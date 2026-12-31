# apps/evaluations/actions.py
"""Funzioni di servizio per le azioni FSM sul Diario e la Valutazione.

Unica fonte di verità per permessi e logica di dominio — usata dai router API, che
fanno il controllo grossolano con `richiedi_ruolo`; queste funzioni aggiungono il
controllo fine-grained (es. "il CSQ deve essere il CSQ di questo specifico diario").
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from django.db import transaction
from django.db.models import QuerySet

from apps.accounts.models import Ruolo
from apps.diaries import completezza
from apps.diaries.models import AzioneDiario, Diario, StatoDiario
from apps.diaries.storico import registra
from apps.diaries.visibility import STATI_ESITO
from apps.evaluations.models import AssegnazionePGV, EsitoValutazione, StatoValutazione, Valutazione


class AzioneNonConsentita(ValueError):
    """Azione non eseguibile per permessi o stato corrente."""


class PermessoNegato(AzioneNonConsentita):
    """L'utente non ha il ruolo/l'accesso necessario."""


class StatoNonValido(AzioneNonConsentita):
    """Il diario o la valutazione non sono nello stato richiesto."""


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


def assegna_pgv(diario: Diario, pgv_user, user) -> tuple[bool, Valutazione]:
    """Assegna un membro PGV a un diario. Ritorna (creata, valutazione).

    Un diario solo inviato passa IN_VALUTAZIONE: la Pattuglia GV può proporre solo da lì.
    """
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    if pgv_user.ruolo != Ruolo.PGV:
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
    if esito not in EsitoValutazione.values:
        raise StatoNonValido("Esito non valido.")
    with _transizione(diario, AzioneDiario.VALUTAZIONE, user):
        if diario.stato == StatoDiario.INVIATO:
            diario.avvia_valutazione()
        val, _ = Valutazione.objects.get_or_create(diario=diario)
        val.valuta_direttamente(user, esito, note)
    return val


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
    with _transizione(diario, AzioneDiario.PROPOSTA, pgv):
        val.proponi_pgv(pgv, esito, note)
    return val


def conferma_proposta(diario: Diario, note: str, user) -> Valutazione:
    """Incaricato EG/Admin conferma la proposta PGV."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    val = _get_val(diario)
    if val.stato != StatoValutazione.IN_REVISIONE:
        raise StatoNonValido("Nessuna proposta in revisione da confermare.")
    with _transizione(diario, AzioneDiario.CONFERMA, user):
        val.conferma(user, note)
    return val


def rigetta_proposta(diario: Diario, user) -> Valutazione:
    """Incaricato EG/Admin rigetta la proposta PGV."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    val = _get_val(diario)
    if val.stato != StatoValutazione.IN_REVISIONE:
        raise StatoNonValido("Nessuna proposta da rigettare.")
    with _transizione(diario, AzioneDiario.RIGETTO, user):
        val.rigetta_proposta(user)
    return val


def modifica_valutazione(diario: Diario, esito: str, note: str, user) -> Valutazione:
    """Incaricato EG/Admin modifica l'esito prima della pubblicazione."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    if esito not in EsitoValutazione.values:
        raise StatoNonValido("Esito non valido.")
    val = _get_val(diario)
    if val.pubblicata:
        raise StatoNonValido("Non è possibile modificare un esito già pubblicato.")
    _richiedi_esito_attuale(diario)
    with _transizione(diario, AzioneDiario.MODIFICA, user):
        val.modifica(user, esito, note)
    return val


def pubblica_esito(diario: Diario, user) -> None:
    """Pubblica l'esito di un singolo diario."""
    if not (user.is_superuser or user.is_staff_plancia):
        raise PermessoNegato("Accesso non consentito.")
    val = _get_val(diario)
    if not val.esito:
        raise StatoNonValido("Nessun esito da pubblicare.")
    _richiedi_esito_attuale(diario)
    from django.utils import timezone

    with _transizione(diario, AzioneDiario.PUBBLICAZIONE, user):
        diario.pubblicato_at = timezone.now()
        diario.save(update_fields=["pubblicato_at"])


def esiti_da_pubblicare(edizione, scadenza: str | None = None) -> QuerySet[Diario]:
    """Diari dell'edizione con l'esito confermato e non ancora pubblicato.

    Lo stato esclude i diari riaperti: la loro valutazione conserva l'esito di prima.
    """
    qs = edizione.diari.filter(
        stato__in=STATI_ESITO,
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
        for d in esiti_da_pubblicare(edizione, scadenza):
            if visti is not None and visti.get(d.pk) != d.valutazione.esito:
                continue
            with _transizione(d, AzioneDiario.PUBBLICAZIONE, user):
                d.pubblicato_at = ts
                d.save(update_fields=["pubblicato_at"])
            count += 1
    return count


def _richiedi_esito_attuale(diario: Diario) -> None:
    """Dopo una riapertura la valutazione conserva l'esito vecchio: non si modifica né si pubblica."""
    if diario.stato not in STATI_ESITO:
        raise StatoNonValido("Il diario è stato riaperto: serve una nuova valutazione.")


def _get_val(diario: Diario) -> Valutazione:
    try:
        return diario.valutazione
    except Valutazione.DoesNotExist:
        raise StatoNonValido("Nessuna valutazione attiva per questo diario.") from None
