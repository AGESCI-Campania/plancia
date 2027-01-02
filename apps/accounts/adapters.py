import time

from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.adapter import DefaultMFAAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

# Ruoli con MFA obbligatoria: tutti quelli che vedono dati di altri minorenni (linee guida § 8).
# Resta fuori solo il Capo Squadriglia, che vede il proprio diario.
RUOLI_CON_MFA = {"admin", "segreteria", "incaricato_eg", "pgv", "crp"}

# Provider id di Sestante (SSO AGESCI Campania), uguale su tutte le piattaforme.
PROVIDER_SESTANTE = "sestante"

# Mappa dal claim Sestante al ruolo Plancia (solo ruoli globali).
_SESTANTE_CLAIM_TO_RUOLO: dict[str, str] = {
    "admin-multipiattaforma": "admin",
    "segreteria": "segreteria",
}

# Gruppo del ruolo globale tecnico: non è un `Ruolo`, diventa `User.tecnico` (D-11).
_GRUPPO_TECNICI = "tecnici"


def sessione_da_sestante(request) -> bool:
    """True se nella sessione corrente l'utente si è autenticato tramite Sestante.

    Il criterio è il metodo di autenticazione della sessione, non l'esistenza di un
    account Sestante collegato: chi ha l'account collegato ma entra con la password
    locale resta soggetto alla MFA di Plancia.
    """
    session = getattr(request, "session", None)
    if session is None:
        return False
    return any(
        m.get("method") == "socialaccount" and m.get("provider") == PROVIDER_SESTANTE
        for m in session.get("account_authentication_methods", [])
    )


# Secondi dall'ultima lettura dei gruppi in cui i ruoli ricevuti da Sestante si possono usare (D-12)
VALIDITA_RUOLI_SSO = 4 * 60 * 60


def gruppi_letti_di_recente(metodi) -> bool:
    """True se tra i metodi di accesso di una sessione c'è un login con Sestante recente: è l'unico
    momento in cui si leggono i gruppi."""
    limite = time.time() - VALIDITA_RUOLI_SSO
    return any(
        isinstance(m, dict)
        and m.get("method") == "socialaccount"
        and m.get("provider") == PROVIDER_SESTANTE
        and float(m.get("at") or 0) > limite
        for m in metodi or []
    )


def applica_sessione(request, user) -> None:
    """Dice a `user` se questa sessione gli permette di usare i ruoli ricevuti da Sestante."""
    from allauth.account.internal.flows.login import get_authentication_records

    user.sestante_in_sessione = gruppi_letti_di_recente(get_authentication_records(request, user))


def _sestante_groups(extra_data: dict) -> list[str]:
    # extra_data è {"userinfo": {...}, "id_token": {...}}: valgono solo i gruppi di `userinfo`, chiesti
    # a Sestante in quel momento. Un id_token può essere stato emesso prima di una revoca.
    return (extra_data.get("userinfo") or {}).get("groups") or []


def _sync_ruoli_globali(user, groups: list[str]) -> None:
    """Allinea i ruoli globali dell'utente al claim groups di Sestante.

    I ruoli globali (ADMIN, SEGRETERIA) arrivati da Sestante sono Nomine con
    `da_sso=True`: create se il gruppo compare nel claim, revocate (attiva=False) se
    non c'è più. Le Nomine locali, anche di Admin/Segreteria, non vengono mai toccate.
    Il ruolo attivo passa al nuovo ruolo globale se di rango maggiore; se il ruolo
    attivo era un ruolo globale revocato, torna al ruolo attivo di rango più alto
    (o a nessun ruolo). Il gruppo `tecnici` dà e toglie `User.tecnico`.
    """
    from apps.accounts.models import Nomina
    from apps.accounts.roles import ROLE_RANK

    attesi = {_SESTANTE_CLAIM_TO_RUOLO[g] for g in groups if g in _SESTANTE_CLAIM_TO_RUOLO}
    usabili_prima = set(user.ruoli_attivi)
    user.ruoli_sso_letti_at = timezone.now()
    User.objects.filter(pk=user.pk).update(ruoli_sso_letti_at=user.ruoli_sso_letti_at)
    nomine_sso = Nomina.objects.filter(utente=user, da_sso=True, attiva=True)
    nomine_sso.exclude(ruolo__in=attesi).update(attiva=False)
    gia_attivi = set(nomine_sso.values_list("ruolo", flat=True))
    nuovi = attesi - gia_attivi
    for ruolo in nuovi:
        Nomina.objects.create(utente=user, socio=user.socio, ruolo=ruolo, da_sso=True)

    tecnico = _GRUPPO_TECNICI in groups
    if user.tecnico != tecnico:
        User.objects.filter(pk=user.pk).update(tecnico=tecnico)
        user.tecnico = tecnico

    user.allinea_ruolo()
    # Anche i ruoli che erano sospesi: rientrando con Sestante tornano in uso
    ritrovati = attesi - usabili_prima
    if ritrovati:
        migliore = max(ritrovati, key=lambda r: ROLE_RANK.get(r, 0))
        if ROLE_RANK.get(migliore, 0) > ROLE_RANK.get(user.ruolo, 0):
            User.objects.filter(pk=user.pk).update(ruolo=migliore)
            user.ruolo = migliore


