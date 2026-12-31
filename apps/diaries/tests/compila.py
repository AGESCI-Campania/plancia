"""Compila le parti di un diario nei test (regola di `apps.diaries.completezza`)."""

from datetime import date

from apps.diaries.models import (
    Anagrafica,
    Impresa,
    MembroSq,
    Missione,
    Presentazione,
    RelazioneFinale,
)


def compila_impresa(diario, numero: int, **campi):
    valori = {
        "titolo": "Rifugio",
        "data_inizio": date(2026, 11, 1),
        "perche": "Perché",
        "come": "Come",
        "cosa": "Cosa",
        **campi,
    }
    return Impresa.objects.update_or_create(diario=diario, numero=numero, defaults=valori)[0]


def compila_parte_squadriglia(diario, *, seconda_impresa=True, missione=True) -> None:
    Anagrafica.objects.update_or_create(
        diario=diario,
        defaults={"crp_nome": "Paolo", "crp_cognome": "De Luca", "specialita": "Campismo"},
    )
    pres, _ = Presentazione.objects.update_or_create(
        diario=diario, defaults={"cosa_sappiamo_fare": "Nodi"}
    )
    MembroSq.objects.get_or_create(presentazione=pres, nome="Giulia")
    compila_impresa(diario, 1)
    if seconda_impresa:
        compila_impresa(diario, 2)
    if missione:
        Missione.objects.update_or_create(
            diario=diario,
            defaults={
                "titolo": "Sentiero",
                "data": date(2027, 3, 1),
                "descrizione_svolgimento": "Fatto",
            },
        )


def compila_relazione(diario, **campi):
    valori = {
        "sintesi_impresa_1": "Bene",
        "sintesi_impresa_2": "Bene",
        "sintesi_missione": "Bene",
        "considerazioni": "Cresciuti",
        **campi,
    }
    return RelazioneFinale.objects.update_or_create(diario=diario, defaults=valori)[0]
