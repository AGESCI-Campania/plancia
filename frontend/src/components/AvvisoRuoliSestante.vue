<script setup lang="ts">
/**
 * Ruoli ricevuti da Sestante che adesso non si possono usare (D-12): si è entrati in altro modo o
 * l'ultima verifica è di più di 4 ore fa. Il pulsante ripassa da Sestante e torna qui.
 */
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import IconaBs from '@/components/IconaBs.vue'
import { rientraConSestante } from '@/composables/rientroSestante'
import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
const route = useRoute()
const nomi = computed(() => (sessione.me?.ruoli_da_riverificare ?? []).map((r) => r.etichetta).join(', '))
</script>

<template>
  <div role="status">
    <div v-if="nomi" class="alert theme-warning rounded-0 mb-0 py-2 d-flex flex-wrap align-items-center gap-3">
      <IconaBs nome="shield-lock" />
      <span>Per usare il ruolo <strong>{{ nomi }}</strong> entra con Sestante.</span>
      <button type="button" class="btn btn-solid btn-sm theme-warning ms-auto" @click="rientraConSestante(route.fullPath)">
        Entra con Sestante
      </button>
    </div>
  </div>
</template>