# Pagina di accesso della SPA: mostra il parametro `errore` (frontend/src/views/auth/AccessoView.vue).
URL_SPA_ACCESSO = "/accesso"


def _rifiuta_login(request, messaggio: str):
    """Interrompe il social login tornando alla pagina di accesso della SPA con il messaggio,
    senza creare account parziali."""
    from urllib.parse import urlencode

    from allauth.core.exceptions import ImmediateHttpResponse
    from django.http import HttpResponseRedirect

    raise ImmediateHttpResponse(
        HttpResponseRedirect(f"{URL_SPA_ACCESSO}?{urlencode({'errore': messaggio})}")
    )


def mfa_da_configurare(request, user) -> bool:
    """L'utente deve configurare la MFA prima di usare Plancia (web e API).

    Esenzioni: DEBUG/SKIP_MFA_ENFORCEMENT, impersonazione (l'operatore reale ha già la sua
    MFA), sessione aperta via SSO Sestante (la MFA l'ha chiesta l'IdP).
    """
    from django.conf import settings

    if settings.DEBUG or getattr(settings, "SKIP_MFA_ENFORCEMENT", False):
        return False
    if not user.is_authenticated or getattr(user, "is_hijacked", False):
        return False
    if not ruolo_richiede_mfa(user) or sessione_da_sestante(request):
        return False
    from allauth.mfa.utils import is_mfa_enabled

    return not is_mfa_enabled(user)


def ruolo_richiede_mfa(user) -> bool:
    """True se la MFA è obbligatoria: per il ruolo attivo (`RUOLI_CON_MFA`), per i superuser, per
    chi ha il permesso tecnico o per il flag `mfa_obbligatoria` del singolo utente. Non si può disattivare da Impostazioni."""
    return (
        getattr(user, "ruolo", None) in RUOLI_CON_MFA
        # Un ruolo di Sestante che adesso non si può usare non toglie la protezione
        or bool(RUOLI_CON_MFA.intersection(getattr(user, "ruoli_da_riverificare", ())))
        or getattr(user, "is_superuser", False)
        or getattr(user, "tecnico", False)
        or getattr(user, "mfa_obbligatoria", False)
    )


