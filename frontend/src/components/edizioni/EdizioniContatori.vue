<script setup lang="ts">
/** Dati dell'edizione in breve (diari, scadenze, evento) e, per lo staff, le tre fasi. */
import { computed } from 'vue'

import type { RiepilogoEdizione } from '@/api/tipi-edizioni'
import PulsantiFase from '@/components/edizioni/PulsantiFase.vue'
import { formatoData, periodoEvento } from '@/composables/edizioni'

const props = defineProps<{ riepilogo: RiepilogoEdizione }>()
const stati = defineModel<string[]>('stati', { required: true })

const voci = computed(() => {
  const e = props.riepilogo.edizione
  const luogo = [e.evento_comune, e.evento_localita].filter(Boolean).join(', ')
  return [
    { nome: 'Diari', valore: String(props.riepilogo.totale_diari) },
    { nome: 'Prima scadenza', valore: formatoData(e.scadenza_evento) },
    { nome: 'Seconda scadenza', valore: formatoData(e.scadenza_assemblea) },
    { nome: 'Evento', valore: [periodoEvento(e), luogo].filter(Boolean).join(' · ') },
  ].filter((v) => v.valore)
})
</script>

<template>
  <dl class="plancia-dati mb-6">
    <template v-for="v in voci" :key="v.nome">
      <dt>{{ v.nome }}</dt>
      <dd>{{ v.valore }}</dd>
    </template>
  </dl>
  <PulsantiFase v-if="riepilogo.stats_diari" v-model="stati" :conteggi="riepilogo.stats_diari.per_stato" />
</template>
