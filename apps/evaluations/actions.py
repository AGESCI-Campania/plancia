# apps/evaluations/actions.py
"""Funzioni di servizio per le azioni FSM sul Diario e la Valutazione.

Unica fonte di verità per permessi e logica di dominio — usata dai router API, che
fanno il controllo grossolano con `richiedi_ruolo`; queste funzioni aggiungono il
controllo fine-grained (es. "il CSQ deve essere il CSQ di questo specifico diario").
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import wraps
from typing import Concatenate

from django.db import transaction
from django.db.models import QuerySet

from apps.accounts.models import Ruolo
from apps.diaries import completezza
from apps.diaries.models import AzioneDiario, Diario, StatoDiario
from apps.diaries.storico import registra
from apps.diaries.visibility import STATI_DECISI
from apps.evaluations.models import AssegnazionePGV, EsitoValutazione, StatoValutazione, Valutazione


class AzioneNonConsentita(ValueError):
    """Azione non eseguibile per permessi o stato corrente."""


class PermessoNegato(AzioneNonConsentita):
    """L'utente non ha il ruolo/l'accesso necessario."""


class StatoNonValido(AzioneNonConsentita):
    """Il diario o la valutazione non sono nello stato richiesto."""


def _in_esclusiva[**P, R](
    azione: Callable[Concatenate[Diario, P], R],
) -> Callable[Concatenate[Diario, P], R]:
    """Una sola azione alla volta sullo stesso diario: blocca la riga e la rilegge, così i controlli
    valgono sui dati attuali e non su quelli letti prima della modifica di un'altra persona."""

    @wraps(azione)
    def esegui(diario: Diario, /, *args: P.args, **kwargs: P.kwargs) -> R:
        with transaction.atomic():
            diario.refresh_from_db(from_queryset=Diario.objects.select_for_update())
            return azione(diario, *args, **kwargs)

    return esegui


@contextmanager
def _transizione(diario: Diario, azione: str, user) -> Iterator[None]:
    """Esegue le modifiche in una transazione e le registra nello storico; i ValueError dei modelli (transizione FSM non
    ammessa) diventano StatoNonValido invece di un errore 500."""
    try:
        with registra(diario, azione, user):
            yield
    except AzioneNonConsentita:
        raise
    except ValueError as exc:
        raise StatoNonValido(str(exc)) from None


# ---------------------------------------------------------------------------
# Transizioni FSM
# ---------------------------------------------------------------------------


@_in_esclusiva
def csq_invia(diario: Diario, user) -> None:
    """IN_COMPILAZIONE → RELAZIONE_FINALE (Capo Squadriglia o staff)."""
    is_csq_proprio = (
        user.ruolo == Ruolo.CSQ and user.socio is not None and diario.csq_id == user.socio.pk
    )
    if not (user.is_superuser or user.is_staff_plancia or is_csq_proprio):
        raise PermessoNegato("Solo il Capo Squadriglia del diario può inviare la propria parte.")
    if diario.stato != StatoDiario.IN_COMPILAZIONE:
        raise StatoNonValido("Il diario deve essere in compilazione.")
    incompleti = [p.nome for p in completezza.passi_squadriglia(diario) if p.blocca_invio]
    if incompleti:
        raise StatoNonValido(f"Mancano ancora delle risposte: {', '.join(incompleti)}.")
    with _transizione(diario, AzioneDiario.INVIO_CSQ, user):
        diario.csq_invia()


@_in_esclusiva
def invia(diario: Diario, user) -> None:
    """RELAZIONE_FINALE → INVIATO (Capo Reparto o staff)."""
    is_crp_proprio = (
        user.ruolo == Ruolo.CRP and user.socio is not None and diario.crp_id == user.socio.pk
    )
    if not (user.is_superuser or user.is_staff_plancia or is_crp_proprio):
        raise PermessoNegato("Solo il Capo Reparto del diario può inviare il diario.")
    if diario.stato != StatoDiario.RELAZIONE_FINALE:
        raise StatoNonValido("Il diario deve essere in stato relazione finale.")
    if completezza.passo_relazione(diario).blocca_invio:
        raise StatoNonValido("Mancano ancora delle risposte nella relazione finale.")
    with _transizione(diario, AzioneDiario.INVIO, user):
        diario.invia()


