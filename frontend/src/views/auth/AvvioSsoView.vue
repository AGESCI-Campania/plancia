<script setup lang="ts">
// Avvio diretto del login con Sestante: è la Launch URL di Plancia nel dashboard SSO, dove
// l'utente è già autenticato. Non va avviato da /accesso: chi usa password o passkey deve
// poterci arrivare, e dopo "Esci" o un errore si rientrerebbe subito.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { accediConProvider } from '@/api/allauth'
import { leggiCookie } from '@/api/http'

const errore = ref('')

// "Indietro" con la pagina ripresa dalla memoria del browser: si riparte da /accesso
function alRitorno(e: PageTransitionEvent): void {
  if (e.persisted) window.location.reload()
}

onMounted(() => {
  window.addEventListener('pageshow', alRitorno)
  // Il cookie lo crea il controllo di sessione della guardia del router: se manca, il server
  // non ha risposto e l'invio del modulo darebbe solo un errore 403.
  if (!leggiCookie('csrftoken')) {
    errore.value = 'Non riesco ad avviare l’accesso con SSO AGESCI Campania: controlla la connessione e riprova.'
    return
  }
  // Nella cronologia resta /accesso: da Sestante, "Indietro" non deve far ripartire il login
  window.history.replaceState(window.history.state, '', '/accesso')
  accediConProvider('sestante')
})
onBeforeUnmount(() => window.removeEventListener('pageshow', alRitorno))
</script>

<template>
  <div v-if="errore" class="alert theme-danger" role="alert">{{ errore }}</div>
  <p v-else class="text-center" role="status"><span class="spinner-border me-2" aria-hidden="true" />Accesso in corso…</p>
  <p class="text-center mb-0"><RouterLink :to="{ name: 'accesso' }">Vai alla pagina di accesso</RouterLink></p>
</template>
