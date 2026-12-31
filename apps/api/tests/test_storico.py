"""Storico delle transizioni e delle valutazioni dei diari."""

import pytest

from apps.accounts.models import Ruolo
from apps.api.tests.conftest import json_body
from apps.diaries.models import AzioneDiario, Diario, StatoDiario, StoricoDiario
from apps.diaries.tests.compila import compila_relazione
from apps.evaluations import actions
from apps.evaluations.models import Valutazione

pytestmark = pytest.mark.django_db


def _in_stato(diario, stato):
    Diario.objects.filter(pk=diario.pk).update(stato=stato)
    diario.refresh_from_db()
    return diario


def _voci(diario):
    return list(diario.storico.values_list("azione", "stato_da", "stato_a", "esito_da", "esito_a"))


def test_valutazione_diretta_una_riga_sola(diario, utenti):
    _in_stato(diario, StatoDiario.INVIATO)
    actions.valuta_direttamente(diario, "approvata", "Bravi", utenti["incaricato_eg"])
    assert _voci(diario) == [("valutazione", "inviato", "approvato", "", "approvata")]
    voce = diario.storico.get()
    assert (voce.nota, voce.autore, voce.operatore) == ("Bravi", utenti["incaricato_eg"], None)


def test_proposta_conferma_modifica_pubblicazione(diario, utenti):
    inc, pgv = utenti["incaricato_eg"], utenti["pgv"]
    _in_stato(diario, StatoDiario.INVIATO)
    actions.assegna_pgv(diario, pgv, inc)
    actions.proponi_pgv(diario, "approvata", "Nota della proposta", pgv)
    diario = Diario.objects.get(pk=diario.pk)
    actions.conferma_proposta(diario, "", inc)
    diario = Diario.objects.get(pk=diario.pk)
    actions.modifica_valutazione(diario, "non_approvata", "Ripensamento", inc)
    diario = Diario.objects.get(pk=diario.pk)
    actions.pubblica_esito(diario, inc)
    assert _voci(diario) == [
        ("avvio_valutazione", "inviato", "in_valutazione", "", ""),
        ("proposta", "in_valutazione", "in_revisione", "", "approvata"),
        ("conferma", "in_revisione", "approvato", "approvata", "approvata"),
        ("modifica", "approvato", "non_approvato", "approvata", "non_approvata"),
        ("pubblicazione", "non_approvato", "non_approvato", "non_approvata", "non_approvata"),
    ]
    note = dict(diario.storico.values_list("azione", "nota"))
    assert note["proposta"] == note["pubblicazione"] == ""
    assert note["modifica"] == "Ripensamento"


def test_rigetto(diario, utenti):
    inc, pgv = utenti["incaricato_eg"], utenti["pgv"]
    _in_stato(diario, StatoDiario.INVIATO)
    actions.assegna_pgv(diario, pgv, inc)
    actions.proponi_pgv(diario, "non_approvata", "", pgv)
    actions.rigetta_proposta(Diario.objects.get(pk=diario.pk), inc)
    assert _voci(diario)[-1] == ("rigetto", "in_revisione", "in_valutazione", "non_approvata", "")


def test_pubblica_tutti_registra_ogni_diario(diario, utenti):
    _in_stato(diario, StatoDiario.INVIATO)
    actions.valuta_direttamente(diario, "approvata", "", utenti["admin"])
    assert actions.pubblica_tutti(diario.edizione, utenti["admin"]) == 1
    assert diario.storico.last().azione == AzioneDiario.PUBBLICAZIONE


def test_azione_fallita_non_lascia_righe(diario, utenti):
    _in_stato(diario, StatoDiario.IN_COMPILAZIONE)
    Valutazione.objects.create(diario=diario, esito="approvata", stato="confermata")
    with pytest.raises(actions.StatoNonValido):
        actions.modifica_valutazione(diario, "non_approvata", "", utenti["admin"])
    assert not StoricoDiario.objects.exists()


