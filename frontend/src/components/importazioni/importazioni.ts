/**
 * Logica delle pagine di import: descrizione dei tracciati, controlli lato client prima
 * dell'upload (il backend ripete gli stessi controlli), presentazione delle righe del log.
 */
import type { ErroriCampo } from '@/api/http'
import type { components } from '@/api/schema'

type Schemi = components['schemas']
export type Tracciato = Schemi['TracciatoSchema']
export type LogImportazione = Schemi['LogImportazioneSchema']
export type LogImportazioneDettaglio = Schemi['LogImportazioneDettaglioSchema']
export type RigaImportazione = Schemi['RigaImportazioneSchema']
export type EsitoLancio = Schemi['LancioImportSchema']
export type EsitoRiconcilia = Schemi['RiconciliaOut']
export type EsitoRiprova = Schemi['RiprovaOut']
export type SocioAutocomplete = Schemi['SocioAutocompleteSchema']
export type EdizioneBreve = Pick<Schemi['EdizioneSchema'], 'id' | 'anno' | 'stato' | 'stato_display'>

/** Testi del percorso di import per ogni tipo di file. */
export interface DescrizioneTracciato {
  icona: string
  /** Che cosa fa l'import (passo 1). */
  descrizione: string
  /** Da dove si prende il file (passo 2). */
  origine?: string
  /** Colonne (o fogli) che Plancia legge, per controllare il file (passo 2). */
  colonne?: string[]
  /** Etichetta accanto al nome ("facoltativo"). */
  nota?: string
  /** Testo della prima voce del selettore edizione quando l'edizione è facoltativa. */
  edizioneVuota?: string
  /** Accetta un'edizione anche se non obbligatoria. */
  edizioneFacoltativa?: boolean
}

export const DESCRIZIONI_TRACCIATI: Record<string, DescrizioneTracciato> = {
  coca: {
    icona: 'person-badge',
    descrizione: 'Aggiunge o aggiorna i capi. Fallo prima delle squadriglie: serve ad abbinare il Capo Reparto.',
    origine: 'L’elenco dei capi (Co.Ca.) esportato da BuonaStrada.',
    colonne: ['CODICE SOCIO', 'NOME', 'COGNOME', 'EMAIL', 'CELLULARE', 'ZONA', 'GRUPPO', 'BRANCA', 'STATUS SOCIO'],
  },
  squadriglie: {
    icona: 'flag',
    descrizione: 'Crea le squadriglie iscritte, i Capi Squadriglia e i diari, e abbina il Capo Reparto.',
    origine: 'L’elenco degli iscritti all’evento, esportato da BuonaCaccia.',
    colonne: [
      'Codice', 'Nome', 'Cognome', 'Indirizzo mail capo squadriglia', 'NomeReferente', 'EmailReferente',
      'Zona', 'Gruppo', 'Nome reparto', 'Nome squadriglia', 'Specialità di squadriglia',
    ],
  },
  ragazzi: {
    icona: 'people',
    nota: 'facoltativo',
    descrizione:
      'Completa i dati dei Capi Squadriglia usando il codice socio. Se lo salti, possono correggerli da soli.',
    origine: 'L’elenco dei ragazzi esportato da BuonaStrada.',
    colonne: ['CODICE SOCIO', 'NOME', 'COGNOME', 'CELLULARE', 'ZONA', 'GRUPPO', 'BRANCA', 'STATUS SOCIO'],
  },
  risposte_eg: {
    icona: 'journal-check',
    edizioneFacoltativa: true,
    edizioneVuota: 'Edizione più recente aperta',
    descrizione:
      'Crea i diari dalle risposte del modulo Jotform. Alla fine gli amministratori ricevono un’email con il risultato.',
    origine: 'Il file Excel scaricato dal modulo Jotform di Branca E/G.',
    colonne: ['foglio «Risposte EG»', 'foglio «Risposte staff»'],
  },
}

/** Ordine consigliato dei tracciati: Capi → Squadriglie → Ragazzi → Risposte EG, poi il resto. */
const ORDINE = ['coca', 'squadriglie', 'ragazzi', 'risposte_eg']

export function ordinaTracciati(tracciati: Tracciato[]): Tracciato[] {
  const pos = (t: Tracciato) => {
    const i = ORDINE.indexOf(t.chiave)
    return i === -1 ? ORDINE.length : i
  }
  return [...tracciati].sort((a, b) => pos(a) - pos(b))
}

export function descrizione(chiave: string): DescrizioneTracciato {
  return DESCRIZIONI_TRACCIATI[chiave] ?? { icona: 'file-earmark-arrow-up', descrizione: '' }
}

/** Il tracciato chiede un'edizione (obbligatoria o facoltativa). */
export function chiedeEdizione(t: Tracciato): boolean {
  return t.edizione_obbligatoria || Boolean(descrizione(t.chiave).edizioneFacoltativa)
}

export function estensioneValida(nomeFile: string, estensione: string): boolean {
  return nomeFile.toLowerCase().endsWith(estensione.toLowerCase())
}

/**
 * Controlli prima dell'upload, con gli stessi messaggi del backend
 * (`apps.imports.services.lancia_import`). Restituisce gli errori per campo (vuoto se ok).
 */
export function validaLancio(t: Tracciato, file: File | null, edizionePk: string): ErroriCampo {
  const errori: ErroriCampo = {}
  if (!file) errori.file = ["Seleziona un file prima di avviare l'import."]
  else if (!estensioneValida(file.name, t.estensione)) {
    errori.file = [`Il file deve essere in formato ${t.estensione}.`]
  }
  if (t.edizione_obbligatoria && !edizionePk) {
    errori.edizione_pk = ["Seleziona un'edizione per l'import squadriglie iscritte."]
  }
  return errori
}

/** Coppie chiave/valore non vuote dei dati grezzi di una riga (come i template Django). */
export function campiValorizzati(dati: Record<string, unknown>): [string, string][] {
  return Object.entries(dati)
    .filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== '')
    .map(([k, v]) => [k, typeof v === 'object' ? JSON.stringify(v) : String(v)])
}

/** Tipo di avviso dopo "Riprova anomalie". */
export function tipoAvvisoRiprova(risolte: number, aperte: number): 'success' | 'warning' | 'info' {
  if (risolte) return 'success'
  if (aperte) return 'warning'
  return 'info'
}

/** "1 riga non importata", "3 righe non importate". */
export function righeScartate(n: number): string {
  return n === 1 ? '1 riga non importata' : `${n} righe non importate`
}

export function dataOra(iso: string): string {
  return new Date(iso).toLocaleString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function etichettaEdizione(e: Pick<EdizioneBreve, 'anno'>): string {
  return `Edizione ${e.anno}`
}

/** Messaggio dopo "Riprova ad abbinare", in parole semplici. */
export function messaggioRiprova(risolte: number, aperte: number): string {
  const righe = (n: number) => (n === 1 ? '1 riga' : `${n} righe`)
  if (risolte) {
    const resto = aperte ? ` Da abbinare a mano: ${righe(aperte)}.` : ''
    return `Abbinate: ${righe(risolte)}.${resto}`
  }
  if (aperte) return 'Nessuna riga abbinata: i Capi Reparto non ci sono ancora. Importa i capi, poi riprova.'
  return 'Non ci sono righe da abbinare.'
}
