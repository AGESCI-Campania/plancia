"""Storico delle transizioni e delle valutazioni di un diario (docs sez. 6 e 12).

Una riga per azione, mai per salvataggio: niente testi dei moduli, foto o PDF. L'unico testo
libero è la nota della valutazione, quando un esito viene deciso o cambiato.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING

from django.db import transaction

from apps.accounts.operatore import operatore_id
from apps.diaries.models import AzioneDiario, Diario, StoricoDiario

if TYPE_CHECKING:
    from apps.accounts.models import User

# Diario con una registrazione aperta: le transizioni dentro la stessa azione (es. la valutazione
# diretta di un diario appena inviato) finiscono in una riga sola
_in_corso: ContextVar[int | None] = ContextVar("storico_in_corso", default=None)

#: Azioni che decidono o cambiano un esito: solo qui si conserva la nota
_CON_NOTA = (AzioneDiario.VALUTAZIONE, AzioneDiario.CONFERMA, AzioneDiario.MODIFICA)


def _valutazione(diario: Diario) -> tuple[str, str]:
    """(esito, nota) attuali; con una proposta in attesa l'esito è quello proposto."""
    from apps.evaluations.models import StatoValutazione, Valutazione

    val = Valutazione.objects.filter(diario_id=diario.pk).first()
    if val is None:
        return "", ""
    in_revisione = val.stato == StatoValutazione.IN_REVISIONE
    return (val.proposta_esito if in_revisione else val.esito) or "", val.note


@contextmanager
def registra(diario: Diario, azione: str, autore: User | None) -> Iterator[None]:
    """Esegue l'azione e ne registra una riga, nella stessa transazione: o tutte e due o niente."""
    if _in_corso.get() == diario.pk:
        yield
        return
    token = _in_corso.set(diario.pk)
    try:
        with transaction.atomic():
            stato_da = diario.stato
            esito_da, _ = _valutazione(diario)
            yield
            esito_a, nota = _valutazione(diario)
            StoricoDiario.objects.create(
                diario=diario,
                azione=azione,
                stato_da=stato_da,
                stato_a=diario.stato,
                esito_da=esito_da,
                esito_a=esito_a,
                nota=nota if azione in _CON_NOTA else "",
                autore=autore,
                operatore_id=operatore_id.get(),
            )
    finally:
        _in_corso.reset(token)
