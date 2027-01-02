"""Fine dell'impersonazione: l'operatore ritrova il proprio accesso (issue n. 12)."""

from __future__ import annotations

import time

import pytest
from django.test import Client

from apps.accounts.adapters import _sync_ruoli_globali
from apps.accounts.models import Nomina, Ruolo, User
from apps.api.tests.conftest import json_body

pytestmark = pytest.mark.django_db

TERMINA = "/api/v1/me/impersonazione/termina"
METODI = "account_authentication_methods"


@pytest.fixture
def operatore(db) -> User:
    u = User.objects.create_user(username="s@test.it", email="s@test.it")
    _sync_ruoli_globali(u, ["segreteria"])
    u.refresh_from_db()
    return u


def _client(u: User, record: dict, auth_time: float | None = None) -> Client:
    c = Client()
    c.force_login(u)
    s = c.session
    s[METODI] = [record]
    s["account_authentication_methods_user"] = str(u.pk)
    if auth_time is not None:
        s["sestante_auth_time"] = auth_time
    s.save()
    return c


def _sestante(u: User, eta: float = 1000) -> Client:
    quando = time.time() - eta
    record = {"method": "socialaccount", "provider": "sestante", "uid": "x", "at": quando}
    return _client(u, record, quando)


def _impersona(c: Client, u: User) -> None:
    r = c.post(f"/api/v1/utenti/{u.pk}/impersona")
    assert r.status_code == 200, r.content


def test_entrato_con_sestante_torna_subito(operatore, utenti):
    c = _sestante(operatore)
    assert c.get("/api/v1/utenti").status_code == 200
    _impersona(c, utenti["crp"])
    assert c.post(TERMINA).status_code == 200
    me = c.get("/api/v1/me").json()
    assert me["email"] == operatore.email and me["mfa_da_configurare"] is False
    assert c.get("/api/v1/utenti").status_code == 200


def test_orari_originali(operatore, utenti):
    c = _sestante(operatore, eta=1000)
    prima = (c.session[METODI], c.session["sestante_auth_time"])
    _impersona(c, utenti["crp"])
    c.post(TERMINA)
    assert (c.session[METODI], c.session["sestante_auth_time"]) == prima


def test_durante_non_valgono(operatore, utenti):
    from types import SimpleNamespace

    from allauth.account.internal.flows.login import get_authentication_records

    c = _sestante(operatore, eta=1)
    _impersona(c, utenti["incaricato_eg"])
    sessione = c.session
    assert METODI not in sessione and "sestante_auth_time" not in sessione
    richiesta = SimpleNamespace(session=sessione)
    assert get_authentication_records(richiesta, utenti["incaricato_eg"]) == []
    assert get_authentication_records(richiesta, operatore) == []


def test_conferma_vecchia_resta_vecchia(utenti, db):
    """Impersonare non fa sembrare recente la conferma chiesta per aggiornare il server."""
    u = User.objects.create_user(username="a@test.it", email="a@test.it")
    _sync_ruoli_globali(u, ["admin-multipiattaforma"])
    u.refresh_from_db()
    c = _sestante(u, eta=1000)
    _impersona(c, utenti["crp"])
    c.post(TERMINA)
    r = c.post("/api/v1/aggiornamenti/richiesta", **json_body({"versione": "v99.0.0"}))
    assert r.status_code == 401 and r.json()["flussi"] == [{"id": "sestante"}]


def test_entrato_con_la_password_resta_obbligato_alla_mfa(operatore, utenti):
    Nomina.objects.create(
        utente=operatore, ruolo=Ruolo.SEGRETERIA
    )  # con la password serve il ruolo locale
    c = _client(operatore, {"method": "password", "at": time.time()})
    assert c.get("/api/v1/utenti").json()["mfa_da_configurare"] is True
    # Stato impossibile dalla SPA, ma l'impersonazione non deve mai regalare l'esenzione
    s = c.session
    s["hijack_history"] = [str(operatore.pk)]
    s["plancia_accesso_operatore"] = [{METODI: s[METODI]}]
    s.save()
    c.post(TERMINA)
    assert c.get("/api/v1/utenti").json()["mfa_da_configurare"] is True


