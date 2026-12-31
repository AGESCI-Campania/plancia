# config/settings/test.py
"""Test (pytest): stesso PostgreSQL dello sviluppo, nessun servizio esterno.

Parte da base.py come la produzione, senza le scorciatoie di dev.py (codice MFA fisso, verifica
email spenta, CORS aperto): un test non deve passare grazie a un'impostazione di sviluppo."""

from .base import *  # noqa: F401,F403
from .base import STORAGES

DEBUG = False
SKIP_MFA_ENFORCEMENT = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

# Hash veloce: quello vero (PBKDF2) costa fino a mezzo secondo per utente creato sui
# processori senza istruzioni SHA.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

_LOCMEM = {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}
MAILERS = {"default": _LOCMEM, "standard": _LOCMEM, "massivo": _LOCMEM}

# I task girano nel processo del test, senza worker
CELERY_TASK_ALWAYS_EAGER = True

# Un test con molti accessi non deve bloccare l'IP dei successivi
AXES_ENABLED = False

# Senza il manifest generato da collectstatic
STORAGES = {
    **STORAGES,
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
