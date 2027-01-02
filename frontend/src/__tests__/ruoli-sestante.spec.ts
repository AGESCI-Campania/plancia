import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { api } from '@/api/http'
import type { Me } from '@/api/tipi'
import AvvisoRuoliSestante from '@/components/AvvisoRuoliSestante.vue'
import { useSessioneStore } from '@/stores/sessione'
import HomeView from '@/views/HomeView.vue'

vi.mock('vue-router', async (originale) => ({
  ...(await originale<typeof import('vue-router')>()),
  useRoute: () => ({ fullPath: '/diari/3/valutazione?da=home' }),
}))
const accedi = vi.hoisted(() => vi.fn())
vi.mock('@/api/allauth', async (originale) => ({
  ...(await originale<typeof import('@/api/allauth')>()),
  accediConProvider: accedi,
}))

const segreteria = { chiave: 'segreteria', etichetta: 'Segreteria regionale' }
const pieno = { id: 1, ruolo: segreteria, ruoli_attivi: [segreteria], ruoli_da_riverificare: [], menu: {} } as unknown as Me
const scaduto = {
  ...pieno,
  ruolo: { chiave: '', etichetta: 'Nessun ruolo' },
  ruoli_attivi: [],
  ruoli_da_riverificare: [segreteria],
} as unknown as Me

describe('ruoli ricevuti da Sestante da riverificare', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    accedi.mockReset()
  })

  it('l’avviso nomina il ruolo e porta a Sestante', async () => {
    useSessioneStore().me = scaduto
    const avviso = mount(AvvisoRuoliSestante)
    expect(avviso.text()).toContain('Segreteria regionale')
    await avviso.get('button').trigger('click')
    await flushPromises()
    expect(accedi).toHaveBeenCalledWith('sestante', '/accesso/ritorno?next=%2Fdiari%2F3%2Fvalutazione%3Fda%3Dhome')
    expect(avviso.get('button').attributes('disabled')).toBeUndefined()
  })

  it('senza ruoli da riverificare non compare', () => {
    useSessioneStore().me = pieno
    expect(mount(AvvisoRuoliSestante).find('button').exists()).toBe(false)
  })

  it('la Home non dice che il ruolo manca', () => {
    useSessioneStore().me = scaduto
    const pagina = mount(HomeView, { global: { stubs: { RouterLink: true, HomeAdulti: true, HomeSquadriglia: true } } })
    expect(pagina.get('h1').text()).toContain('Entra con Sestante')
  })

  it('alla scadenza a pagina aperta rilegge il profilo una volta sola', async () => {
    const sessione = useSessioneStore()
    sessione.me = pieno
    const profilo = vi.fn()
    vi.stubGlobal('fetch', async (url: string) => {
      if (url.endsWith('/me')) profilo()
      return new Response(JSON.stringify(url.endsWith('/me') ? scaduto : []), {
        headers: { 'Content-Type': 'application/json', 'X-Plancia-Ruoli-Da-Riverificare': '1' },
      })
    })
    await Promise.all([api.get('/diari'), api.get('/edizioni')])
    await flushPromises()
    await vi.waitFor(() => expect(sessione.me?.ruoli_da_riverificare).toHaveLength(1))
    await api.get('/diari')
    await flushPromises()
    expect(profilo).toHaveBeenCalledTimes(1)
    vi.unstubAllGlobals()
  })
})