def test_ruolo_perso_durante(operatore, utenti):
    c = _sestante(operatore)
    _impersona(c, utenti["crp"])
    Nomina.objects.filter(utente=operatore).update(attiva=False)
    assert c.get("/api/v1/me").status_code == 401  # la sessione finisce
    assert c.get("/api/v1/utenti").status_code == 401


def test_due_passaggi(db, utenti):
    """Impersonazioni una dentro l'altra: ognuno ritrova il proprio accesso."""
    u = User.objects.create_user(username="a@test.it", email="a@test.it")
    _sync_ruoli_globali(u, ["admin-multipiattaforma"])
    u.refresh_from_db()
    c = _sestante(u)
    prima = c.session[METODI]
    _impersona(c, utenti["segreteria"])
    _impersona(c, utenti["crp"])
    assert c.post(TERMINA).status_code == 200
    assert METODI not in c.session
    assert c.post(TERMINA).status_code == 200
    assert c.session[METODI] == prima
    assert u.ruolo == Ruolo.ADMIN and c.get("/api/v1/utenti").status_code == 200


def test_sessione_iniziata_prima_dell_aggiornamento(operatore, utenti):
    Nomina.objects.create(utente=operatore, ruolo=Ruolo.SEGRETERIA)
    c = _sestante(operatore)
    _impersona(c, utenti["crp"])
    s = c.session
    del s["plancia_accesso_operatore"]
    s.save()
    assert c.post(TERMINA).status_code == 200
    assert c.get("/api/v1/utenti").json()["mfa_da_configurare"] is True  # come prima della 3.5.1


def test_conferma_recente_resta_valida(utenti, db):
    u = User.objects.create_user(username="a@test.it", email="a@test.it")
    _sync_ruoli_globali(u, ["admin-multipiattaforma"])
    u.refresh_from_db()
    c = _sestante(u, eta=10)
    _impersona(c, utenti["crp"])
    c.post(TERMINA)
    r = c.post("/api/v1/aggiornamenti/richiesta", **json_body({"versione": "non valida"}))
    assert r.status_code == 422, r.content


def test_password_cambiata_altrove_chiude_la_sessione(operatore, utenti):
    c = _sestante(operatore)
    _impersona(c, utenti["crp"])
    assert c.get("/api/v1/me").status_code == 200
    operatore.set_password("nuova-password-123")
    operatore.save()
    assert c.post(TERMINA).status_code == 401
    assert c.get("/api/v1/me").status_code == 401


@pytest.mark.parametrize("finita", [False, True])
def test_chiusa_da_un_altro_dispositivo(operatore, utenti, finita):
    """La sessione resta nell'elenco dell'operatore, mai in quello dell'impersonato."""
    from allauth.usersessions.models import UserSession

    c = _sestante(operatore)
    _impersona(c, utenti["crp"])
    if finita:
        c.post(TERMINA)
    (voce,) = UserSession.objects.all()
    assert (voce.user, voce.session_key) == (operatore, c.session.session_key)
    altro = _sestante(operatore)
    assert altro.post("/api/v1/me/sessioni/termina-altre").json()["terminate"] == 1
    assert c.get("/api/v1/me").status_code == 401
    assert c.post(TERMINA).status_code == 401


def test_elenco_delle_sessioni_dopo(operatore, utenti):
    c = _sestante(operatore)
    _impersona(c, utenti["crp"])
    assert c.get("/api/v1/me/sessioni").json() == []  # quelle dell'impersonato
    c.post(TERMINA)
    (voce,) = c.get("/api/v1/me/sessioni").json()
    assert voce["corrente"] is True
