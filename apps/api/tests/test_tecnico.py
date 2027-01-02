"""Permesso tecnico di Sestante (D-11): apre gli Aggiornamenti e nient'altro."""

from __future__ import annotations

import time
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount
from django.core.cache import cache
from django.test import Client

from apps.accounts.adapters import _sync_ruoli_globali
from apps.accounts.models import NESSUN_RUOLO, Nomina, Ruolo, User
from apps.aggiornamenti.models import ReleaseGitHub, RichiestaAggiornamento, StatoRichiesta
from apps.api.tests.conftest import json_body

pytestmark = pytest.mark.django_db

BASE = "/api/v1/aggiornamenti"


@pytest.fixture(autouse=True)
def ambiente(settings, tmp_path):
    cache.clear()  # Impostazioni (manutenzione) è in cache
    settings.AGGIORNAMENTI_DIR = tmp_path / "aggiornamenti"
    r = ReleaseGitHub.get()
    r.versione = "v99.0.0"
    r.save()
    yield
    cache.clear()


@pytest.fixture
def tecnico(db) -> User:
    u = User.objects.create_user(username="t@test.it", email="t@test.it")
    _sync_ruoli_globali(u, ["tecnici"])
    u.refresh_from_db()
    return u


def _sessione(u: User, *, at: float = 0, auth_time: float | None = 0) -> Client:
    """Sessione aperta con Sestante: `at` e `auth_time` in secondi rispetto ad adesso."""
    adesso = time.time()
    SocialAccount.objects.update_or_create(
        user=u,
        provider="sestante",
        defaults={
            "uid": f"sub-{u.pk}",
            "extra_data": {
                "userinfo": {},
                "id_token": {} if auth_time is None else {"auth_time": int(adesso + auth_time)},
            },
        },
    )
    c = Client()
    c.force_login(u)
    s = c.session
    s["account_authentication_methods"] = [
        {
            "method": "socialaccount",
            "provider": "sestante",
            "uid": f"sub-{u.pk}",
            "at": adesso + at,
        }
    ]
    s["account_authentication_methods_user"] = str(u.pk)
    if auth_time is not None:
        s["sestante_auth_time"] = int(adesso + auth_time)
    s.save()
    return c


def _chiedi(c: Client):
    return c.post(f"{BASE}/richiesta", **json_body({"versione": "v99.0.0"}))


# ── Da dove arriva ──────────────────────────────────────────────────────────


def test_dato_e_tolto_dal_gruppo(tecnico):
    assert tecnico.tecnico and tecnico.solo_tecnico
    assert tecnico.ruolo == NESSUN_RUOLO
    assert not Nomina.objects.filter(utente=tecnico).exists()
    _sync_ruoli_globali(tecnico, ["altro"])
    tecnico.refresh_from_db()
    assert not tecnico.tecnico and not tecnico.puo_aggiornare_server


def test_si_somma_al_ruolo(utenti):
    u = utenti["crp"]
    _sync_ruoli_globali(u, ["tecnici"])
    u.refresh_from_db()
    assert u.ruolo == Ruolo.CRP and not u.solo_tecnico
    c = _sessione(u)
    assert c.get(BASE).status_code == 200
    assert c.get("/api/v1/diari").status_code == 200
    assert c.get("/api/v1/impostazioni").status_code == 403


def test_con_la_password_serve_la_mfa(tecnico):
    c = Client()
    c.force_login(tecnico)
    r = c.get(BASE)
    assert r.status_code == 403 and r.json()["mfa_da_configurare"] is True
    Authenticator.objects.create(
        user=tecnico, type=Authenticator.Type.TOTP, data={"secret": "A" * 16}
    )
    # Con la MFA entra, ma il permesso resta legato a Sestante (D-12)
    assert c.get("/api/v1/helpdesk").status_code == 200
    assert c.get(BASE).status_code == 403


# ── Cosa vede ───────────────────────────────────────────────────────────────


def _percorsi_get() -> list[str]:
    """Tutti i GET autenticati dello schema OpenAPI, con 1 al posto dei parametri."""
    import re

    from apps.api.api import api

    return sorted(
        re.sub(r"\{[^}]+\}", "1", p)
        for p, metodi in api.get_openapi_schema()["paths"].items()
        if "get" in metodi and metodi["get"].get("security")
    )


def test_ogni_altra_lettura_risponde_no(tecnico, diario, utenti):
    c = _sessione(tecnico)
    percorsi = _percorsi_get()
    assert len(percorsi) > 30
    ammessi = ("/api/v1/me", "/api/v1/aggiornamenti", "/api/v1/helpdesk", "/api/v1/sito")
    for p in percorsi:
        stato = c.get(p).status_code
        if p.startswith(ammessi):
            assert stato in (200, 404), (p, stato)
        else:
            assert stato == 403, (p, stato)


