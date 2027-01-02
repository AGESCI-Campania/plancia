"""Schemi dell'aggiornamento del server dal web (Admin e tecnici)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from ninja import Schema


class ReleaseSchema(Schema):
    versione: str
    nome: str
    note: str  # markdown
    pubblicata_at: datetime | None
    url: str
    controllata_at: datetime | None
    errore: str


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _senza_email(valore: Any, user: Any) -> Any:
    """Gli indirizzi li vedono solo gli Admin: a chi ha il permesso tecnico (D-11) resta il proprio.
    Vale anche per i registri, che possono contenere errori con dati dentro."""
    if user.is_superuser or user.ruolo == "admin":
        return valore
    if isinstance(valore, str):
        return _EMAIL.sub(lambda m: m[0] if m[0].rstrip(".") == user.email else "[email]", valore)
    if isinstance(valore, list):
        return [_senza_email(v, user) for v in valore]
    if isinstance(valore, dict):
        return {k: _senza_email(v, user) for k, v in valore.items()}
    return valore


class RichiestaSchema(Schema):
    id: int
    versione: str
    versione_partenza: str
    richiesta_da: str
    richiesta_at: datetime
    stato: str
    stato_display: str
    fase: str
    messaggio: str
    percentuale: int | None
    log: str
    completato_at: datetime | None

    @staticmethod
    def resolve_richiesta_da(obj, context) -> str:
        user = context["request"].auth
        da = _senza_email(obj.richiesta_da_email, user)
        return "" if da == "[email]" else da

    @staticmethod
    def resolve_messaggio(obj, context) -> str:
        return _senza_email(obj.messaggio, context["request"].auth).replace(" da [email]", "")

    @staticmethod
    def resolve_log(obj, context) -> str:
        return _senza_email(obj.log, context["request"].auth)

    @staticmethod
    def resolve_stato_display(obj) -> str:
        return obj.get_stato_display()


class AggiornamentiSchema(Schema):
    installata: str
    ultima: ReleaseSchema | None
    aggiornamento_disponibile: bool
    richiesta_in_corso: RichiestaSchema | None


class ConfermaSestanteSchema(Schema):
    url: str


class RichiestaIn(Schema):
    versione: str


class StatoAggiornamentoSchema(Schema):
    installata: str
    richiesta: RichiestaSchema | None
    stato: dict[str, Any] | None  # contenuto grezzo di stato.json (vedi aggiornamenti.md)
    in_corso: bool

    @staticmethod
    def resolve_stato(obj, context) -> dict[str, Any] | None:
        stato = obj["stato"] if isinstance(obj, dict) else obj.stato
        return _senza_email(stato, context["request"].auth)


class RiautenticazioneSchema(Schema):
    detail: str
    riautenticazione_richiesta: bool
    # flussi allauth disponibili per l'utente, es. [{"id": "reauthenticate"},
    # {"id": "mfa_reauthenticate", "types": ["totp", "recovery_codes"]}]
    flussi: list[dict[str, Any]]
