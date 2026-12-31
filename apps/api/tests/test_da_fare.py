"""«Da fare» della Home, passi del diario e didascalie delle foto."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.api.tests.conftest import json_body
from apps.diaries.models import Allegato, Diario, Presentazione, StatoDiario
from apps.evaluations import actions
from apps.notifications.models import Invito, StatoInvito

pytestmark = pytest.mark.django_db

URL = "/api/v1/diari/da-fare"


def _stato(diario, stato):
    Diario.objects.filter(pk=diario.pk).update(stato=stato)
    diario.refresh_from_db()


def _tipi(client):
    r = client.get(URL)
    assert r.status_code == 200, r.content
    return {v["tipo"]: v for v in r.json()}


def _invito(diario, utente, stato):
    return Invito.objects.create(diario=diario, utente=utente, ruolo_target="csq", stato=stato)


def test_capo_reparto_relazione(client_di, diario):
    _stato(diario, StatoDiario.RELAZIONE_FINALE)
    voci = _tipi(client_di("crp"))
    assert list(voci) == ["relazione"]
    assert voci["relazione"]["diari"][0]["squadriglia"] == "Tigri"


def test_capo_reparto_capo_squadriglia_da_attivare(client_di, diario, utenti):
    invito = _invito(diario, utenti["csq"], StatoInvito.INVIATO)
    assert list(_tipi(client_di("crp"))) == ["csq_da_attivare"]
    invito.attiva()
    assert _tipi(client_di("crp")) == {}


def test_capo_reparto_diario_fermo(client_di, diario, utenti):
    _invito(diario, utenti["csq"], StatoInvito.ATTIVATO)
    Diario.objects.filter(pk=diario.pk).update(aggiornato_at=timezone.now() - timedelta(days=12))
    voce = _tipi(client_di("crp"))["diario_fermo"]["diari"][0]
    assert (voce["giorni_fermo"], voce["passi_completi"]) == (12, 0)
    Presentazione.objects.create(diario=diario)  # un salvataggio recente
    assert _tipi(client_di("crp")) == {}


def test_valutazione_dal_diario_inviato_alla_pubblicazione(client_di, diario, utenti):
    _stato(diario, StatoDiario.INVIATO)
    assert "da_valutare" in _tipi(client_di("incaricato_eg"))
    assert _tipi(client_di("pgv")) == {}
    actions.assegna_pgv(diario, utenti["pgv"], utenti["admin"])
    assert list(_tipi(client_di("pgv"))) == ["da_proporre"]
    actions.proponi_pgv(diario, "approvata", "", utenti["pgv"])
    assert _tipi(client_di("pgv")) == {}
    assert "proposte" in _tipi(client_di("incaricato_eg"))
    assert "proposte" not in _tipi(client_di("segreteria"))
    actions.conferma_proposta(Diario.objects.get(pk=diario.pk), "", utenti["admin"])
    assert "da_pubblicare" in _tipi(client_di("incaricato_eg"))
    assert "da_pubblicare" not in _tipi(client_di("segreteria"))
    actions.pubblica_esito(Diario.objects.get(pk=diario.pk), utenti["admin"])
    assert "da_pubblicare" not in _tipi(client_di("incaricato_eg"))


def test_staff_inviti_e_anomalie(client_di, diario):
    from apps.imports.models import LogImportazione, RigaImportazione

    log = LogImportazione.objects.create(tipo="squadriglie", edizione=diario.edizione)
    RigaImportazione.objects.create(log=log, numero=1, stato_match="da_riconciliare")
    voci = _tipi(client_di("segreteria"))
    assert voci["inviti"]["conteggio"] == 2  # Capo Reparto e Capo Squadriglia
    assert voci["anomalie_import"]["conteggio"] == 1


@pytest.mark.parametrize("ruolo", ["csq", "estraneo"])
def test_capo_squadriglia_vuoto(client_di, diario, ruolo):
    _stato(diario, StatoDiario.RELAZIONE_FINALE)
    assert client_di(ruolo).get(URL).json() == []


def test_anonimo(client_di):
    assert client_di("anonimo").get(URL).status_code == 401


def test_passi_nel_dettaglio_relazione_mai_al_capo_squadriglia(client_di, diario):
    url = f"/api/v1/diari/{diario.pk}"
    passi = {
        r: [p["chiave"] for p in client_di(r).get(url).json()["stato_moduli"]["passi"]]
        for r in ("csq", "crp")
    }
    assert passi["csq"] == ["anagrafica", "presentazione", "impresa_1", "impresa_2", "missione"]
    assert passi["crp"] == [*passi["csq"], "relazione_finale"]


@pytest.fixture
def foto(diario, utenti):
    return Allegato.objects.create(
        diario=diario, modulo="impresa_1", nome="a.jpg", caricato_da=utenti["csq"]
    )


@pytest.mark.parametrize(
    ("ruolo", "atteso"), [("csq", 200), ("admin", 200), ("crp", 403), ("estraneo", 403)]
)
def test_didascalia_permessi(client_di, diario, foto, ruolo, atteso):
    r = client_di(ruolo).patch(
        f"/api/v1/diari/{diario.pk}/allegati/{foto.pk}",
        **json_body({"didascalia": "  I primi   pali "}),
    )
    assert r.status_code == atteso
    foto.refresh_from_db()
    assert foto.didascalia == ("I primi pali" if atteso == 200 else "")


def test_didascalia_troppo_lunga_e_diario_inviato(client_di, diario, foto):
    url = f"/api/v1/diari/{diario.pk}/allegati/{foto.pk}"
    r = client_di("csq").patch(url, **json_body({"didascalia": "x" * 201}))
    assert r.status_code == 422 and "didascalia" in r.json()["errori"]
    _stato(diario, StatoDiario.RELAZIONE_FINALE)
    assert client_di("csq").patch(url, **json_body({"didascalia": "x"})).status_code == 403
