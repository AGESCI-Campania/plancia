import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { router } from '@/router'
import { useSessioneStore } from '@/stores/sessione'
import AvvioSsoView from '@/views/auth/AvvioSsoView.vue'

const accediConProvider = vi.fn()
vi.mock('@/api/allauth', async (originale) => ({
  ...(await originale<typeof import('@/api/allauth')>()),
  accediConProvider: (...a: unknown[]) => accediConProvider(...a),
}))

const scadenza = 'path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT'

describe('/accesso/sso', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useSessioneStore().caricata = true
    accediConProvider.mockReset()
    document.cookie = `csrftoken=; ${scadenza}`
    window.history.replaceState(null, '', '/accesso/sso')
  })

  it('senza sessione apre la vista di avvio, e /accesso resta la pagina di login', async () => {
    await router.push('/accesso/sso')
    expect(router.currentRoute.value.name).toBe('accesso-sso')
    await router.push('/accesso')
    expect(router.currentRoute.value.name).toBe('accesso')
  })

  it('con una sessione attiva va alla home senza un nuovo login', async () => {
    useSessioneStore().me = { id: 1, mfa_da_configurare: false } as never
    await router.push('/accesso/sso')
    expect(router.currentRoute.value.name).toBe('home')
    expect(accediConProvider).not.toHaveBeenCalled()
  })

  it('avvia Sestante una volta e lascia /accesso nella cronologia', async () => {
    document.cookie = 'csrftoken=abc; path=/'
    const w = mount(AvvioSsoView, { global: { plugins: [router] } })
    await flushPromises()
    expect(accediConProvider).toHaveBeenCalledExactlyOnceWith('sestante')
    expect(window.location.pathname).toBe('/accesso')
    expect(w.text()).toContain('Accesso in corso…')
    expect(w.find('a').attributes('href')).toBe('/accesso')
    w.unmount()
  })

  it('senza cookie CSRF non invia il modulo e spiega cosa fare', async () => {
    const w = mount(AvvioSsoView, { global: { plugins: [router] } })
    await flushPromises()
    expect(accediConProvider).not.toHaveBeenCalled()
    expect(w.find('[role="alert"]').text()).toContain('riprova')
    expect(w.find('a').attributes('href')).toBe('/accesso')
    w.unmount()
  })
})
