"""Un account non si prende passando da inviti, impersonazione o provider esterni."""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.test import Client, RequestFactory

from apps.accounts.adapters import PlanciaSocialAccountAdapter
from apps.accounts.models import Nomina, Ruolo, User
from apps.api.tests.conftest import json_body
from apps.notifications.models import Invito, StatoInvito, TipoInvito
from apps.notifications.service import crea_o_ottieni_utente_per_socio

pytestmark = pytest.mark.django_db


def _socio(org, email: str, codice: str = "710001", categoria: str = "ragazzo"):
    from apps.org.models import Socio

    return Socio.objects.create(
        codice_socio=codice,
        nome="Nuovo",
        cognome="Socio",
        email=email,
        categoria=categoria,
        zona=org["zona"],
        gruppo=org["gruppo"],
    )


def _account(caso: str) -> User:
    u = User.objects.create_user(username="x@test.it", email="X@test.it", ruolo=Ruolo.CSQ)
    u.set_unusable_password()
    if caso == "superutente":
        u.is_superuser = True
    elif caso == "password":
        u.set_password("pw-test-123")
    elif caso == "sestante":
        SocialAccount.objects.create(user=u, provider="sestante", uid="1", extra_data={})
    elif caso == "sospeso":
        Nomina.objects.create(utente=u, ruolo=Ruolo.ADMIN, da_sso=True)
    elif caso == "tecnico":
        User.objects.filter(pk=u.pk).update(tecnico=True)
    elif caso != "nuovo":
        Nomina.objects.create(utente=u, ruolo=caso)
    u.save()
    u.refresh_from_db()
    return u


USATI = ["admin", "crp", "sospeso", "tecnico", "superutente", "password", "sestante"]


# ── Inviti ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("caso", USATI)
def test_un_ragazzo_non_si_collega_a_un_account_in_uso(org, caso):
    altro = _account(caso)
    u = crea_o_ottieni_utente_per_socio(_socio(org, "x@test.it"), "csq")
    altro.refresh_from_db()
    assert u.pk != altro.pk and altro.socio is None
    assert u.email == "noemail.710001@noemail.internal" and u.username == "710001"


def test_due_ragazzi_con_la_stessa_email(org):
    primo = crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it"), "csq")
    secondo = crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it", "710002"), "csq")
    assert primo.pk != secondo.pk and primo.email == "casa@test.it"


def test_collegamenti_legittimi(org):
    nuovo = _account("nuovo")
    assert crea_o_ottieni_utente_per_socio(_socio(org, "x@test.it"), "csq") == nuovo
    capo = User.objects.create_user(username="c@test.it", email="c@test.it", password="p")
    Nomina.objects.create(utente=capo, ruolo=Ruolo.INCARICATO_EG)
    assert (
        crea_o_ottieni_utente_per_socio(_socio(org, "c@test.it", "710003", "capo"), "crp") == capo
    )


def _attiva(org, diario, utente: User, email: str):
    """Account già collegato per sbaglio a un ragazzo, come prima della correzione."""
    utente.socio = _socio(org, "")
    utente.save(update_fields=["socio"])
    invito = Invito.objects.create(
        diario=diario, utente=utente, ruolo_target=Ruolo.CSQ, tipo=TipoInvito.CODICE_SOCIO
    )
    r = Client().post(
        f"/api/v1/notifiche/inviti/{invito.token}/attiva",
        **json_body({"codice_socio": "710001", "email": email}),
    )
    invito.refresh_from_db()
    utente.refresh_from_db()
    return r, invito


@pytest.mark.parametrize("caso", USATI)
def test_l_invito_non_cambia_l_email_di_un_account_in_uso(org, diario, caso):
    u = _account(caso)
    r, invito = _attiva(org, diario, u, "altro@test.it")
    assert r.status_code == 422 and "email" in r.json()["errori"]
    assert u.email == "X@test.it" and invito.stato == StatoInvito.INVIATO


def test_chi_e_gia_attivo_conferma_con_la_sua_email(org, diario):
    u = _account("password")
    r, invito = _attiva(org, diario, u, "x@test.it")
    assert r.status_code == 200 and r.json()["login"] is False
    assert invito.stato == StatoInvito.ATTIVATO


