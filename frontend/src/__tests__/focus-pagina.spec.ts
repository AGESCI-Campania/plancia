import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, nextTick, onMounted, ref } from 'vue'
import { createMemoryHistory, createRouter, RouterView, type Router } from 'vue-router'

import { ATTESA_MS, installaFocusPagina } from '@/composables/focusPagina'

const caricata = ref(false)
const Pagina = (titolo: string) => defineComponent(() => () => h('h1', titolo))
const Lenta = defineComponent(() => () => (caricata.value ? h('h1', 'Lenta') : h('p', 'attendi')))
const ConCampo = defineComponent(() => {
  const campo = ref<HTMLInputElement>()
  onMounted(() => campo.value?.focus())
  return () => h('div', [h('h1', 'Campo'), h('input', { ref: campo })])
})

let router: Router
let wrapper: VueWrapper

const titolo = () => document.querySelector('h1')
async function vai(to: string): Promise<void> {
  await router.push(to)
  await flushPromises()
  await nextTick()
}

describe('focus al cambio pagina', () => {
  beforeEach(async () => {
    caricata.value = false
    router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', component: Pagina('Home') },
        { path: '/altra', component: Pagina('Altra') },
        { path: '/lenta', component: Lenta },
        { path: '/campo', component: ConCampo },
      ],
    })
    installaFocusPagina(router)
    await router.push('/')
    wrapper = mount(
      { render: () => h('main', [h(RouterView)]) },
      { global: { plugins: [router] }, attachTo: document.body },
    )
    await flushPromises()
  })
  afterEach(() => {
    wrapper.unmount()
    vi.useRealTimers()
  })

  it('non agisce al primo caricamento né se cambiano solo query o hash', async () => {
    expect(document.activeElement).toBe(document.body)
    await vai('/?q=1')
    await vai('/?q=1#sotto')
    expect(document.activeElement).toBe(document.body)
  })

  it('porta il focus sull’h1 della nuova pagina', async () => {
    await vai('/altra')
    expect(titolo()?.textContent).toBe('Altra')
    expect(document.activeElement).toBe(titolo())
    expect(titolo()?.getAttribute('tabindex')).toBe('-1')
  })

  it('aspetta l’h1 che arriva dopo il caricamento', async () => {
    await vai('/lenta')
    expect(titolo()).toBeNull()
    caricata.value = true
    await flushPromises()
    expect(document.activeElement).toBe(titolo())
  })

  it('smette di aspettare dopo il limite', async () => {
    vi.useFakeTimers()
    await vai('/lenta')
    vi.advanceTimersByTime(ATTESA_MS + 1)
    caricata.value = true
    await flushPromises()
    expect(document.activeElement).toBe(document.body)
  })

  it('non sposta il focus se l’utente intanto agisce', async () => {
    await vai('/lenta')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab' }))
    caricata.value = true
    await flushPromises()
    expect(document.activeElement).toBe(document.body)
  })

  it('non ruba il focus a un campo scelto dalla vista', async () => {
    await vai('/campo')
    expect(document.activeElement?.tagName).toBe('INPUT')
  })
})
