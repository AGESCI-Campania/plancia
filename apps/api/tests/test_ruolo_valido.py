"""Il ruolo in uso vale solo con una nomina valida, controllata a ogni richiesta."""

from datetime import timedelta

import pytest
from django.core import mail
from django.test import Client
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import NESSUN_RUOLO, Nomina, Ruolo, User
from apps.api.tests.conftest import _attiva_totp, json_body

pytestmark = pytest.mark.django_db


def _revoca(utenti, u):
    services.revoca_nomina(utenti["admin"], Nomina.objects.get(utente=u, ruolo=u.ruolo))


def _fai_scadere(utenti, u):
    Nomina.objects.filter(utente=u, ruolo=u.ruolo).update(
        scadenza=timezone.localdate() - timedelta(days=1)
    )


def _admin_senza_superuser(**campi) -> User:
    u = User.objects.create_user(
        username="adm", email="adm@test.it", password="x", ruolo=Ruolo.ADMIN, **campi
    )
    Nomina.objects.create(utente=u, ruolo=Ruolo.ADMIN)
    _attiva_totp(u)
    return u


@pytest.mark.parametrize("perdi", [_revoca, _fai_scadere])
@pytest.mark.parametrize("ruolo", ["segreteria", "incaricato_eg", "pgv", "crp", "csq"])
class TestUltimoRuoloPerso:
    def test_sessione_aperta_e_nuovo_accesso(self, utenti, client_di, diario, ruolo, perdi):
        from apps.evaluations.models import AssegnazionePGV, Valutazione

        u = utenti[ruolo]
        if ruolo == "pgv":
            AssegnazionePGV.objects.create(
                valutazione=Valutazione.objects.create(diario=diario), pgv=u
            )
        aperta = client_di(ruolo)
        url = f"/api/v1/diari/{diario.pk}"
        assert aperta.get(url).status_code == 200
        perdi(utenti, u)
        for c in (aperta, client_di(ruolo)):
            assert c.get(url).status_code == 403
            assert c.get("/api/v1/utenti").status_code == 403
            assert c.get("/api/v1/diari").json()["items"] == []
            me = c.get("/api/v1/me").json()
            assert me["ruolo"] == {"chiave": "", "etichetta": "Nessun ruolo"}
            assert not me["menu"]["puo_vedere_diari"]
        u.refresh_from_db()
        assert u.ruolo == NESSUN_RUOLO


class TestRuoliValidi:
    def test_ultimo_giorno_ancora_valido(self, utenti, client_di):
        Nomina.objects.filter(utente=utenti["incaricato_eg"]).update(scadenza=timezone.localdate())
        assert client_di("incaricato_eg").get("/api/v1/utenti").status_code == 200

    def test_scade_a_mezzanotte_italiana(self, utenti):
        """Alle 00:30 in Italia per UTC è ancora ieri: il ruolo deve essere già caduto."""
        from datetime import date, datetime
        from unittest import mock
        from zoneinfo import ZoneInfo

        u = utenti["incaricato_eg"]
        Nomina.objects.filter(utente=u).update(scadenza=date(2027, 6, 30))
        for ora, atteso in (
            (datetime(2027, 6, 30, 23, 30, tzinfo=ZoneInfo("Europe/Rome")), "incaricato_eg"),
            (datetime(2027, 7, 1, 0, 30, tzinfo=ZoneInfo("Europe/Rome")), NESSUN_RUOLO),
        ):
            with mock.patch(
                "django.utils.timezone.now", return_value=ora.astimezone(ZoneInfo("UTC"))
            ):
                assert u.ruolo_valido == atteso

    def test_scade_quello_in_uso_resta_l_altro(self, utenti, client_di):
        u = utenti["incaricato_eg"]
        _fai_scadere(utenti, u)
        Nomina.objects.create(utente=u, socio=u.socio, ruolo=Ruolo.CRP)
        c = client_di("incaricato_eg")
        assert c.get("/api/v1/utenti").status_code == 403
        assert c.get("/api/v1/me").json()["ruolo"]["chiave"] == Ruolo.CRP

    def test_cambio_di_ruolo(self, utenti, client_di):
        """Il ruolo scelto, anche se di rango più basso, non viene cambiato dall'allineamento."""
        u = utenti["incaricato_eg"]
        Nomina.objects.create(utente=u, socio=u.socio, ruolo=Ruolo.CRP)
        c = client_di("incaricato_eg")
        assert c.post("/api/v1/me/ruolo", **json_body({"ruolo": "crp"})).status_code == 200
        assert c.get("/api/v1/me").json()["ruolo"]["chiave"] == "crp"
        _fai_scadere(utenti, u)
        r = c.post("/api/v1/me/ruolo", **json_body({"ruolo": "incaricato_eg"}))
        assert r.status_code == 422

    def test_superutente_senza_nomina(self, utenti, client_di):
        Nomina.objects.filter(utente=utenti["admin"]).delete()
        c = client_di("admin")
        assert c.get("/api/v1/utenti").status_code == 200
        assert c.get("/api/v1/me").json()["ruolo"]["chiave"] == Ruolo.ADMIN

    def test_nuova_nomina_rida_il_ruolo(self, utenti, client_di):
        from apps.accounts.roles import nomina

        u = utenti["pgv"]
        _revoca(utenti, u)
        u.refresh_from_db()
        nomina(utenti["admin"], u, Ruolo.PGV)
        assert client_di("pgv").get("/api/v1/me").json()["ruolo"]["chiave"] == Ruolo.PGV


