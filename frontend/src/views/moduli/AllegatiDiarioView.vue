<script setup lang="ts">
// Foto del diario, divise per modulo (1ª impresa, 2ª impresa, missione).
import { onMounted } from 'vue'

import IconaBs from '@/components/IconaBs.vue'
import GalleriaFoto from '@/components/moduli/GalleriaFoto.vue'
import { MODULI_FOTO } from '@/components/moduli/elenco'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { useDiarioCompilazione } from '@/composables/diarioCompilazione'

const props = defineProps<{ id: string }>()
const { diario, opzioni, errore, inCorso, carica, aggiorna } = useDiarioCompilazione(props.id)
onMounted(carica)
</script>

<template>
  <header class="mb-5">
    <RouterLink :to="`/diari/${id}`" class="plancia-indietro">
      <IconaBs nome="arrow-left" class="me-2" />Torna al diario
    </RouterLink>
    <h1>Le foto del diario</h1>
    <p v-if="diario" class="fg-2 mb-0">Squadriglia {{ diario.squadriglia }}, {{ diario.reparto }}</p>
  </header>
  <StatoCaricamento :in-corso="inCorso && !diario" :errore="errore" @riprova="carica">
    <template v-if="diario">
      <p v-if="!diario.permessi?.puo_caricare_allegati" class="fg-2">
        Il diario è nello stato «{{ diario.stato_display }}»: puoi guardare le foto, ma non aggiungerne.
      </p>
      <GalleriaFoto
        v-for="m in MODULI_FOTO"
        :key="m.valore"
        class="mb-7"
        :livello="2"
        :diario-id="id"
        :modulo="m.valore"
        :titolo="m.etichetta"
        :puo-caricare="Boolean(diario.permessi?.puo_caricare_allegati)"
        :puo-eliminare="Boolean(diario.permessi?.puo_eliminare_allegati)"
        :max-px="opzioni?.allegati_max_px"
        :max-mb="opzioni?.allegati_max_mb"
        :tipi="opzioni?.allegati_tipi"
        @modificata="aggiorna()"
      />
    </template>
  </StatoCaricamento>
</template>
