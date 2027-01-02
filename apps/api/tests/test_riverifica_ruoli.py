"""Ruoli ricevuti da Sestante: validità nella sessione e sospensione (D-12, issue n. 13)."""

from __future__ import annotations

import time
from datetime import timedelta
from importlib import import_module
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount
from django.test import Client
from django.utils import timezone

from apps.accounts.adapters import VALIDITA_RUOLI_SSO, _sync_ruoli_globali, ruolo_richiede_mfa
from apps.accounts.models import NESSUN_RUOLO, Nomina, Ruolo, User
from apps.accounts.services import email_amministratori
from apps.api.tests.conftest import json_body
from apps.api.tests.test_tecnico import idp  # noqa: F401

pytestmark = pytest.mark.django_db

INTESTAZIONE = "X-Plancia-Ruoli-Da-Riverificare"
GRUPPI = {"admin": "admin-multipiattaforma", "segreteria": "segreteria"}


def _utente(ruolo: str, email: str = "sso@test.it") -> User:
    u = User.objects.create_user(username=email, email=email, password="pw-test-123")
    _sync_ruoli_globali(u, [GRUPPI.get(ruolo, ruolo)])
    u.refresh_from_db()
    return u


def _con_totp(u: User) -> User:
    Authenticator.objects.create(user=u, type=Authenticator.Type.TOTP, data={"secret": "A" * 16})
    return u


def _sospendi(u: User, giorni: int = 31) -> None:
    User.objects.filter(pk=u.pk).update(ruoli_sso_letti_at=timezone.now() - timedelta(days=giorni))
    u.refresh_from_db()


def _client(u: User, *, eta: float | None = 0, metodo: str = "socialaccount") -> Client:
    """`eta`: secondi dall'accesso con Sestante; None = accesso con la password."""
    c = Client()
    c.force_login(u)
    s = c.session
    record = {"method": "password", "at": time.time()}
    if eta is not None:
        record = {"method": metodo, "provider": "sestante", "uid": "x", "at": time.time() - eta}
    s["account_authentication_methods"] = [record]
    s["account_authentication_methods_user"] = str(u.pk)
    s.save()
    return c


# ── Nella sessione ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("ruolo", ["admin", "segreteria"])
def test_vale_solo_entrando_con_sestante(ruolo):
    u = _con_totp(_utente(ruolo))
    buona = _client(u)
    assert buona.get("/api/v1/utenti").status_code == 200
    assert INTESTAZIONE not in buona.get("/api/v1/me")

    locale = _client(u, eta=None)
    r = locale.get("/api/v1/utenti")
    assert r.status_code == 403 and r.json()["sestante_da_riverificare"] is True
    r = locale.get("/api/v1/me")
    assert r[INTESTAZIONE] == "1"
    me = r.json()
    assert me["ruolo"]["chiave"] == NESSUN_RUOLO and me["ruoli_attivi"] == []
    assert [x["chiave"] for x in me["ruoli_da_riverificare"]] == [ruolo]
    assert not any(me["menu"][f] for f in ("puo_vedere_utenti", "puo_vedere_impostazioni"))

    u.refresh_from_db()
    assert u.ruolo == ruolo
    # L'altra sessione, aperta con Sestante, non ne risente
    assert buona.get("/api/v1/utenti").status_code == 200


@pytest.mark.parametrize(("scarto", "stato"), [(-60, 200), (60, 403)])
def test_scade_dopo_quattro_ore(scarto, stato):
    c = _client(_utente("segreteria"), eta=VALIDITA_RUOLI_SSO + scarto)
    assert c.get("/api/v1/utenti").status_code == stato


def test_altro_provider_non_vale():
    c = _client(_con_totp(_utente("segreteria")), eta=0)
    s = c.session
    s["account_authentication_methods"][0]["provider"] = "google"
    s.save()
    assert c.get("/api/v1/utenti").status_code == 403


