from django.conf import settings
from django.db import migrations, models
from django.db.models import Max


def data_iniziale(apps, schema_editor):
    """Chi ha già un ruolo da Sestante parte dall'ultimo accesso registrato da allauth; se manca, da
    quando il ruolo è arrivato."""
    User = apps.get_model("accounts", "User")
    Nomina = apps.get_model("accounts", "Nomina")
    SocialAccount = apps.get_model("socialaccount", "SocialAccount")
    for pk, creata in (
        Nomina.objects.filter(da_sso=True, utente__isnull=False)
        .values_list("utente")
        .annotate(Max("creato_at"))
    ):
        User.objects.filter(pk=pk).update(ruoli_sso_letti_at=creata)
    for user_id, accesso in SocialAccount.objects.filter(provider="sestante").values_list(
        "user_id", "last_login"
    ):
        User.objects.filter(pk=user_id).update(ruoli_sso_letti_at=accesso)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_tecnico"),
        ("socialaccount", "__first__"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="ruoli_sso_letti_at",
            field=models.DateTimeField(
                blank=True,
                editable=False,
                null=True,
                verbose_name="ultima lettura dei gruppi di Sestante",
            ),
        ),
        migrations.RunPython(data_iniziale, migrations.RunPython.noop),
    ]
