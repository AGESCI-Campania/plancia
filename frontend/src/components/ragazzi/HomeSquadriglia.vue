<script setup lang="ts">
/**
 * Home del Capo Squadriglia: a che punto è il diario e una sola cosa da fare. Funziona anche
 * offline, con la copia sul dispositivo.
 */
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { useRichiesta } from '@/composables/richiesta'
import { useDiarioSquadrigliaStore } from '@/stores/diarioSquadriglia'
import { useSessioneStore } from '@/stores/sessione'

import CordaGuidoncini from './CordaGuidoncini.vue'
import {
  dataEstesa,
  fraseEsito,
  fraseMancanti,
  giorniMancanti,
  inCompilazione,
  nomeCapoReparto,
  passiDiario,
  prossimoPasso,
} from './percorso'

const sessione = useSessioneStore()
const store = useDiarioSquadrigliaStore()
const lettura = useRichiesta(() => store.carica())
onMounted(lettura.esegui)

const diario = computed(() => store.diario)
const nome = computed(() => sessione.me?.socio?.nome || sessione.me?.first_name || sessione.me?.nome_completo || '')
const passi = computed(() => (diario.value ? passiDiario(diario.value) : []))
const compila = computed(() => Boolean(diario.value && inCompilazione(diario.value)))
const crp = computed(() => (diario.value ? nomeCapoReparto(diario.value) : ''))

const adesso = computed(() => {
  const d = diario.value
  if (!d) return null
  const to = `/diari/${d.id}`
  if (!compila.value) {
    const esito = fraseEsito(d)
    return esito
      ? { titolo: 'L’esito è arrivato', testo: esito, pulsante: 'Rileggi il diario', to }
      : { titolo: 'Diario inviato!', testo: 'Per ora non devi fare altro.', pulsante: 'Guarda a che punto è', to }
  }
  const titolo = nome.value ? `Ciao ${nome.value}!` : 'Ciao!'
  const prossimo = prossimoPasso(passi.value)
  if (!prossimo)
    return { titolo, testo: 'Avete completato tutti i passi. Manca solo l’invio.', pulsante: 'Controlla e invia', to: `${to}/invia` }
  if (passi.value.every((p) => p.stato === 'vuoto'))
    return {
      titolo,
      testo: 'Qui raccontate le vostre imprese, un passo alla volta. Si comincia dalla squadriglia.',
      pulsante: 'Inizia il diario',
      to: prossimo.to,
    }
  return {
    titolo,
    testo: `Il prossimo passo: ${prossimo.nome}. ${fraseMancanti(prossimo.mancanti.length)}.`,
    pulsante: 'Continua',
    to: prossimo.to,
  }
})

const scadenza = computed(() => diario.value?.scadenze?.effettiva ?? diario.value?.scadenza ?? null)
const giorni = computed(() => giorniMancanti(scadenza.value))
</script>

<template>
  <StatoCaricamento
    :in-corso="lettura.inCorso.value && !diario"
    :errore="diario ? '' : lettura.errore.value"
    @riprova="lettura.esegui"
  >
    <template v-if="diario && adesso">
      <section class="plancia-eroe">
        <h1>{{ adesso.titolo }}</h1>
        <CordaGuidoncini :passi="passi" class="my-4" />
        <p class="fs-lg mb-5">{{ adesso.testo }}</p>
        <RouterLink :to="adesso.to" class="btn plancia-btn-oro">{{ adesso.pulsante }}</RouterLink>
      </section>

      <div v-if="compila && scadenza && giorni !== null" class="plancia-scadenza">
        <template v-if="giorni > 0">
          <strong class="plancia-scadenza__giorni">{{ giorni }}</strong>
          <p class="mb-0">
            {{ giorni === 1 ? 'giorno' : 'giorni' }} per finire.<br />
            Il diario va inviato entro il <strong>{{ dataEstesa(scadenza) }}</strong>.
          </p>
        </template>
        <p v-else-if="giorni === 0" class="mb-0"><strong>Il diario va inviato entro oggi.</strong></p>
        <p v-else class="mb-0">
          <strong>La scadenza era il {{ dataEstesa(scadenza) }}.</strong>
          Parlane subito con {{ crp || 'il tuo Capo Reparto' }}.
        </p>
      </div>
    </template>

    <template v-else>
      <h1>{{ nome ? `Ciao ${nome}!` : 'Ciao!' }}</h1>
      <p class="fs-lg">
        Per ora non c’è un diario da compilare. Quando si aprono i Guidoncini Verdi e la tua squadriglia è
        iscritta, lo trovi qui.
      </p>
      <p><RouterLink to="/diari">Guarda i diari degli anni passati</RouterLink></p>
    </template>

    <section class="mt-7">
      <h2 class="h4">Bloccati?</h2>
      <p>
        Chiedi a {{ crp ? `${crp}, il tuo Capo Reparto,` : 'il tuo Capo Reparto' }} oppure scrivi a chi segue i
        Guidoncini Verdi.
      </p>
      <RouterLink to="/aiuto" class="btn btn-outline theme-primary">Chiedi aiuto</RouterLink>
    </section>
  </StatoCaricamento>
</template>
