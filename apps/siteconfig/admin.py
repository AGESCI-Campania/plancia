# apps/siteconfig/admin.py
"""Admin per Impostazioni singleton e template email/PDF."""

from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse

from apps.siteconfig.models import Impostazioni


@admin.register(Impostazioni)
class ImpostazioniAdmin(admin.ModelAdmin):
    """Singleton: add è disabilitato, change punta sempre a pk=1."""

    fieldsets = [
        ("Identità piattaforma", {"fields": ["titolo", "sottotitolo"]}),
        (
            "Email (SMTP)",
            {
                "fields": [
                    "email_mode",
                    "from_name",
                    "from_email",
                    "smtp_host",
                    "smtp_port",
                    "smtp_user",
                    "smtp_password",
                    "smtp_use_tls",
                ],
                "classes": ["collapse"],
            },
        ),
        (
            "API — rate limiting",
            {
                "fields": [
                    "api_ratelimit_abilitato",
                    "api_ratelimit_per_minuto",
                    "api_ratelimit_per_ora",
                ],
                "classes": ["collapse"],
            },
        ),
        (
            "App version control",
            {
                "fields": [
                    "app_versione_minima",
                    "app_versione_deprecata",
                    "app_messaggio_aggiornamento",
                    "app_funzioni_limitate",
                ],
                "classes": ["collapse"],
            },
        ),
        ("Stato piattaforma", {"fields": ["manutenzione", "debug_toolbar", "debug_diagnostico"]}),
    ]
    readonly_fields = ["aggiornato_at"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return HttpResponseRedirect(reverse("admin:siteconfig_impostazioni_change", args=[1]))
