<script setup lang="ts">
// Dalle pagine di Django (admin, Mailpit, Flower) che rispondono 403 perché il ruolo ricevuto da
// Sestante va riconfermato (`templates/403_sestante.html`): ripassa da Sestante e torna a `next`.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { leggiCookie } from '@/api/http'
import { destinazioneSicura, vaiDopoAccesso } from '@/composables/destinazione'
import { rientraConSestante } from '@/composables/rientroSestante'
import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
const route = useRoute()
const router = useRouter()
const errore = ref('')

// "Indietro" con la pagina ripresa dalla memoria del browser: si riparte dalla Home
function alRitorno(e: PageTransitionEvent): void {
  if (e.persisted) window.location.reload()
}

onMounted(async () => {
  window.addEventListener('pageshow', alRitorno)
  // Già riconfermato, per esempio in un'altra scheda
  if (sessione.autenticato && !sessione.me?.ruoli_da_riverificare?.length) {
    await vaiDopoAccesso(router, route.query.next)
    return
  }
  if (!leggiCookie('csrftoken')) {
    errore.value = 'Non riesco ad aprire Sestante: controlla la connessione e riprova.'
    return
  }
  // Nella cronologia resta la Home: "Indietro" da Sestante non deve far ripartire il login
  const pulisci = () => window.history.replaceState(window.history.state, '', '/')
  if (!(await rientraConSestante(destinazioneSicura(route.query.next), pulisci))) await router.replace({ name: 'home' })
})
onBeforeUnmount(() => window.removeEventListener('pageshow', alRitorno))
</script>

<template>
  <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
  <p v-else class="text-center" role="status"><span class="spinner-border me-2" aria-hidden="true" />Passaggio a Sestante…</p>
  <p class="text-center mb-0"><RouterLink :to="{ name: 'home' }">Torna alla Home</RouterLink></p>
</template>
