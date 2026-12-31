import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import CampoForm from '@/components/CampoForm.vue'
import { focusPrimoErrore } from '@/composables/focusErrore'

describe('CampoForm', () => {
  it('senza errori non è invalido e collega solo l’aiuto', () => {
    const w = mount(CampoForm, { props: { etichetta: 'Codice', aiuto: 'Quattro cifre' } })
    const input = w.get('input')
    expect(input.attributes('aria-invalid')).toBeUndefined()
    const id = input.attributes('id')
    expect(input.attributes('aria-describedby')).toBe(`${id}-aiuto`)
  })

  it('con errori segna il campo e collega aiuto ed errori', async () => {
    const w = mount(CampoForm, {
      props: {
        etichetta: 'Password',
        tipo: 'password',
        aiuto: 'Almeno 8',
        errori: ['Troppo corta'],
      },
    })
    const input = w.get('input')
    const id = input.attributes('id')
    expect(input.attributes('aria-invalid')).toBe('true')
    expect(input.attributes('aria-describedby')).toBe(`${id}-aiuto ${id}-errori`)
    expect(w.get(`[id="${id}-errori"]`).text()).toBe('Troppo corta')
    expect(w.get('.invalid-feedback').classes()).toContain('d-block')
    await w.setProps({ errori: [], aiuto: '' })
    expect(input.attributes('aria-describedby')).toBeUndefined()
  })

  it('dopo un invio rifiutato va al primo campo con errore', () => {
    const w = mount(
      {
        components: { CampoForm },
        template: `<form><CampoForm etichetta="A" /><CampoForm etichetta="B" :errori="['no']" />
          <CampoForm etichetta="C" :errori="['no']" /></form>`,
      },
      { attachTo: document.body },
    )
    focusPrimoErrore(w.element as HTMLElement)
    expect(document.activeElement).toBe(w.findAll('input')[1]!.element)
    w.unmount()
  })
})