def test_menu_e_profilo(tecnico, client_di):
    me = _sessione(tecnico).get("/api/v1/me").json()
    assert me["solo_tecnico"] is True
    assert {k for k, v in me["menu"].items() if v} == {
        "puo_aggiornare_server",
        "puo_vedere_helpdesk",
    }
    menu = client_di("segreteria").get("/api/v1/me").json()["menu"]
    assert menu["puo_aggiornare_server"] is False
    assert client_di("admin").get("/api/v1/me").json()["menu"]["puo_aggiornare_server"] is True


def test_messaggi_solo_i_propri(tecnico, client_di):
    r = client_di("crp").post(
        "/api/v1/helpdesk", **json_body({"oggetto": "Altrui", "descrizione": "x", "categoria": ""})
    )
    lista = _sessione(tecnico).get("/api/v1/helpdesk")
    assert lista.status_code == 200, (r.status_code, lista.content)
    assert lista.json()["count"] == 0


def test_storico_senza_email_altrui(tecnico, utenti, client_di):
    for u, messaggio in (
        (utenti["admin"], f"Annullato da {utenti['admin'].email}."),
        (tecnico, f"Annullato da {tecnico.email}."),
    ):
        RichiestaAggiornamento.objects.create(
            versione="v1.0.0",
            versione_partenza="0.9.0",
            richiesta_da=u,
            richiesta_da_email=u.email,
            stato=StatoRichiesta.ANNULLATO,
            messaggio=messaggio,
        )
    r = _sessione(tecnico).get(f"{BASE}/storico")
    assert utenti["admin"].email not in r.content.decode()
    assert sorted(v["richiesta_da"] for v in r.json()["items"]) == ["", tecnico.email]
    assert utenti["admin"].email in client_di("admin").get(f"{BASE}/storico").content.decode()


def test_email_nascoste_anche_nei_registri(tecnico, client_di):
    RichiestaAggiornamento.objects.create(
        versione="v1.0.0",
        stato=StatoRichiesta.FALLITO,
        log="DETAIL: Key (email)=(mario.rossi@example.org) already exists.",
    )
    r = _sessione(tecnico).get(f"{BASE}/storico").json()["items"][0]
    assert r["log"] == "DETAIL: Key (email)=([email]) already exists."
    assert "mario.rossi" in client_di("admin").get(f"{BASE}/storico").json()["items"][0]["log"]


def test_registro_in_corso_senza_email(tecnico, settings):
    import json

    settings.AGGIORNAMENTI_DIR.mkdir(parents=True)
    (settings.AGGIORNAMENTI_DIR / "stato.json").write_text(
        json.dumps({"id": 999, "log": ["errore per mario@example.org"]})
    )
    r = _sessione(tecnico).get(f"{BASE}/stato")
    assert r.json()["stato"]["log"] == ["errore per [email]"]


def test_senza_ruolo_ne_permesso_non_vede_di_piu(tecnico):
    _sync_ruoli_globali(tecnico, [])
    c = _sessione(tecnico)
    for p in ("/edizioni", "/org/albero", "/diari", "/aggiornamenti"):
        assert c.get(f"/api/v1{p}").status_code == 403, p
    assert c.get("/api/v1/me").status_code == 200


def test_manutenzione(tecnico, utenti, client_di):
    from apps.siteconfig.models import Impostazioni

    imp = Impostazioni.get()
    imp.manutenzione = True
    imp.save()
    c = _sessione(tecnico)
    assert c.get("/api/v1/me").status_code == 200
    assert c.get(f"{BASE}/stato").status_code == 200
    assert c.get("/api/v1/helpdesk").status_code == 503
    # Sommato a un altro ruolo non apre il resto durante la manutenzione
    _sync_ruoli_globali(utenti["crp"], ["tecnici"])
    assert client_di("crp").get("/api/v1/diari").status_code == 503


def test_chi_impersona_non_prende_il_permesso(tecnico, client_di):
    c = client_di("segreteria")
    r = c.post(f"/api/v1/utenti/{tecnico.pk}/impersona")
    assert r.status_code == 200, r.content
    assert c.get("/api/v1/me").json()["email"] == tecnico.email
    assert c.get(BASE).status_code == 403


# ── Conferma dell'identità ──────────────────────────────────────────────────


def test_avvia_dopo_la_conferma_con_sestante(tecnico):
    r = _chiedi(_sessione(tecnico, at=-10, auth_time=-20))
    assert r.status_code == 201, r.content


