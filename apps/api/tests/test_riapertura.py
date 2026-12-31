"""Diario riaperto: l'esito pubblicato si legge fino al nuovo invio, poi il nuovo è riservato."""

import pytest

from apps.diaries.models import Diario, StatoDiario
from apps.diaries.tests.compila import compila_relazione
from apps.evaluations import actions

pytestmark = pytest.mark.django_db


@pytest.fixture
def riaperto(diario, utenti) -> Diario:
    """Diario con esito «Maggiori informazioni» pubblicato e poi riaperto."""
    inc = utenti["incaricato_eg"]
    Diario.objects.filter(pk=diario.pk).update(stato=StatoDiario.INVIATO)
    diario.refresh_from_db()
    actions.valuta_direttamente(diario, "maggiori_info", "Servono le foto", inc)
    actions.pubblica_esito(diario, inc)
    actions.riapri(diario, inc)
    return Diario.objects.get(pk=diario.pk)


def _reinvia(d: Diario, utenti) -> Diario:
    Diario.objects.filter(pk=d.pk).update(stato=StatoDiario.RELAZIONE_FINALE)
    d = Diario.objects.get(pk=d.pk)
    compila_relazione(d)
    actions.invia(d, utenti["admin"])
    return Diario.objects.get(pk=d.pk)


@pytest.mark.parametrize("stato", [StatoDiario.IN_COMPILAZIONE, StatoDiario.RELAZIONE_FINALE])
def test_durante_le_integrazioni_il_capo_reparto_rilegge_le_note(riaperto, client_di, stato):
    assert riaperto.stato == StatoDiario.IN_COMPILAZIONE
    Diario.objects.filter(pk=riaperto.pk).update(stato=stato)
    url = f"/api/v1/diari/{riaperto.pk}"
    r = client_di("crp").get(f"{url}/valutazione")
    assert r.status_code == 200
    assert r.json()["note"] == "Servono le foto"
    assert client_di("crp").get(url).json()["stato"] == stato
    assert client_di("csq").get(f"{url}/valutazione").status_code == 403


def test_il_nuovo_invio_annulla_la_pubblicazione(riaperto, utenti, client_di):
    d = _reinvia(riaperto, utenti)
    assert d.stato == StatoDiario.INVIATO
    assert not d.pubblicato
    assert client_di("crp").get(f"/api/v1/diari/{d.pk}/valutazione").status_code == 403


@pytest.mark.parametrize("stato", [StatoDiario.IN_COMPILAZIONE, StatoDiario.INVIATO])
def test_il_vecchio_esito_non_si_ripubblica(riaperto, utenti, client_di, stato):
    inc = utenti["incaricato_eg"]
    d = _reinvia(riaperto, utenti) if stato == StatoDiario.INVIATO else riaperto
    assert not actions.esiti_da_pubblicare(d.edizione).exists()
    assert actions.pubblica_tutti(d.edizione, inc) == 0
    with pytest.raises(actions.StatoNonValido):
        actions.pubblica_esito(d, inc)
    with pytest.raises(actions.StatoNonValido):
        actions.modifica_valutazione(d, "approvata", "", inc)
    azioni = client_di("incaricato_eg").get(f"/api/v1/diari/{d.pk}/valutazione/azioni").json()
    assert not azioni["puo_pubblicare"]
    assert not azioni["puo_modificare"]


def test_il_nuovo_esito_resta_riservato_e_modificabile(riaperto, utenti, client_di):
    inc = utenti["incaricato_eg"]
    url = f"/api/v1/diari/{riaperto.pk}"
    d = _reinvia(riaperto, utenti)
    actions.valuta_direttamente(d, "non_approvata", "", inc)
    crp = client_di("crp")
    assert crp.get(url).json()["stato"] == "in_valutazione"
    assert crp.get(f"{url}/valutazione").status_code == 403
    actions.modifica_valutazione(Diario.objects.get(pk=d.pk), "approvata", "Bravi", inc)
    assert list(actions.esiti_da_pubblicare(d.edizione)) == [d]
    actions.pubblica_esito(Diario.objects.get(pk=d.pk), inc)
    assert crp.get(url).json()["stato"] == "approvato"
    assert crp.get(f"{url}/valutazione").json()["esito"] == "approvata"
