import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { api } from '@/api/http'
import { useAvvisiStore } from '@/stores/avvisi'
import Vista from '@/views/impostazioni/ImpostazioniAggiornamentiView.vue'

async function apri(query: string) {
  setActivePinia(createPinia())
  vi.spyOn(api, 'get').mockImplementation((p: string) =>
    Promise.resolve(
      p === '/aggiornamenti'
        ? { installata: '1.0.0', ultima: { versione: 'v2.0.0', note: '' }, aggiornamento_disponibile: true, richiesta_in_corso: null }
        : { items: [], count: 0 },
    ),
  )
  const mostra = vi.spyOn(useAvvisiStore(), 'mostra')
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Vista }] })
  await router.push(`/${query}`)
  const pagina = mount(Vista, { global: { plugins: [router] } })
  await flushPromises()
  return { testo: pagina.text(), mostra, router }
}

describe('ritorno da Sestante', () => {
  afterEach(() => vi.restoreAllMocks())

  it('identità confermata', async () => {
    const { testo, mostra, router } = await apri('?confermata=1')
    expect(testo).toContain('Identità confermata')
    expect(mostra).not.toHaveBeenCalled()
    expect(router.currentRoute.value.query).toEqual({})
  })

  it('conferma annullata: lo dice e non mostra il messaggio verde', async () => {
    const { testo, mostra } = await apri('?confermata=1&error=cancelled&error_process=login')
    expect(testo).not.toContain('Identità confermata')
    expect(mostra).toHaveBeenCalledWith(expect.stringContaining('annullata'), 'warning', 8000)
  })
})
