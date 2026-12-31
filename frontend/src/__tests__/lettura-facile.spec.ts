import { beforeEach, describe, expect, it, vi } from 'vitest'

const CHIAVE = 'plancia:lettura-facile'
const attiva = () => document.documentElement.classList.contains('plancia-lettura-facile')

describe('lettura facile', () => {
  beforeEach(() => {
    vi.resetModules()
    vi.restoreAllMocks()
    localStorage.clear()
    document.documentElement.className = ''
  })

  it('è spenta di default e non scrive nulla', async () => {
    const { letturaFacile } = await import('@/composables/letturaFacile')
    expect(letturaFacile.value).toBe(false)
    expect(attiva()).toBe(false)
    expect(localStorage.getItem(CHIAVE)).toBeNull()
  })

  it('applica all’avvio la preferenza salvata', async () => {
    localStorage.setItem(CHIAVE, '1')
    await import('@/composables/letturaFacile')
    expect(attiva()).toBe(true)
  })

  it('salva e applica i cambi', async () => {
    const { letturaFacile } = await import('@/composables/letturaFacile')
    letturaFacile.value = true
    expect(attiva()).toBe(true)
    expect(localStorage.getItem(CHIAVE)).toBe('1')
    letturaFacile.value = false
    expect(attiva()).toBe(false)
    expect(localStorage.getItem(CHIAVE)).toBe('0')
  })

  it('funziona anche se localStorage non è disponibile', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('negato')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('negato')
    })
    const { letturaFacile } = await import('@/composables/letturaFacile')
    letturaFacile.value = true
    expect(attiva()).toBe(true)
  })
})