# ── Impersonazione ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("nomina", [None, Ruolo.CRP])
def test_la_segreteria_non_impersona_un_superutente(client_di, nomina):
    u = _account("superutente")
    if nomina:
        Nomina.objects.create(utente=u, ruolo=nomina)
    url = f"/api/v1/utenti/{u.pk}"
    c = client_di("segreteria")
    assert c.post(f"{url}/impersona").status_code == 403
    assert c.patch(url, **json_body({"first_name": "Altro"})).status_code == 403
    assert client_di("admin").post(f"{url}/impersona").status_code == 200


# ── Provider esterni ────────────────────────────────────────────────────────


def _accesso(provider: str, verificata: bool) -> SocialLogin:
    return SocialLogin(
        user=User(email="x@test.it", username="y"),
        account=SocialAccount(provider=provider, uid="u-1", extra_data={}),
        email_addresses=[EmailAddress(email="x@test.it", verified=verificata, primary=True)],
    )


def _richiesta():
    from django.contrib.sessions.backends.db import SessionStore

    r = RequestFactory().get("/")
    r.session = SessionStore()
    r.user = type("Anon", (), {"is_authenticated": False})()
    return r


@pytest.mark.parametrize("provider", ["microsoft", "google", "apple"])
def test_email_non_verificata_non_collega(provider):
    _account("password")
    with pytest.raises(ImmediateHttpResponse) as e:
        PlanciaSocialAccountAdapter().pre_social_login(_richiesta(), _accesso(provider, False))
    assert e.value.response["Location"].startswith("/accesso?errore=")
    assert not SocialAccount.objects.exists()


def test_email_verificata_collega(settings):
    settings.SOCIALACCOUNT_PROVIDERS = {"google": {"APP": {"client_id": "i", "secret": "s"}}}
    u = _account("password")
    PlanciaSocialAccountAdapter().pre_social_login(_richiesta(), _accesso("google", True))
    assert SocialAccount.objects.get().user == u


def test_chi_era_gia_collegato_entra():
    u = _account("password")
    sl = _accesso("microsoft", False)
    sl.account = SocialAccount.objects.create(
        user=u, provider="microsoft", uid="u-1", extra_data={}
    )
    sl.user = u
    PlanciaSocialAccountAdapter().pre_social_login(_richiesta(), sl)


# ── Registrazione ───────────────────────────────────────────────────────────


def test_nessuno_si_registra_da_solo(db):
    c = Client()
    corpo = {"email": "futuro@test.it", "username": "futuro", "password": "Frase-lunga-9"}
    assert c.post("/_allauth/browser/v1/auth/signup", **json_body(corpo)).status_code == 403
    c.post("/_allauth/browser/v1/auth/webauthn/signup", **json_body({"email": "futuro@test.it"}))
    assert not User.objects.filter(email="futuro@test.it").exists()


def test_solo_sestante_crea_account():
    a = PlanciaSocialAccountAdapter()
    assert a.is_open_for_signup(_richiesta(), _accesso("sestante", True)) is True
    assert a.is_open_for_signup(_richiesta(), _accesso("google", True)) is False


def _occupato(verificata: bool = False) -> User:
    """Account creato da qualcuno con l'email di un'altra persona e una password propria."""
    from allauth.mfa.models import Authenticator

    u = User.objects.create_user(username="occ", email="futuro@test.it", password="di-un-altro")
    User.objects.filter(pk=u.pk).update(ruolo="")
    EmailAddress.objects.create(user=u, email=u.email, verified=verificata, primary=True)
    Authenticator.objects.create(user=u, type=Authenticator.Type.TOTP, data={"secret": "A" * 16})
    u.refresh_from_db()
    return u


@pytest.mark.parametrize("verificata", [False, True])
@pytest.mark.parametrize("via", ["staff", "nomina", "sestante"])
def test_il_ruolo_non_finisce_a_chi_ha_occupato_l_email(utenti, settings, via, verificata):
    from allauth.mfa.models import Authenticator

    from apps.accounts.roles import nomina, nomina_staff_diretto

    u = _occupato(verificata)
    if via == "staff":
        nomina_staff_diretto(utenti["admin"], u.email, "A", "B", "admin")
    elif via == "nomina":
        nomina(utenti["admin"], u, Ruolo.ADMIN)
    else:
        app = {"provider_id": "sestante", "name": "S", "client_id": "i", "secret": "s"}
        app["settings"] = {"server_url": "https://auth.example.test/x"}
        settings.SOCIALACCOUNT_PROVIDERS = {"openid_connect": {"APPS": [app]}}
        sl = _accesso("sestante", False)
        sl.account.extra_data = {"userinfo": {"groups": ["admin-multipiattaforma"]}}
        sl.email_addresses[0].email = u.email
        PlanciaSocialAccountAdapter().pre_social_login(_richiesta(), sl)
    u.refresh_from_db()
    assert Ruolo.ADMIN in u.ruoli_attivi
    assert u.has_usable_password() is verificata
    assert Authenticator.objects.filter(user=u).exists() is verificata


