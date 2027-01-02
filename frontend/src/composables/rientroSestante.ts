/** Ripassa da Sestante per tornare a usare un ruolo ricevuto da lì (D-12), poi va a `next`. */
import { accediConProvider } from '@/api/allauth'
import { conferma } from '@/composables/conferma'
import { inAttesa, sincronizzaCoda } from '@/offline/coda'
import { useSessioneStore } from '@/stores/sessione'

/** `false` se la persona rinuncia per non perdere le modifiche in coda. */
export async function rientraConSestante(next: string, primaDiUscire?: () => void): Promise<boolean> {
  if (inAttesa.value) await sincronizzaCoda()
  if (
    inAttesa.value &&
    !(await conferma(
      `Ci sono ${inAttesa.value} modifiche non ancora inviate su questo dispositivo. Restano solo se rientri con questo stesso account: ${useSessioneStore().me?.nome_completo}.`,
      { titolo: 'Entrare con Sestante?', testoConferma: 'Entra con Sestante' },
    ))
  )
    return false
  primaDiUscire?.()
  accediConProvider('sestante', `/accesso/ritorno?next=${encodeURIComponent(next)}`)
  return true
}
