# apps/accounts/middleware.py
"""MFA obbligatoria sui percorsi Django rimasti (docs sez. 2, 12).

L'interfaccia è la SPA: la configurazione della MFA si fa lì (Profilo → Sicurezza, via
`/_allauth/`). Sull'API la stessa regola la applica `apps/api/auth.py` (403
`mfa_da_configurare`). Qui si coprono admin, proxy Mailpit/Flower e le altre viste Django:
chi deve configurare la MFA riceve 403 con una pagina statica che spiega cosa fare.
"""

from django.http import HttpResponse, JsonResponse
from django.template.loader import get_template

from apps.accounts.adapters import mfa_da_configurare
from apps.accounts.operatore import operatore_id

# Percorsi esclusi: allauth headless (serve proprio a configurare la MFA), API (regola
# applicata da PlanciaAuth), callback dei provider, statici, healthcheck.
_PERCORSI_ESCLUSI = (
    "/_allauth/",
    "/api/v1/",
    "/accounts/",
    "/static/",
    "/media/",
    "/healthz/",
    "/anymail/",
)


class MFAEnforcementMiddleware:
    """403 agli utenti con ruolo che impone la MFA e senza MFA configurata.

    Le esenzioni (DEBUG, impersonazione, sessione aperta via Sestante) stanno in
    `adapters.mfa_da_configurare`, regola unica per web e API.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._deve_bloccare(request):
            return HttpResponse(get_template("403_mfa.html").render(), status=403)
        return self.get_response(request)

    def _deve_bloccare(self, request) -> bool:
        if request.path_info.startswith(_PERCORSI_ESCLUSI):
            return False
        return mfa_da_configurare(request, request.user)


class CredenzialiInImpersonazioneMiddleware:
    """Durante l'impersonazione le credenziali dell'utente impersonato non si toccano.

    Su `/_allauth/` (password, email, MFA, passkey, account social, sessioni) sono ammesse solo
    le letture e l'uscita: altrimenti chi impersona potrebbe impostare una password e rientrare
    come quell'utente anche dopo. I dettagli della MFA (segreto TOTP, codici di recupero) non si
    possono nemmeno leggere. Va dopo `HijackUserMiddleware`, che valorizza `is_hijacked`.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._deve_bloccare(request):
            return JsonResponse(
                {
                    "detail": "Durante l'impersonazione non puoi vedere o modificare le "
                    "credenziali dell'utente."
                },
                status=403,
            )
        return self.get_response(request)

    def _deve_bloccare(self, request) -> bool:
        percorso = request.path_info
        if not percorso.startswith("/_allauth/") or not getattr(request.user, "is_hijacked", False):
            return False
        if "/account/authenticators/" in percorso:
            return True
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return False
        return not (request.method == "DELETE" and percorso.endswith("/auth/session"))


class OperatoreMiddleware:
    """Rende disponibile ai servizi l'operatore che impersona (`apps.accounts.operatore`)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Il primo della catena: con impersonazioni annidate è chi ha fatto davvero l'accesso
        storia = request.session.get("hijack_history") or [None]
        token = operatore_id.set(int(storia[0]) if storia[0] else None)
        try:
            return self.get_response(request)
        finally:
            operatore_id.reset(token)
