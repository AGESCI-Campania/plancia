<script setup lang="ts">
/** Le tre fasi come filtro: un tocco mostra solo quei diari, un altro li rimostra tutti. */
import { computed } from 'vue'

import { faseDegliStati, FASI } from '@/composables/fasi'

const props = defineProps<{
  /** Diari per stato, se si conoscono: il numero compare sopra il nome della fase. */
  conteggi?: { stato: string; totale: number }[]
}>()
/** Stati filtrati; vuoto = tutti. */
const stati = defineModel<string[]>({ required: true })

const attiva = computed(() => faseDegliStati(stati.value)?.chiave)
const quanti = (degli: string[]) =>
  props.conteggi?.filter((c) => degli.includes(c.stato)).reduce((n, c) => n + c.totale, 0)
</script>

<template>
  <div class="plancia-fasi" role="group" aria-label="Filtra per fase">
    <button
      v-for="f in FASI"
      :key="f.chiave"
      type="button"
      :aria-pressed="attiva === f.chiave"
      @click="stati = attiva === f.chiave ? [] : [...f.stati]"
    >
      <strong v-if="conteggi">{{ quanti(f.stati) }}</strong>
      {{ f.etichetta }}
    </button>
  </div>
</template>
