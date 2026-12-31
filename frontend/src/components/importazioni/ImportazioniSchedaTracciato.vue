<script setup lang="ts">
/**
 * Passi 2 e 3 del percorso di import: che file serve, poi scelta del file (con controllo
 * dell'estensione), edizione dove serve e avvio. L'import gira in background: il 202 porta il
 * messaggio da mostrare. Il passo 3 resta montato, così tornando indietro il file non si perde.
 */
import { computed, ref, useId, useTemplateRef } from 'vue'

import { ErroreApi, richiesta, type ErroriCampo } from '@/api/http'
import IconaBs from '@/components/IconaBs.vue'
import {
  chiedeEdizione,
  descrizione,
  etichettaEdizione,
  validaLancio,
  type EdizioneBreve,
  type EsitoLancio,
  type Tracciato,
} from '@/components/importazioni/importazioni'
import { useAvvisiStore } from '@/stores/avvisi'

const props = defineProps<{ tracciato: Tracciato; passo: 2 | 3; edizioni: EdizioneBreve[] }>()
const emit = defineEmits<{ avviato: [esito: EsitoLancio]; avanti: []; indietro: [] }>()

const avvisi = useAvvisiStore()
const id = useId()
const info = computed(() => descrizione(props.tracciato.chiave))
const conEdizione = computed(() => chiedeEdizione(props.tracciato))

const inputFile = useTemplateRef<HTMLInputElement>('inputFile')
const file = ref<File | null>(null)
const edizionePk = ref('')
const errori = ref<ErroriCampo>({})
const erroreGenerale = ref('')
const inCorso = ref(false)

function sceltoFile(evento: Event): void {
  file.value = (evento.target as HTMLInputElement).files?.[0] ?? null
  // Controllo immediato dell'estensione, prima ancora di premere "Importa"
  const e = validaLancio(props.tracciato, file.value, edizionePk.value)
  errori.value = file.value && e.file ? { file: e.file } : {}
}

async function avvia(): Promise<void> {
  erroreGenerale.value = ''
  errori.value = validaLancio(props.tracciato, file.value, edizionePk.value)
  if (Object.keys(errori.value).length) return
  const dati = new FormData()
  dati.append('file', file.value as File)
  if (edizionePk.value) dati.append('edizione_pk', edizionePk.value)
  inCorso.value = true
  try {
    const esito = await richiesta<EsitoLancio>(
      `/api/v1/importazioni/lancia/${encodeURIComponent(props.tracciato.chiave)}`,
      { metodo: 'POST', corpo: dati },
    )
    avvisi.mostra(esito.messaggio, 'success', 8000)
    file.value = null
    edizionePk.value = ''
    if (inputFile.value) inputFile.value.value = ''
    emit('avviato', esito)
  } catch (e) {
    if (e instanceof ErroreApi) {
      errori.value = e.errori
      const campi = ['file', 'edizione_pk']
      const altri = Object.entries(e.errori).filter(([k]) => !campi.includes(k)).flatMap(([, v]) => v)
      erroreGenerale.value = altri.join(' ') || (Object.keys(e.errori).length ? '' : e.message)
    } else erroreGenerale.value = 'Errore imprevisto.'
  } finally {
    inCorso.value = false
  }
}
</script>

<template>
  <div>
    <div v-if="passo === 2">
      <p>{{ info.origine }} Il file deve finire con <strong>{{ tracciato.estensione }}</strong>.</p>
      <template v-if="info.colonne">
        <p class="mb-1">Aprilo e controlla che ci siano queste voci, scritte così:</p>
        <ul>
          <li v-for="c in info.colonne" :key="c">{{ c }}</li>
        </ul>
      </template>
      <p>Non c’è un modello da scaricare: usa il file così come esce dal programma.</p>
      <div class="d-flex flex-wrap gap-3 mt-4">
        <button type="button" class="btn btn-outline theme-secondary" @click="emit('indietro')">Indietro</button>
        <button type="button" class="btn btn-solid theme-primary" @click="emit('avanti')">Il file è pronto, avanti</button>
      </div>
    </div>

    <form v-show="passo === 3" novalidate @submit.prevent="avvia">
      <div v-if="conEdizione" class="mb-4">
        <label :for="`${id}-edizione`" class="form-label">
          Edizione<span v-if="tracciato.edizione_obbligatoria"> (obbligatoria)</span>
        </label>
        <select
          :id="`${id}-edizione`"
          v-model="edizionePk"
          class="form-control"
          :class="{ 'is-invalid': errori.edizione_pk?.length }"
          :required="tracciato.edizione_obbligatoria"
          :aria-describedby="`${id}-edizione-aiuto${errori.edizione_pk?.length ? ` ${id}-edizione-err` : ''}`"
        >
          <option value="">
            {{ tracciato.edizione_obbligatoria ? 'Scegli l’edizione' : (info.edizioneVuota ?? 'Nessuna') }}
          </option>
          <option v-for="ed in edizioni" :key="ed.id" :value="String(ed.id)">
            {{ etichettaEdizione(ed) }} ({{ ed.stato_display }})
          </option>
        </select>
        <div :id="`${id}-edizione-aiuto`" class="form-text">I diari finiscono in questa edizione.</div>
        <div v-if="errori.edizione_pk?.length" :id="`${id}-edizione-err`" class="invalid-feedback d-block">
          {{ errori.edizione_pk.join(' ') }}
        </div>
      </div>

      <div class="mb-4">
        <label :for="`${id}-file`" class="form-label">File {{ tracciato.estensione }}</label>
        <input
          :id="`${id}-file`"
          ref="inputFile"
          type="file"
          name="file"
          :accept="tracciato.estensione"
          class="form-control"
          :class="{ 'is-invalid': errori.file?.length }"
          required
          :aria-describedby="errori.file?.length ? `${id}-file-err` : undefined"
          @change="sceltoFile"
        />
        <div v-if="errori.file?.length" :id="`${id}-file-err`" class="invalid-feedback d-block">
          {{ errori.file.join(' ') }}
        </div>
      </div>

      <div v-if="erroreGenerale" class="alert theme-danger" role="alert">{{ erroreGenerale }}</div>

      <div class="d-flex flex-wrap gap-3">
        <button type="button" class="btn btn-outline theme-secondary" @click="emit('indietro')">Indietro</button>
        <button type="submit" class="btn btn-solid theme-primary" :disabled="inCorso">
          <span v-if="inCorso" class="spinner-border spinner-sm me-1" aria-hidden="true" />
          <IconaBs v-else nome="upload" class="me-1" />Importa il file
        </button>
      </div>
    </form>
  </div>
</template>