# ── Nomine ──────────────────────────────────────────────────────────────────


def test_non_ci_si_nomina_impersonando(utenti, client_di):
    c = client_di("admin")
    altro = User.objects.create_user(username="a2", email="a2@test.it", ruolo=Ruolo.ADMIN)
    Nomina.objects.create(utente=altro, ruolo=Ruolo.ADMIN)
    assert c.post(f"/api/v1/utenti/{altro.pk}/impersona").status_code == 200
    Nomina.objects.filter(utente=utenti["admin"]).delete()
    r = c.post(f"/api/v1/utenti/{utenti['admin'].pk}/nomine", **json_body({"ruolo": "admin"}))
    assert r.status_code == 403, r.content
    assert not Nomina.objects.filter(utente=utenti["admin"]).exists()


# ── Soci con la stessa email ────────────────────────────────────────────────


def test_un_capo_non_riceve_l_account_di_un_altro_socio(org):
    from django.core.exceptions import ValidationError

    ragazzo = crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it"), "csq")
    ragazzo.set_password("pw-test-123")  # account già in uso
    ragazzo.save()
    with pytest.raises(ValidationError):
        crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it", "710004", "capo"), "crp")
    ragazzo.refresh_from_db()
    assert ragazzo.socio.codice_socio == "710001"


@pytest.mark.parametrize(("categoria", "ruolo"), [("ragazzo", "csq"), ("capo", "crp")])
def test_dal_provvisorio_al_reale(org, categoria, ruolo):
    provvisorio = _socio(org, "p@test.it", "tmp00001", categoria)
    provvisorio.provvisorio = True
    provvisorio.save()
    u = crea_o_ottieni_utente_per_socio(provvisorio, ruolo)
    reale = _socio(org, "p@test.it", "710005", categoria)
    assert crea_o_ottieni_utente_per_socio(reale, ruolo) == u
    u.refresh_from_db()
    assert u.socio == reale


def test_codice_gia_usato_non_rompe_la_transazione(org):
    from django.core.exceptions import ValidationError

    User.objects.create_user(username="710001", email="altro@test.it")
    with pytest.raises(ValidationError):
        crea_o_ottieni_utente_per_socio(_socio(org, ""), "csq")
    assert User.objects.count()  # la transazione è ancora buona


def test_l_invito_da_capo_non_vale_per_un_ragazzo(org, diario):
    u = crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it"), "csq")
    invito = Invito.objects.create(
        diario=diario, utente=u, ruolo_target=Ruolo.CRP, tipo=TipoInvito.STANDARD
    )
    r = Client().post(f"/api/v1/notifiche/inviti/{invito.token}/attiva", **json_body({}))
    assert r.status_code == 422
    assert not Nomina.objects.filter(utente=u, ruolo=Ruolo.CRP).exists()


# ── Terza revisione ─────────────────────────────────────────────────────────


def _provvisorio(org, categoria, nome="Nuovo"):
    s = _socio(org, "casa@test.it", "tmp00001", categoria)
    s.provvisorio, s.nome = True, nome
    s.save()
    return s


def test_il_provvisorio_non_passa_a_un_altra_persona(org):
    from django.core.exceptions import ValidationError

    mario = crea_o_ottieni_utente_per_socio(_provvisorio(org, "capo", "Mario"), "crp")
    with pytest.raises(ValidationError):
        crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it", "710006", "capo"), "crp")
    mario.refresh_from_db()
    assert mario.socio.codice_socio == "tmp00001"


