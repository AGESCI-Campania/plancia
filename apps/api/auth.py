# apps/api/auth.py
"""Auth dell'API REST: cookie di sessione Django (SPA), con l'obbligo di MFA."""

from __future__ import annotations

from ninja.security import SessionAuth

# Con la MFA obbligatoria e non ancora configurata l'utente può usare solo il proprio
# profilo (`/me…`): il resto dell'API risponde 403 con `mfa_da_configurare` finché non
# configura la MFA (che passa da allauth headless, fuori da /api/v1). Stesse esenzioni di
# MFAEnforcementMiddleware, che non agisce su /api/v1/.
_PERCORSI_SENZA_MFA = ("/api/v1/me",)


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


class SessioneDjangoConMfa(SessionAuth):
    """Cookie di sessione (SPA), con l'obbligo di MFA."""

    def authenticate(self, request, key):
        return _controlla_mfa(request, super().authenticate(request, key))


plancia_auth = [SessioneDjangoConMfa()]
