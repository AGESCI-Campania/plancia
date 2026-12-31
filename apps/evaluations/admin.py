# apps/evaluations/admin.py
from django.contrib import admin

from apps.evaluations.models import AssegnazionePGV, Valutazione


class AssegnazionePGVInline(admin.TabularInline):
    model = AssegnazionePGV
    extra = 0
    fields = ("pgv", "assegnato_da", "creata_at")
    readonly_fields = ("creata_at",)
    autocomplete_fields = ["pgv", "assegnato_da"]
    fk_name = "valutazione"


@admin.register(Valutazione)
class ValutazioneAdmin(admin.ModelAdmin):
    """Sola lettura: esito e stato si cambiano dalla SPA (`actions.py`), con lo storico."""

    list_display = (
        "diario",
        "esito",
        "stato",
        "valutatore",
        "confermata_da",
        "pubblicata",
        "creata_at",
    )
    list_filter = ("esito", "stato", "diario__edizione")
    search_fields = ("diario__squadriglia__nome", "valutatore__email")
    readonly_fields = (
        "diario",
        "esito",
        "stato",
        "valutatore",
        "proposta_esito",
        "confermata_da",
        "note",
        "creata_at",
        "aggiornata_at",
    )
    fieldsets = (
        (None, {"fields": ("diario", "esito", "stato")}),
        ("Valutatori", {"fields": ("valutatore", "proposta_esito", "confermata_da")}),
        ("Note", {"fields": ("note",)}),
        ("Timestamp", {"fields": ("creata_at", "aggiornata_at"), "classes": ("collapse",)}),
    )
    inlines = [AssegnazionePGVInline]

    def has_add_permission(self, request):
        return False

    @admin.display(description="pubblicata", boolean=True)
    def pubblicata(self, obj):
        return obj.pubblicata


@admin.register(AssegnazionePGV)
class AssegnazionePGVAdmin(admin.ModelAdmin):
    list_display = ("valutazione", "pgv", "assegnato_da", "creata_at")
    list_filter = ("valutazione__diario__edizione",)
    search_fields = ("valutazione__diario__squadriglia__nome", "pgv__email")
    autocomplete_fields = ["pgv", "assegnato_da"]
    raw_id_fields = ["valutazione"]