class TestFuoriDallApi:
    def test_admin_django_e_proxy(self, utenti, client):
        u = _admin_senza_superuser(is_staff=True)
        client.force_login(u)
        assert client.get("/admin/").status_code == 200
        _revoca(utenti, u)
        assert (
            client.get("/admin/login/?next=/admin/").status_code == 403
        )  # niente giro di redirect
        assert client.get("/celery/").status_code == 403
        assert client.get("/mailadmin/").status_code == 403

    def test_manutenzione(self, utenti, client):
        from apps.siteconfig.models import Impostazioni

        u = _admin_senza_superuser()
        client.force_login(u)
        imp = Impostazioni.get()
        imp.manutenzione = True
        imp.save()
        try:
            assert client.get("/api/v1/me").status_code == 200
            _revoca(utenti, u)
            assert client.get("/api/v1/me").status_code == 503
        finally:  # le impostazioni restano in cache oltre il test
            imp.manutenzione = False
            imp.save()

    def test_export_rimasto_in_coda(self, utenti, diario):
        from apps.exports.tasks import task_export_diari

        u = utenti["incaricato_eg"]
        _fai_scadere(utenti, u)
        assert task_export_diari(diario.edizione_id, u.pk, "csv")["ok"] is False
        assert mail.outbox == []

    def test_avvisi_tecnici_solo_agli_admin_di_adesso(self, utenti):
        u = _admin_senza_superuser()
        assert set(services.email_amministratori()) == {"admin@test.it", "adm@test.it"}
        _fai_scadere(utenti, u)
        assert services.email_amministratori() == ["admin@test.it"]


class TestImpersonazione:
    def test_finisce_se_l_operatore_perde_il_ruolo(self, utenti, client_di):
        c = client_di("segreteria")
        r = c.post(f"/api/v1/utenti/{utenti['incaricato_eg'].pk}/impersona")
        assert r.status_code == 200
        assert c.get("/api/v1/utenti").status_code == 200
        _revoca(utenti, utenti["segreteria"])
        assert c.get("/api/v1/utenti").status_code == 401

    def test_superutente_senza_nomina_continua(self, utenti, client_di):
        Nomina.objects.filter(utente=utenti["admin"]).delete()
        c = client_di("admin")
        assert c.post(f"/api/v1/utenti/{utenti['crp'].pk}/impersona").status_code == 200
        assert c.get("/api/v1/me").json()["ruolo"]["chiave"] == Ruolo.CRP


def test_invito_rinnova_una_nomina_scaduta(utenti, diario):
    from apps.notifications.models import Invito
    from apps.notifications.service import completa_attivazione_invito

    u = utenti["crp"]
    _fai_scadere(utenti, u)
    u.allinea_ruolo()
    invito = Invito.objects.create(utente=u, diario=diario, ruolo_target=Ruolo.CRP)
    assert completa_attivazione_invito(invito).ruoli_attivi == [Ruolo.CRP]
    c = Client()
    c.force_login(u)
    assert c.get(f"/api/v1/diari/{diario.pk}").status_code == 200
