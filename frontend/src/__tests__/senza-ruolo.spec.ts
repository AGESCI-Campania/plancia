import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import type { Me } from '@/api/tipi'
import { vociMenu } from '@/layouts/menu'
import { useSessioneStore } from '@/stores/sessione'
import HomeView from '@/views/HomeView.vue'

const me = { ruolo: { chiave: '', etichetta: 'Nessun ruolo' }, ruoli_attivi: [], menu: {} } as unknown as Me

describe('account senza ruolo valido', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('la Home lo spiega e non mostra i diari', () => {
    useSessioneStore().me = me
    const pagina = mount(HomeView, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' }, HomeAdulti: true, HomeSquadriglia: true } },
    })
    expect(pagina.get('h1').text()).toContain('non ha un ruolo attivo')
    expect(pagina.find('home-adulti-stub').exists()).toBe(false)
  })

  it('nel menu restano solo Home e Messaggi', () => {
    expect(vociMenu(me).flatMap((s) => s.voci.map((v) => v.to))).toEqual(['/', '/helpdesk'])
  })
})
