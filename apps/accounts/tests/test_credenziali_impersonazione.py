"""Durante l'impersonazione le credenziali dell'utente impersonato non si toccano."""

import pytest
from django.test import Client

from apps.accounts.models import Nomina, Ruolo, User

pytestmark = pytest.mark.django_db

BASE = "/_allauth/browser/v1"


@pytest.fixture
def capo(db):
    """Capo Reparto entrato dall'invito: senza password, il caso più esposto."""
    u = User.objects.create_user(username="capo", email="capo@example.org", ruolo=Ruolo.CRP)
    u.set_unusable_password()
    u.save()
    Nomina.objects.create(utente=u, ruolo=Ruolo.CRP)
    return u


@pytest.fixture
def client_impersonato(capo):
    admin = User.objects.create_user(
        username="admin", email="admin@example.org", password="Pass123!", ruolo=Ruolo.ADMIN
    )
    Nomina.objects.create(utente=admin, ruolo=Ruolo.ADMIN)
    # L'operatore vero ha la MFA: senza, l'API lo fermerebbe prima di impersonare
    from allauth.mfa.models import Authenticator

    Authenticator.objects.create(user=admin, type=Authenticator.Type.TOTP, data={"secret": "x"})
    c = Client()
    c.force_login(admin, backend="django.contrib.auth.backends.ModelBackend")
    r = c.post(f"/api/v1/utenti/{capo.pk}/impersona")
    assert r.status_code == 200, r.content
    return c


@pytest.mark.parametrize(
    ("metodo", "percorso"),
    [
        ("post", "/account/password/change"),
        ("post", "/account/email"),
        ("delete", "/account/email"),
        ("get", "/account/authenticators/totp"),
        ("post", "/account/authenticators/totp"),
        ("delete", "/account/authenticators/totp"),
        ("get", "/account/authenticators/recovery-codes"),
        ("post", "/account/authenticators/webauthn"),
        ("delete", "/account/providers"),
        ("post", "/auth/provider/redirect"),
        ("delete", "/auth/sessions"),
    ],
)
def test_credenziali_bloccate(client_impersonato, metodo, percorso):
    r = getattr(client_impersonato, metodo)(
        BASE + percorso, data={}, content_type="application/json"
    )
    assert r.status_code == 403
    assert "impersonazione" in r.json()["detail"]


def test_password_non_impostata(client_impersonato, capo):
    client_impersonato.post(
        f"{BASE}/account/password/change",
        data={"new_password": "Nuova-Password-2026!"},
        content_type="application/json",
    )
    capo.refresh_from_db()
    assert not capo.has_usable_password()


def test_letture_e_uscita_consentite(client_impersonato):
    assert client_impersonato.get(f"{BASE}/auth/session").status_code == 200
    assert client_impersonato.get(f"{BASE}/account/authenticators").status_code == 200
    r = client_impersonato.delete(f"{BASE}/auth/session", content_type="application/json")
    assert r.status_code == 401  # allauth: sessione chiusa


def test_dopo_l_impersonazione_si_torna_liberi(client_impersonato):
    assert client_impersonato.post("/api/v1/me/impersonazione/termina").status_code == 200
    r = client_impersonato.post(
        f"{BASE}/account/password/change", data={}, content_type="application/json"
    )
    assert r.status_code != 403


def test_chi_non_e_impersonato_imposta_la_password(capo):
    c = Client()
    c.force_login(capo, backend="django.contrib.auth.backends.ModelBackend")
    r = c.post(
        f"{BASE}/account/password/change",
        data={"new_password": "Nuova-Password-2026!"},
        content_type="application/json",
    )
    assert r.status_code == 200, r.content
