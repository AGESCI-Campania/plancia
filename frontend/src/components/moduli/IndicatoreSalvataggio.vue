<script setup lang="ts">
/**
 * Striscia in testa alla pagina del passo, visibile scorrendo: dice se quello che si scrive è
 * al sicuro. Si salva da solo: un pulsante compare solo se il salvataggio non è riuscito.
 */
import { computed, ref, watch } from 'vue'

import IconaBs from '@/components/IconaBs.vue'
import type { StatoSalvataggio } from '@/composables/moduloDiario'

const props = defineProps<{
  stato: StatoSalvataggio
  ultimoSalvataggio: Date | null
  inRipetizione: boolean
  solaLettura: boolean
  /** Ci sono modifiche al sicuro sul dispositivo, in attesa della rete. */
  sulDispositivo?: boolean
}>()
defineEmits<{ ripeti: [] }>()

const SALVATAGGIO = 'Salvataggio…'

const descrizione = computed(() => {
  if (props.solaLettura) return { icona: 'lock', testo: 'Puoi solo leggere', colore: 'fg-2' }
  switch (props.stato) {
    case 'da_salvare':
    case 'salvataggio':
      return { icona: 'arrow-repeat', testo: SALVATAGGIO, colore: 'fg-2' }
    case 'errore':
      return {
        icona: 'exclamation-triangle-fill',
        testo: props.inRipetizione ? 'Non ancora salvato: riproviamo tra poco' : 'Non salvato',
        colore: 'fg-danger',
      }
    case 'non_valido':
      return { icona: 'exclamation-circle-fill', testo: 'Non salvato: correggi le risposte segnate in rosso', colore: 'fg-danger' }
    case 'conflitto':
      return { icona: 'exclamation-octagon-fill', testo: 'Cambiato da un altro dispositivo', colore: 'fg-danger' }
    default:
      if (props.sulDispositivo)
        return { icona: 'cloud-upload', testo: 'Salvato sul dispositivo: parte quando torni in rete', colore: 'fg-2' }
      return props.ultimoSalvataggio
        ? { icona: 'check-circle-fill', testo: 'Salvato', colore: 'fg-success' }
        : { icona: 'check-circle', testo: 'Si salva da solo mentre scrivi', colore: 'fg-success' }
  }
})

// Ai lettori di schermo solo gli esiti, non ogni «Salvataggio…» mentre si scrive
const annuncio = ref('')
watch(
  () => descrizione.value.testo,
  (testo) => {
    if (testo !== SALVATAGGIO) annuncio.value = testo
  },
)
</script>

<template>
  <div class="plancia-salvataggio d-flex align-items-center gap-3">
    <span class="d-inline-flex align-items-center gap-2 fw-semibold" :class="descrizione.colore" data-testid="salvataggio">
      <IconaBs :nome="descrizione.icona" />{{ descrizione.testo }}
    </span>
    <span class="visually-hidden" role="status">{{ annuncio }}</span>
    <button
      v-if="!solaLettura && stato === 'errore'"
      type="button"
      class="btn btn-solid theme-primary btn-sm ms-auto"
      @click="$emit('ripeti')"
    >
      Riprova ora
    </button>
  </div>
</template>
