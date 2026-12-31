/**
 * I passi del diario e le domande che fanno compilare: unica fonte dei testi per le pagine
 * dei moduli e per l'elenco delle risposte mancanti. Le chiavi sono i nomi dei campi dell'API
 * (`stato_moduli.passi[].mancanti`, regola in `apps/diaries/completezza.py`).
 */
export type ChiavePasso = 'anagrafica' | 'presentazione' | 'impresa_1' | 'impresa_2' | 'missione' | 'relazione_finale'

export interface Domanda {
  testo: string
  aiuto?: string
  /** Spunti per chi non sa da dove iniziare. */
  spunti?: string[]
  /** Non serve per completare il passo: accanto alla domanda si legge «(se volete)». */
  facoltativa?: boolean
}

export interface Passo {
  chiave: ChiavePasso
  nome: string
  /** Una riga che dice che cosa si trova nel passo. */
  descrizione: string
  /** Percorso relativo al diario (`/diari/:id/…`). */
  segmento: string
  domande: Record<string, Domanda>
}

const impresa: Record<string, Domanda> = {
  titolo: { testo: 'Che nome date all’impresa?' },
  data_inizio: { testo: 'Quando avete iniziato?' },
  data_fine: { testo: 'Quando avete finito?', facoltativa: true },
  perche: {
    testo: 'Perché avete scelto questa impresa?',
    aiuto: 'Raccontate che cosa vi piaceva e che cosa vi ha spinto a farla.',
    spunti: ['Di chi è stata l’idea?', 'Che cosa volevate imparare?', 'A chi o a che cosa serviva?'],
  },
  come: {
    testo: 'Come vi siete preparati?',
    aiuto: 'Raccontate come avete progettato il lavoro, che cosa avete imparato e come avete diviso i compiti.',
    spunti: [
      'Quante riunioni avete fatto?',
      'Chi vi ha insegnato quello che non sapevate?',
      'Che materiali vi servivano?',
    ],
  },
  cosa: {
    testo: 'Che cosa avete fatto?',
    aiuto: 'Raccontate l’impresa dall’inizio alla fine, a chi non c’era.',
    spunti: ['Dove eravate?', 'Qual è stato il momento più difficile?', 'Com’è venuta alla fine?'],
  },
  link_esterno: {
    testo: 'Avete un video o altro materiale?',
    aiuto: 'Incollate qui il link, per esempio di YouTube o Google Drive.',
    facoltativa: true,
  },
}

export const PASSI: Passo[] = [
  {
    chiave: 'anagrafica',
    nome: 'La squadriglia',
    descrizione: 'Nome, specialità e contatti',
    segmento: 'anagrafica',
    domande: {
      squadriglia_nome: { testo: 'Come si chiama la squadriglia?' },
      specialita: { testo: 'Quale specialità volete conquistare?' },
      tipo_diario: {
        testo: 'È una specialità nuova o un rinnovo?',
        aiuto: 'Nuovo: è la prima volta che la conquistate. Rinnovo: l’avete già e la confermate.',
      },
      crp_nome: { testo: 'Nome del Capo Reparto' },
      crp_cognome: { testo: 'Cognome del Capo Reparto' },
    },
  },
  {
    chiave: 'presentazione',
    nome: 'Chi siamo',
    descrizione: 'I membri e che cosa sapete fare',
    segmento: 'presentazione',
    domande: {
      cosa_sappiamo_fare: {
        testo: 'Che cosa sapete fare bene?',
        aiuto: 'Le tecniche e le attività in cui siete più forti.',
        spunti: ['Che cosa vi chiedono sempre di fare al campo?', 'Quali specialità avete già?'],
      },
      membri: { testo: 'Chi fa parte della squadriglia?', aiuto: 'Aggiungete una persona alla volta.' },
    },
  },
  {
    chiave: 'impresa_1',
    nome: 'Prima impresa',
    descrizione: 'Il racconto, i compiti e le foto',
    segmento: 'imprese/1',
    domande: impresa,
  },
  {
    chiave: 'impresa_2',
    nome: 'Seconda impresa',
    descrizione: 'Il racconto, i compiti e le foto',
    segmento: 'imprese/2',
    domande: impresa,
  },
  {
    chiave: 'missione',
    nome: 'Missione',
    descrizione: 'Quella che vi hanno affidato',
    segmento: 'missione',
    domande: {
      titolo: { testo: 'Come si chiama la missione?' },
      data: { testo: 'Quando l’avete svolta?' },
      descrizione_svolgimento: {
        testo: 'Com’è andata?',
        aiuto: 'Raccontate gli obiettivi, le tecniche usate e i problemi che avete risolto.',
        spunti: ['Che cosa vi hanno chiesto di fare?', 'Che cosa avete dovuto imparare?'],
      },
    },
  },
]

/** La relazione finale del Capo Reparto: mai mostrata al Capo Squadriglia. */
export const RELAZIONE: Passo = {
  chiave: 'relazione_finale',
  nome: 'Relazione finale',
  descrizione: 'La parte del Capo Reparto',
  segmento: 'relazione-finale',
  domande: {
    sintesi_impresa_1: {
      testo: 'Com’è andata la prima impresa?',
      aiuto: 'Il percorso della squadriglia, che cosa ti aspettavi e che cosa hanno raggiunto.',
      spunti: ['Tempi e luoghi', 'Obiettivi raggiunti e cambiamenti in corso d’opera', 'Eventuali problemi'],
    },
    sintesi_impresa_2: {
      testo: 'Com’è andata la seconda impresa?',
      aiuto: 'Il percorso della squadriglia, che cosa ti aspettavi e che cosa hanno raggiunto.',
      spunti: ['Tempi e luoghi', 'Obiettivi raggiunti e cambiamenti in corso d’opera', 'Eventuali problemi'],
    },
    sintesi_missione: {
      testo: 'Com’è andata la missione?',
      aiuto: 'Gli obiettivi dati, come li hanno affrontati e che cosa hanno raggiunto.',
      spunti: ['Tempi e luoghi', 'Eventuali problemi'],
    },
    considerazioni: {
      testo: 'Che cosa è cambiato nella squadriglia?',
      aiuto: 'Le competenze acquisite si vedono nella vita di squadriglia e di reparto?',
      spunti: ['Chi ha conquistato specialità individuali o brevetti di competenza?'],
    },
    specialita_conquistata: {
      testo: 'Secondo te la specialità di squadriglia è stata conquistata?',
      facoltativa: true,
    },
  },
}

export function passo(chiave: string): Passo {
  return [...PASSI, RELAZIONE].find((p) => p.chiave === chiave)!
}

export const percorsoPasso = (diarioId: number | string, chiave: string): string =>
  `/diari/${diarioId}/${passo(chiave).segmento}`

/** `id` del campo nella pagina: ci porta l'elenco delle risposte mancanti. */
export const idCampo = (campo: string): string => `campo-${campo}`
