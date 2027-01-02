# apps/api/auth.py
"""Auth dell'API REST: cookie di sessione Django (SPA), con l'obbligo di MFA."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from ninja.security import SessionAuth

# Con la MFA obbligatoria e non ancora configurata l'utente può usare solo il proprio
# profilo (`/me…`): il resto dell'API risponde 403 con `mfa_da_configurare` finché non
# configura la MFA (che passa da allauth headless, fuori da /api/v1). Stesse esenzioni di
# MFAEnforcementMiddleware, che non agisce su /api/v1/.
_PERCORSI_SENZA_MFA = ("/api/v1/me",)


# Chi non ha un ruolo, anche con il permesso tecnico (D-11), usa solo questi percorsi: il resto
# risponde 403, anche dove basterebbe aver fatto l'accesso (edizioni, organizzazione). Un endpoint
# nuovo è chiuso da sé. Gli Aggiornamenti hanno il loro controllo nel router.
_PERCORSI_SENZA_RUOLO = (
    "/api/v1/me",
    "/api/v1/aggiornamenti",
    "/api/v1/helpdesk",
    "/api/v1/sito",
)


class MfaDaConfigurare(Exception):
    """Risposta 403 con `mfa_da_configurare: true` (gestore in `apps.api.errors`)."""


def _controlla_mfa(request, user):
    from apps.accounts.adapters import mfa_da_configurare

    if (
        user is not None
        and not request.path_info.startswith(_PERCORSI_SENZA_MFA)
        and mfa_da_configurare(request, user)
    ):
        raise MfaDaConfigurare
    return user


def _controlla_senza_ruolo(request, user):
    from apps.accounts.models import NESSUN_RUOLO

    if user is not None and user.ruolo == NESSUN_RUOLO and not user.is_superuser:
        percorso = request.path_info
        if not any(percorso == p or percorso.startswith(f"{p}/") for p in _PERCORSI_SENZA_RUOLO):
            raise PermissionDenied("Il tuo ruolo non consente questa operazione.")
    return user


class SessioneDjangoConMfa(SessionAuth):
    """Cookie di sessione (SPA), con l'obbligo di MFA."""

    def authenticate(self, request, key):
        user = _controlla_mfa(request, super().authenticate(request, key))
        return _controlla_senza_ruolo(request, user)


plancia_auth = [SessioneDjangoConMfa()]
