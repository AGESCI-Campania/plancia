<script setup lang="ts">
/** Home di chi non ha un ruolo valido: mai avuto, revocato o scaduto. */
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
// Il ruolo c'è ma va riletto da Sestante: il pulsante è nell'avviso in alto
const daRiverificare = computed(() => Boolean(sessione.me?.ruoli_da_riverificare?.length))
</script>

<template>
  <div v-if="daRiverificare" class="plancia-colonna">
    <h1 class="mb-3">Entra con Sestante per continuare</h1>
    <p>Il tuo ruolo arriva da Sestante, che lo conferma quando entri da lì. Usa il pulsante in alto.</p>
    <p>Di solito non serve ridare la password, se hai già fatto l'accesso a Sestante.</p>
  </div>
  <div v-else class="plancia-colonna">
    <h1 class="mb-3">Il tuo account non ha un ruolo attivo</h1>
    <p>Per questo non vedi i diari. Può succedere quando il ruolo è scaduto o non è ancora stato assegnato.</p>
    <p>Se hai ricevuto un invito per email, apri il link che contiene. Altrimenti scrivi alla Segreteria regionale.</p>
    <RouterLink to="/helpdesk/nuovo" class="btn btn-solid theme-primary">Scrivi alla Segreteria</RouterLink>
  </div>
</template>
