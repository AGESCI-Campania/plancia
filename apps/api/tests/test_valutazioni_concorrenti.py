"""Azioni su dati letti prima della modifica di un'altra persona, e proposte dopo una riapertura."""

import pytest

from apps.api.tests.conftest import json_body
from apps.diaries.models import Diario, StatoDiario
from apps.diaries.tests.compila import compila_relazione
from apps.evaluations import actions
from apps.evaluations.models import Valutazione

pytestmark = pytest.mark.django_db


def _letto(diario) -> Diario:
    """Il diario come lo legge una nuova richiesta."""
    return Diario.objects.get(pk=diario.pk)


@pytest.fixture
def inviato(diario) -> Diario:
    Diario.objects.filter(pk=diario.pk).update(stato=StatoDiario.INVIATO)
    return _letto(diario)


@pytest.fixture
def riproposto(inviato, utenti) -> Diario:
    """Esito pubblicato, diario riaperto e inviato di nuovo, con una proposta da confermare."""
    inc, pgv = utenti["incaricato_eg"], utenti["pgv"]
    actions.assegna_pgv(inviato, pgv, inc)
    actions.valuta_direttamente(inviato, "maggiori_info", "vecchia nota", inc)
    actions.pubblica_esito(inviato, inc)
    actions.riapri(inviato, inc)
    # Come dopo il nuovo invio e l'avvio della valutazione
    Diario.objects.filter(pk=inviato.pk).update(
        stato=StatoDiario.IN_VALUTAZIONE, pubblicato_at=None
    )
    actions.proponi_pgv(_letto(inviato), "approvata", "nota della proposta", pgv)
    return _letto(inviato)


def test_proposta_dopo_riapertura_va_in_revisione(riproposto):
    assert riproposto.stato == StatoDiario.IN_REVISIONE


def test_con_una_proposta_il_vecchio_esito_non_si_pubblica(riproposto, utenti, client_di):
    inc = utenti["incaricato_eg"]
    c, url = client_di("incaricato_eg"), f"/api/v1/diari/{riproposto.pk}/valutazione"
    azioni = c.get(f"{url}/azioni").json()
    assert not azioni["puo_pubblicare"]
    assert not azioni["puo_modificare"]
    assert azioni["puo_confermare"]
    assert c.post(f"{url}/pubblica").status_code == 422
    assert actions.pubblica_tutti(riproposto.edizione, inc) == 0
    assert not _letto(riproposto).pubblicato


def test_conferma_solo_della_proposta_letta(riproposto, utenti, client_di):
    c, url = client_di("incaricato_eg"), f"/api/v1/diari/{riproposto.pk}/valutazione/conferma"
    actions.proponi_pgv(_letto(riproposto), "non_approvata", "", utenti["pgv"])
    r = c.post(url, **json_body({"note": "", "esito": "approvata"}))
    assert r.status_code == 422
    assert "proposta è cambiata" in r.json()["detail"]
    assert _letto(riproposto).stato == StatoDiario.IN_REVISIONE
    assert c.post(url, **json_body({"note": "", "esito": "non_approvata"})).status_code == 200


def test_maggiori_informazioni_al_posto_della_proposta(riproposto, utenti):
    actions.valuta_direttamente(riproposto, "maggiori_info", "", utenti["incaricato_eg"])
    assert _letto(riproposto).stato == StatoDiario.MAGGIORI_INFO


def test_una_modifica_con_dati_vecchi_non_annulla_la_pubblicazione(inviato, utenti):
    inc = utenti["incaricato_eg"]
    actions.valuta_direttamente(inviato, "approvata", "", inc)
    vecchio = _letto(inviato)
    actions.pubblica_esito(_letto(inviato), utenti["admin"])
    with pytest.raises(actions.StatoNonValido):
        actions.modifica_valutazione(vecchio, "non_approvata", "", inc)
    d = _letto(inviato)
    assert d.pubblicato
    assert d.stato == StatoDiario.APPROVATO


def test_due_valutazioni_insieme_vale_la_prima(inviato, utenti):
    altro = _letto(inviato)
    actions.valuta_direttamente(inviato, "approvata", "", utenti["incaricato_eg"])
    with pytest.raises(actions.StatoNonValido):
        actions.valuta_direttamente(altro, "non_approvata", "", utenti["admin"])
    assert Valutazione.objects.get(diario=inviato).esito == "approvata"
    assert inviato.storico.count() == 1


def test_salvare_lo_stato_non_riscrive_gli_altri_campi(diario):
    vecchio = _letto(diario)
    Diario.objects.filter(pk=diario.pk).update(drive_folder_output_id="cartella")
    vecchio.stato = StatoDiario.INVIATO
    vecchio.avvia_valutazione()
    assert _letto(diario).drive_folder_output_id == "cartella"


def test_lo_storico_ha_lo_stato_finale_anche_con_la_valutazione_esistente(inviato, utenti):
    inc = utenti["incaricato_eg"]
    actions.assegna_pgv(inviato, utenti["pgv"], inc)
    actions.valuta_direttamente(_letto(inviato), "approvata", "", inc)
    assert inviato.storico.last().stato_a == StatoDiario.APPROVATO


def test_reinvio_azzera_una_pubblicazione_rimasta(diario, utenti):
    """Diari pubblicati e riaperti con una versione precedente alla 3.2."""
    from django.utils import timezone

    Diario.objects.filter(pk=diario.pk).update(
        stato=StatoDiario.RELAZIONE_FINALE, pubblicato_at=timezone.now()
    )
    d = _letto(diario)
    compila_relazione(d)
    actions.invia(d, utenti["admin"])
    d = _letto(diario)
    assert not d.pubblicato
    assert d.inviato_at is not None


def test_impersonazione_annidata_registra_il_primo_operatore(diario, utenti, client_di):
    Diario.objects.filter(pk=diario.pk).update(stato=StatoDiario.RELAZIONE_FINALE)
    compila_relazione(_letto(diario))
    c = client_di("admin")
    for ruolo in ("segreteria", "crp"):
        assert c.post(f"/api/v1/utenti/{utenti[ruolo].pk}/impersona").status_code == 200
    assert c.post(f"/api/v1/diari/{diario.pk}/azioni/invia").status_code == 200
    voce = diario.storico.get()
    assert voce.autore == utenti["crp"]
    assert voce.operatore == utenti["admin"]
    assert c.post("/api/v1/me/sessioni/termina-altre").status_code == 403


@pytest.mark.parametrize(
    ("link", "stato"),
    [
        ("javascript:alert(1)", 400),
        (" JavaScript:alert(1)", 400),
        ("data:text/html,x", 400),
        ("https://example.org/v", 200),
        ("example.org/video", 200),
        ("", 200),
    ],
)
def test_link_esterno_solo_indirizzi_web(diario, client_di, link, stato):
    r = client_di("csq").put(
        f"/api/v1/diari/{diario.pk}/imprese/1",
        **json_body({"version": 0, "data": {"link_esterno": link}}),
    )
    assert r.status_code == stato, r.content