def test_due_ragazzi_provvisori_con_la_stessa_email(org):
    aldo = crea_o_ottieni_utente_per_socio(_provvisorio(org, "ragazzo", "Aldo"), "csq")
    bice = crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it"), "csq")
    aldo.refresh_from_db()
    assert bice != aldo and aldo.socio.nome == "Aldo"


def test_con_l_account_passano_anche_i_diari(org, diario):
    provvisorio = _provvisorio(org, "capo")
    diario.crp = provvisorio
    diario.save(update_fields=["crp"])
    crea_o_ottieni_utente_per_socio(provvisorio, "crp")
    reale = _socio(org, "casa@test.it", "710007", "capo")
    crea_o_ottieni_utente_per_socio(reale, "crp")
    diario.refresh_from_db()
    assert diario.crp == reale


@pytest.mark.parametrize("prima_il_ragazzo", [True, False])
def test_email_del_capo_scritta_anche_per_il_ragazzo(org, prima_il_ragazzo):
    ragazzo = _socio(org, "capo@test.it")
    if prima_il_ragazzo:  # importato quando il capo non c'era ancora
        assert crea_o_ottieni_utente_per_socio(ragazzo, "csq").email == "capo@test.it"
    capo = _socio(org, "capo@test.it", "710008", "capo")
    if not prima_il_ragazzo:
        crea_o_ottieni_utente_per_socio(ragazzo, "csq")
    assert crea_o_ottieni_utente_per_socio(capo, "crp").email == "capo@test.it"
    assert User.objects.get(socio=ragazzo).email == "noemail.710001@noemail.internal"


@pytest.mark.parametrize("abbinato_da_allauth", [True, False])
def test_sestante_non_entra_nell_account_di_un_ragazzo(org, abbinato_da_allauth):
    u = crea_o_ottieni_utente_per_socio(_socio(org, "x@test.it"), "csq")
    sl = _accesso("sestante", False)
    sl.account.extra_data = {"userinfo": {"groups": ["segreteria"]}}
    if abbinato_da_allauth:
        sl.user = u
    with pytest.raises(ImmediateHttpResponse) as e:
        PlanciaSocialAccountAdapter().pre_social_login(_richiesta(), sl)
    assert e.value.response["Location"].startswith("/accesso?errore=")
    assert not SocialAccount.objects.exists() and not Nomina.objects.filter(utente=u).exists()


def test_un_ragazzo_non_diventa_admin(org, utenti):
    from apps.accounts.roles import nomina

    u = crea_o_ottieni_utente_per_socio(_socio(org, "x@test.it"), "csq")
    with pytest.raises(ValueError):
        nomina(utenti["admin"], u, Ruolo.ADMIN)


def test_la_sessione_dell_invito_si_puo_chiudere(org, diario):
    from apps.accounts.services import termina_altre_sessioni

    u = crea_o_ottieni_utente_per_socio(_socio(org, "x@test.it"), "csq")
    invito = Invito.objects.create(
        diario=diario, utente=u, ruolo_target=Ruolo.CSQ, tipo=TipoInvito.CODICE_SOCIO
    )
    c = Client()
    corpo = json_body({"codice_socio": "710001", "email": "x@test.it"})
    assert c.post(f"/api/v1/notifiche/inviti/{invito.token}/attiva", **corpo).status_code == 200
    assert c.get("/api/v1/me").status_code == 200
    assert termina_altre_sessioni(u, None) == 1
    assert c.get("/api/v1/me").status_code == 401


def test_azzerare_chiude_anche_le_sessioni_non_registrate(org):
    from apps.accounts.services import azzera_accesso_non_verificato

    u = crea_o_ottieni_utente_per_socio(_socio(org, "x@test.it"), "csq")
    c = Client()
    c.force_login(u, backend="django.contrib.auth.backends.ModelBackend")
    azzera_accesso_non_verificato(u)
    assert c.get("/api/v1/me").status_code == 401


def test_utente_staff_con_dati_gia_usati(utenti):
    from apps.accounts.roles import nomina_staff_diretto

    u = User.objects.create_user(username="nome@test.it", email="Maiusc@test.it")
    with pytest.raises(ValueError):
        nomina_staff_diretto(utenti["admin"], "nome@test.it", "A", "B", "admin")
    trovato, _, creato = nomina_staff_diretto(utenti["admin"], "maiusc@test.it", "A", "B", "admin")
    assert trovato == u and not creato


