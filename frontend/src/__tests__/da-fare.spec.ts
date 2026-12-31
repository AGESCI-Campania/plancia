import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import PulsantiFase from '@/components/edizioni/PulsantiFase.vue'
import { diariDaLeggere, righeDaFare, type VoceDaFare } from '@/composables/daFare'
import { faseDegliStati, FASI } from '@/composables/fasi'

const diario = (id: number, squadriglia: string, altro = {}) => ({
  id,
  squadriglia,
  reparto: 'Orione',
  capo_squadriglia: 'Sara Neri',
  giorni_fermo: null,
  passi_completi: null,
  ...altro,
})
const voce = (tipo: string, ...diari: ReturnType<typeof diario>[]): VoceDaFare => ({ tipo, conteggio: diari.length, diari })

describe('da fare', () => {
  it('una riga con un solo pulsante per ogni cosa da fare', () => {
    const righe = righeDaFare(
      [
        voce('relazione', diario(1, 'Aquile')),
        voce('diario_fermo', diario(2, 'Pantere', { giorni_fermo: 12, passi_completi: 1 })),
        voce('da_valutare', ...['Lupi', 'Orsi', 'Tigri', 'Volpi', 'Cervi', 'Falchi'].map((n, i) => diario(10 + i, n))),
        voce('da_pubblicare', diario(3, 'Castori')),
      ],
      5,
    )
    expect(righe.map((r) => r.to)).toEqual(['/diari/1/relazione-finale', '/diari/2', '/diari/10/valutazione', '/edizioni/5/esiti'])
    expect(righe[1]!.titolo).toBe('Pantere: diario fermo da 12 giorni')
    expect(righe[1]!.testo).toMatch(/^1 passo completo su 5/)
    expect(righe[2]!.testo).toBe('Lupi, Orsi, Tigri, Volpi e altri 2.')
    expect(righe[3]!.titolo).toBe('1 esito da pubblicare')
  })

  it('un tipo sconosciuto non rompe la Home', () => {
    expect(righeDaFare([voce('novita', diario(1, 'Aquile'))], 5)).toEqual([])
  })

  it('da leggere: prima le proposte, mai gli esiti già decisi', () => {
    const voci = [voce('da_valutare', diario(1, 'Lupi')), voce('da_pubblicare', diario(2, 'Orsi')), voce('proposte', diario(3, 'Tigri'))]
    expect(diariDaLeggere(voci).map((d) => d.id)).toEqual([3, 1])
  })
})

describe('fasi', () => {
  it('ogni stato del diario sta in una sola fase', () => {
    const stati = FASI.flatMap((f) => f.stati)
    expect(stati).toHaveLength(9)
    expect(new Set(stati).size).toBe(9)
    expect(faseDegliStati(['inviato'])).toBeUndefined()
  })

  it('un tocco filtra, il secondo toglie il filtro', async () => {
    const w = mount(PulsantiFase, {
      props: {
        modelValue: [],
        conteggi: [{ stato: 'inviato', totale: 2 }, { stato: 'in_revisione', totale: 1 }],
        'onUpdate:modelValue': (v: string[]) => w.setProps({ modelValue: v }),
      },
    })
    const fase = w.findAll('button')[1]!
    expect(fase.text()).toContain('3')
    await fase.trigger('click')
    expect(w.props('modelValue')).toEqual(FASI[1]!.stati)
    expect(fase.attributes('aria-pressed')).toBe('true')
    await fase.trigger('click')
    expect(w.props('modelValue')).toEqual([])
  })
})
