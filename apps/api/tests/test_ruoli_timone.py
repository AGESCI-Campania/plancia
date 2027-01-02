"""`POST /api/integrazioni/v1/ruoli`: contratto INTEGRAZIONE-RUOLI.md, checklist § 8 (D-09)."""

from __future__ import annotations

import json
import logging
from datetime import timedelta

import pytest
from allauth.socialaccount.models import SocialAccount
from django.core import mail
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Nomina, Ruolo, User

URL = "/api/integrazioni/v1/ruoli"
TOKEN = "t" * 40

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _token(settings):
    settings.TIMONE_RUOLI_TOKEN = TOKEN


def _chiama(corpo, token: str | None = TOKEN, **extra):
    # Controlli CSRF attivi: l'endpoint deve funzionare senza cookie né token CSRF
    testo = corpo if isinstance(corpo, str) else json.dumps(corpo)
    if token is not None:
        extra["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    return Client(enforce_csrf_checks=True).post(
        URL, testo, content_type="application/json", **extra
    )


def _chiedi(email: str, uid: str = "uid-1") -> dict:
    r = _chiama({"persone": [{"uid": uid, "email": email}]})
    assert r.status_code == 200, r.content
    (voce,) = r.json()["persone"]
    assert voce["uid"] == uid
    return voce


def _non_trovata(uid: str = "uid-1") -> dict:
    return {
        "uid": uid,
        "esito": "non_trovata",
        "riconosciuta_per": None,
        "attiva": None,
        "ruoli": [],
    }


def _collega(u: User, uid: str, provider: str = "sestante") -> None:
    SocialAccount.objects.create(user=u, uid=uid, provider=provider)


def _utente(nome: str, email: str) -> User:
    return User.objects.create_user(username=nome, email=email)


class TestRiconoscimento:
    def test_per_uid_anche_con_email_diversa(self, utenti):
        _collega(utenti["incaricato_eg"], "uid-1")
        voce = _chiedi("altra@example.org")
        assert (voce["esito"], voce["riconosciuta_per"]) == ("trovata", "uid")
        assert [r["codice"] for r in voce["ruoli"]] == ["incaricato_eg"]

    def test_per_email_senza_maiuscole(self, utenti):
        voce = _chiedi("Incaricato_EG@Test.IT")
        assert (voce["esito"], voce["riconosciuta_per"]) == ("trovata", "email")

    def test_uid_di_un_altro_provider_non_vale(self, utenti):
        _collega(utenti["incaricato_eg"], "uid-1", provider="google")
        assert _chiedi("altra@example.org") == _non_trovata()

    def test_ambigua_se_l_account_ha_un_altro_uid(self, utenti):
        _collega(utenti["incaricato_eg"], "uid-vecchio")
        voce = _chiedi("incaricato_eg@test.it")
        assert voce == {**_non_trovata(), "esito": "ambigua"}

    def test_ambigua_se_ce_n_e_piu_d_uno(self, utenti):
        doppio = _utente("doppio", "x@test.it")
        User.objects.filter(pk=doppio.pk).update(email="PGV@test.it")
        Nomina.objects.create(utente=doppio, ruolo=Ruolo.PGV)
        assert _chiedi("pgv@test.it")["esito"] == "ambigua"

    def test_non_trovata(self, utenti):
        assert _chiedi("nessuno@example.org") == _non_trovata()

    def test_ordine_e_uid_ricevuti(self, utenti):
        persone = [
            {"uid": "c", "email": "crp@test.it"},
            {"uid": "a", "email": "nessuno@example.org"},
            {"uid": "b", "email": "pgv@test.it"},
        ]
        r = _chiama({"persone": persone}).json()
        assert [(p["uid"], p["esito"]) for p in r["persone"]] == [
            ("c", "trovata"),
            ("a", "non_trovata"),
            ("b", "trovata"),
        ]
        assert (r["versione"], r["piattaforma"]) == (1, "plancia")
        assert timezone.datetime.fromisoformat(r["generato_il"]).utcoffset() is not None


