# apps/accounts/signals.py
"""Registra LoginEvent dai signal di django-allauth (docs sez. 12)."""

import ipaddress

from allauth.account.signals import user_logged_in, user_logged_out
from django.contrib.auth.signals import user_login_failed as auth_login_failed
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver


def _get_ip(request) -> str | None:
    """Estrae e valida l'IP del client; restituisce None se non ricavabile."""
    candidates: list[str] = []
    for header in ("HTTP_X_FORWARDED_FOR", "HTTP_X_REAL_IP", "REMOTE_ADDR"):
        value = request.META.get(header, "") or ""
        candidates.extend(part.strip() for part in value.split(",") if part.strip())
    for addr in candidates:
        try:
            ipaddress.ip_address(addr)
            return addr
        except ValueError:
            continue
    return None


@receiver(post_save, sender="accounts.User")
def ensure_superuser_ruolo(sender, instance, **kwargs):
    """I superutenti devono avere ruolo Admin; corregge il default CSQ di createsuperuser."""
    from apps.accounts.models import Ruolo

    if instance.is_superuser and instance.ruolo != Ruolo.ADMIN:
        sender.objects.filter(pk=instance.pk).update(ruolo=Ruolo.ADMIN)


SESSIONE_AUTH_TIME_SESTANTE = "sestante_auth_time"


@receiver(user_logged_in)
def ricorda_auth_time_sestante(sender, request, user, **kwargs):
    """Salva nella sessione quando sono state date le credenziali a Sestante (`auth_time`): vale per
    questa sessione sola, mentre `SocialAccount.extra_data` è comune a tutte quelle della persona."""
    from apps.accounts.adapters import PROVIDER_SESTANTE

    sociallogin = kwargs.get("sociallogin")
    request.session.pop(SESSIONE_AUTH_TIME_SESTANTE, None)
    if sociallogin is None or sociallogin.account.provider != PROVIDER_SESTANTE:
        return
    id_token = (sociallogin.account.extra_data or {}).get("id_token")
    auth_time = id_token.get("auth_time") if isinstance(id_token, dict) else None
    if isinstance(auth_time, int | float):
        request.session[SESSIONE_AUTH_TIME_SESTANTE] = auth_time


_CSQ_SESSION_SECONDS = 30 * 24 * 60 * 60  # 30 giorni


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    from apps.accounts.models import EsitoLogin, LoginEvent, Ruolo

    LoginEvent.objects.create(
        utente=user,
        ip=_get_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
        provider=getattr(getattr(request, "socialaccount_last_login", None), "provider", ""),
        esito=EsitoLogin.OK,
    )

    user.allinea_ruolo()
    # Sessione più lunga per il CSQ: tipicamente in campo con connessione intermittente.
    # Il CSQ non ha MFA obbligatoria, quindi il profilo di rischio è diverso da Admin/Incaricati.
    if user.ruolo == Ruolo.CSQ:
        request.session.set_expiry(_CSQ_SESSION_SECONDS)


@receiver(user_logged_out)
def on_logout(sender, request, user, **kwargs):
    from apps.accounts.models import EsitoLogin, LoginEvent

    if user:
        LoginEvent.objects.create(
            utente=user,
            ip=_get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            esito=EsitoLogin.LOGOUT,
        )


@receiver(auth_login_failed)
def on_login_failed(sender, credentials, request, **kwargs):
    from apps.accounts.models import EsitoLogin, LoginEvent, User

    email = credentials.get("email") or credentials.get("username", "")
    utente = User.objects.filter(email=email).first()
    LoginEvent.objects.create(
        utente=utente,
        ip=_get_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
        esito=EsitoLogin.FALLITO,
    )


@receiver(post_delete, sender="accounts.User")
def elimina_file_avatar(sender, instance, **kwargs):
    """Il file dell'immagine del profilo non resta orfano su disco."""
    if instance.avatar:
        instance.avatar.delete(save=False)