@_in_esclusiva
def riapri(diario: Diario, user) -> None:
    """NON_APPROVATO / MAGGIORI_INFO → IN_COMPILAZIONE (solo staff)."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Solo lo staff può riaprire un diario.")
    if not diario.puo_essere_riaperto():
        raise StatoNonValido("Riapertura non consentita: verifica stato e scadenza.")
    with _transizione(diario, AzioneDiario.RIAPERTURA, user):
        diario.riapri()


# ---------------------------------------------------------------------------
# Azioni Valutazione
# ---------------------------------------------------------------------------


@_in_esclusiva
def assegna_pgv(diario: Diario, pgv_user, user) -> tuple[bool, Valutazione]:
    """Assegna un membro PGV a un diario. Ritorna (creata, valutazione).

    Un diario solo inviato passa IN_VALUTAZIONE: la Pattuglia GV può proporre solo da lì.
    """
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    if pgv_user.ruolo != Ruolo.PGV or Ruolo.PGV not in pgv_user.ruoli_attivi:
        raise StatoNonValido("L'utente indicato non è un membro della Pattuglia GV.")
    with transaction.atomic():
        # L'assegnazione ha già autore e data propri: nello storico va solo il cambio di stato
        if diario.stato == StatoDiario.INVIATO:
            with _transizione(diario, AzioneDiario.AVVIO_VALUTAZIONE, user):
                diario.avvia_valutazione()
        val, _ = Valutazione.objects.get_or_create(diario=diario)
        _, created = AssegnazionePGV.objects.get_or_create(
            valutazione=val, pgv=pgv_user, defaults={"assegnato_da": user}
        )
    return created, val


@_in_esclusiva
def valuta_direttamente(diario: Diario, esito: str, note: str, user) -> Valutazione:
    """Incaricato EG/Admin/Segreteria valuta direttamente (esito definitivo)."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    if diario.stato not in (
        StatoDiario.INVIATO,
        StatoDiario.IN_VALUTAZIONE,
        StatoDiario.IN_REVISIONE,
    ):
        raise StatoNonValido("Il diario non è in uno stato valutabile.")
    _richiedi_non_pubblicato(diario)
    if esito not in EsitoValutazione.values:
        raise StatoNonValido("Esito non valido.")
    with _transizione(diario, AzioneDiario.VALUTAZIONE, user):
        if diario.stato == StatoDiario.INVIATO:
            diario.avvia_valutazione()
        val, _ = Valutazione.objects.get_or_create(diario=diario)
        val.diario = diario  # la stessa istanza: lo storico ne legge lo stato finale
        val.valuta_direttamente(user, esito, note)
    return val


@_in_esclusiva
def proponi_pgv(diario: Diario, esito: str, note: str, pgv) -> Valutazione:
    """Membro PGV propone Approvata/Non approvata."""
    if pgv.ruolo != Ruolo.PGV:
        raise PermessoNegato("Solo un membro della Pattuglia GV può fare una proposta.")
    val = _get_val(diario)
    if not val.assegnazioni_pgv.filter(pgv=pgv).exists():
        raise PermessoNegato("Non sei assegnato a questo diario.")
    if esito == EsitoValutazione.MAGGIORI_INFO:
        raise StatoNonValido("Maggiori informazioni non può essere proposto dalla Pattuglia GV.")
    if esito not in EsitoValutazione.values:
        raise StatoNonValido("Esito non valido.")
    _richiedi_non_pubblicato(diario)
    with _transizione(diario, AzioneDiario.PROPOSTA, pgv):
        val.proponi_pgv(pgv, esito, note)
    return val


@_in_esclusiva
def conferma_proposta(
    diario: Diario, note: str, user, esito_atteso: str | None = None
) -> Valutazione:
    """Incaricato EG/Admin conferma la proposta PGV.

    Con `esito_atteso` (la proposta che chi conferma ha letto) una proposta cambiata nel frattempo
    non viene confermata."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    val = _get_val(diario)
    if val.stato != StatoValutazione.IN_REVISIONE:
        raise StatoNonValido("Nessuna proposta in revisione da confermare.")
    if esito_atteso is not None and esito_atteso != val.proposta_esito:
        raise StatoNonValido("Nel frattempo la proposta è cambiata: rileggila e decidi di nuovo.")
    _richiedi_non_pubblicato(diario)
    with _transizione(diario, AzioneDiario.CONFERMA, user):
        val.conferma(user, note)
    return val


@_in_esclusiva
def rigetta_proposta(diario: Diario, user) -> Valutazione:
    """Incaricato EG/Admin rigetta la proposta PGV."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    val = _get_val(diario)
    if val.stato != StatoValutazione.IN_REVISIONE:
        raise StatoNonValido("Nessuna proposta da rigettare.")
    _richiedi_non_pubblicato(diario)
    with _transizione(diario, AzioneDiario.RIGETTO, user):
        val.rigetta_proposta(user)
    return val


