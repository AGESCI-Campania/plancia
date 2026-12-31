<script setup lang="ts">
/** Scelta dell'esito con pulsanti ben visibili e note facoltative. */
import { nextTick, ref, useId, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    domanda: string
    esiti: readonly { valore: string; etichetta: string }[]
    testoInvio: string
    esitoIniziale?: string | null
    noteIniziali?: string
    /** Esito proposto dalla Pattuglia GV: segnato accanto alla scelta. */
    proposto?: string | null
    inCorso?: boolean
  }>(),
  { esitoIniziale: '', noteIniziali: '', proposto: null, inCorso: false },
)
const emit = defineEmits<{ invia: [dati: { esito: string; note: string }] }>()

/** Ci sono note scritte e non inviate. */
const sporco = defineModel<boolean>('sporco', { default: false })

const id = useId()
const esito = ref(props.esitoIniziale ?? '')
const note = ref(props.noteIniziali)
const errore = ref('')
const primo = ref<HTMLElement>()
watch(
  () => [props.esitoIniziale, props.noteIniziali],
  () => {
    esito.value = props.esitoIniziale ?? ''
    note.value = props.noteIniziali
  },
)

watch(note, (n) => (sporco.value = n.trim() !== props.noteIniziali.trim()))

function invia(): void {
  errore.value = esito.value ? '' : 'Scegli un esito.'
  if (!errore.value) emit('invia', { esito: esito.value, note: note.value.trim() })
  else void nextTick(() => primo.value?.querySelector('input')?.focus())
}
</script>

<template>
  <form novalidate @submit.prevent="invia">
    <fieldset ref="primo" class="mb-4" :aria-describedby="errore ? `${id}-errore` : undefined">
      <legend class="plancia-domanda mb-3">{{ domanda }}</legend>
      <label v-for="e in esiti" :key="e.valore" class="plancia-scelta">
        <input v-model="esito" type="radio" class="radio" :name="`${id}-esito`" :value="e.valore" @change="errore = ''" />
        <span>{{ e.etichetta }}<template v-if="proposto === e.valore"> (come proposto)</template></span>
      </label>
      <p v-if="errore" :id="`${id}-errore`" class="fg-danger fw-semibold mb-0" role="alert">{{ errore }}</p>
    </fieldset>
    <div class="mb-4">
      <label :for="`${id}-note`" class="form-label">Note <span class="fw-normal fg-2">(facoltative)</span></label>
      <textarea :id="`${id}-note`" v-model="note" class="form-control plancia-testo-lungo" rows="4" />
    </div>
    <button type="submit" class="btn btn-solid theme-primary plancia-btn-largo" :disabled="inCorso">
      <span v-if="inCorso" class="spinner-border spinner-sm me-2" aria-hidden="true" />{{ testoInvio }}
    </button>
  </form>
</template>
