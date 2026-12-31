<script setup lang="ts">
/**
 * Campo di un modulo del diario: testo, area di testo (con contatore vicino al limite), data,
 * email, telefono, link o scelta; etichetta, aiuto, errori del server, sola lettura.
 * Con `domanda` testo, aiuto e spunti arrivano da `domande.ts`; con `campo` l'`id` è fisso,
 * così l'elenco delle risposte mancanti può portarci.
 */
import { computed, useId } from 'vue'

import { idCampo, type Domanda } from '@/domande'

const valore = defineModel<string | null | undefined>({ default: '' })
const props = withDefaults(
  defineProps<{
    etichetta?: string
    domanda?: Domanda
    /** Nome del campo nell'API. */
    campo?: string
    /** Aggiunge «(se volete)» all'etichetta. */
    facoltativo?: boolean
    tipo?: 'text' | 'email' | 'tel' | 'url' | 'date' | 'textarea' | 'select'
    opzioni?: { valore: string; etichetta: string }[]
    /** Voce vuota in testa alla scelta (es. "— Scegli —"). */
    vuota?: string
    maxlength?: number
    righe?: number
    aiuto?: string
    segnaposto?: string
    errori?: string[]
    solaLettura?: boolean
    /** Testo del badge accanto all'etichetta (es. "solo staff"). */
    badge?: string
    autocomplete?: string
    etichettaNascosta?: boolean
  }>(),
  {
    etichetta: '',
    domanda: undefined,
    campo: undefined,
    facoltativo: false,
    tipo: 'text',
    opzioni: () => [],
    vuota: undefined,
    maxlength: undefined,
    righe: 4,
    aiuto: '',
    segnaposto: '',
    errori: () => [],
    solaLettura: false,
    badge: '',
    autocomplete: 'off',
    etichettaNascosta: false,
  },
)
const idCasuale = useId()
const id = computed(() => (props.campo ? idCampo(props.campo) : idCasuale))
const testoAiuto = computed(() => props.aiuto || props.domanda?.aiuto || '')

const testo = computed({
  get: () => valore.value ?? '',
  // Le date vuote vanno al server come null
  set: (v: string) => (valore.value = props.tipo === 'date' && v === '' ? null : v),
})
const lunghezza = computed(() => (valore.value ?? '').length)
const mostraContatore = computed(
  () => props.maxlength !== undefined && !props.solaLettura && lunghezza.value >= props.maxlength * 0.8,
)
const descrittori = computed(
  () => [testoAiuto.value ? `${id.value}-aiuto` : '', props.errori.length ? `${id.value}-errori` : ''].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div class="form-field">
    <label :for="id" class="form-label" :class="{ 'visually-hidden': etichettaNascosta }">
      {{ etichetta || domanda?.testo }}
      <span v-if="facoltativo || domanda?.facoltativa" class="fw-normal fg-2">(se volete)</span>
      <span v-if="badge" class="badge theme-secondary ms-1 fw-normal">{{ badge }}</span>
    </label>
    <p v-if="testoAiuto" :id="`${id}-aiuto`" class="form-text mt-0 mb-2">{{ testoAiuto }}</p>
    <textarea
      v-if="tipo === 'textarea'"
      :id="id"
      v-model="testo"
      class="form-control plancia-testo-lungo"
      :class="{ 'is-invalid': errori.length }"
      :rows="righe"
      :maxlength="maxlength"
      :placeholder="segnaposto || undefined"
      :readonly="solaLettura"
      :aria-invalid="errori.length ? 'true' : undefined"
      :aria-describedby="descrittori"
    />
    <select
      v-else-if="tipo === 'select'"
      :id="id"
      v-model="testo"
      class="form-control"
      :class="{ 'is-invalid': errori.length }"
      :disabled="solaLettura"
      :aria-invalid="errori.length ? 'true' : undefined"
      :aria-describedby="descrittori"
    >
      <option v-if="vuota !== undefined" value="">{{ vuota }}</option>
      <!-- Valore salvato non più tra le scelte: resta visibile invece di sparire -->
      <option v-if="testo && !opzioni.some((o) => o.valore === testo)" :value="testo">{{ testo }}</option>
      <option v-for="o in opzioni" :key="o.valore" :value="o.valore">{{ o.etichetta }}</option>
    </select>
    <input
      v-else
      :id="id"
      v-model="testo"
      :type="tipo"
      class="form-control"
      :class="{ 'is-invalid': errori.length }"
      :maxlength="maxlength"
      :placeholder="segnaposto || undefined"
      :readonly="solaLettura"
      :autocomplete="autocomplete"
      :inputmode="tipo === 'tel' ? 'tel' : tipo === 'email' ? 'email' : tipo === 'url' ? 'url' : undefined"
      :aria-invalid="errori.length ? 'true' : undefined"
      :aria-describedby="descrittori"
    />
    <div v-if="mostraContatore" class="form-text text-end" aria-live="polite">{{ lunghezza }} / {{ maxlength }}</div>
    <div v-if="errori.length" :id="`${id}-errori`" class="invalid-feedback">
      <div v-for="e in errori" :key="e">{{ e }}</div>
    </div>
    <details v-if="domanda?.spunti && !solaLettura" class="plancia-spunti">
      <summary>Non sai da dove iniziare?</summary>
      <ul>
        <li v-for="s in domanda.spunti" :key="s">{{ s }}</li>
      </ul>
    </details>
  </div>
</template>