def test_non_si_sceglie_e_restano_i_ruoli_locali():
    u = _con_totp(_utente("segreteria"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.INCARICATO_EG)
    c = _client(u, eta=None)
    assert c.get("/api/v1/me").json()["ruolo"]["chiave"] == Ruolo.INCARICATO_EG
    assert c.get("/api/v1/utenti").status_code == 200
    r = c.post("/api/v1/me/ruolo", **json_body({"ruolo": "segreteria"}))
    assert r.status_code == 422
    u.refresh_from_db()
    assert u.ruolo == Ruolo.SEGRETERIA


def test_stesso_ruolo_anche_locale():
    u = _con_totp(_utente("admin"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.ADMIN)
    _sospendi(u)
    r = _client(u, eta=None).get("/api/v1/impostazioni")
    assert r.status_code == 200 and INTESTAZIONE not in r


def test_superutente_invariato(client_di):
    r = client_di("admin").get("/api/v1/impostazioni")
    assert r.status_code == 200 and INTESTAZIONE not in r


def test_tecnico():
    u = _con_totp(_utente("tecnici"))
    assert _client(u).get("/api/v1/aggiornamenti").status_code == 200
    c = _client(u, eta=None)
    assert c.get("/api/v1/aggiornamenti").status_code == 403
    me = c.get("/api/v1/me").json()
    assert me["solo_tecnico"] is False
    assert me["ruoli_da_riverificare"] == [{"chiave": "tecnico", "etichetta": "Tecnico"}]


def test_percorsi_django():
    """`/admin/` e i proxy leggono lo stesso ruolo."""
    u = _con_totp(_utente("admin"))
    assert _client(u, eta=None).get("/mailadmin/").status_code in (302, 403, 404)


@pytest.mark.parametrize(
    ("percorso", "ritorno"),
    [
        ("/admin/org/socio/?q=a", "/admin/org/socio/?q=a"),
        ("/admin/login/?next=//altro.example", "/admin/"),
        ("/mailadmin/", "/mailadmin/"),
        ("/celery/", "/celery/"),
    ],
)
def test_le_pagine_degli_admin_propongono_sestante(percorso, ritorno):
    from urllib.parse import urlencode

    u = _con_totp(_utente("admin"))
    User.objects.filter(pk=u.pk).update(is_staff=True)
    r = _client(u, eta=None).get(percorso, follow=True)
    assert r.status_code == 403
    assert f'href="/accesso/sestante?{urlencode({"next": ritorno})}"' in r.content.decode()


@pytest.mark.parametrize("ruolo", ["segreteria", "incaricato_eg"])
def test_chi_non_e_admin_vede_accesso_negato(client_di, ruolo):
    for percorso in ("/admin/", "/mailadmin/", "/celery/"):
        r = client_di(ruolo).get(percorso, follow=True)
        assert r.status_code == 403 and b"/accesso/sestante" not in r.content


def test_segreteria_da_riconfermare_non_basta():
    r = _client(_con_totp(_utente("segreteria")), eta=None).get("/mailadmin/")
    assert r.status_code == 403 and b"/accesso/sestante" not in r.content


# ── Impersonazione ──────────────────────────────────────────────────────────


def test_impersonazione_finisce_con_la_validita(utenti):
    c = _client(_utente("segreteria"))
    assert c.post(f"/api/v1/utenti/{utenti['crp'].pk}/impersona").status_code == 200
    assert c.get("/api/v1/me").json()["ruoli_da_riverificare"] == []
    s = c.session
    accessi = s["plancia_accesso_operatore"]
    accessi[0]["account_authentication_methods"][0]["at"] -= VALIDITA_RUOLI_SSO + 1
    s["plancia_accesso_operatore"] = accessi
    s.save()
    assert c.get("/api/v1/diari").status_code == 401


def test_chi_entra_con_la_password_non_impersona(utenti):
    c = _client(_con_totp(_utente("segreteria")), eta=None)
    assert c.post(f"/api/v1/utenti/{utenti['crp'].pk}/impersona").status_code == 403


def _scade_operatore(c: Client) -> None:
    s = c.session
    accessi = s["plancia_accesso_operatore"]
    accessi[0]["account_authentication_methods"][0]["at"] -= VALIDITA_RUOLI_SSO + 1
    s["plancia_accesso_operatore"] = accessi
    s.save()


@pytest.mark.parametrize(("chi", "stato"), [("admin", 401), ("crp", 200)])
def test_scaduto_l_admin_la_segreteria_non_resta_admin(utenti, chi, stato):
    u = _con_totp(_utente("admin"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.SEGRETERIA)
    c = _client(u)
    assert c.post(f"/api/v1/utenti/{utenti[chi].pk}/impersona").status_code == 200
    assert c.get("/api/v1/me").status_code == 200
    _scade_operatore(c)
    assert c.get("/api/v1/me").status_code == stato


def test_a_fine_impersonazione_il_profilo_e_quello_della_sessione(utenti):
    u = _con_totp(_utente("admin"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.SEGRETERIA)
    c = _client(u)
    c.post(f"/api/v1/utenti/{utenti['crp'].pk}/impersona")
    _scade_operatore(c)
    me = c.post("/api/v1/me/impersonazione/termina").json()
    assert me["ruolo"]["chiave"] == Ruolo.SEGRETERIA
    assert [r["chiave"] for r in me["ruoli_da_riverificare"]] == ["admin"]


# ── Il ruolo della sessione non finisce sul database ────────────────────────


def test_cambio_password_non_tocca_il_ruolo():
    u = _con_totp(_utente("admin"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.CRP)
    c = _client(u, eta=None)
    r = c.post(
        "/_allauth/browser/v1/account/password/change",
        **json_body({"current_password": "pw-test-123", "new_password": "Nuova-frase-lunga-9"}),
    )
    assert r.status_code == 200, r.content
    u.refresh_from_db()
    assert u.check_password("Nuova-frase-lunga-9") and u.ruolo == Ruolo.ADMIN


def test_salvare_non_annulla_una_revoca():
    u = _utente("tecnici")
    vecchio = User.objects.get(pk=u.pk)
    _sync_ruoli_globali(u, [])
    vecchio.first_name = "Nome"
    vecchio.save()
    u.refresh_from_db()
    assert u.first_name == "Nome" and u.tecnico is False


def test_il_ruolo_scelto_si_salva():
    u = _con_totp(_utente("segreteria"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.PGV)
    r = _client(u, eta=None).post("/api/v1/me/ruolo", **json_body({"ruolo": "pgv"}))
    assert r.status_code == 200
    u.refresh_from_db()
    assert u.ruolo == Ruolo.PGV


# ── Niente ruoli locali a se stessi grazie a Sestante ───────────────────────


def test_non_si_nomina_da_solo(utenti):
    from apps.accounts.roles import nomina

    u = _utente("admin")
    u.socio = utenti["segreteria"].socio.__class__.objects.create(
        codice_socio="700099",
        nome="Sso",
        cognome="Test",
        categoria="capo",
        zona=utenti["crp"].socio.zona,
        gruppo=utenti["crp"].socio.gruppo,
    )
    u.save(update_fields=["socio"])
    with pytest.raises(PermissionError, match="Sestante"):
        nomina(u, u, Ruolo.SEGRETERIA)
    Nomina.objects.create(utente=u, ruolo=Ruolo.ADMIN)
    assert nomina(u, u, Ruolo.SEGRETERIA).ruolo == Ruolo.SEGRETERIA


def test_403_dei_router_dice_di_rientrare(diario):
    u = _con_totp(_utente("segreteria"))
    Nomina.objects.create(utente=u, ruolo=Ruolo.PGV)
    r = _client(u, eta=None).get(f"/api/v1/diari/{diario.pk}/anagrafica")
    assert r.status_code == 403 and r.json()["sestante_da_riverificare"] is True


# ── Sospensione dopo 30 giorni ──────────────────────────────────────────────


def _timone(u: User) -> dict:
    from apps.accounts.ruoli_timone import PersonaChiesta, ruoli_di

    (voce,) = ruoli_di([PersonaChiesta("x", u.email)])
    return voce


@pytest.mark.parametrize(("giorni", "valido"), [(29, True), (31, False)])
def test_email_e_timone(giorni, valido):
    a, t = _utente("admin"), _utente("tecnici", "t@test.it")
    _sospendi(a, giorni)
    _sospendi(t, giorni)
    assert (a.email in email_amministratori()) is valido
    for u, codice in ((a, "admin"), (t, "TECNICO")):
        voce = _timone(u)
        assert voce["esito"] == "trovata"
        assert [r["codice"] for r in voce["ruoli"]] == ([codice] if valido else [])


def test_torna_al_primo_accesso():
    u = _utente("admin")
    _sospendi(u)
    u.allinea_ruolo()
    u.refresh_from_db()
    assert u.ruolo == NESSUN_RUOLO and u.ruoli_attivi == []
    assert Nomina.objects.get(utente=u).attiva  # sospesa, non revocata
    _sync_ruoli_globali(u, [GRUPPI["admin"]])
    u.refresh_from_db()
    assert u.ruolo == Ruolo.ADMIN and u.email in email_amministratori()
    assert Nomina.objects.filter(utente=u).count() == 1


def test_torna_admin_anche_con_un_ruolo_locale_in_uso():
    u = _utente("admin")
    Nomina.objects.create(utente=u, ruolo=Ruolo.PGV)
    _sospendi(u)
    u.allinea_ruolo()
    assert u.ruolo == Ruolo.PGV
    _sync_ruoli_globali(u, [GRUPPI["admin"]])
    u.refresh_from_db()
    assert u.ruolo == Ruolo.ADMIN


def test_rientrare_non_cambia_il_ruolo_scelto():
    u = _utente("segreteria")
    Nomina.objects.create(utente=u, ruolo=Ruolo.PGV)
    User.objects.filter(pk=u.pk).update(ruolo=Ruolo.PGV)
    u.refresh_from_db()
    _sync_ruoli_globali(u, ["segreteria"])
    u.refresh_from_db()
    assert u.ruolo == Ruolo.PGV


def test_nomina_mostrata_sospesa(client_di):
    u = _utente("segreteria")
    url = f"/api/v1/utenti/{u.pk}"
    c = client_di("admin")
    assert c.get(url).json()["nomine"][0]["sospesa"] is False
    _sospendi(u)
    n = c.get(url).json()["nomine"][0]
    assert n["sospesa"] is True and n["attiva"] is True


# ── La sospensione non toglie protezioni ────────────────────────────────────


@pytest.fixture
def admin_sospeso() -> User:
    u = _utente("admin")
    _sospendi(u)
    u.allinea_ruolo()
    u.refresh_from_db()
    assert u.ruolo == NESSUN_RUOLO
    return u


def test_non_impersonabile_ne_modificabile(admin_sospeso, client_di):
    c = client_di("segreteria")
    url = f"/api/v1/utenti/{admin_sospeso.pk}"
    d = c.get(url).json()
    assert d["puo_impersonare"] is False and d["puo_modificare_nome"] is False
    assert c.post(f"{url}/impersona").status_code == 403
    assert c.patch(url, **json_body({"first_name": "Altro"})).status_code == 403


def test_link_di_invito_non_apre_la_sessione(admin_sospeso):
    from apps.notifications.service import login_da_invito_consentito

    admin_sospeso.set_unusable_password()
    admin_sospeso.save(update_fields=["password"])
    assert login_da_invito_consentito(admin_sospeso) is False


def test_mfa_sempre_obbligatoria(admin_sospeso, settings):
    from apps.accounts.adapters import PlanciaMFAAdapter

    settings.DEBUG = False
    assert ruolo_richiede_mfa(admin_sospeso)
    r = _client(admin_sospeso, eta=None).get("/api/v1/helpdesk")
    assert r.status_code == 403 and r.json()["mfa_da_configurare"] is True
    _con_totp(admin_sospeso)
    totp = Authenticator.objects.get(user=admin_sospeso)
    assert PlanciaMFAAdapter().can_delete_authenticator(totp) is False


def test_mfa_anche_senza_data_di_lettura():
    u = User.objects.create_user(username="x@test.it", email="x@test.it", ruolo=Ruolo.ADMIN)
    Nomina.objects.create(utente=u, ruolo=Ruolo.ADMIN, da_sso=True)
    u.allinea_ruolo()
    assert u.ruolo == NESSUN_RUOLO and ruolo_richiede_mfa(u)


def test_non_si_ricrea_come_utente_staff(admin_sospeso, utenti):
    from apps.accounts.roles import nomina_staff_diretto

    with pytest.raises(ValueError, match="già ruoli"):
        nomina_staff_diretto(utenti["admin"], admin_sospeso.email, "A", "B", "segreteria")


# ── Giro con la vera callback ───────────────────────────────────────────────


@pytest.mark.parametrize("totp", [False, True])
@pytest.mark.parametrize("eta", [None, VALIDITA_RUOLI_SSO + 60])
@pytest.mark.parametrize(("gruppi", "stato"), [(["segreteria"], 200), ([], 403)])
def test_rientro_a_sessione_aperta(idp, totp, eta, gruppi, stato):  # noqa: F811
    from allauth.account.models import EmailAddress

    u = _utente("segreteria", "t@test.it")
    if totp or eta is None:
        _con_totp(u)
    EmailAddress.objects.create(user=u, email=u.email, verified=True, primary=True)
    SocialAccount.objects.create(user=u, provider="sestante", uid="sub-x", extra_data={})
    idp["groups"] = gruppi
    c = _client(u, eta=eta)
    assert c.get("/api/v1/utenti").status_code == 403
    r = c.post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": "sestante", "callback_url": "/accesso/ritorno", "process": "login"},
    )
    assert r.status_code == 302, r.content
    (state,) = parse_qs(urlparse(r["Location"]).query)["state"]
    r = c.get("/accounts/oidc/sestante/login/callback/", {"state": state, "code": "c"})
    assert r.status_code == 302 and "error" not in r["Location"]
    assert c.get("/_allauth/browser/v1/auth/session").status_code == 200
    assert c.get("/api/v1/utenti").status_code == stato


# ── Migrazione ──────────────────────────────────────────────────────────────


def test_data_iniziale():
    from django.apps import apps

    con_account, senza, estraneo = (
        _utente("admin", "a@test.it"),
        _utente("segreteria", "b@test.it"),
        User.objects.create_user(username="c@test.it", email="c@test.it"),
    )
    User.objects.update(ruoli_sso_letti_at=None)
    SocialAccount.objects.create(user=con_account, provider="sestante", uid="1", extra_data={})
    accesso = timezone.now() - timedelta(days=3)
    SocialAccount.objects.update(last_login=accesso)
    import_module("apps.accounts.migrations.0005_ruoli_sso_letti_at").data_iniziale(apps, None)
    for u in (con_account, senza, estraneo):
        u.refresh_from_db()
    assert con_account.ruoli_sso_letti_at == accesso
    assert senza.ruoli_sso_letti_at == Nomina.objects.get(utente=senza).creato_at
    assert estraneo.ruoli_sso_letti_at is None
