"""L'unico accesso all'API è il cookie di sessione (SPA): niente token né client *app*."""

import pytest
from django.conf import settings
from django.test import Client, RequestFactory

from apps.siteconfig.middleware import _chiave_client

pytestmark = pytest.mark.django_db


def test_cookie_di_sessione_autentica(client_di, utenti):
    r = client_di("crp").get("/api/v1/me")
    assert r.status_code == 200
    assert r.json()["id"] == utenti["crp"].pk


def test_session_token_di_una_sessione_valida_non_autentica(client_di):
    chiave = client_di("crp").session.session_key
    assert chiave

    r = Client().get("/api/v1/me", HTTP_X_SESSION_TOKEN=chiave)
    assert r.status_code == 401

    # La stessa sessione è valida: nel cookie autentica.
    c = Client()
    c.cookies[settings.SESSION_COOKIE_NAME] = chiave
    assert c.get("/api/v1/me").status_code == 200


def test_session_token_non_conta_per_il_rate_limit():
    """Un header inventato a ogni richiesta non deve scavalcare il limite per IP."""
    r = RequestFactory().get("/api/v1/me", REMOTE_ADDR="10.0.0.1", HTTP_X_SESSION_TOKEN="inventato")
    assert _chiave_client(r) == "ip:10.0.0.1"


def test_client_app_di_allauth_non_esiste(client):
    assert client.get("/_allauth/app/v1/config").status_code == 404
    assert client.get("/_allauth/browser/v1/config").status_code == 200


def test_app_status_non_esiste(client):
    assert client.get("/api/v1/app-status").status_code == 404
