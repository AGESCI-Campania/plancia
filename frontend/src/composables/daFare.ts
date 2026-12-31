/** «Da fare» della Home e diari da leggere uno dopo l'altro (`GET /diari/da-fare`). */
import { api } from '@/api/http'
import type { components } from '@/api/schema'

export type VoceDaFare = components['schemas']['DaFareSchema']
export type DiarioDaFare = components['schemas']['DiarioDaFareSchema']

export interface RigaDaFare {
  chiave: string
  titolo: string
  testo: string
  pulsante: string
  to: string
}

export const leggiDaFare = () => api.get<VoceDaFare[]>('/diari/da-fare')

const TIPI_DA_LEGGERE = ['proposte', 'da_valutare', 'da_proporre']

/** I diari da valutare, prima le proposte da confermare. */
export const diariDaLeggere = (voci: VoceDaFare[]): DiarioDaFare[] =>
  TIPI_DA_LEGGERE.flatMap((tipo) => voci.find((v) => v.tipo === tipo)?.diari ?? [])

const quanti = (n: number, uno: string, molti: string) => (n === 1 ? `1 ${uno}` : `${n} ${molti}`)

/** I primi nomi, poi «e altri N». */
function nomi(diari: DiarioDaFare[], massimo = 4): string {
  const elenco = diari.slice(0, massimo).map((d) => d.squadriglia).join(', ')
  const altri = diari.length - massimo
  return altri > 0 ? `${elenco} e ${altri === 1 ? 'un altro' : `altri ${altri}`}.` : `${elenco}.`
}

/** Ogni riga dice che cosa succede e ha un solo pulsante. */
export function righeDaFare(voci: VoceDaFare[], edizioneId: number | null): RigaDaFare[] {
  return voci.flatMap((v): RigaDaFare[] => {
    const d = v.diari[0]
    const csq = d?.capo_squadriglia ?? 'Il Capo Squadriglia'
    const n = v.conteggio
    const chiave = `${v.tipo}-${d?.id ?? ''}`
    const riga = (titolo: string, testo: string, pulsante: string, to: string) => [{ chiave, titolo, testo, pulsante, to }]
    switch (v.tipo) {
      case 'relazione':
        return d
          ? riga(
              `${d.squadriglia}: scrivi la relazione finale`,
              `${csq} ha finito la sua parte. Quando la relazione è pronta puoi inviare il diario.`,
              'Scrivi la relazione',
              `/diari/${d.id}/relazione-finale`,
            )
          : []
      case 'csq_da_attivare':
        return d
          ? riga(
              `${d.squadriglia}: account non ancora attivato`,
              `Finché ${d.capo_squadriglia ?? 'il Capo Squadriglia'} non attiva l’account non può iniziare il diario.`,
              'Vai agli inviti',
              '/inviti',
            )
          : []
      case 'diario_fermo':
        return d
          ? riga(
              `${d.squadriglia}: diario fermo da ${quanti(d.giorni_fermo ?? 0, 'giorno', 'giorni')}`,
              `${quanti(d.passi_completi ?? 0, 'passo completo', 'passi completi')} su 5. Forse serve una mano.`,
              'Guarda a che punto è',
              `/diari/${d.id}`,
            )
          : []
      case 'da_proporre':
        return d
          ? riga(quanti(n, 'diario da leggere', 'diari da leggere'), nomi(v.diari), 'Inizia a leggere', `/diari/${d.id}/valutazione`)
          : []
      case 'proposte':
        return d
          ? riga(
              quanti(n, 'proposta da confermare', 'proposte da confermare'),
              `La Pattuglia GV ha già letto: ${nomi(v.diari)}`,
              'Leggi e conferma',
              `/diari/${d.id}/valutazione`,
            )
          : []
      case 'da_valutare':
        return d
          ? riga(quanti(n, 'diario da valutare', 'diari da valutare'), nomi(v.diari), 'Inizia a valutare', `/diari/${d.id}/valutazione`)
          : []
      case 'da_pubblicare':
        return edizioneId
          ? riga(
              quanti(n, 'esito da pubblicare', 'esiti da pubblicare'),
              'I Capi Reparto non li vedono finché non li pubblichi.',
              'Controlla e pubblica',
              `/edizioni/${edizioneId}/esiti`,
            )
          : []
      case 'inviti':
        return riga(
          quanti(n, 'invito da mandare', 'inviti da mandare'),
          'Senza invito non si può entrare in Plancia.',
          'Vai agli inviti',
          '/gestione/inviti',
        )
      case 'anomalie_import':
        return riga(
          quanti(n, 'riga importata da sistemare', 'righe importate da sistemare'),
          'Il capo indicato non è stato trovato in anagrafica.',
          'Vai agli import',
          '/import',
        )
      default:
        return []
    }
  })
}
