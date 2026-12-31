# apps/accounts/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Ruolo(models.TextChoices):
    ADMIN = "admin", "Admin"
    SEGRETERIA = "segreteria", "Segreteria regionale"
    INCARICATO_EG = "incaricato_eg", "Incaricato EG (IABR EG)"
    PGV = "pgv", "Membro Pattuglia Guidoncini Verdi"
    CRP = "crp", "Capo Reparto"
    CSQ = "csq", "Capo Squadriglia"


def _percorso_avatar(instance, filename: str) -> str:
    """File con nome casuale: l'URL pubblico non esiste (si serve dall'API), ma il nome non
    deve dire di chi è."""
    import uuid
    from pathlib import Path

    return f"avatar/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class User(AbstractUser):
    """Utente custom. AUTH_USER_MODEL non è modificabile dopo la prima migrazione.

    Il campo `socio` collega l'account all'anagrafica (1:1); null=True perché
    gli Admin possono non avere un Socio associato. Vedi docs sez. 2.

    `ruolo` = ruolo attivo corrente (quello con cui l'utente sta operando adesso).
    L'insieme completo dei ruoli assegnati si legge da `Nomina` (vedi `ruoli_attivi`).
    """

    email = models.EmailField("indirizzo email", unique=True)
    ruolo = models.CharField(max_length=20, choices=Ruolo.choices, default=Ruolo.CSQ)
    mfa_obbligatoria = models.BooleanField(default=False)
    socio = models.OneToOneField(
        "org.Socio",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="utente",
        verbose_name="socio collegato",
    )
    # Immagine del profilo: oggi arriva solo da Sestante (scope `avatar`, `apps.accounts.avatar`).
    # Servita da `/api/v1/…/avatar`, mai da /media/ (ci sono minorenni).
    avatar = models.FileField("immagine del profilo", upload_to=_percorso_avatar, blank=True)
    avatar_sha256 = models.CharField(max_length=64, blank=True)
    avatar_da_sso = models.BooleanField("immagine arrivata da Sestante", default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self) -> str:
        return self.email or self.username

    @property
    def nome_completo(self) -> str:
        if self.socio:
            return f"{self.socio.cognome} {self.socio.nome}"
        # Stesso ordine dei soci (Cognome Nome) in tutta l'interfaccia.
        return f"{self.last_name} {self.first_name}".strip() or self.email

    def ha_ruolo(self, *ruoli: str) -> bool:
        return self.ruolo in ruoli

    @property
    def is_staff_plancia(self) -> bool:
        """Admin, Segreteria e Incaricati EG: gestiscono la piattaforma."""
        return self.ruolo in (Ruolo.ADMIN, Ruolo.SEGRETERIA, Ruolo.INCARICATO_EG)

    @property
    def ruoli_attivi(self) -> list[str]:
        """Chiavi di tutti i ruoli attivi e non scaduti (da Nomina)."""
        oggi = timezone.now().date()
        return list(
            self.nomine.filter(attiva=True)
            .filter(Q(scadenza__isnull=True) | Q(scadenza__gte=oggi))
            .values_list("ruolo", flat=True)
            .distinct()
        )

    @property
    def ruoli_attivi_choices(self) -> list[tuple[str, str]]:
        """Lista (chiave, etichetta) dei ruoli attivi non scaduti, per i template."""
        return [(r, Ruolo(r).label) for r in self.ruoli_attivi]


class Nomina(models.Model):
    """Assegnazione di un ruolo a un utente.

    È sia un record di audit sia la fonte di verità per i ruoli multipli.
    `attiva=False` equivale a revoca senza cancellazione (per l'audit trail).
    `scadenza` è opzionale e si usa per PGV, IABR e Segreteria.
    Vedi docs sez. 2.
    """

    socio = models.ForeignKey(
        "org.Socio", on_delete=models.CASCADE, related_name="nomine", null=True, blank=True
    )
    utente = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="nomine", null=True, blank=True
    )
    ruolo = models.CharField(max_length=20, choices=Ruolo.choices)
    nominato_da = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, related_name="nomine_effettuate"
    )
    edizione = models.ForeignKey(
        "editions.Edizione",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="nomine",
        help_text="Valorizzato solo per i ruoli contestuali CRP/CSQ.",
    )
    attiva = models.BooleanField(
        default=True,
        help_text="False se revocata. Il record rimane per l'audit trail.",
    )
    scadenza = models.DateField(
        null=True,
        blank=True,
        help_text="Scadenza opzionale (PGV, IABR, Segreteria). Null = nessuna scadenza.",
    )
    da_sso = models.BooleanField(
        default=False,
        help_text="Ruolo globale derivato dal claim groups di Sestante: "
        "creato e revocato solo dal login SSO.",
    )
    creato_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.ruolo} → {self.socio or self.utente}"


class EsitoLogin(models.TextChoices):
    OK = "login", "Login riuscito"
    LOGOUT = "logout", "Logout"
    FALLITO = "fallito", "Tentativo fallito"


class LoginEvent(models.Model):
    """Audit delle sessioni di accesso (docs sez. 12).

    Alimentato dai signal di django-allauth in apps/accounts/apps.py.
    """

    utente = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="login_events",
        null=True,
        blank=True,
    )
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    provider = models.CharField(
        max_length=50, blank=True, help_text="vuoto=email; google/microsoft/apple"
    )
    esito = models.CharField(max_length=10, choices=EsitoLogin.choices)
    creato_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creato_at"]
        verbose_name = "evento di login"
        verbose_name_plural = "eventi di login"

    def __str__(self) -> str:
        return f"{self.esito} {self.utente} {self.creato_at:%Y-%m-%d %H:%M}"
