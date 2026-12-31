"""Quando un passo del diario è completo (docs sez. 5): unica fonte di verità.

Un passo è completo se tutte le domande non facoltative hanno una risposta. Facoltativi: foto,
video, posti d'azione, specialità e brevetti, contatti; per i rinnovi anche la seconda impresa e
la missione intere. La relazione finale segue la stessa regola: seconda impresa e missione si
commentano se erano dovute o se sono state svolte.

Le domande mostrate all'utente stanno nella SPA (`frontend/src/domande.ts`): qui solo i nomi dei
campi, uguali a quelli dell'API dei moduli.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from apps.diaries.models import Diario, TipoDiario

PASSI = {
    "anagrafica": "La squadriglia",
    "presentazione": "Chi siamo",
    "impresa_1": "Prima impresa",
    "impresa_2": "Seconda impresa",
    "missione": "Missione",
}
RELAZIONE = "relazione_finale"

_CAMPI_IMPRESA = ("titolo", "data_inizio", "perche", "come", "cosa")
_ALTRI_IMPRESA = ("data_fine", "link_esterno")
_CAMPI_MISSIONE = ("titolo", "data", "descrizione_svolgimento")

VUOTO, INIZIATO, COMPLETO = "vuoto", "iniziato", "completo"


@dataclass
class Passo:
    chiave: str
    nome: str
    obbligatorio: bool
    stato: str
    #: campi obbligatori ancora senza risposta, nell'ordine della pagina
    mancanti: list[str] = field(default_factory=list)

    @property
    def blocca_invio(self) -> bool:
        return self.obbligatorio and self.stato != COMPLETO


def _pieno(valore) -> bool:
    return bool(valore.strip()) if isinstance(valore, str) else valore is not None


def _passo(chiave, nome, obbligatorio, risposte: dict, altro: bool = False) -> Passo:
    """`risposte`: campo obbligatorio → c'è; `altro`: c'è già qualcosa di facoltativo."""
    mancanti = [campo for campo, presente in risposte.items() if not presente]
    if not mancanti:
        stato = COMPLETO
    elif altro or len(mancanti) < len(risposte):
        stato = INIZIATO
    else:
        stato = VUOTO
    return Passo(chiave, nome, obbligatorio, stato, mancanti)


def _campi(oggetto, nomi) -> dict[str, bool]:
    return {n: oggetto is not None and _pieno(getattr(oggetto, n)) for n in nomi}


def passi_squadriglia(diario: Diario) -> list[Passo]:
    """I cinque passi del Capo Squadriglia, nell'ordine."""
    nuovo = diario.tipo == TipoDiario.NUOVO
    passi = [
        _passo(
            "anagrafica",
            PASSI["anagrafica"],
            True,
            _campi(getattr(diario, "anagrafica", None), ("crp_cognome", "crp_nome", "specialita")),
        )
    ]

    pres = getattr(diario, "presentazione", None)
    membri = [m for m in pres.membri.all() if m.nome.strip()] if pres else []
    passi.append(
        _passo(
            "presentazione",
            PASSI["presentazione"],
            True,
            {**_campi(pres, ("cosa_sappiamo_fare",)), "membri": bool(membri)},
        )
    )

    imprese = {i.numero: i for i in diario.imprese.all()}
    for numero in (1, 2):
        imp = imprese.get(numero)
        altro = imp is not None and (
            any(_campi(imp, _ALTRI_IMPRESA).values())
            or bool(imp.posti_azione.all())
            or bool(imp.esiti_specialita.all())
        )
        chiave = f"impresa_{numero}"
        passi.append(
            _passo(chiave, PASSI[chiave], numero == 1 or nuovo, _campi(imp, _CAMPI_IMPRESA), altro)
        )

    missione = getattr(diario, "missione", None)
    passi.append(_passo("missione", PASSI["missione"], nuovo, _campi(missione, _CAMPI_MISSIONE)))
    return passi


def passo_relazione(diario: Diario, passi: list[Passo] | None = None) -> Passo:
    """La relazione finale del Capo Reparto. Non mostrarla mai al Capo Squadriglia."""
    per_chiave = {p.chiave: p for p in passi or passi_squadriglia(diario)}
    campi = ["sintesi_impresa_1"]
    for chiave in ("impresa_2", "missione"):
        if per_chiave[chiave].obbligatorio or per_chiave[chiave].stato != VUOTO:
            campi.append(f"sintesi_{chiave}")
    campi.append("considerazioni")
    rf = getattr(diario, "relazione_finale", None)
    return _passo(RELAZIONE, "Relazione finale", True, _campi(rf, campi))


def parte_squadriglia_completa(diario: Diario) -> bool:
    return not any(p.blocca_invio for p in passi_squadriglia(diario))
