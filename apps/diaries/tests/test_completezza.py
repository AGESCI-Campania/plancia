"""Regola di «Completo» (docs sez. 5): tutte le domande non facoltative hanno una risposta."""

import pytest

from apps.diaries.completezza import passi_squadriglia, passo_relazione
from apps.diaries.models import Diario, Missione, PostoAzione, TipoDiario
from apps.diaries.tests.compila import (
    compila_impresa,
    compila_parte_squadriglia,
    compila_relazione,
)

pytestmark = pytest.mark.django_db


def _ricarica(diario):
    return Diario.objects.get(pk=diario.pk)


def _passo(diario, chiave):
    return next(p for p in passi_squadriglia(_ricarica(diario)) if p.chiave == chiave)


def _rinnovo(diario):
    diario.tipo = TipoDiario.RINNOVO
    diario.save()


def test_diario_nuovo_tutto_da_iniziare(diario):
    passi = passi_squadriglia(diario)
    assert [p.stato for p in passi] == ["vuoto"] * 5
    assert all(p.obbligatorio for p in passi)
    assert not diario.moduli_csq_completi


def test_tutto_compilato(diario):
    compila_parte_squadriglia(diario)
    d = _ricarica(diario)
    assert [p.stato for p in passi_squadriglia(d)] == ["completo"] * 5
    assert d.moduli_csq_completi


def test_una_risposta_vuota_o_di_soli_spazi_manca(diario):
    compila_parte_squadriglia(diario)
    compila_impresa(diario, 1, cosa="   ", data_inizio=None)
    p = _passo(diario, "impresa_1")
    assert (p.stato, p.mancanti) == ("iniziato", ["data_inizio", "cosa"])
    assert not _ricarica(diario).moduli_csq_completi


def test_facoltativi_non_mancano_ma_contano_come_iniziato(diario):
    imp = compila_impresa(diario, 1, titolo="", data_inizio=None, perche="", come="", cosa="")
    assert _passo(diario, "impresa_1").stato == "vuoto"
    PostoAzione.objects.create(impresa=imp, chi="Marta", cosa="Cuoca")
    assert _passo(diario, "impresa_1").stato == "iniziato"


def test_membri_richiesti(diario):
    compila_parte_squadriglia(diario)
    diario.presentazione.membri.all().delete()
    assert _passo(diario, "presentazione").mancanti == ["membri"]


@pytest.mark.parametrize("parte", ["seconda_impresa", "missione"])
def test_nuovo_richiede_seconda_impresa_e_missione(diario, parte):
    compila_parte_squadriglia(diario, **{parte: False})
    assert not _ricarica(diario).moduli_csq_completi


def test_rinnovo_senza_seconda_impresa_e_missione(diario):
    _rinnovo(diario)
    compila_parte_squadriglia(diario, seconda_impresa=False, missione=False)
    d = _ricarica(diario)
    assert d.moduli_csq_completi
    assert [p.obbligatorio for p in passi_squadriglia(d)] == [True, True, True, False, False]


def test_rinnovo_con_missione_a_meta_non_blocca(diario):
    _rinnovo(diario)
    compila_parte_squadriglia(diario, seconda_impresa=False, missione=False)
    Missione.objects.create(diario=diario, titolo="Solo il titolo")
    assert _passo(diario, "missione").stato == "iniziato"
    assert _ricarica(diario).moduli_csq_completi


def test_relazione_del_nuovo_tutte_le_risposte(diario):
    compila_parte_squadriglia(diario)
    assert passo_relazione(_ricarica(diario)).stato == "vuoto"
    compila_relazione(diario, sintesi_missione="")
    assert passo_relazione(_ricarica(diario)).mancanti == ["sintesi_missione"]
    compila_relazione(diario)
    assert passo_relazione(_ricarica(diario)).stato == "completo"


def test_relazione_del_rinnovo_solo_cio_che_e_stato_svolto(diario):
    _rinnovo(diario)
    compila_parte_squadriglia(diario, seconda_impresa=False, missione=False)
    compila_relazione(diario, sintesi_impresa_2="", sintesi_missione="")
    assert passo_relazione(_ricarica(diario)).stato == "completo"
    compila_impresa(diario, 2)
    assert passo_relazione(_ricarica(diario)).mancanti == ["sintesi_impresa_2"]
