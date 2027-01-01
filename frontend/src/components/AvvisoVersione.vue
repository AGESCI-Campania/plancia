<script setup lang="ts">
/**
 * Avviso fisso sotto la versione minima dell'app (D-10): non si può rimandare, ma lascia finire
 * quello che si sta facendo. Le modifiche in coda non partono da qui: il server potrebbe rifiutare
 * il formato vecchio. Restano sul dispositivo e le invia la versione nuova.
 */
import { ref } from 'vue'

import { useOnline } from '@/composables/online'
import { aggiornaOra } from '@/pwa/aggiornamento'
import { useSitoStore } from '@/stores/sito'

const sito = useSitoStore()
const online = useOnline()
const inCorso = ref(false)

async function aggiorna(): Promise<void> {
  inCorso.value = true
  try {
    await aggiornaOra()
  } finally {
    inCorso.value = false
  }
}
</script>

<template>
  <div v-if="sito.troppoVecchia && online" class="alert theme-warning plancia-avviso-versione" role="alert">
    <span>Questa versione di Plancia non va più bene: finisci quello che stai facendo e aggiorna.</span>
    <button type="button" class="btn btn-solid theme-primary" :disabled="inCorso" @click="aggiorna">
      <span v-if="inCorso" class="spinner-border spinner-sm me-2" aria-hidden="true" />Aggiorna
    </button>
  </div>
</template>