def test_import_con_la_stessa_email_per_ragazzo_e_capo(org, edizione, tmp_path):
    from django.core.management import call_command

    from apps.diaries.models import Diario
    from apps.imports.models import RigaImportazione

    capo = _socio(org, "capo@test.it", "710020", "capo")
    User.objects.create_user(username="710022", email="altro@test.it")  # codice già occupato
    campi = [
        "Codice",
        "Nome",
        "Cognome",
        "Indirizzo mail capo squadriglia",
        "NomeReferente",
        "EmailReferente",
        "Zona",
        "Gruppo",
        "Nome reparto",
        "Nome squadriglia",
    ]
    fine = ["SOCIO, NUOVO", "capo@test.it", "Zona API", "Gruppo API", "Reparto API"]
    righe = [
        campi,
        ["710021", "Aldo", "Rossi", "capo@test.it", *fine, "Volpi"],
        ["710022", "Bice", "Verdi", "bice@test.it", *fine, "Lupi"],
    ]
    csv = tmp_path / "sq.csv"
    csv.write_text("\n".join(";".join(f'"{v}"' for v in r) for r in righe), encoding="utf-8")
    for _ in range(2):  # un import ripetuto dà lo stesso risultato
        call_command("import_squadriglie", str(csv), edizione=edizione.pk)
        assert User.objects.get(socio=capo).email == "capo@test.it"
        ragazzo = User.objects.get(username="710021")
        assert ragazzo.email == "noemail.710021@noemail.internal"
        for nome in ("Volpi", "Lupi"):
            assert Diario.objects.get(edizione=edizione, squadriglia__nome=nome).crp == capo
        prima, seconda = RigaImportazione.objects.order_by("-pk")[:2][::-1]
        assert prima.note == "" and "Account non creato per Verdi Bice" in seconda.note


# ── Quarta revisione: riconciliazione e inviti ──────────────────────────────


def _riga_da_riconciliare(org, diario, nome="SOCIO, MARIO"):
    """Diario con un Capo Reparto provvisorio, come dopo l'import; restituisce (riga, provvisorio)."""
    from apps.imports.models import LogImportazione, RigaImportazione, StatoMatch, TipoImport

    provvisorio = _provvisorio(org, "capo", "Mario")
    diario.crp = provvisorio
    diario.save(update_fields=["crp"])
    log = LogImportazione.objects.create(
        tipo=TipoImport.SQUADRIGLIE, edizione=diario.edizione, totale=1, da_riconciliare=1
    )
    riga = RigaImportazione.objects.create(
        log=log,
        numero=1,
        stato_match=StatoMatch.DA_RICONCILIARE,
        dati_grezzi={
            "Codice": diario.csq.codice_socio,
            "EmailReferente": "casa@test.it",
            "NomeReferente": nome,
        },
    )
    return riga, provvisorio


def _attivo(provvisorio):
    u = crea_o_ottieni_utente_per_socio(provvisorio, "crp")
    Nomina.objects.create(utente=u, ruolo=Ruolo.CRP, socio=provvisorio)
    return u


@pytest.mark.parametrize("nome_csv", ["SOCIO, MARIO", ""])
def test_riprova_non_da_l_account_a_un_altra_persona(client_di, org, diario, nome_csv):
    riga, provvisorio = _riga_da_riconciliare(org, diario, nome_csv)
    mario = _attivo(provvisorio)
    anna = _socio(org, "casa@test.it", "710030", "capo")
    c = client_di("admin")
    r = c.post(f"/api/v1/importazioni/log/{riga.log_id}/riprova")
    assert r.status_code == 200 and r.json()["risolte"] == 0 and r.json()["ancora_aperte"] == 1
    r = c.post(
        f"/api/v1/importazioni/righe/{riga.pk}/riconcilia", **json_body({"socio_pk": anna.pk})
    )
    assert r.status_code == 422 and "già usato" in r.json()["errori"]["__all__"][0]
    mario.refresh_from_db()
    diario.refresh_from_db()
    assert mario.socio == provvisorio and diario.crp == provvisorio


