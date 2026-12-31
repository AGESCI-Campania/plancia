"""Le cose da fare mostrate in testa alla Home degli adulti, diverse per ruolo.

Solo indicazioni ricavate dai dati già visibili all'utente (`diari_visibili`): ogni azione
ricontrolla permessi e stato. Il Capo Squadriglia non ne ha: la sua Home legge il diario.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from django.utils import timezone

from apps.accounts.models import Ruolo
from apps.diaries.completezza import COMPLETO, passi_squadriglia
from apps.diaries.models import Diario, StatoDiario
from apps.diaries.permessi import STATI_COMPILAZIONE
from apps.diaries.visibility import diari_visibili

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.editions.models import Edizione

#: Giorni senza salvataggi dopo cui un diario in compilazione si segnala al Capo Reparto
GIORNI_FERMO = 10


@dataclass
class VoceDiario:
    diario: Diario
    giorni_fermo: int | None = None
    passi_completi: int | None = None


@dataclass
class DaFare:
    tipo: str
    conteggio: int
    diari: list[VoceDiario] = field(default_factory=list)


def _voci(tipo: str, diari: list[Diario]) -> list[DaFare]:
    return [DaFare(tipo, len(diari), [VoceDiario(d) for d in diari])] if diari else []


def _ultimo_salvataggio(diario: Diario) -> datetime:
    date = [diario.aggiornato_at]
    date += [
        m.aggiornato_at
        for nome in ("anagrafica", "presentazione", "missione")
        if (m := getattr(diario, nome, None))
    ]
    date += [i.aggiornato_at for i in diario.imprese.all()]
    date += [a.creato_at for a in diario.allegati.all()]
    return max(date)


def _capo_reparto(diari) -> list[DaFare]:
    from apps.notifications.models import StatoInvito

    relazioni, da_attivare, fermi = [], [], []
    limite = timezone.now() - timedelta(days=GIORNI_FERMO)
    for d in diari.select_related("presentazione", "missione").prefetch_related(
        "imprese", "allegati", "inviti"
    ):
        if d.stato == StatoDiario.RELAZIONE_FINALE:
            relazioni.append(VoceDiario(d))
        elif d.stato in STATI_COMPILAZIONE:
            inviti = [i for i in d.inviti.all() if i.ruolo_target == Ruolo.CSQ]
            if inviti and not any(i.stato == StatoInvito.ATTIVATO for i in inviti):
                da_attivare.append(VoceDiario(d))
            elif (ultimo := _ultimo_salvataggio(d)) < limite:
                fermi.append(
                    VoceDiario(
                        d,
                        giorni_fermo=(timezone.now() - ultimo).days,
                        passi_completi=sum(p.stato == COMPLETO for p in passi_squadriglia(d)),
                    )
                )
    # Una voce per diario: ognuna ha il suo pulsante
    return [
        DaFare(tipo, 1, [voce])
        for tipo, voci in (
            ("relazione", relazioni),
            ("csq_da_attivare", da_attivare),
            ("diario_fermo", fermi),
        )
        for voce in voci
    ]


def _staff(user: User, edizione: Edizione, diari) -> list[DaFare]:
    from apps.evaluations.models import StatoValutazione
    from apps.imports.models import RigaImportazione, StatoMatch
    from apps.notifications.service import calcola_stato_inviti

    voci: list[DaFare] = []
    # Conferma e pubblicazione: Incaricati EG e Admin, come i rispettivi endpoint
    conferma = user.is_superuser or user.ruolo in (Ruolo.INCARICATO_EG, Ruolo.ADMIN)
    if conferma:
        voci += _voci("proposte", list(diari.filter(stato=StatoDiario.IN_REVISIONE)))
    voci += _voci(
        "da_valutare",
        list(
            diari.filter(stato__in=(StatoDiario.INVIATO, StatoDiario.IN_VALUTAZIONE)).order_by(
                "inviato_at", "pk"
            )
        ),
    )
    if conferma:
        voci += _voci(
            "da_pubblicare",
            list(
                diari.filter(
                    pubblicato_at__isnull=True,
                    valutazione__stato=StatoValutazione.CONFERMATA,
                    valutazione__esito__isnull=False,
                )
            ),
        )
    inviti = calcola_stato_inviti(edizione.diari.select_related("crp").prefetch_related("inviti"))
    da_invitare = inviti["capi_da_invitare"] + inviti["csq_da_invitare"]
    if da_invitare:
        voci.append(DaFare("inviti", da_invitare))
    anomalie = RigaImportazione.objects.filter(
        log__edizione=edizione, stato_match=StatoMatch.DA_RICONCILIARE
    ).count()
    if anomalie:
        voci.append(DaFare("anomalie_import", anomalie))
    return voci


def da_fare(user: User, edizione: Edizione | None) -> list[DaFare]:
    if edizione is None:
        return []
    diari = diari_visibili(user, edizione)
    if user.is_superuser or user.is_staff_plancia:
        return _staff(user, edizione, diari)
    if user.ruolo == Ruolo.PGV:
        return _voci(
            "da_proporre",
            list(diari.filter(stato=StatoDiario.IN_VALUTAZIONE).order_by("inviato_at", "pk")),
        )
    if user.ruolo == Ruolo.CRP:
        return _capo_reparto(diari)
    return []
