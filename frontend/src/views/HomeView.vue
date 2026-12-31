<script setup lang="ts">
/** Home: al Capo Squadriglia il suo percorso, agli adulti l'edizione attiva. */
import { computed } from 'vue'

import HomeAdulti from '@/components/edizioni/HomeAdulti.vue'
import HomeSquadriglia from '@/components/ragazzi/HomeSquadriglia.vue'
import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
const csq = computed(() => sessione.me?.ruolo.chiave === 'csq')
</script>

<template>
  <div v-if="csq" class="plancia-colonna"><HomeSquadriglia /></div>
  <HomeAdulti v-else />
</template>
