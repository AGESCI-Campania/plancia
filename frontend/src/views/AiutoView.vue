<script setup lang="ts">
/**
 * Aiuto: lettura facilitata, domande frequenti, messaggio a chi segue i Guidoncini Verdi. Per il
 * Capo Squadriglia, che sul telefono non ha il menu laterale, anche profilo e uscita.
 */
import { computed } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import IconaBs from '@/components/IconaBs.vue'
import InterruttoreLettura from '@/components/InterruttoreLettura.vue'
import { nomeCapoReparto } from '@/components/ragazzi/percorso'
import { useDiarioSquadrigliaStore } from '@/stores/diarioSquadriglia'
import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
const store = useDiarioSquadrigliaStore()
const router = useRouter()
const csq = computed(() => sessione.me?.ruolo.chiave === 'csq')
const crp = computed(() => {
  const nome = store.diario ? nomeCapoReparto(store.diario) : ''
  return nome ? `${nome}, il tuo Capo Reparto` : 'il tuo Capo Reparto'
})

const domande = computed(() => [
  {
    domanda: 'Posso scrivere senza internet?',
    risposta:
      'Sì. Quello che scrivi resta su questo dispositivo e parte da solo quando torni in rete. Prima però apri la pagina almeno una volta con la rete.',
  },
  { domanda: 'Devo salvare?', risposta: 'No, si salva da solo mentre scrivi. In alto leggi «Salvato».' },
  { domanda: 'Ho inviato per sbaglio. Che faccio?', risposta: `Avvisa subito ${crp.value}.` },
  {
    domanda: 'Chi legge il diario?',
    risposta: `${crp.value.charAt(0).toUpperCase()}${crp.value.slice(1)} e chi, in Regione, segue i Guidoncini Verdi.`,
  },
  {
    domanda: 'Chi vede le nostre foto?',
    risposta: 'Le stesse persone che leggono il diario. Non sono pubbliche.',
  },
])

async function esci(): Promise<void> {
  if (await sessione.esci()) await router.push({ name: 'accesso' })
}
</script>

<template>
  <div class="plancia-colonna">
    <h1 class="mb-5">Aiuto</h1>
    <InterruttoreLettura />

    <section v-if="csq" class="mt-6">
      <h2 class="h4">Domande frequenti</h2>
      <details v-for="d in domande" :key="d.domanda" class="plancia-spunti">
        <summary>{{ d.domanda }}</summary>
        <p>{{ d.risposta }}</p>
      </details>
    </section>

    <section class="mt-6">
      <h2 class="h4">{{ csq ? 'Non hai trovato la risposta?' : 'Serve una mano?' }}</h2>
      <p>Scrivi a chi segue i Guidoncini Verdi in Regione.</p>
      <div class="d-flex flex-wrap gap-3">
        <RouterLink to="/helpdesk/nuovo" class="btn btn-solid theme-primary">Scrivi un messaggio</RouterLink>
        <RouterLink to="/helpdesk" class="btn btn-outline theme-primary">I miei messaggi</RouterLink>
      </div>
    </section>

    <section v-if="csq" class="mt-7">
      <h2 class="h4">Il tuo account</h2>
      <p>{{ sessione.me?.nome_completo }}</p>
      <div class="d-flex flex-wrap gap-3">
        <RouterLink to="/profilo" class="btn btn-outline theme-primary">
          <IconaBs nome="person" class="me-2" />Profilo e password
        </RouterLink>
        <button type="button" class="btn btn-outline theme-secondary" @click="esci">
          <IconaBs nome="box-arrow-right" class="me-2" />Esci
        </button>
      </div>
    </section>
  </div>
</template>
