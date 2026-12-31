"""Fixture globali dei test."""

from unittest import mock

import pytest


def pytest_configure(config):
    """Hash delle password veloce, solo nei test: quello vero (PBKDF2) costa fino a mezzo secondo
    per utente creato sui processori senza istruzioni SHA."""
    from django.conf import settings

    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def _senza_rate_limit_api(request):
    """Il rate limit dell'API conta le richieste su Redis per IP, condiviso tra test ed esecuzioni:
    qui si disattiva. I test del rate limit lo riattivano con il marker `rate_limit`."""
    if request.node.get_closest_marker("rate_limit"):
        yield
        return
    with mock.patch("apps.siteconfig.middleware._rate_limit_check", return_value=(True, 0)):
        yield
