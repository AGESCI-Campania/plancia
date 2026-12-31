"""Chi sta davvero operando quando la sessione è un'impersonazione.

I servizi di dominio ricevono l'utente impersonato: per registrare anche l'operatore reale
(storico dei diari) il middleware lo mette qui per la durata della richiesta.
"""

from contextvars import ContextVar

#: pk dell'operatore che impersona, None fuori dall'impersonazione
operatore_id: ContextVar[int | None] = ContextVar("operatore_id", default=None)