@pytest.mark.parametrize(
    ("at", "auth_time"),
    [
        (-400, -400),  # login vecchio
        (-10, -4000),  # login recente ma senza ridare le credenziali a Sestante
        (-10, None),  # Sestante non dice quando sono state date
    ],
)
def test_senza_conferma_recente(tecnico, at, auth_time):
    r = _chiedi(_sessione(tecnico, at=at, auth_time=auth_time))
    assert r.status_code == 401
    assert r.json()["flussi"] == [{"id": "sestante"}]
    assert not RichiestaAggiornamento.objects.exists()


def _password_appena_confermata(u: User) -> Client:
    u.set_password("pw-test-123")
    u.save()
    Authenticator.objects.get_or_create(
        user=u, type=Authenticator.Type.TOTP, defaults={"data": {"secret": "A" * 16}}
    )
    c = Client()
    c.force_login(u)
    r = c.post("/_allauth/browser/v1/auth/reauthenticate", **json_body({"password": "pw-test-123"}))
    assert r.status_code == 200, r.content
    return c


def test_la_password_non_basta_a_chi_ha_il_permesso_da_sestante(tecnico, db):
    assert _chiedi(_password_appena_confermata(tecnico)).status_code == 403
    admin = User.objects.create_user(username="a@test.it", email="a@test.it")
    _sync_ruoli_globali(admin, ["admin-multipiattaforma"])
    admin.refresh_from_db()
    assert _chiedi(_password_appena_confermata(admin)).status_code == 403


def test_la_password_basta_all_admin_nominato_in_plancia(db):
    u = User.objects.create_user(username="l@test.it", email="l@test.it", ruolo=Ruolo.ADMIN)
    Nomina.objects.create(utente=u, ruolo=Ruolo.ADMIN)
    # Anche se lo è pure da Sestante
    _sync_ruoli_globali(u, ["admin-multipiattaforma", "tecnici"])
    assert _chiedi(_password_appena_confermata(u)).status_code == 201


def test_annullare_chiede_la_stessa_conferma(tecnico):
    assert _chiedi(_sessione(tecnico)).status_code == 201
    vecchia = _sessione(tecnico, at=-400, auth_time=-400)
    r = vecchia.post(f"{BASE}/richiesta/annulla")
    assert r.status_code == 401 and r.json()["flussi"] == [{"id": "sestante"}]
    assert _sessione(tecnico).post(f"{BASE}/richiesta/annulla").status_code == 200


def test_conferma_in_un_altra_sessione_non_vale(tecnico):
    vecchia = _sessione(tecnico, at=-10, auth_time=-4000)
    _sessione(tecnico)  # conferma vera su un altro dispositivo
    assert _chiedi(vecchia).status_code == 401


def test_nessuno_si_nomina_admin_da_solo(db):
    u = User.objects.create_user(username="a@test.it", email="a@test.it")
    _sync_ruoli_globali(u, ["admin-multipiattaforma"])
    r = _sessione(u).post(f"/api/v1/utenti/{u.pk}/nomine", **json_body({"ruolo": "admin"}))
    assert r.status_code == 403, r.content
    assert not Nomina.objects.filter(utente=u, da_sso=False).exists()


def test_auth_time_salvato_nella_sessione(tecnico):
    from types import SimpleNamespace

    from apps.accounts.signals import ricorda_auth_time_sestante

    request = SimpleNamespace(session={"sestante_auth_time": 1})
    account = SimpleNamespace(provider="sestante", extra_data={"id_token": {"auth_time": 50}})
    ricorda_auth_time_sestante(None, request, tecnico, sociallogin=SimpleNamespace(account=account))
    assert request.session == {"sestante_auth_time": 50}
    ricorda_auth_time_sestante(None, request, tecnico)  # login con password
    assert request.session == {}


def test_gruppi_solo_da_userinfo():
    from apps.accounts.adapters import _sestante_groups

    assert _sestante_groups({"id_token": {"groups": ["tecnici"]}}) == []
    assert _sestante_groups({"userinfo": {"groups": ["tecnici"]}}) == ["tecnici"]


def test_gruppo_perso_non_avvia_niente(tecnico):
    c = _sessione(tecnico)
    _sync_ruoli_globali(tecnico, [])
    assert _chiedi(c).status_code == 403
    assert c.post(f"{BASE}/conferma-sestante").status_code == 403