def test_esito_pubblicato_non_rettificabile(diario, utenti):
    _in_stato(diario, StatoDiario.INVIATO)
    actions.valuta_direttamente(diario, "approvata", "", utenti["admin"])
    actions.pubblica_esito(diario, utenti["admin"])
    with pytest.raises(ValueError, match="pubblicato"):
        diario.rettifica()


def test_transizione_diretta_registrata_senza_autore(diario):
    """Anche chi chiama il modello senza passare da `actions` lascia traccia."""
    _in_stato(diario, StatoDiario.NON_INIZIATO)
    diario.inizia()
    diario.azzera()
    assert [v[0] for v in _voci(diario)] == ["inizio", "azzeramento"]
    assert not diario.storico.exclude(autore=None).exists()


def test_salvataggi_dei_moduli_non_registrati(diario, client_di, utenti):
    """Il primo salvataggio avvia la compilazione; i successivi non aggiungono righe."""
    _in_stato(diario, StatoDiario.NON_INIZIATO)
    c = client_di("csq")
    for versione, testo in enumerate(("Uno", "Due")):
        r = c.put(
            f"/api/v1/diari/{diario.pk}/presentazione",
            **json_body({"version": versione, "data": {"cosa_sappiamo_fare": testo, "membri": []}}),
        )
        assert r.status_code == 200, r.content
    assert _voci(diario) == [("inizio", "non_iniziato", "in_compilazione", "", "")]
    assert diario.storico.get().autore == utenti["csq"]


def test_operatore_in_impersonazione(diario, client_di, utenti):
    _in_stato(diario, StatoDiario.RELAZIONE_FINALE)
    compila_relazione(diario)
    c = client_di("segreteria")
    assert c.post(f"/api/v1/utenti/{utenti['crp'].pk}/impersona").status_code == 200
    r = c.post(f"/api/v1/diari/{diario.pk}/azioni/invia")
    assert r.status_code == 200, r.content
    voce = diario.storico.get()
    assert (voce.autore, voce.operatore) == (utenti["crp"], utenti["segreteria"])
    # Finita la richiesta non resta traccia dell'operatore per le azioni successive
    from apps.accounts.operatore import operatore_id

    assert operatore_id.get() is None


@pytest.mark.parametrize(
    ("ruolo", "atteso"),
    [
        ("admin", 200),
        ("segreteria", 200),
        ("incaricato_eg", 200),
        ("pgv", 403),
        ("crp", 403),
        ("csq", 403),
        ("estraneo", 403),
        ("anonimo", 401),
    ],
)
def test_visibilita(diario, client_di, utenti, ruolo, atteso):
    _in_stato(diario, StatoDiario.INVIATO)
    actions.valuta_direttamente(diario, "approvata", "Riservata", utenti["admin"])
    r = client_di(ruolo).get(f"/api/v1/diari/{diario.pk}/storico")
    assert r.status_code == atteso
    if atteso == 200:
        assert r.json()[0]["esito_a_display"] == "Approvata"
        assert r.json()[0]["azione_display"] == "Esito deciso"
    else:
        assert "Riservata" not in r.content.decode()


def test_eliminato_con_il_diario_e_non_con_l_autore(diario, utenti):
    _in_stato(diario, StatoDiario.INVIATO)
    actions.valuta_direttamente(diario, "approvata", "", utenti["admin"])
    utenti["admin"].delete()
    assert diario.storico.get().autore is None
    diario.delete()
    assert not StoricoDiario.objects.exists()


def test_valutazione_in_sola_lettura_nell_admin(diario, client_di, utenti):
    from django.contrib import admin

    from apps.evaluations.admin import ValutazioneAdmin

    campi = ValutazioneAdmin(Valutazione, admin.site).readonly_fields
    assert {"esito", "stato", "proposta_esito", "note"} <= set(campi)
    assert utenti["admin"].ruolo == Ruolo.ADMIN
