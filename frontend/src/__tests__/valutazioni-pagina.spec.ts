import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErroreApi } from '@/api/http'
import ValutazioneView from '@/views/valutazioni/ValutazioneView.vue'

const get = vi.fn()
const post = vi.fn()
vi.mock('@/api/http', async (originale) => {
  const vero = await originale<typeof import('@/api/http')>()
  return { ...vero, api: { get: (...a: unknown[]) => get(...a), post: (...a: unknown[]) => post(...a) } }
})

const AZIONI_NESSUNA = {
  puo_valutare_direttamente: false,
  puo_proporre: false,
  puo_confermare: false,
  puo_rigettare: false,
  puo_modificare: false,
  puo_pubblicare: false,
  puo_assegnare_pgv: false,
}

async function monta() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }] })
  const w = mount(ValutazioneView, { props: { id: 7 }, global: { plugins: [router] } })
  await flushPromises()
  return { w, router }
}

describe('pagina valutazione', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    get.mockReset()
    post.mockReset()
  })

  const DIARIO = {
    id: 7, squadriglia: 'Tigri', reparto: 'Orione', zona: 'Sannio', edizione_anno: 2026, stato: 'inviato',
    stato_display: 'Inviato', tipo_display: 'Nuovo', imprese: [], allegati: [], stato_moduli: { passi: [] },
  }
  const voce = (id: number, squadriglia: string) => ({ id, squadriglia, reparto: '', capo_squadriglia: null, giorni_fermo: null, passi_completi: null })
  const PROPOSTA = {
    esito: null, esito_display: null, stato: 'in_revisione', stato_display: 'In revisione', note: 'Ben fatto',
    pubblicata: false, assegnazioni: [], proposta_esito: 'approvata', proposta_esito_display: 'Approvata',
    azioni: { ...AZIONI_NESSUNA, puo_confermare: true, puo_rigettare: true, puo_valutare_direttamente: true },
  }
  function risposte(valutazione: unknown, daFare: unknown[] = []) {
    get.mockImplementation((url: string) => {
      if (url === '/diari/da-fare') return Promise.resolve(daFare)
      if (url.endsWith('/valutazione/azioni'))
        return Promise.resolve({ ...AZIONI_NESSUNA, puo_valutare_direttamente: true, puo_assegnare_pgv: true })
      if (url.endsWith('/valutazione'))
        return valutazione ? Promise.resolve(valutazione) : Promise.reject(new ErroreApi(404, 'Nessuna valutazione'))
      return Promise.resolve(DIARIO)
    })
  }

  it('senza valutazione chiede le azioni e propone i tre esiti, senza sceglierne uno', async () => {
    risposte(null)
    const { w } = await monta()
    expect(get).toHaveBeenCalledWith('/diari/7/valutazione/azioni')
    expect(w.text()).toContain('Qual è l’esito?')
    expect(w.text()).toContain('Pattuglia GV')
    expect(w.text()).not.toContain('Pubblica questo esito')
    expect(w.findAll('input[type=radio]')).toHaveLength(3)
    await w.find('form').trigger('submit')
    expect(w.text()).toContain('Scegli un esito.')
    expect(post).not.toHaveBeenCalled()
  })

  it('a chi non può vederla mostra solo il messaggio dell’API', async () => {
    get.mockRejectedValue(new ErroreApi(403, 'Valutazione non ancora pubblicata.'))
    const { w } = await monta()
    expect(w.text()).toContain('Valutazione non ancora pubblicata.')
    expect(w.text()).not.toContain('Esito')
    expect(w.find('form').exists()).toBe(false)
  })

  it('stesso esito della proposta: la conferma, poi passa al diario successivo', async () => {
    risposte(PROPOSTA, [{ tipo: 'da_valutare', conteggio: 1, diari: [voce(9, 'Lupi')] }])
    post.mockResolvedValue({ ...PROPOSTA, stato: 'confermata' })
    const { w, router } = await monta()
    expect(w.text()).toContain('La Pattuglia GV propone: Approvata')
    expect(w.text()).toContain('Rimanda alla Pattuglia GV')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/diari/7/valutazione/conferma', { esito: 'approvata', note: '' })
    expect(router.currentRoute.value.path).toBe('/diari/9/valutazione')
  })

  it('esito diverso dalla proposta: è una valutazione diretta; finiti i diari torna alla Home', async () => {
    risposte(PROPOSTA)
    post.mockResolvedValue({ ...PROPOSTA, stato: 'confermata' })
    const { w, router } = await monta()
    await w.find('input[value=non_approvata]').setValue()
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/diari/7/valutazione/valuta', { esito: 'non_approvata', note: '' })
    expect(router.currentRoute.value.path).toBe('/')
  })

  it('se l’API rifiuta, si resta sul diario', async () => {
    risposte(PROPOSTA)
    post.mockRejectedValue(new ErroreApi(422, 'Il diario non è in uno stato valutabile.'))
    const { w, router } = await monta()
    const push = vi.spyOn(router, 'push')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(push).not.toHaveBeenCalled()
    expect(w.find('form').exists()).toBe(true)
  })

  it('il titolo della pagina resta lo stesso elemento quando arriva il diario', async () => {
    risposte(PROPOSTA)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }] })
    const w = mount(ValutazioneView, { props: { id: 7 }, global: { plugins: [router] } })
    const titolo = w.get('h1').element
    expect(titolo.textContent).toBe('Valutazione')
    await flushPromises()
    expect(w.get('h1').element).toBe(titolo)
    expect(titolo.textContent).toBe('Tigri')
  })
})
