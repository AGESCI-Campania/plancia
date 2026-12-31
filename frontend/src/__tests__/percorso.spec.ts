import { describe, expect, it } from 'vitest'

import {
  fasiInvio,
  fraseEsito,
  giorniMancanti,
  passiDiario,
  prossimoPasso,
  sottotitoloPasso,
} from '@/components/ragazzi/percorso'
import type { DiarioDettaglio } from '@/composables/diarioCompilazione'
import { passo } from '@/domande'

const CHIAVI = ['anagrafica', 'presentazione', 'impresa_1', 'impresa_2', 'missione', 'relazione_finale']

function diario(stati: string[], altro: Partial<DiarioDettaglio> = {}, rinnovo = false): DiarioDettaglio {
  return {
    id: 7,
    stato: 'in_compilazione',
    pubblicato: false,
    crp: { id: 1, nome: 'Paolo', cognome: 'De Luca' },
    stato_moduli: {
      passi: stati.map((stato, i) => ({
        chiave: CHIAVI[i],
        nome: '',
        stato,
        obbligatorio: !(rinnovo && (i === 3 || i === 4)),
        mancanti: stato === 'completo' ? [] : ['titolo'],
      })),
    },
    ...altro,
  } as unknown as DiarioDettaglio
}

describe('percorso della squadriglia', () => {
  it('cinque passi numerati, mai la relazione finale', () => {
    const passi = passiDiario(diario(['completo', 'completo', 'iniziato', 'vuoto', 'vuoto', 'vuoto']))
    expect(passi.map((p) => p.numero)).toEqual([1, 2, 3, 4, 5])
    expect(passi.map((p) => p.to)).toContain('/diari/7/imprese/1')
    expect(passi.some((p) => p.chiave === 'relazione_finale')).toBe(false)
  })

  it('il prossimo passo è il primo da completare', () => {
    expect(prossimoPasso(passiDiario(diario(['completo', 'iniziato', 'vuoto', 'vuoto', 'vuoto'])))?.nome).toBe('Chi siamo')
  })

  it('per un rinnovo i passi facoltativi non bloccano l’invio', () => {
    const passi = passiDiario(diario(['completo', 'completo', 'completo', 'vuoto', 'iniziato'], {}, true))
    expect(prossimoPasso(passi)).toBeUndefined()
    expect(sottotitoloPasso(passi[3]!)).toMatch(/se volete/)
  })

  it('giorni di calendario fino alla scadenza, senza dipendere dall’ora', () => {
    const sera = new Date(2027, 2, 27, 23, 30) // la notte dopo cambia l'ora legale
    expect(giorniMancanti('2027-03-29', sera)).toBe(2)
    expect(giorniMancanti('2027-03-27', sera)).toBe(0)
    expect(giorniMancanti('2027-03-26', sera)).toBe(-1)
    expect(giorniMancanti(null)).toBeNull()
  })

  it('dopo l’invio dice chi ha in mano il diario', () => {
    const adesso = (d: DiarioDettaglio) => fasiInvio(d).find((f) => f.stato === 'adesso')?.testo
    expect(adesso(diario([], { stato: 'relazione_finale' }))).toMatch(/Paolo.*completa/)
    expect(adesso(diario([], { stato: 'in_valutazione' }))).toMatch(/Incaricati/)
  })

  it('l’esito compare solo se pubblicato', () => {
    expect(fraseEsito(diario([], { stato: 'approvato' }))).toBe('')
    const pubblicato = diario([], { stato: 'approvato', pubblicato: true })
    expect(fraseEsito(pubblicato)).toMatch(/approvato/)
    expect(fasiInvio(pubblicato).every((f) => f.stato === 'fatto')).toBe(true)
  })
})

/** Gli stessi campi di `apps/diaries/completezza.py`: ognuno deve avere la sua domanda. */
it.each([
  ['anagrafica', ['specialita', 'crp_nome', 'crp_cognome']],
  ['presentazione', ['cosa_sappiamo_fare', 'membri']],
  ['impresa_1', ['titolo', 'data_inizio', 'perche', 'come', 'cosa']],
  ['missione', ['titolo', 'data', 'descrizione_svolgimento']],
  ['relazione_finale', ['sintesi_impresa_1', 'sintesi_impresa_2', 'sintesi_missione', 'considerazioni']],
])('ogni risposta obbligatoria di %s ha una domanda', (chiave, campi) => {
  for (const campo of campi) expect(passo(chiave).domande[campo]?.testo).toBeTruthy()
})
