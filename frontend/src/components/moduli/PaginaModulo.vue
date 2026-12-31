<script setup lang="ts">
/**
 * Struttura comune delle pagine dei passi: stato del salvataggio, a che passo si è, avvisi (sola
 * lettura, conflitto, errori), le domande (slot), «Indietro» e «Avanti». Con `#campo-…`
 * nell'indirizzo (elenco delle risposte mancanti) porta a quella domanda.
 */
import { computed, nextTick, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import IconaBs from '@/components/IconaBs.vue'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { conferma } from '@/composables/conferma'
import type { DiarioDettaglio } from '@/composables/diarioCompilazione'
import type { ModuloDiario } from '@/composables/moduloDiario'
import { passo as passoDi, PASSI, percorsoPasso, type ChiavePasso } from '@/domande'
import { inAttesa } from '@/offline/coda'

import IndicatoreSalvataggio from './IndicatoreSalvataggio.vue'
import ModificheOffline from './ModificheOffline.vue'

const props = withDefaults(
  defineProps<{
    diarioId: number | string
    chiave: ChiavePasso
    diario: DiarioDettaglio | null
    erroreDiario?: string
    inCorsoDiario?: boolean
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    modulo: ModuloDiario<any>
    solaLettura: boolean
    /** Perché il modulo non è modificabile (mostrato se `solaLettura`). */
    avvisoSolaLettura?: string
    descrizione?: string
    /** Diario letto dalla copia sul dispositivo (offline). */
    copiaLocale?: boolean
  }>(),
  { erroreDiario: '', inCorsoDiario: false, avvisoSolaLettura: '', descrizione: '', copiaLocale: false },
)
const emit = defineEmits<{ ricaricaDiario: [] }>()

const passo = computed(() => passoDi(props.chiave))
/** Posizione tra i cinque passi; -1 per la relazione finale. */
const indice = computed(() => PASSI.findIndex((p) => p.chiave === props.chiave))
const diarioTo = computed(() => `/diari/${props.diarioId}`)
const indietro = computed(() =>
  indice.value > 0 ? percorsoPasso(props.diarioId, PASSI[indice.value - 1]!.chiave) : diarioTo.value,
)
const avanti = computed(() => {
  const successivo = indice.value >= 0 ? PASSI[indice.value + 1] : undefined
  if (successivo) return { to: percorsoPasso(props.diarioId, successivo.chiave), testo: 'Avanti' }
  return props.solaLettura
    ? { to: diarioTo.value, testo: 'Torna al diario' }
    : { to: `${diarioTo.value}/invia`, testo: 'Controlla' }
})

const route = useRoute()
watch(
  () => Boolean(props.modulo.dati.value && props.diario),
  async (pronto) => {
    if (!pronto || !route.hash.startsWith('#campo-')) return
    await nextTick()
    const campo = document.getElementById(route.hash.slice(1))
    campo?.scrollIntoView({ block: 'center' })
    campo?.focus({ preventScroll: true })
  },
  { immediate: true, flush: 'post' },
)

const m = props.modulo
const inCorso = computed(() => props.inCorsoDiario || m.caricamento.value)
const erroreTotale = computed(() => props.erroreDiario || m.erroreCaricamento.value)

function riprovaCaricamento(): void {
  if (props.erroreDiario) emit('ricaricaDiario')
  if (m.erroreCaricamento.value) void m.carica()
}

async function sovrascrivi(): Promise<void> {
  const ok = await conferma(
    'Quello che è stato scritto dall’altro dispositivo in questo passo verrà cancellato.',
    { titolo: 'Tenere quello che vedi qui?', testoConferma: 'Sì, tieni questa', pericolosa: true },
  )
  if (ok) await m.sovrascrivi()
}

async function ricarica(): Promise<void> {
  const ok = await conferma('Quello che hai scritto qui e non è stato salvato andrà perso.', {
    titolo: 'Tenere l’altra versione?',
    testoConferma: 'Sì, tieni l’altra',
  })
  if (ok) await m.ricarica()
}
</script>

<template>
  <IndicatoreSalvataggio
    v-if="diario"
    :stato="m.stato.value"
    :ultimo-salvataggio="m.ultimoSalvataggio.value"
    :in-ripetizione="m.inRipetizione.value"
    :sola-lettura="solaLettura"
    :sul-dispositivo="inAttesa > 0"
    @ripeti="m.ripeti()"
  />
  <div v-else class="plancia-salvataggio" />
  <header class="mb-5">
    <RouterLink :to="diarioTo" class="plancia-indietro">
      <IconaBs nome="arrow-left" class="me-2" />{{ indice >= 0 ? 'Tutti i passi' : 'Torna al diario' }}
    </RouterLink>
    <p v-if="indice >= 0" class="mb-1">Passo {{ indice + 1 }} di {{ PASSI.length }}</p>
    <h1 class="mb-3">{{ passo.nome }}</h1>
    <div v-if="indice >= 0" class="plancia-avanzamento" aria-hidden="true">
      <span :style="{ width: `${((indice + 1) / PASSI.length) * 100}%` }" />
    </div>
    <p v-if="diario" class="fg-2 mt-3 mb-0">Squadriglia {{ diario.squadriglia }}, {{ diario.reparto }}</p>
    <p v-if="descrizione" class="fg-2 mt-2 mb-0">{{ descrizione }}</p>
  </header>

  <StatoCaricamento :in-corso="inCorso" :errore="erroreTotale" @riprova="riprovaCaricamento">
    <div v-if="solaLettura && avvisoSolaLettura" class="alert theme-info d-flex gap-2" role="note">
      <IconaBs nome="lock-fill" class="mt-1" />
      <span>{{ avvisoSolaLettura }}</span>
    </div>

    <div v-if="m.conflitto.value" class="alert theme-danger" role="alert">
      <div>
      <p class="fw-semibold mb-2">
        <IconaBs nome="exclamation-octagon-fill" class="me-1" />Queste risposte sono cambiate da un altro dispositivo
      </p>
      <p class="mb-3">
        Qualcuno, o tu da un altro telefono, ha scritto qui dopo che hai aperto la pagina. Scegli quale
        versione tenere.
      </p>
      <div class="d-flex flex-wrap gap-2">
        <button type="button" class="btn btn-solid theme-primary btn-sm" @click="ricarica">Tieni quella dell’altro dispositivo</button>
        <button type="button" class="btn btn-outline theme-danger btn-sm" @click="sovrascrivi">Tieni quella che vedo qui</button>
      </div>
      </div>
    </div>
    <div v-else-if="m.stato.value === 'errore' && m.errore.value" class="alert theme-warning" role="alert">
      {{ m.errore.value }}
      <span v-if="m.inRipetizione.value"> Le modifiche restano in questa pagina e verranno inviate appena possibile.</span>
    </div>
    <div v-else-if="m.stato.value === 'non_valido'" class="alert theme-danger" role="alert">
      <div>
      {{ m.errore.value }}
      <ul v-if="m.erroriDi('__all__').length" class="mb-0 mt-2">
        <li v-for="e in m.erroriDi('__all__')" :key="e">{{ e }}</li>
      </ul>
      </div>
    </div>

    <ModificheOffline v-if="m.dati.value && !solaLettura" :modulo="m" />
    <div v-if="copiaLocale" class="alert theme-info" role="status">
      Sei offline: vedi i dati salvati sul dispositivo. Le modifiche vengono inviate quando torni online.
    </div>

    <form v-if="m.dati.value" novalidate @submit.prevent="m.salvaOra()">
      <slot />
      <div class="plancia-avanti-indietro">
        <RouterLink :to="indietro" class="btn btn-outline theme-primary">Indietro</RouterLink>
        <RouterLink :to="avanti.to" class="btn btn-solid theme-primary">{{ avanti.testo }}</RouterLink>
      </div>
    </form>
  </StatoCaricamento>
</template>