class TestRuoli:
    def test_disattivato(self, utenti):
        User.objects.filter(pk=utenti["pgv"].pk).update(is_active=False)
        voce = _chiedi("pgv@test.it")
        assert (voce["esito"], voce["attiva"], voce["ruoli"]) == ("trovata", False, [])

    @pytest.mark.parametrize("come", ["revocata", "scaduta"])
    def test_nomina_non_valida(self, utenti, come):
        ieri = timezone.localdate() - timedelta(days=1)
        cambio = {"attiva": False} if come == "revocata" else {"scadenza": ieri}
        Nomina.objects.filter(utente=utenti["pgv"]).update(**cambio)
        voce = _chiedi("pgv@test.it")
        assert (voce["esito"], voce["attiva"], voce["ruoli"]) == ("trovata", True, [])

    def test_scadenza_oggi_ancora_valida(self, utenti):
        oggi = timezone.localdate()
        Nomina.objects.filter(utente=utenti["pgv"]).update(scadenza=oggi)
        (ruolo,) = _chiedi("pgv@test.it")["ruoli"]
        assert ruolo == {
            "codice": "pgv",
            "etichetta": Ruolo.PGV.label,
            "origine": "locale",
            "ambito": None,
            "dal": oggi.isoformat(),
            "al": oggi.isoformat(),
        }

    def test_capo_reparto_con_ambito(self, utenti, edizione):
        Nomina.objects.filter(utente=utenti["crp"]).update(edizione=edizione)
        (ruolo,) = _chiedi("crp@test.it")["ruoli"]
        assert ruolo["ambito"] == f"Gruppo API, Edizione {edizione.anno}"

    def test_tutti_i_ruoli_validi_non_solo_quello_in_uso(self, utenti):
        u = utenti["crp"]
        Nomina.objects.create(utente=u, ruolo=Ruolo.SEGRETERIA, da_sso=True)
        User.objects.filter(pk=u.pk).update(ruoli_sso_letti_at=timezone.now())
        ruoli = _chiedi("crp@test.it")["ruoli"]
        assert [(r["codice"], r["origine"]) for r in ruoli] == [
            ("segreteria", "sestante"),
            ("crp", "locale"),
        ]
        assert ruoli[0]["dal"] is None


class TestEsclusi:
    @pytest.mark.parametrize("stato", ["valida", "revocata", "scaduta", "disattivato", "senza"])
    def test_ragazzo(self, utenti, stato):
        u = utenti["csq"]
        nomine = Nomina.objects.filter(utente=u)
        if stato == "revocata":
            nomine.update(attiva=False)
        elif stato == "scaduta":
            nomine.update(scadenza=timezone.localdate() - timedelta(days=1))
        elif stato == "disattivato":
            User.objects.filter(pk=u.pk).update(is_active=False)
        elif stato == "senza":
            nomine.delete()
        assert _chiedi("csq@test.it") == _non_trovata()

    def test_registrato_come_ragazzo_con_un_ruolo_da_adulto(self, utenti):
        Nomina.objects.create(utente=utenti["csq"], ruolo=Ruolo.PGV)
        assert _chiedi("csq@test.it") == _non_trovata()

    @pytest.mark.parametrize("attiva", [True, False])
    def test_solo_nomine_da_ragazzo_senza_socio(self, db, attiva):
        u = _utente("solo", "solo@test.it")
        Nomina.objects.create(utente=u, ruolo=Ruolo.CSQ, attiva=attiva)
        assert _chiedi("solo@test.it") == _non_trovata()

    def test_non_si_sa_se_sia_adulto(self, db):
        _utente("ignoto", "ignoto@test.it")
        assert _chiedi("ignoto@test.it") == _non_trovata()

    def test_adulto_per_una_nomina_passata(self, db):
        u = _utente("ex", "ex@test.it")
        Nomina.objects.create(utente=u, ruolo=Ruolo.PGV, attiva=False)
        assert _chiedi("ex@test.it")["esito"] == "trovata"

    def test_socio_capo_senza_nomine(self, utenti):
        Nomina.objects.filter(utente=utenti["crp"]).delete()
        voce = _chiedi("crp@test.it")
        assert (voce["esito"], voce["ruoli"]) == ("trovata", [])

    def test_superutente_anche_per_uid(self, utenti):
        u = utenti["admin"]
        User.objects.filter(pk=u.pk).update(is_superuser=True)
        assert _chiedi("admin@test.it") == _non_trovata()
        _collega(u, "uid-1")
        assert _chiedi("altra@example.org") == _non_trovata()

    def test_account_tecnico(self, db, settings):
        from guardian.conf import settings as guardian_settings

        nome = guardian_settings.ANONYMOUS_USER_NAME
        u = User.objects.filter(username=nome).first() or _utente(nome, "")
        User.objects.filter(pk=u.pk).update(email="anonimo@test.it")
        Nomina.objects.create(utente=u, ruolo=Ruolo.PGV)
        assert _chiedi("anonimo@test.it") == _non_trovata()

    def test_escluso_con_un_altro_uid_non_e_ambigua(self, utenti):
        _collega(utenti["csq"], "uid-vecchio")
        assert _chiedi("csq@test.it") == _non_trovata()

    def test_uno_dei_trovati_per_email_e_escluso(self, utenti):
        User.objects.filter(pk=utenti["csq"].pk).update(email="PGV@test.it")
        assert _chiedi("pgv@test.it") == _non_trovata()

    def test_escluso_per_uid_ferma_la_ricerca(self, utenti):
        """Con l'uid di un ragazzo e l'email di un adulto non si passa all'adulto."""
        _collega(utenti["csq"], "uid-1")
        assert _chiedi("pgv@test.it") == _non_trovata()

    def test_nessun_dato_in_piu(self, utenti):
        voce = _chiedi("crp@test.it")
        assert set(voce) == {"uid", "esito", "riconosciuta_per", "attiva", "ruoli"}
        campi = {"codice", "etichetta", "origine", "ambito", "dal", "al"}
        assert all(set(r) == campi for r in voce["ruoli"])
        assert "700004" not in json.dumps(voce)


