<script setup lang="ts">
/**
 * Copre tutto mentre l'app si aggiorna da sola (D-10). È montata a parte, anche prima dell'app:
 * vedi `pwa/aggiornamentoAutomatico.ts`. Prima dell'accesso non si sa chi la legge: parole semplici.
 */
import { onMounted, ref } from 'vue'

import type { StatoAggiornamento } from '@/pwa/aggiornamentoAutomatico'

defineProps<{ stato: StatoAggiornamento }>()
defineEmits<{ continua: [] }>()

const titolo = ref<HTMLElement>()
onMounted(() => titolo.value?.focus())
</script>

<template>
  <main class="plancia-aggiornamento" aria-labelledby="aggiornamento-titolo">
    <div class="plancia-aggiornamento__riquadro">
      <img src="/icone/icona-192.png" alt="" width="96" height="96" class="mb-5" />
      <h1 id="aggiornamento-titolo" ref="titolo" class="h4" tabindex="-1">Sto aggiornando Plancia…</h1>
      <p>Ci vuole poco. Quello che hai scritto resta al sicuro.</p>
      <div
        class="progress"
        role="progressbar"
        aria-label="Aggiornamento"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-valuenow="stato.percento ?? undefined"
      >
        <div
          class="progress-bar"
          :class="{ 'progress-bar-striped progress-bar-animated': stato.percento === null }"
          :style="{ width: `${stato.percento ?? 100}%` }"
        />
      </div>
      <p class="small mt-2 mb-0" aria-hidden="true">{{ stato.percento === null ? '&nbsp;' : `${stato.percento}%` }}</p>
      <div role="status">
        <template v-if="stato.puoContinuare">
          <p class="mt-5">La connessione è lenta. Puoi aspettare, oppure aggiornare più tardi.</p>
          <button type="button" class="btn btn-outline theme-primary" @click="$emit('continua')">
            Continua senza aggiornare
          </button>
        </template>
      </div>
    </div>
  </main>
</template>

<style scoped>
.plancia-aggiornamento {
  position: fixed;
  inset: 0;
  z-index: 10000;
  display: grid;
  place-items: center;
  padding: 1.5rem;
  overflow-y: auto;
  background: var(--bs-body-bg, #fff);
  text-align: center;
}
.plancia-aggiornamento__riquadro {
  width: 100%;
  max-width: 24rem;
}
h1:focus {
  outline: none;
}
</style>
