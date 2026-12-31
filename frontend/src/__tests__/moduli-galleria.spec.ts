import { type DOMWrapper, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'

import { ErroreApi } from '@/api/http'
import GalleriaFoto from '@/components/moduli/GalleriaFoto.vue'

const patch = vi.fn()
const foto = (id: number, didascalia = '') => ({
  id, modulo: 'missione', nome: `f${id}.jpg`, didascalia, mime: 'image/jpeg', dimensione: 1, stato_sync: 'locale',
  creato_at: '', anteprima_url: '/a', miniatura_url: '/m', download_url: '/d',
})
vi.mock('@/api/http', async (originale) => {
  const vero = await originale<typeof import('@/api/http')>()
  return { ...vero, api: { get: () => Promise.resolve([foto(1), foto(2)]), patch: (...a: unknown[]) => patch(...a) } }
})

async function monta() {
  const Pagina = { components: { GalleriaFoto }, template: '<GalleriaFoto diario-id="1" modulo="missione" puo-caricare puo-eliminare />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: Pagina }, { path: '/altra', component: { template: '<p>Altra</p>' } }],
  })
  await router.push('/')
  const w = mount(RouterView, { global: { plugins: [router] } })
  await vi.waitFor(() => expect(w.findAll('input[type=text]')).toHaveLength(2))
  return { w, router, campi: w.findAll<HTMLInputElement>('input[type=text]') }
}

/** Scrive senza uscire dal campo (`setValue` farebbe partire anche il salvataggio). */
async function scrivi(campo: DOMWrapper<HTMLInputElement>, testo: string) {
  campo.element.value = testo
  await campo.trigger('input')
}

describe('descrizioni delle foto', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    patch.mockReset()
  })

  it('se il salvataggio fallisce il testo resta nel campo', async () => {
    patch.mockRejectedValue(new ErroreApi(500, 'server giù'))
    const { w, campi } = await monta()
    await scrivi(campi[0]!, 'Noi al fiume')
    await campi[0]!.trigger('change')
    await flushPromises()
    expect(w.text()).toContain('Descrizione non salvata')
    expect(campi[0]!.element.value).toBe('Noi al fiume')
  })

  it('salvarne una non cancella quella che si sta scrivendo', async () => {
    patch.mockResolvedValue(foto(2, 'Seconda'))
    const { campi } = await monta()
    await scrivi(campi[0]!, 'Sto scriv')
    await scrivi(campi[1]!, 'Seconda')
    await campi[1]!.trigger('change')
    await flushPromises()
    expect(campi[0]!.element.value).toBe('Sto scriv')
    expect(campi[1]!.element.value).toBe('Seconda')
  })

  it('uscendo dalla pagina salva ciò che resta', async () => {
    patch.mockResolvedValue(foto(1, 'Noi'))
    const { router, campi } = await monta()
    await scrivi(campi[0]!, 'Noi')
    await router.push('/altra')
    expect(patch).toHaveBeenCalledWith('/diari/1/allegati/1', { didascalia: 'Noi' })
    expect(router.currentRoute.value.path).toBe('/altra')
  })
})
