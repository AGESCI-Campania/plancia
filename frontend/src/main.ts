// Caratteri serviti da Plancia, mai da Google (privacy dei minori)
import '@fontsource/montserrat/latin-600.css'
import '@fontsource/montserrat/latin-ext-600.css'
import '@fontsource/montserrat/latin-700.css'
import '@fontsource/montserrat/latin-ext-700.css'
import '@fontsource/open-sans/latin-400.css'
import '@fontsource/open-sans/latin-ext-400.css'
import '@fontsource/open-sans/latin-600.css'
import '@fontsource/open-sans/latin-ext-600.css'
import '@fontsource/open-sans/latin-700.css'
import '@fontsource/open-sans/latin-ext-700.css'
import 'bootstrap/dist/css/bootstrap.css'
import '@/theme/plancia.scss'
// Bootstrap 6 è solo ESM: importarlo attiva la data API (menu, tooltip…) sui nodi creati da Vue.
import 'bootstrap'

import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from '@/App.vue'
import { installaFocusPagina } from '@/composables/focusPagina'
import '@/composables/letturaFacile' // applica la preferenza salvata già all'avvio
import { aggiornaDaSola, seguiUso } from '@/pwa/aggiornamentoAutomatico'
import { router } from '@/router'
import { useSitoStore } from '@/stores/sito'

// Una versione nuova entra prima che si apra qualunque pagina (D-10); altrimenti si parte subito.
void aggiornaDaSola().then(() => {
  const app = createApp(App)
  app.use(createPinia())
  app.use(router)
  installaFocusPagina(router)
  // Titolo, footer, manutenzione e versione del server: anche prima del login.
  const sito = useSitoStore()
  void sito.carica()
  sito.seguiVersioneMinima()
  app.mount('#app')
  seguiUso(router)
})