class TestRichiesta:
    PERSONA = {"uid": "uid-1", "email": "segreta@example.org"}

    @pytest.mark.parametrize("token", [None, "", "sbagliato", TOKEN + "x", "tòken"])
    def test_token_assente_o_errato(self, db, token):
        r = _chiama({"persone": [self.PERSONA]}, token=token)
        assert r.status_code == 401
        assert r["WWW-Authenticate"] == "Bearer"

    def test_la_sessione_non_basta(self, client_di):
        r = client_di("admin").post(URL, {"persone": [self.PERSONA]}, "application/json")
        assert r.status_code == 401

    @pytest.mark.parametrize("configurato", ["", "troppo-corto"])
    def test_spento_senza_token(self, db, settings, configurato):
        settings.TIMONE_RUOLI_TOKEN = configurato
        settings.ADMINS = ["admin@example.org"]
        assert _chiama({"persone": [self.PERSONA]}, token=configurato).status_code == 404
        assert mail.outbox == []

    @pytest.mark.parametrize(
        "corpo",
        [
            "non json",
            "[]",
            {},
            {"persone": []},
            {"persone": [{"uid": "uid-1"}]},
            {"persone": [{"email": "segreta@example.org"}]},
            {"persone": [{"uid": "", "email": "segreta@example.org"}]},
            {"persone": [{"uid": "a\x00", "email": "segreta@example.org"}]},
            {"persone": [PERSONA, PERSONA]},
            {"persone": [{"uid": str(i), "email": "segreta@example.org"} for i in range(101)]},
        ],
    )
    def test_non_valida(self, db, corpo):
        r = _chiama(corpo)
        assert r.status_code == 422
        assert "segreta" not in r.content.decode()

    def test_solo_post(self, db):
        assert Client().get(URL).status_code == 405

    def test_manutenzione(self, db):
        from apps.siteconfig.models import Impostazioni

        imp = Impostazioni.get()
        imp.manutenzione = True
        imp.save()
        try:
            r = _chiama({"persone": [self.PERSONA]})
            assert r.status_code == 503
            assert r.json()["maintenance"] is True
        finally:  # le impostazioni restano in cache oltre il test
            imp.manutenzione = False
            imp.save()

    def test_nei_log_quante_persone_mai_chi(self, utenti, caplog):
        with caplog.at_level(logging.INFO):
            _chiedi("crp@test.it", uid="uid-riservato")
        assert "1 persone chieste" in caplog.text
        assert "crp@test.it" not in caplog.text
        assert "uid-riservato" not in caplog.text

    def test_query_costanti_e_cento_persone(self, utenti, django_assert_num_queries):
        from apps.accounts.ruoli_timone import PersonaChiesta, ruoli_di

        for i in range(99):
            u = _utente(f"u{i}", f"u{i}@test.it")
            Nomina.objects.create(utente=u, ruolo=Ruolo.PGV)
        cento = [PersonaChiesta(str(i), f"u{i}@test.it") for i in range(99)]
        cento.append(PersonaChiesta("99", "crp@test.it"))
        for persone in (cento[-1:], cento):
            with django_assert_num_queries(4):
                voci = ruoli_di(persone)
            assert {v["esito"] for v in voci} == {"trovata"}
        r = _chiama({"persone": [{"uid": p.uid, "email": p.email} for p in cento]})
        assert len(r.json()["persone"]) == 100


@pytest.mark.rate_limit
class TestLimite:
    @pytest.fixture(autouse=True)
    def _contatori_puliti(self, monkeypatch):
        """Contatori in memoria: quelli di Redis restano tra un'esecuzione e l'altra."""
        conta: dict[str, int] = {}

        def finto(chiave, massimo, _secondi):
            conta[chiave] = conta.get(chiave, 0) + 1
            return conta[chiave] <= massimo, 7

        monkeypatch.setattr("apps.siteconfig.middleware._rate_limit_check", finto)

    def test_token_errati_non_bloccano_timone(self, db):
        corpo = {"persone": [{"uid": "a", "email": "nessuno@example.org"}]}
        codici = [_chiama(corpo, token="sbagliato").status_code for _ in range(31)]
        assert codici == [401] * 30 + [429]
        codici = [_chiama(corpo).status_code for _ in range(61)]
        assert codici == [200] * 60 + [429]
        assert _chiama(corpo)["Retry-After"] == "7"
