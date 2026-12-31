# apps/diaries/visibility.py
"""Visibilità dei diari, e del loro stato, condivisa tra API ed export."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db.models import Case, F, Q, QuerySet, Value, When

from apps.diaries.models import Diario, StatoDiario

if TYPE_CHECKING:
    from apps.accounts.models import User


def diari_visibili(user: User, edizione=None) -> QuerySet:
    """Restituisce il QuerySet dei diari visibili all'utente.

    - Admin/Segreteria/Incaricati EG/superuser: tutti i diari.
    - CSQ: solo il proprio diario (filtrato per csq=user.socio).
    - CRP: solo i diari del proprio reparto (filtrati per crp=user.socio).
    - PGV: solo i diari assegnati tramite AssegnazionePGV.
    - Qualunque altro ruolo: nessun diario.

    Se edizione è fornita, filtra ulteriormente per quell'edizione.
    """
    qs = Diario.objects.select_related(
        "edizione",
        "squadriglia__reparto__gruppo__zona",
        "csq",
        "crp",
        "anagrafica",
    )
    if edizione is not None:
        qs = qs.filter(edizione=edizione)

    if user.is_superuser or user.is_staff_plancia:
        return qs

    if user.ruolo == "csq" and user.socio:
        return qs.filter(csq=user.socio)

    if user.ruolo == "crp" and user.socio:
        return qs.filter(crp=user.socio)

    if user.ruolo == "pgv":
        from apps.evaluations.models import AssegnazionePGV

        assegnati = AssegnazionePGV.objects.filter(pgv=user).values_list(
            "valutazione__diario_id", flat=True
        )
        return qs.filter(pk__in=assegnati)

    return qs.none()


# Stati che dicono l'esito (o che ce n'è uno proposto): riservati fino alla pubblicazione
STATI_ESITO = (
    StatoDiario.IN_REVISIONE,
    StatoDiario.APPROVATO,
    StatoDiario.NON_APPROVATO,
    StatoDiario.MAGGIORI_INFO,
)
# Esito deciso: si può cambiare o pubblicare. Con una proposta `IN_REVISIONE` non lo è ancora
STATI_DECISI = (StatoDiario.APPROVATO, StatoDiario.NON_APPROVATO, StatoDiario.MAGGIORI_INFO)


def vede_esiti_riservati(user: User) -> bool:
    """Prima della pubblicazione l'esito lo vedono solo lo staff e la Pattuglia GV."""
    return bool(user.is_superuser or user.is_staff_plancia or user.ruolo == "pgv")


def stato_mostrato(user: User, diario: Diario) -> StatoDiario:
    """Lo stato da mostrare a `user`: «In valutazione» finché l'esito non è pubblicato.

    Ogni stato di un diario che esce verso un utente passa da qui (o da `con_stato_mostrato`).
    """
    if diario.stato in STATI_ESITO and not diario.pubblicato and not vede_esiti_riservati(user):
        return StatoDiario.IN_VALUTAZIONE
    return StatoDiario(diario.stato)


def con_stato_mostrato(qs: QuerySet, user: User) -> QuerySet:
    """`qs` con `stato_mostrato`, per filtrare e ordinare senza rivelare l'esito."""
    if vede_esiti_riservati(user):
        return qs.annotate(stato_mostrato=F("stato"))
    return qs.annotate(
        stato_mostrato=Case(
            When(
                Q(stato__in=STATI_ESITO, pubblicato_at__isnull=True),
                then=Value(StatoDiario.IN_VALUTAZIONE.value),
            ),
            default=F("stato"),
        )
    )
