/** Dove si trova la squadriglia nel diario: passi, prossima cosa da fare, giorni che mancano. */
import type { components } from '@/api/schema'
import type { DiarioDettaglio } from '@/composables/diarioCompilazione'
import { passo, percorsoPasso, RELAZIONE, type Passo } from '@/domande'

type PassoApi = components['schemas']['PassoSchema']

export interface PassoDiario extends Passo {
  numero: number
  stato: string
  obbligatorio: boolean
  mancanti: string[]
  to: string
}

const STATI_COMPILAZIONE = new Set(['non_iniziato', 'in_compilazione'])

export const ETICHETTE_PASSO: Record<string, string> = {
  completo: 'Completo',
  iniziato: 'Iniziato',
  vuoto: 'Da iniziare',
}

/** I cinque passi della squadriglia (la relazione finale resta fuori). */
export function passiDiario(d: DiarioDettaglio): PassoDiario[] {
  return (d.stato_moduli?.passi ?? [])
    .filter((p: PassoApi) => p.chiave !== RELAZIONE.chiave)
    .map((p: PassoApi, i: number) => ({
      ...passo(p.chiave),
      numero: i + 1,
      stato: p.stato,
      obbligatorio: p.obbligatorio,
      mancanti: p.mancanti,
      to: percorsoPasso(d.id, p.chiave),
    }))
}

export const inCompilazione = (d: DiarioDettaglio): boolean => STATI_COMPILAZIONE.has(d.stato)

/** Il primo passo che serve ancora per inviare; `undefined` se si può inviare. */
export const prossimoPasso = (passi: PassoDiario[]): PassoDiario | undefined =>
  passi.find((p) => p.obbligatorio && p.stato !== 'completo')

export const fraseMancanti = (n: number): string => (n === 1 ? 'Manca 1 risposta' : `Mancano ${n} risposte`)

/** Riga sotto il nome del passo: che cosa manca, o di che cosa si tratta. */
export function sottotitoloPasso(p: PassoDiario): string {
  if (p.stato === 'iniziato') return fraseMancanti(p.mancanti.length)
  return p.obbligatorio ? p.descrizione : `${p.descrizione} (se volete)`
}

/** Giorni di calendario da oggi alla data ISO; negativo se è passata. */
export function giorniMancanti(iso: string | null | undefined, oggi = new Date()): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  if (!m) return null
  const data = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  return Math.round((data - Date.UTC(oggi.getFullYear(), oggi.getMonth(), oggi.getDate())) / 86_400_000)
}

export function dataEstesa(iso: string | null | undefined): string {
  if (!iso) return ''
  const [a, m, g] = iso.slice(0, 10).split('-').map(Number)
  return new Date(a!, m! - 1, g).toLocaleDateString('it-IT', { day: 'numeric', month: 'long', year: 'numeric' })
}

/** Nome del Capo Reparto per rivolgersi ai ragazzi («Paolo»), se si conosce. */
export const nomeCapoReparto = (d: DiarioDettaglio): string => (d.crp?.nome ?? d.anagrafica?.crp_nome ?? '').trim()

export interface FaseInvio {
  testo: string
  stato: 'fatto' | 'adesso' | 'dopo'
}

const ESITI: Record<string, string> = {
  approvato: 'Complimenti, il diario è stato approvato!',
  non_approvato: 'Il diario non è stato approvato.',
  maggiori_info: 'Gli Incaricati regionali chiedono altre informazioni.',
}

/** L'esito a parole, solo se pubblicato. */
export const fraseEsito = (d: DiarioDettaglio): string => (d.pubblicato ? (ESITI[d.stato] ?? '') : '')

/** Che cosa succede dopo l'invio, a parole semplici. */
export function fasiInvio(d: DiarioDettaglio): FaseInvio[] {
  const crp = nomeCapoReparto(d)
  const ora = fraseEsito(d) ? 3 : d.stato === 'relazione_finale' ? 1 : 2
  return [
    `Hai inviato il diario${crp ? ` a ${crp}` : ' al Capo Reparto'}.`,
    `${crp ? `${crp}, il tuo Capo Reparto,` : 'Il Capo Reparto'} completa la sua parte.`,
    'Gli Incaricati regionali leggono il diario.',
    fraseEsito(d) || 'Quando l’esito è pronto lo trovi qui.',
  ].map((testo, i) => ({ testo, stato: i < ora || (i === 3 && ora === 3) ? 'fatto' : i === ora ? 'adesso' : 'dopo' }))
}