@pytest.mark.parametrize("via", ["riprova", "riconcilia", "nomina"])
def test_la_stessa_persona_conserva_ruolo_e_diari(client_di, org, diario, via):
    riga, provvisorio = _riga_da_riconciliare(org, diario)
    mario = _attivo(provvisorio)
    reale = _socio(org, "casa@test.it", "710031", "capo")
    reale.nome = "Mariò"
    reale.save()
    c = client_di("admin")
    if via == "riprova":
        r = c.post(f"/api/v1/importazioni/log/{riga.log_id}/riprova")
        assert r.json()["risolte"] == 1
    elif via == "riconcilia":
        r = c.post(
            f"/api/v1/importazioni/righe/{riga.pk}/riconcilia", **json_body({"socio_pk": reale.pk})
        )
        assert r.status_code == 200
    else:
        assert crea_o_ottieni_utente_per_socio(reale, "crp") == mario
    mario = User.objects.get(pk=mario.pk)
    diario.refresh_from_db()
    assert mario.socio == reale and diario.crp == reale
    assert list(mario.ruoli_attivi) == [Ruolo.CRP] and mario.nomine.get().socio == reale


@pytest.mark.parametrize("usato", [True, False])
def test_provvisorio_e_reale_con_due_account(client_di, org, diario, usato):
    riga, provvisorio = _riga_da_riconciliare(org, diario)
    primo = _attivo(provvisorio) if usato else crea_o_ottieni_utente_per_socio(provvisorio, "crp")
    reale = _socio(org, "vera@test.it", "710032", "capo")
    reale.nome = "Mario"
    reale.save()
    secondo = crea_o_ottieni_utente_per_socio(reale, "crp")
    r = client_di("admin").post(
        f"/api/v1/importazioni/righe/{riga.pk}/riconcilia", **json_body({"socio_pk": reale.pk})
    )
    assert r.status_code == (422 if usato else 200), r.content
    secondo.refresh_from_db()
    diario.refresh_from_db()
    assert secondo.socio == reale and User.objects.filter(pk=primo.pk).exists() is usato
    assert diario.crp == (provvisorio if usato else reale)


@pytest.fixture
def coda_finta(monkeypatch):
    from apps.notifications import tasks

    chiamate: list = []
    for nome in ("task_invia_inviti_bulk", "task_invia_invito"):
        monkeypatch.setattr(
            getattr(tasks, nome), "delay", lambda *a, **k: chiamate.append(a), raising=False
        )
    return chiamate


def test_invito_di_un_ragazzo_senza_email_arriva_al_capo_reparto(
    client_di, diario, coda_finta, mailoutbox
):
    from apps.notifications.service import invia_invito

    u = diario.csq.utente
    u.email = "noemail.1@noemail.internal"
    u.save(update_fields=["email"])
    diario.crp.email = "capo@test.it"
    diario.crp.save(update_fields=["email"])
    invito = Invito.objects.create(
        diario=diario, utente=u, ruolo_target=Ruolo.CSQ, tipo=TipoInvito.CODICE_SOCIO
    )
    r = client_di("admin").post(f"/api/v1/notifiche/inviti/{invito.pk}/reinvia")
    assert r.status_code == 200 and "capo@test.it" in r.json()["detail"]
    nuovo = Invito.objects.get(pk=r.json()["invito"]["id"])
    assert invia_invito(nuovo) is True
    assert mailoutbox[-1].to == ["capo@test.it"] and str(nuovo.token) in mailoutbox[-1].body

    # Senza nessuna email: errore, e il link di prima vale ancora
    diario.crp.email = ""
    diario.crp.save(update_fields=["email"])
    r = client_di("admin").post(f"/api/v1/notifiche/inviti/{nuovo.pk}/reinvia")
    assert r.status_code == 422
    nuovo.refresh_from_db()
    assert nuovo.stato == StatoInvito.INVIATO


def test_un_invito_impossibile_non_ferma_l_altro(client_di, org, diario, coda_finta):
    altro = crea_o_ottieni_utente_per_socio(_socio(org, "casa@test.it", "710040", "capo"), "crp")
    assert altro.pk
    capo = _socio(org, "casa@test.it", "710041", "capo")
    diario.crp = capo
    diario.save(update_fields=["crp"])
    url = f"/api/v1/notifiche/diari/{diario.pk}/inviti"
    c = client_di("admin")
    r = c.post(url, **json_body({"ruoli": ["csq", "crp"]}))
    assert r.status_code == 202 and "Capo Reparto" in r.json()["detail"]
    assert coda_finta == [(diario.pk, ["csq"])]
    assert c.post(url, **json_body({"ruoli": ["crp"]})).status_code == 422


