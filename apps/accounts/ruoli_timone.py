"""Ruoli locali comunicati a Timone (contratto `INTEGRAZIONE-RUOLI.md`, decisione D-09).

Solo persone riconosciute come adulte e solo ruoli validi adesso. Nel dubbio la persona è
`non_trovata`: qui passano richieste su chiunque, e in Plancia ci sono minorenni.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from django.db.models import BooleanField, ExpressionWrapper, Q
from django.db.models.functions import Lower
from django.utils import timezone
from guardian.conf import settings as guardian_settings

from apps.accounts.adapters import PROVIDER_SESTANTE
from apps.accounts.models import Nomina, Ruolo, User, nomina_valida
from apps.accounts.roles import ROLE_RANK


@dataclass(frozen=True)
class PersonaChiesta:
    uid: str
    email: str


def _escluso(u: User, nomine: list[Nomina]) -> bool:
    """§ 5 del contratto: superutenti, account tecnici, ragazzi e chi non si sa se sia adulto."""
    from apps.org.models import Categoria

    if u.is_superuser or u.username == guardian_settings.ANONYMOUS_USER_NAME:
        return True
    if u.socio is not None and u.socio.categoria == Categoria.RAGAZZO:
        return True
    if nomine:
        # Anche revocate o scadute: con sole nomine da Capo Squadriglia è un ragazzo
        return all(n.ruolo == Ruolo.CSQ for n in nomine)
    # Il gruppo `tecnici` di Sestante è di soli adulti (D-11)
    return u.socio is None and not u.tecnico


def _ambito(u: User, n: Nomina) -> str | None:
    if n.ruolo != Ruolo.CRP:
        return None
    parti = [u.socio.gruppo.nome] if u.socio is not None else []
    if n.edizione is not None:
        parti.append(str(n.edizione))
    return ", ".join(parti) or None


def _ruoli(u: User, nomine: list[Nomina]) -> list[dict[str, Any]]:
    valide = [n for n in nomine if n.valida and n.ruolo != Ruolo.CSQ]  # type: ignore[attr-defined]
    ruoli = [
        {
            "codice": n.ruolo,
            "etichetta": n.get_ruolo_display(),
            "origine": "sestante" if n.da_sso else "locale",
            "ambito": _ambito(u, n),
            # Per i ruoli da Sestante sappiamo solo quando li abbiamo visti, non da quando valgono
            "dal": None if n.da_sso else timezone.localdate(n.creato_at).isoformat(),
            "al": n.scadenza.isoformat() if n.scadenza else None,
        }
        for n in sorted(valide, key=lambda n: (-ROLE_RANK.get(n.ruolo, 0), n.pk))
    ]
    if u.tecnico_valido:
        ruoli.append(
            {
                "codice": "TECNICO",
                "etichetta": "Tecnico",
                "origine": "sestante",
                "ambito": None,
                "dal": None,
                "al": None,
            }
        )
    return ruoli


def ruoli_di(persone: Iterable[PersonaChiesta]) -> list[dict[str, Any]]:
    """Una voce per persona, nello stesso ordine. Le query non dipendono da quante sono."""
    from allauth.socialaccount.models import SocialAccount

    persone = list(persone)
    account_sestante = SocialAccount.objects.filter(provider=PROVIDER_SESTANTE)
    utente_di_uid = dict(
        account_sestante.filter(uid__in=[p.uid for p in persone]).values_list("uid", "user_id")
    )
    utenti = {
        u.pk: u
        for u in User.objects.annotate(email_minuscola=Lower("email"))
        .filter(
            Q(pk__in=utente_di_uid.values())
            | Q(email_minuscola__in={p.email.lower() for p in persone})
        )
        .select_related("socio__gruppo")
    }
    per_email: dict[str, list[User]] = defaultdict(list)
    for u in utenti.values():
        per_email[u.email_minuscola].append(u)  # type: ignore[attr-defined]
    con_sestante = set(
        account_sestante.filter(user_id__in=utenti).values_list("user_id", flat=True)
    )
    nomine: dict[int, list[Nomina]] = defaultdict(list)
    for n in (
        Nomina.objects.filter(utente_id__in=utenti)
        .annotate(valida=ExpressionWrapper(nomina_valida(), output_field=BooleanField()))
        .select_related("edizione")
    ):
        nomine[n.utente_id].append(n)  # type: ignore[index]

    def voce(p: PersonaChiesta) -> dict[str, Any]:
        base: dict[str, Any] = {"uid": p.uid, "riconosciuta_per": None, "attiva": None, "ruoli": []}
        per_uid = utente_di_uid.get(p.uid)
        trovati = [utenti[per_uid]] if per_uid else per_email.get(p.email.lower(), [])
        # Le esclusioni vengono prima di tutto, anche di «ambigua»
        if not trovati or any(_escluso(u, nomine[u.pk]) for u in trovati):
            return {**base, "esito": "non_trovata"}
        # Trovato per email ma già collegato a Sestante: ha un altro uid
        if not per_uid and (len(trovati) > 1 or trovati[0].pk in con_sestante):
            return {**base, "esito": "ambigua"}
        u = trovati[0]
        return {
            "uid": p.uid,
            "esito": "trovata",
            "riconosciuta_per": "uid" if per_uid else "email",
            "attiva": u.is_active,
            "ruoli": _ruoli(u, nomine[u.pk]) if u.is_active else [],
        }

    return [voce(p) for p in persone]