class PlanciaAccountAdapter(DefaultAccountAdapter):
    """Oggetto email con titolo piattaforma; template da DB se disponibile."""

    _KEY_MAP = {
        "account/email/password_reset_key": "password_reset",
        "account/email/email_confirmation_signup": "email_confirmation",
        "account/email/email_confirmation": "email_confirmation",
    }

    def is_open_for_signup(self, request) -> bool:
        """Nessuno si registra da solo: gli account nascono da inviti, importazioni, staff e Sestante."""
        return False

    def is_reauthentication_required(self, *, app: str) -> bool:
        """Prima configurazione della MFA per chi non ha ancora credenziali (es. Capo Reparto
        entrato dal link dell'invito, senza password): allauth chiederebbe di riconfermare
        l'identità, ma non c'è niente con cui farlo e la MFA obbligatoria lo lascerebbe chiuso
        fuori. Appena ha una password o la MFA vale di nuovo la regola di allauth."""
        from allauth.mfa.models import Authenticator

        user = self.request.user
        if (
            app == "allauth.mfa"
            and user.is_authenticated
            # Mai per chi sta impersonando: registrerebbe la propria MFA sull'account altrui
            and not getattr(user, "is_hijacked", False)
            and not user.has_usable_password()
            and not Authenticator.objects.filter(user=user).exists()
        ):
            return False
        return super().is_reauthentication_required(app=app)

    def format_email_subject(self, subject):
        from apps.siteconfig.models import Impostazioni

        titolo = Impostazioni.get().titolo
        return f"[{titolo}] {subject}"

    def send_mail(self, template_prefix, email, context):
        from apps.notifications.models import MailTemplate, render_mail

        plancia_key = self._KEY_MAP.get(template_prefix)
        if plancia_key:
            try:
                MailTemplate.objects.get(chiave=plancia_key, attivo=True)
                plancia_ctx = self._build_context(plancia_key, context)
                oggetto, corpo_html = render_mail(plancia_key, plancia_ctx)
                from django.core.mail import EmailMultiAlternatives
                from django.utils.html import strip_tags

                msg = EmailMultiAlternatives(
                    subject=oggetto,
                    body=strip_tags(corpo_html),
                    to=[email],
                )
                msg.attach_alternative(corpo_html, "text/html")
                msg.send()
                return
            except MailTemplate.DoesNotExist:
                pass

        super().send_mail(template_prefix, email, context)

    def _build_context(self, chiave: str, allauth_ctx: dict) -> dict:
        from apps.siteconfig.models import Impostazioni

        user = allauth_ctx.get("user")
        ctx = {
            "nome": getattr(user, "first_name", "") if user else "",
            "cognome": getattr(user, "last_name", "") if user else "",
            "titolo_piattaforma": Impostazioni.get().titolo,
        }
        if chiave == "password_reset":
            ctx["link_reset"] = allauth_ctx.get("password_reset_url", "")
        elif chiave == "email_confirmation":
            ctx["link_conferma"] = allauth_ctx.get("activate_url", "") or ""
            ctx["codice"] = allauth_ctx.get("code", "") or ""
        return ctx


class PlanciaMFAAdapter(DefaultMFAAdapter):
    """Impedisce agli utenti privilegiati di disattivare il TOTP."""

    def can_delete_authenticator(self, authenticator) -> bool:
        from django.conf import settings

        if settings.DEBUG:
            return True

        from allauth.mfa.models import Authenticator

        user = authenticator.user
        if not ruolo_richiede_mfa(user):
            return True
        # Il TOTP non può essere rimosso; i recovery codes sì (sono rigenerabili).
        return authenticator.type != Authenticator.Type.TOTP

    def is_mfa_enabled(self, user, types=None) -> bool:
        # Sestante verifica già la MFA: non richiedere TOTP anche su Plancia.
        # Il bypass è attivo solo durante la pipeline di login (prima che Django
        # autentichi l'utente nella sessione), non nelle view MFA post-login.
        from allauth.core import context as allauth_context

        request = allauth_context.request
        if (
            request is not None
            and not request.user.is_authenticated
            and sessione_da_sestante(request)
        ):
            return False
        return super().is_mfa_enabled(user, types=types)


def _rifiuta_account_di_ragazzo(request, utente) -> None:
    """I ragazzi cambiano la propria email senza conferma: chi arriva da Sestante con quell'indirizzo può
    essere un adulto, che non deve finire nel loro account."""
    if utente.socio is not None and utente.socio.categoria == "ragazzo":
        _rifiuta_login(
            request,
            "Questo indirizzo email è già usato dall'account di una squadriglia: "
            "scrivi alla Segreteria regionale.",
        )


class PlanciaSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Gestisce il social login per Plancia.

    - Google/Microsoft/Apple: solo collegamento a utenti esistenti per email (nessun auto-signup).
    - Sestante (SSO AGESCI Campania): auto-provisioning consentito; sincronizzazione ruoli globali
      dal claim `groups` ad ogni login. Vedi docs/guide/sso_sestante.md.
    """

    def is_auto_signup_allowed(self, request, sociallogin):
        return sociallogin.account.provider == PROVIDER_SESTANTE

    def is_open_for_signup(self, request, sociallogin) -> bool:
        return sociallogin.account.provider == PROVIDER_SESTANTE

    def populate_user(self, request, sociallogin, data):
        """Sestante (authentik) manda in `given_name` il nome intero e nessun `family_name`:
        allauth ne farebbe "Andrea Bruno" + cognome "Bruno". Il nome intero va tutto in
        `first_name`, senza indovinare il cognome (nomi doppi, "De Luca")."""
        user = super().populate_user(request, sociallogin, data)
        if sociallogin.account.provider == PROVIDER_SESTANTE:
            nome = (data.get("name") or data.get("first_name") or "").strip()
            user.first_name = nome[
                : getattr(User._meta.get_field("first_name"), "max_length", None)
            ]
            user.last_name = ""
        return user

    def pre_social_login(self, request, sociallogin):
        """Collega per email gli utenti esistenti; sincronizza ruoli globali per Sestante."""
        from apps.accounts.avatar import allinea_avatar, estrai_picture

        da_sestante = sociallogin.account.provider == PROVIDER_SESTANTE
        email = sociallogin.email_addresses[0].email if sociallogin.email_addresses else None
        if da_sestante:
            # Prima di ogni salvataggio dell'account: il data-URI non va in extra_data
            sociallogin.picture_sestante = estrai_picture(sociallogin.account.extra_data)
            if not sociallogin.account.extra_data.get("userinfo"):
                # Login con un token presentato dal browser: la SPA usa solo il redirect
                _rifiuta_login(request, "Accesso con Sestante non riuscito: riprova.")
            if not email:
                _rifiuta_login(
                    request,
                    "Il tuo account SSO AGESCI Campania non ha un indirizzo email: "
                    "chiedi alla Segreteria regionale di aggiungerlo.",
                )
            # Sestante verifica le email dei propri utenti: senza questo allauth
            # chiederebbe una nuova conferma via email ai nuovi utenti.
            for indirizzo in sociallogin.email_addresses:
                indirizzo.verified = True

        if da_sestante and sociallogin.is_existing and sociallogin.account.pk is None:
            _rifiuta_account_di_ragazzo(request, sociallogin.user)  # abbinato per email da allauth

        if (
            not da_sestante
            and not sociallogin.is_existing
            and not any(e.verified and e.email == email for e in sociallogin.email_addresses)
        ):
            # Chiunque può dichiarare l'email di un altro: senza la conferma del provider non si collega
            _rifiuta_login(
                request,
                "Questo servizio non conferma che l'indirizzo email sia tuo: "
                "entra con email e password o in un altro modo.",
            )

        if not sociallogin.is_existing and email:
            utenti = list(User.objects.filter(email__iexact=email)[:2])
            if len(utenti) > 1 and da_sestante:
                _rifiuta_login(
                    request,
                    f"Più account Plancia usano l'indirizzo {email}: "
                    "contatta la Segreteria regionale per unificarli.",
                )
            if da_sestante and len(utenti) == 1:
                _rifiuta_account_di_ragazzo(request, utenti[0])
            if len(utenti) == 1:
                from apps.accounts.services import azzera_accesso_non_verificato

                azzera_accesso_non_verificato(utenti[0])
                sociallogin.connect(request, utenti[0])

        if da_sestante and sociallogin.is_existing:
            groups = _sestante_groups(sociallogin.account.extra_data)
            _sync_ruoli_globali(sociallogin.user, groups)
            allinea_avatar(sociallogin.user, sociallogin.picture_sestante)

    def save_user(self, request, sociallogin, form=None):
        """Nuovi utenti da Sestante: ruoli globali dal claim groups e immagine del profilo."""
        from apps.accounts.avatar import allinea_avatar, estrai_picture

        if sociallogin.account.provider == PROVIDER_SESTANTE and not hasattr(
            sociallogin, "picture_sestante"
        ):
            sociallogin.picture_sestante = estrai_picture(sociallogin.account.extra_data)
        user = super().save_user(request, sociallogin, form=form)
        if sociallogin.account.provider == PROVIDER_SESTANTE:
            _sync_ruoli_globali(user, _sestante_groups(sociallogin.account.extra_data))
            allinea_avatar(user, sociallogin.picture_sestante)
        return user
