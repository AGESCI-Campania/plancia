import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { Me } from '@/api/tipi'
import { richiestaConferma } from '@/composables/conferma'
import { inAttesa } from '@/offline/coda'
import { rotte } from '@/router'
import { useSessioneStore } from '@/stores/sessione'
import RientroSestanteView from '@/views/auth/RientroSestanteView.vue'

const accedi = vi.hoisted(() => vi.fn())
vi.mock('@/api/allauth', async (originale) => ({
  ...(await originale<typeof import('@/api/allauth')>()),
  accediConProvider: accedi,
}))
vi.mock('@/offline/coda', async (originale) => ({
  ...(await originale<typeof import('@/offline/coda')>()),
  inAttesa: (await import('vue')).ref(0),
  sincronizzaCoda: vi.fn(async () => 0),
}))
const coda = inAttesa as unknown as Ref<number>

const admin = { chiave: 'admin', etichetta: 'Admin' }

async function apri(next: string, daRiverificare = [admin]) {
  useSessioneStore().me = { id: 1, nome_completo: 'Ada', ruoli_da_riverificare: daRiverificare, menu: {} } as unknown as Me
  const router = createRouter({ history: createMemoryHistory(), routes: rotte })
  const vai = vi.spyOn(router, 'replace').mockResolvedValue(undefined)
  await router.push({ path: '/accesso/sestante', query: { next } })
  const pagina = mount(RientroSestanteView, { global: { plugins: [router] } })
  await flushPromises()
  return { pagina, vai }
}

describe('rientro con Sestante dalle pagine di Django', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    accedi.mockReset()
    coda.value = 0
    document.cookie = 'csrftoken=x'
  })

  it('porta a Sestante e poi alla pagina richiesta', async () => {
    await apri('/admin/org/socio/?q=a')
    expect(accedi).toHaveBeenCalledWith('sestante', '/accesso/ritorno?next=%2Fadmin%2Forg%2Fsocio%2F%3Fq%3Da')
  })

  it('non porta mai fuori da Plancia', async () => {
    await apri('//altro.example')
    expect(accedi).toHaveBeenCalledWith('sestante', '/accesso/ritorno?next=%2F')
  })

  it('se il ruolo è già riconfermato non ripassa da Sestante', async () => {
    const { vai } = await apri('/edizioni', [])
    expect(accedi).not.toHaveBeenCalled()
    expect(vai).toHaveBeenCalledWith('/edizioni')
  })

  it('con modifiche in coda chiede prima conferma', async () => {
    coda.value = 2
    const { vai } = await apri('/admin/')
    expect(richiestaConferma.value?.messaggio).toContain('2 modifiche')
    richiestaConferma.value?.risolvi(false)
    await flushPromises()
    expect(accedi).not.toHaveBeenCalled()
    expect(vai).toHaveBeenCalledWith({ name: 'home' })
  })
})