# ── Ultimo controllo: un'altra persona non eredita link, email né diari ─────


def test_riconciliando_con_un_altro_il_link_gia_spedito_non_vale(client_di, org, diario):
    riga, provvisorio = _riga_da_riconciliare(org, diario)
    mario = crea_o_ottieni_utente_per_socio(provvisorio, "crp")
    invito = Invito.objects.create(
        diario=diario, utente=mario, ruolo_target=Ruolo.CRP, tipo=TipoInvito.STANDARD
    )
    anna = _socio(org, "anna@test.it", "710050", "capo")
    r = client_di("admin").post(
        f"/api/v1/importazioni/righe/{riga.pk}/riconcilia", **json_body({"socio_pk": anna.pk})
    )
    assert r.status_code == 200, r.content
    diario.refresh_from_db()
    assert diario.crp == anna
    url = f"/api/v1/notifiche/inviti/{invito.token}/attiva"
    assert Client().post(url, **json_body({})).status_code == 404
    nuovo = crea_o_ottieni_utente_per_socio(anna, "crp")
    assert nuovo.pk != mario.pk and nuovo.email == "anna@test.it"
    # L'email di Mario torna libera
    assert not User.objects.filter(email="casa@test.it").exists()


def _importa(tmp_path, edizione, referenti):
    from django.core.management import call_command

    from apps.diaries.models import Diario
    from apps.imports.models import RigaImportazione

    testa = (
        "Codice;Nome;Cognome;NomeReferente;EmailReferente;Zona;Gruppo;Nome reparto;Nome squadriglia"
    )
    righe = [
        f"72000{i};Ragazzo{i};Rossi;{nome};{email};Zona API;Gruppo API;Reparto API;Sq{i}"
        for i, (nome, email) in enumerate(referenti)
    ]
    csv = tmp_path / "sq.csv"
    csv.write_text("\n".join([testa, *righe]), encoding="utf-8")
    call_command("import_squadriglie", str(csv), edizione=edizione.pk)
    crp = [
        Diario.objects.get(edizione=edizione, squadriglia__nome=f"Sq{i}").crp
        for i in range(len(referenti))
    ]
    return crp, list(RigaImportazione.objects.order_by("-log", "numero")[: len(referenti)])


def test_due_capi_assenti_con_la_stessa_email(org, edizione, tmp_path):
    casa = "casa@test.it"
    referenti = [("BIANCHI, MARIO", casa), ("BIANCHI, ANNA", casa), ("Bianchi, Mario", casa)]
    (mario, anna, ancora), righe = _importa(tmp_path, edizione, referenti)
    assert mario != anna and mario == ancora
    assert anna.nome == "Anna" and anna.provvisorio
    assert [r.stato_match for r in righe[:2]] == ["da_riconciliare"] * 2
    assert "altro nome" in righe[1].note


def test_email_di_un_capo_reale_con_un_altro_nome(org, edizione, tmp_path):
    reale = _socio(org, "casa@test.it", "710051", "capo")
    referenti = [("BIANCHI, ANNA", "casa@test.it"), ("SOCIO, NUOVO", "casa@test.it")]
    (anna, giusto), righe = _importa(tmp_path, edizione, referenti)
    assert anna != reale and anna.provvisorio and giusto == reale
    assert righe[0].stato_match == "da_riconciliare" and righe[1].stato_match == "ok"
    (senza_nome,), _ = _importa(tmp_path, edizione, [("", "casa@test.it")])
    assert senza_nome == anna  # il diario c'era già: un nuovo import non cambia il referente


def test_il_codice_provvisorio_non_si_riusa(org):
    from apps.org.models import Socio

    provvisorio = _provvisorio(org, "capo", "Mario")
    u = crea_o_ottieni_utente_per_socio(provvisorio, "crp")
    reale = _socio(org, "casa@test.it", "710052", "capo")
    reale.nome = "Mario"
    reale.save()
    assert crea_o_ottieni_utente_per_socio(reale, "crp").username == "710052"
    User.objects.filter(pk=u.pk).update(username="tmp00001")  # com'era prima della correzione
    assert Socio.genera_codice_tmp() == "tmp00002"
