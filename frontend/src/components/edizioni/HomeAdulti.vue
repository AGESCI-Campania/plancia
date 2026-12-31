<script setup lang="ts">
/**
 * Home degli adulti: prima le cose da fare, poi i diari dell'edizione attiva
 * (`GET /edizioni/attiva`), oppure un avviso se non ce n'è una.
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/http'
import type { EdizioneAttiva } from '@/api/tipi-edizioni'
import EdizioniTabellaDiari from '@/components/edizioni/EdizioniTabellaDiari.vue'
import PulsantiFase from '@/components/edizioni/PulsantiFase.vue'
import IconaBs from '@/components/IconaBs.vue'
import { dataEstesa, giorniMancanti } from '@/components/ragazzi/percorso'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { leggiDaFare, righeDaFare } from '@/composables/daFare'
import { useRichiesta } from '@/composables/richiesta'
import { useSessioneStore } from '@/stores/sessione'

const sessione = useSessioneStore()
const attiva = useRichiesta(() => api.get<EdizioneAttiva>('/edizioni/attiva'))
const daFare = useRichiesta(leggiDaFare)
onMounted(() => {
  void attiva.esegui()
  void daFare.esegui()
})

const nome = computed(() => sessione.me?.socio?.nome || sessione.me?.first_name || sessione.me?.nome_completo || '')
const riepilogo = computed(() => attiva.dati.value?.riepilogo ?? null)
const righe = computed(() => righeDaFare(daFare.dati.value ?? [], riepilogo.value?.edizione.id ?? null))
const stati = ref<string[]>([])

const TITOLI: Record<string, string> = { crp: 'I diari del reparto', pgv: 'I diari assegnati a te' }
const titoloDiari = computed(() => TITOLI[sessione.me?.ruolo.chiave ?? ''] ?? 'Tutti i diari')

/** La prossima scadenza dell'edizione, prima quella dell'evento. */
const scadenza = computed(() => {
  const e = riepilogo.value?.edizione
  return [
    { data: e?.scadenza_evento, nome: 'prima scadenza' },
    { data: e?.scadenza_assemblea, nome: 'seconda scadenza' },
  ]
    .map((s) => ({ ...s, giorni: giorniMancanti(s.data) }))
    .find((s) => s.giorni !== null && s.giorni >= 0)
})
</script>

<template>
  <h1 class="mb-3">Ciao {{ nome }}</h1>

  <StatoCaricamento
    :in-corso="attiva.inCorso.value && !attiva.dati.value"
    :errore="attiva.errore.value"
    @riprova="attiva.esegui"
  >
    <template v-if="riepilogo">
      <p class="fs-lg">
        Guidoncini Verdi {{ riepilogo.edizione.anno }}<template v-if="scadenza">:
          <strong v-if="scadenza.giorni === 0">la {{ scadenza.nome }} è oggi</strong>
          <template v-else
            >{{ scadenza.giorni === 1 ? 'manca' : 'mancano' }}
            <strong>{{ scadenza.giorni }} {{ scadenza.giorni === 1 ? 'giorno' : 'giorni' }}</strong> alla
            {{ scadenza.nome }}, il {{ dataEstesa(scadenza.data) }}</template
          ></template
        >.
        <RouterLink v-if="riepilogo.puo_gestire" :to="`/edizioni/${riepilogo.edizione.id}`" class="text-nowrap">
          Gestisci edizione
        </RouterLink>
      </p>

      <section class="mt-6 mb-8" aria-labelledby="titolo-da-fare">
        <h2 id="titolo-da-fare" class="h4">Da fare</h2>
        <StatoCaricamento
          :in-corso="daFare.inCorso.value && !daFare.dati.value"
          :errore="daFare.errore.value"
          @riprova="daFare.esegui"
        >
          <ul v-if="righe.length" class="plancia-da-fare">
            <li v-for="(r, i) in righe" :key="r.chiave">
              <div>
                <h3>{{ r.titolo }}</h3>
                <p>{{ r.testo }}</p>
              </div>
              <RouterLink :to="r.to" class="btn theme-primary" :class="i ? 'btn-outline' : 'btn-solid'">{{ r.pulsante }}</RouterLink>
            </li>
          </ul>
          <p v-else>Niente da fare: sei in pari.</p>
        </StatoCaricamento>
      </section>

      <section aria-labelledby="titolo-diari">
        <h2 id="titolo-diari" class="h4 mb-4">{{ titoloDiari }}</h2>
        <PulsantiFase v-if="riepilogo.stats_diari" v-model="stati" :conteggi="riepilogo.stats_diari.per_stato" />
        <EdizioniTabellaDiari
          v-model:stati="stati"
          :edizione-id="riepilogo.edizione.id"
          :mostra-valutazione="sessione.me?.ruolo.chiave !== 'crp'"
        />
      </section>
    </template>

    <div v-else class="card text-center">
      <div class="card-body py-10">
        <IconaBs nome="calendar-x" class="fs-1 fg-2 mb-4" />
        <h2 class="h4">Nessuna edizione attiva</h2>
        <p class="fg-2">Al momento non ci sono edizioni dei Guidoncini Verdi aperte o in valutazione.</p>
        <template v-if="attiva.dati.value?.puo_gestire">
          <p class="fg-2">Puoi creare una nuova edizione o aprirne una in bozza.</p>
          <div class="d-flex flex-wrap gap-3 justify-content-center">
            <RouterLink to="/edizioni" class="btn btn-outline theme-primary">Elenco edizioni</RouterLink>
            <RouterLink to="/edizioni/nuova" class="btn btn-solid theme-primary">Nuova edizione</RouterLink>
          </div>
        </template>
        <RouterLink v-else to="/aiuto" class="btn btn-outline theme-primary">Chiedi aiuto</RouterLink>
      </div>
    </div>
  </StatoCaricamento>
</template>
