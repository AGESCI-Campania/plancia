/** Il diario del Capo Squadriglia nell'edizione attiva: lo usano Home, menu e pagina di aiuto. */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api, type Pagina } from '@/api/http'
import type { EdizioneAttiva } from '@/api/tipi-edizioni'
import type { components } from '@/api/schema'
import type { DiarioDettaglio } from '@/composables/diarioCompilazione'
import { leggiConCopia } from '@/offline/letture'

type Riga = components['schemas']['DiarioListaSchema']

export const useDiarioSquadrigliaStore = defineStore('diario-squadriglia', () => {
  const diario = ref<DiarioDettaglio | null>(null)
  /** Letto dalla copia sul dispositivo (offline). */
  const copia = ref(false)
  const id = computed(() => diario.value?.id ?? null)

  /** Rilegge il diario; `null` se non c'è un'edizione attiva o un diario in quell'edizione. */
  async function carica(): Promise<DiarioDettaglio | null> {
    const attiva = await leggiConCopia('/edizioni/attiva', () => api.get<EdizioneAttiva>('/edizioni/attiva'))
    const edizione = attiva.dati.riepilogo?.edizione.id
    if (!edizione) return (diario.value = null)
    const elenco = await leggiConCopia(`/diari?edizione_id=${edizione}`, () =>
      api.get<Pagina<Riga>>('/diari', { edizione_id: edizione, limit: 1 }),
    )
    const riga = elenco.dati.items[0]
    if (!riga) return (diario.value = null)
    const letto = await leggiConCopia(`/diari/${riga.id}`, () => api.get<DiarioDettaglio>(`/diari/${riga.id}`))
    copia.value = letto.copia
    return (diario.value = letto.dati)
  }

  return { diario, copia, id, carica }
})
