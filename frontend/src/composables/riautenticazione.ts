/**
 * Riautenticazione per le operazioni sensibili (MFA, passkey, aggiornamento del server…).
 * allauth risponde 401 con il flusso `reauthenticate`/`mfa_reauthenticate`; le API di Plancia
 * 401 con `riautenticazione_richiesta: true`. In entrambi i casi la SPA chiede password o
 * codice nella finestra di `RiautenticazioneDialogo.vue` e ripete l'operazione.
 */
import { ref } from 'vue'

import { allauth, type RispostaAllauth } from '@/api/allauth'
import { api, ErroreApi } from '@/api/http'
import { conferma } from '@/composables/conferma'

/** Richiesta in corso, letta dalla finestra (montata una sola volta in App.vue). */
export const richiestaRiautenticazione = ref<{
  conCodice: boolean
  risolvi: (ok: boolean) => void
} | null>(null)

function chiedi(conCodice: boolean): Promise<boolean> {
  return new Promise((risolvi) => {
    richiestaRiautenticazione.value = { conCodice, risolvi }
  })
}

export async function confermaRiautenticazione(segreto: string, conCodice: boolean): Promise<string> {
  const r = conCodice ? await allauth.mfaRiautentica(segreto) : await allauth.riautentica(segreto)
  return r.status === 200 ? '' : (r.errors?.[0]?.message ?? 'Verifica non riuscita.')
}

function richiedeRiautenticazione(r: RispostaAllauth): 'password' | 'codice' | null {
  if (r.status !== 401) return null
  const flussi = r.data?.flows?.map((f) => f.id) ?? []
  if (flussi.includes('reauthenticate')) return 'password'
  if (flussi.includes('mfa_reauthenticate')) return 'codice'
  return null
}

/** Esegue un'operazione di allauth; se serve, riautentica e la ripete una volta. */
export async function conRiautenticazioneAllauth<T>(
  operazione: () => Promise<RispostaAllauth<T>>,
): Promise<RispostaAllauth<T>> {
  const r = await operazione()
  const tipo = richiedeRiautenticazione(r)
  if (!tipo) return r
  if (!(await chiedi(tipo === 'codice'))) return r
  return operazione()
}

/**
 * Tipo di verifica per un 401 di Plancia: dai `flussi` allauth della risposta (password se
 * disponibile, altrimenti codice MFA); `null` se l'utente non ne ha (es. entrato con SSO
 * senza password né MFA: deve rifare l'accesso). Senza `flussi` si chiede la password.
 */
export function tipoRiautenticazione(flussi: { id?: string }[] | undefined): 'password' | 'codice' | null {
  if (!Array.isArray(flussi)) return 'password'
  const id = flussi.map((f) => f.id)
  if (id.includes('reauthenticate')) return 'password'
  if (id.includes('mfa_reauthenticate')) return 'codice'
  return null
}

/**
 * Conferma dell'identità con Sestante (D-11): il browser ci va e torna sulla pagina di prima, dove
 * l'operazione si ripete. `false` se l'utente rinuncia; altrimenti la pagina viene lasciata.
 */
async function confermaConSestante(): Promise<boolean> {
  const ok = await conferma(
    'Per questa operazione conferma la tua identità con Sestante. Poi torni qui e la ripeti.',
    { titolo: 'Conferma la tua identità', testoConferma: 'Vai a Sestante' },
  )
  if (!ok) return false
  const { url } = await api.post<{ url: string }>('/aggiornamenti/conferma-sestante')
  // Tornando indietro con il browser la pagina sarebbe quella bloccata in attesa: si rilegge
  window.addEventListener('pageshow', (e) => e.persisted && window.location.reload(), { once: true })
  window.location.assign(url)
  return true
}

/** Come sopra per le API di Plancia (`riautenticazione_richiesta` in un 401). */
export async function conRiautenticazione<T>(operazione: () => Promise<T>): Promise<T> {
  try {
    return await operazione()
  } catch (e) {
    const corpo =
      e instanceof ErroreApi ? (e.corpo as { riautenticazione_richiesta?: boolean; flussi?: { id?: string }[] } | null) : null
    if (!(e instanceof ErroreApi) || e.stato !== 401 || !corpo?.riautenticazione_richiesta) throw e
    if (corpo.flussi?.some((f) => f.id === 'sestante')) {
      if (await confermaConSestante()) return new Promise<T>(() => undefined) // si sta lasciando la pagina
      throw e
    }
    const tipo = tipoRiautenticazione(corpo.flussi)
    if (!tipo) {
      throw new ErroreApi(401, 'Per confermare questa operazione esci e rientra in Plancia, poi riprova entro 5 minuti.', {}, corpo)
    }
    if (!(await chiedi(tipo === 'codice'))) throw e
    return operazione()
  }
}
