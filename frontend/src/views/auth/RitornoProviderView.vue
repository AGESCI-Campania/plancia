<script setup lang="ts">
// Ritorno dal provider social/SSO (callback_url di allauth): controlla la sessione e prosegue.
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { vaiDopoAccesso } from '@/composables/destinazione'
import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
const route = useRoute()
const router = useRouter()

onMounted(async () => {
  await sessione.carica()
  // Rientro annullato da chi aveva già una sessione (D-12): si torna alla pagina di prima
  if (route.query.error && !sessione.autenticato) {
    await router.replace({
      name: 'accesso',
      query: { errore: 'Accesso con il provider non riuscito o annullato.' },
    })
    return
  }
  if (sessione.autenticato) await vaiDopoAccesso(router, route.query.next)
  else if (sessione.passoInSospeso === 'mfa_authenticate') await router.replace({ name: 'accesso-mfa', query: route.query.next ? { next: route.query.next } : {} })
  else
    await router.replace({
      name: 'accesso',
      query: { errore: 'Nessun account di Plancia collegato a questo accesso.' },
    })
})
</script>

<template>
  <p class="text-center"><span class="spinner-border me-2" aria-hidden="true" />Accesso in corso…</p>
</template>
