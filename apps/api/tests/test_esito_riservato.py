"""Un esito non pubblicato non si capisce dallo stato del diario (docs sez. 6, regola 6)."""

import pytest

from apps.diaries.models import Diario, StatoDiario
from apps.diaries.visibility import diari_visibili
from apps.evaluations import actions

pytestmark = pytest.mark.django_db

ESITI = {
    "approvata": StatoDiario.APPROVATO,
    "non_approvata": StatoDiario.NON_APPROVATO,
    "maggiori_info": StatoDiario.MAGGIORI_INFO,
}


def _valutato(diario, utenti, esito):
    Diario.objects.filter(pk=diario.pk).update(stato=StatoDiario.INVIATO)
    actions.valuta_direttamente(Diario.objects.get(pk=diario.pk), esito, "", utenti["admin"])


def _stati(client, diario):
    """Lo stato in ogni risposta che lo contiene."""
    base = "/api/v1/diari"
    risposte = [
        client.get(f"{base}/{diario.pk}").json(),
        client.get(f"{base}/{diario.pk}/stato").json(),
        client.get(base).json()["items"][0],
    ]
    return {(r["stato"], r["stato_display"]) for r in risposte}


@pytest.mark.parametrize("ruolo", ["csq", "crp"])
@pytest.mark.parametrize("esito", list(ESITI))
def test_prima_della_pubblicazione_in_valutazione(client_di, diario, utenti, ruolo, esito):
    _valutato(diario, utenti, esito)
    c = client_di(ruolo)
    assert _stati(c, diario) == {("in_valutazione", "In valutazione")}
    # Nemmeno dal filtro
    assert c.get("/api/v1/diari", {"stato": ESITI[esito]}).json()["count"] == 0
    assert c.get("/api/v1/diari", {"stato": "in_valutazione"}).json()["count"] == 1


@pytest.mark.parametrize("ruolo", ["csq", "crp"])
def test_dopo_la_pubblicazione_si_vede(client_di, diario, utenti, ruolo):
    _valutato(diario, utenti, "approvata")
    actions.pubblica_esito(Diario.objects.get(pk=diario.pk), utenti["admin"])
    c = client_di(ruolo)
    assert {s for s, _ in _stati(c, diario)} == {"approvato"}
    assert c.get("/api/v1/diari", {"stato": "approvato"}).json()["count"] == 1


def test_proposta_della_pattuglia_riservata(client_di, diario, utenti):
    Diario.objects.filter(pk=diario.pk).update(stato=StatoDiario.INVIATO)
    actions.assegna_pgv(Diario.objects.get(pk=diario.pk), utenti["pgv"], utenti["admin"])
    actions.proponi_pgv(Diario.objects.get(pk=diario.pk), "approvata", "", utenti["pgv"])
    assert {s for s, _ in _stati(client_di("crp"), diario)} == {"in_valutazione"}
    assert {s for s, _ in _stati(client_di("pgv"), diario)} == {"in_revisione"}


@pytest.mark.parametrize("ruolo", ["admin", "segreteria", "incaricato_eg"])
def test_staff_vede_lo_stato_vero(client_di, diario, utenti, ruolo):
    _valutato(diario, utenti, "non_approvata")
    c = client_di(ruolo)
    assert {s for s, _ in _stati(c, diario)} == {"non_approvato"}
    assert c.get("/api/v1/diari", {"stato": "non_approvato"}).json()["count"] == 1


def test_export_riassuntivo(diario, utenti):
    from apps.exports.service import costruisci_tabella_diari

    _valutato(diario, utenti, "approvata")
    for ruolo, atteso in (("crp", "In valutazione"), ("admin", "Approvato")):
        _, righe = costruisci_tabella_diari(diari_visibili(utenti[ruolo]), utenti[ruolo])
        assert atteso in righe[0], ruolo
        assert ("Approvato" in righe[0]) is (ruolo == "admin")
