"""`POST /api/integrazioni/v1/ruoli`: i ruoli locali per Timone (`INTEGRAZIONE-RUOLI.md`).

Fuori da `/api/v1`: niente sessione né CSRF, vale solo il token di `TIMONE_RUOLI_TOKEN`.
Errori sempre JSON e senza dati personali; nei log quante persone, mai chi.
"""

from __future__ import annotations

import logging
import secrets

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from pydantic import BaseModel, Field, ValidationError, field_validator

from apps.accounts.ruoli_timone import PersonaChiesta, ruoli_di

logger = logging.getLogger(__name__)

PIATTAFORMA = "plancia"  # slug dell'applicazione su Sestante
MAX_PERSONE = 100
LUNGHEZZA_MINIMA_TOKEN = 32
# Al minuto. I token errati si contano a parte, per IP: non devono poter bloccare Timone
RICHIESTE_AL_MINUTO = 60
TOKEN_ERRATI_AL_MINUTO = 30


class _Persona(BaseModel):
    uid: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=1, max_length=254)

    @field_validator("uid", "email")
    @classmethod
    def _senza_nul(cls, v: str) -> str:
        if "\x00" in v:  # PostgreSQL non lo accetta
            raise ValueError("carattere non ammesso")
        return v


class _Richiesta(BaseModel):
    persone: list[_Persona] = Field(min_length=1, max_length=MAX_PERSONE)

    @field_validator("persone")
    @classmethod
    def _uid_non_ripetuti(cls, v: list[_Persona]) -> list[_Persona]:
        if len({p.uid for p in v}) != len(v):
            raise ValueError("uid ripetuti")
        return v


def _errore(status: int, testo: str, **intestazioni: str) -> JsonResponse:
    return JsonResponse({"detail": testo}, status=status, headers=intestazioni)


def _troppe(chiave: str, massimo: int) -> JsonResponse | None:
    from apps.siteconfig import middleware

    ok, attesa = middleware._rate_limit_check(f"ruoli-timone:{chiave}", massimo, 60)
    return None if ok else _errore(429, "Troppe richieste.", **{"Retry-After": str(attesa)})


def _token_valido(request: HttpRequest, atteso: str) -> bool:
    tipo, _, token = request.headers.get("Authorization", "").partition(" ")
    return tipo.lower() == "bearer" and secrets.compare_digest(
        token.strip().encode(), atteso.encode()
    )


@csrf_exempt
@never_cache
@require_POST
def ruoli_per_timone(request: HttpRequest) -> JsonResponse:
    from apps.siteconfig.axes_helpers import ip_client_dietro_proxy

    atteso = settings.TIMONE_RUOLI_TOKEN
    if len(atteso) < LUNGHEZZA_MINIMA_TOKEN:
        if atteso:
            logger.warning("TIMONE_RUOLI_TOKEN troppo corto: endpoint dei ruoli spento")
        # Risposta diretta e non Http404, che manderebbe un'email agli amministratori
        return _errore(404, "Non trovato.")
    if not _token_valido(request, atteso):
        ip = ip_client_dietro_proxy(request) or "sconosciuto"
        return _troppe(f"errati:{ip}", TOKEN_ERRATI_AL_MINUTO) or _errore(
            401, "Token assente o errato.", **{"WWW-Authenticate": "Bearer"}
        )
    if troppe := _troppe("timone", RICHIESTE_AL_MINUTO):
        return troppe
    try:
        richiesta = _Richiesta.model_validate_json(request.body)
    except ValidationError, RequestDataTooBig:
        return _errore(422, f"Richiesta non valida: da 1 a {MAX_PERSONE} persone con uid ed email.")
    persone = ruoli_di(PersonaChiesta(p.uid, p.email.strip()) for p in richiesta.persone)
    logger.info("Ruoli comunicati a Timone: %d persone chieste", len(persone))
    return JsonResponse(
        {
            "versione": 1,
            "piattaforma": PIATTAFORMA,
            "generato_il": timezone.localtime().isoformat(timespec="seconds"),
            "persone": persone,
        }
    )
