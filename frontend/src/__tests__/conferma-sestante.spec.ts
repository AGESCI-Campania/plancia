import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, ErroreApi } from '@/api/http'
import { richiestaConferma } from '@/composables/conferma'
import { conRiautenticazione } from '@/composables/riautenticazione'

const rifiuto = new ErroreApi(401, 'Conferma', {}, { riautenticazione_richiesta: true, flussi: [{ id: 'sestante' }] })

describe('conferma dell’identità con Sestante', () => {
  const assign = vi.fn()
  beforeEach(() => vi.stubGlobal('location', { ...window.location, assign }))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
    assign.mockReset()
  })

  it('porta il browser a Sestante senza ripetere l’operazione', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ url: 'https://auth.example.test/authorize/' })
    const operazione = vi.fn().mockRejectedValue(rifiuto)
    void conRiautenticazione(operazione)
    await flushPromises()
    richiestaConferma.value!.risolvi(true)
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/aggiornamenti/conferma-sestante')
    expect(assign).toHaveBeenCalledWith('https://auth.example.test/authorize/')
    expect(operazione).toHaveBeenCalledTimes(1)
  })

  it('se si rinuncia resta sulla pagina con l’errore', async () => {
    const post = vi.spyOn(api, 'post')
    const esito = conRiautenticazione(() => Promise.reject(rifiuto))
    const atteso = expect(esito).rejects.toBe(rifiuto)
    await flushPromises()
    richiestaConferma.value!.risolvi(false)
    await atteso
    expect(post).not.toHaveBeenCalled()
    expect(assign).not.toHaveBeenCalled()
  })
})