def test_indirizzo_di_sestante(tecnico, client_di, monkeypatch, settings):
    from allauth.socialaccount.providers.openid_connect.views import OpenIDConnectOAuth2Adapter

    settings.SOCIALACCOUNT_PROVIDERS = {
        "openid_connect": {
            "APPS": [
                {
                    "provider_id": "sestante",
                    "name": "S",
                    "client_id": "id",
                    "secret": "s",
                    "settings": {"server_url": "https://auth.example.test/application/o/plancia"},
                }
            ]
        }
    }
    monkeypatch.setattr(
        OpenIDConnectOAuth2Adapter,
        "openid_config",
        {
            "authorization_endpoint": "https://auth.example.test/authorize/",
            "token_endpoint": "https://auth.example.test/token/",
        },
    )
    r = _sessione(tecnico).post(f"{BASE}/conferma-sestante")
    assert r.status_code == 200, r.content
    url = urlparse(r.json()["url"])
    assert url.netloc == "auth.example.test"
    assert parse_qs(url.query)["max_age"] == ["120"]
    assert client_di("admin").post(f"{BASE}/conferma-sestante").status_code == 403


def test_sestante_non_risponde(tecnico, monkeypatch):
    import requests

    def esplode(*a, **k):
        raise requests.ConnectionError

    monkeypatch.setattr("allauth.socialaccount.adapter.get_adapter", esplode)
    r = _sessione(tecnico).post(f"{BASE}/conferma-sestante")
    assert r.status_code == 503 and "Sestante" in r.json()["detail"]


@pytest.fixture
def idp(settings, monkeypatch):
    """Sestante simulato dietro la vera callback di allauth."""
    from allauth.socialaccount.providers.openid_connect.views import OpenIDConnectOAuth2Adapter as A

    app = {"provider_id": "sestante", "name": "S", "client_id": "id", "secret": "s"}
    app["settings"] = {"server_url": "https://auth.example.test/x"}
    settings.SOCIALACCOUNT_PROVIDERS = {"openid_connect": {"APPS": [app]}}
    stato = {"groups": ["tecnici"], "auth_time": int(time.time())}

    def token(self, *a, **k):
        self.did_fetch_access_token = True
        return {"access_token": "a", "id_token": "x"}

    def userinfo(self, token):
        return {"sub": "sub-x", "email": "t@test.it", "name": "T", "groups": stato["groups"]}

    monkeypatch.setattr(
        A,
        "openid_config",
        {
            "authorization_endpoint": "https://auth.example.test/authorize/",
            "token_endpoint": "https://auth.example.test/token/",
            "userinfo_endpoint": "https://auth.example.test/userinfo/",
            "jwks_uri": "https://auth.example.test/jwks/",
            "issuer": "https://auth.example.test/",
        },
    )
    monkeypatch.setattr(A, "get_access_token_data", token)
    monkeypatch.setattr(A, "_fetch_user_info", userinfo)
    monkeypatch.setattr(
        A, "_decode_id_token", lambda *a: {"sub": "sub-x", "auth_time": stato["auth_time"]}
    )
    return stato


@pytest.mark.parametrize(
    ("cambio", "ritorno", "atteso"),
    [
        ({}, {"code": "c"}, 201),
        ({"auth_time": 1000}, {"code": "c"}, 401),  # credenziali non ridate
        ({"groups": []}, {"code": "c"}, 403),  # gruppo perso
        ({}, {"error": "access_denied"}, 401),  # annullato su Sestante
    ],
)
def test_giro_completo(tecnico, idp, cambio, ritorno, atteso):
    from allauth.account.models import EmailAddress

    EmailAddress.objects.create(user=tecnico, email=tecnico.email, verified=True, primary=True)
    c = _sessione(tecnico, at=-4000, auth_time=-4000)
    SocialAccount.objects.update(uid="sub-x")
    assert _chiedi(c).status_code == 401
    idp.update(cambio)
    url = c.post(f"{BASE}/conferma-sestante").json()["url"]
    (state,) = parse_qs(urlparse(url).query)["state"]
    r = c.get("/accounts/oidc/sestante/login/callback/", {"state": state, **ritorno})
    assert r.status_code == 302
    assert r["Location"].startswith("/impostazioni/aggiornamenti?confermata=1")
    assert ("error=" in r["Location"]) == ("error" in ritorno)
    assert _chiedi(c).status_code == atteso


# ── Timone ──────────────────────────────────────────────────────────────────


def test_comunicato_a_timone(tecnico, utenti):
    from apps.accounts.ruoli_timone import PersonaChiesta, ruoli_di

    (voce,) = ruoli_di([PersonaChiesta("x", tecnico.email)])
    assert voce["esito"] == "trovata"
    assert [(r["codice"], r["origine"]) for r in voce["ruoli"]] == [("TECNICO", "sestante")]
    # Un ragazzo resta escluso anche con il gruppo
    _sync_ruoli_globali(utenti["csq"], ["tecnici"])
    (voce,) = ruoli_di([PersonaChiesta("y", utenti["csq"].email)])
    assert voce["esito"] == "non_trovata"
