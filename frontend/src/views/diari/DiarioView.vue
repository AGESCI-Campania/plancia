<script setup lang="ts">
/** Pagina del diario: al Capo Squadriglia i suoi passi, agli altri il dettaglio completo. */
import { computed } from 'vue'

import DiarioSquadriglia from '@/components/ragazzi/DiarioSquadriglia.vue'
import { useSessioneStore } from '@/stores/sessione'

import DiarioDettaglioView from './DiarioDettaglioView.vue'

defineProps<{ id: number }>()
const sessione = useSessioneStore()
const csq = computed(() => sessione.me?.ruolo.chiave === 'csq')
</script>

<template>
  <div v-if="csq" class="plancia-colonna"><DiarioSquadriglia :id="id" :key="id" /></div>
  <DiarioDettaglioView v-else :id="id" />
</template>