@_in_esclusiva
def modifica_valutazione(diario: Diario, esito: str, note: str, user) -> Valutazione:
    """Incaricato EG/Admin modifica l'esito prima della pubblicazione."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    if esito not in EsitoValutazione.values:
        raise StatoNonValido("Esito non valido.")
    val = _get_val(diario)
    _richiedi_non_pubblicato(diario)
    _richiedi_esito_attuale(val)
    with _transizione(diario, AzioneDiario.MODIFICA, user):
        val.modifica(user, esito, note)
    return val


@_in_esclusiva
def pubblica_esito(diario: Diario, user) -> None:
    """Pubblica l'esito di un singolo diario."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    val = _get_val(diario)
    if not val.esito:
        raise StatoNonValido("Nessun esito da pubblicare.")
    if diario.pubblicato:
        raise StatoNonValido("L'esito è già pubblicato.")
    _richiedi_esito_attuale(val)
    from django.utils import timezone

    with _transizione(diario, AzioneDiario.PUBBLICAZIONE, user):
        diario.pubblicato_at = timezone.now()
        diario.save(update_fields=["pubblicato_at"])


def esiti_da_pubblicare(edizione, scadenza: str | None = None) -> QuerySet[Diario]:
    """Diari dell'edizione con l'esito confermato e non ancora pubblicato.

    Lo stato esclude i diari riaperti: la loro valutazione conserva l'esito di prima.
    """
    qs = edizione.diari.filter(
        stato__in=STATI_DECISI,
        pubblicato_at__isnull=True,
        valutazione__stato=StatoValutazione.CONFERMATA,
        valutazione__esito__isnull=False,
    ).select_related("valutazione")
    return qs.filter(scadenza_riferimento=scadenza) if scadenza else qs


def pubblica_tutti(
    edizione, user, scadenza: str | None = None, visti: dict[int, str] | None = None
) -> int:
    """Pubblica gli esiti confermati di un'edizione. Ritorna il conteggio.

    Con `visti` (diario → esito mostrato a chi pubblica) restano fuori gli esiti confermati o
    cambiati nel frattempo: nessuno pubblica un esito che non ha visto.
    """
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    from django.utils import timezone

    count = 0
    ts = timezone.now()
    with transaction.atomic():
        # Prima il blocco dei diari, poi la lettura degli esiti: quelli arrivati con la query
        # possono essere stati cambiati da chi teneva il blocco
        diari = list(
            esiti_da_pubblicare(edizione, scadenza).select_for_update(of=("self",)).order_by("pk")
        )
        esiti = dict(
            Valutazione.objects.filter(
                diario__in=diari, stato=StatoValutazione.CONFERMATA
            ).values_list("diario_id", "esito")
        )
        for d in diari:
            esito = esiti.get(d.pk)
            if not esito or (visti is not None and visti.get(d.pk) != esito):
                continue
            with _transizione(d, AzioneDiario.PUBBLICAZIONE, user):
                d.pubblicato_at = ts
                d.save(update_fields=["pubblicato_at"])
            count += 1
    return count


def esito_attuale(val: Valutazione) -> bool:
    """L'esito della valutazione è quello deciso per il diario com'è ora.

    Dopo una riapertura la valutazione conserva l'esito vecchio, anche mentre c'è una nuova
    proposta da confermare: quell'esito non si modifica né si pubblica.
    """
    return (
        bool(val.esito)
        and val.stato == StatoValutazione.CONFERMATA
        and val.diario.stato in STATI_DECISI
    )


def _richiedi_esito_attuale(val: Valutazione) -> None:
    if not esito_attuale(val):
        raise StatoNonValido("Non c'è un esito deciso per questo diario: serve una valutazione.")


def _richiedi_non_pubblicato(diario: Diario) -> None:
    if diario.pubblicato:
        raise StatoNonValido("Non è possibile modificare un esito già pubblicato.")


def _get_val(diario: Diario) -> Valutazione:
    try:
        return diario.valutazione
    except Valutazione.DoesNotExist:
        raise StatoNonValido("Nessuna valutazione attiva per questo diario.") from None
