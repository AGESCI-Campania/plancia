import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/http'
import type { Sito } from '@/api/tipi'
import { versioneInferiore } from '@/pwa/aggiornamento'

const CHIAVE_COPIA = 'plancia:sito'
/** Ogni quanto, tornando nell'app, si richiede la versione minima. */
const PAUSA_MINIMA_MS = 15 * 60_000

/**
 * Dati pubblici del sito (`/api/v1/sito`): titolo, footer, manutenzione, provider di login e
 * versione del server. Una copia resta nel browser per mostrare titolo e footer offline, ma
 * `versioneServer` è solo quella appena letta dal server: una copia vecchia non deve far
 * credere che ci sia (o non ci sia) un aggiornamento.
 */
export const useSitoStore = defineStore('sito', () => {
  const sito = ref<Sito | null>(leggiCopia())
  const versioneServer = ref('')
  /** Sotto questa versione l'app va aggiornata (D-10); vuota finché il server non la dice. */
  const versioneMinima = ref('')
  const troppoVecchia = computed(() => versioneInferiore(__VERSIONE_APP__, versioneMinima.value))
  let chiestaAlle = 0

  async function carica(): Promise<void> {
    chiestaAlle = Date.now()
    try {
      const dati = await api.get<Sito>('/sito')
      sito.value = dati
      versioneServer.value = dati.versione ?? ''
      versioneMinima.value = dati.versione_minima ?? ''
      try {
        localStorage.setItem(CHIAVE_COPIA, JSON.stringify(dati))
      } catch {
        // spazio pieno o storage bloccato: la copia è solo una comodità
      }
    } catch {
      versioneServer.value = ''
    }
  }

  /** L'app può restare aperta per giorni: al ritorno si richiede solo la versione minima. */
  function seguiVersioneMinima(): void {
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState !== 'visible' || Date.now() - chiestaAlle < PAUSA_MINIMA_MS) return
      chiestaAlle = Date.now()
      api
        .get<Sito>('/sito')
        .then((dati) => (versioneMinima.value = dati.versione_minima ?? ''))
        .catch(() => {})
    })
  }

  return { sito, versioneServer, versioneMinima, troppoVecchia, carica, seguiVersioneMinima }
})

function leggiCopia(): Sito | null {
  try {
    const testo = localStorage.getItem(CHIAVE_COPIA)
    return testo ? (JSON.parse(testo) as Sito) : null
  } catch {
    return null
  }
}
