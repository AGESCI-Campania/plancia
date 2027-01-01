<script setup lang="ts">
/**
 * Valutazione di un diario (`/diari/{id}/valutazione`): il diario da leggere e accanto l'esito.
 * Deciso l'esito si passa al diario successivo da leggere. Che cosa si può fare lo dicono le
 * `azioni` dell'API; mai al Capo Squadriglia (403: la pagina mostra solo il messaggio).
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, RouterLink, useRouter } from 'vue-router'

import { api, ErroreApi } from '@/api/http'
import type {
  AzioniValutazione,
  DiarioDettaglio,
  SocioAutocomplete,
  Valutazione,
} from '@/api/tipi-edizioni'
import BadgeStato from '@/components/BadgeStato.vue'
import { STATI_DOPO_INVIO } from '@/components/diari/diari'
import DiariContenutoModuli from '@/components/diari/DiariContenutoModuli.vue'
import IconaBs from '@/components/IconaBs.vue'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import ValutazioniFormEsito from '@/components/valutazioni/ValutazioniFormEsito.vue'
import ValutazioniSelettorePgv from '@/components/valutazioni/ValutazioniSelettorePgv.vue'
import { conferma } from '@/composables/conferma'
import { diariDaLeggere, leggiDaFare, type DiarioDaFare } from '@/composables/daFare'
import { ESITI, ESITI_PROPOSTA, formatoDataOra, messaggioAccessoValutazione } from '@/composables/edizioni'
import { useAvvisiStore } from '@/stores/avvisi'

const props = defineProps<{ id: number }>()
const avvisi = useAvvisiStore()
const router = useRouter()

const diario = ref<DiarioDettaglio | null>(null)
const valutazione = ref<Valutazione | null>(null)
/** Azioni quando la valutazione non esiste ancora (il dettaglio risponde 404). */
const azioniSenzaValutazione = ref<AzioniValutazione | null>(null)
const inCorso = ref(true)
const errore = ref('')
const occupato = ref('')

const azioni = computed<AzioniValutazione | null>(
  () => valutazione.value?.azioni ?? azioniSenzaValutazione.value,
)
/** Diari ancora da leggere, nell'ordine della Home. */
const coda = ref<DiarioDaFare[]>([])
const posizione = computed(() => coda.value.findIndex((d) => d.id === props.id))
const leggiCoda = async () => {
  coda.value = diariDaLeggere(await leggiDaFare().catch(() => []))
}
const inRevisione = computed(() => valutazione.value?.stato === 'in_revisione')

async function carica(): Promise<void> {
  inCorso.value = true
  errore.value = ''
  azioniSenzaValutazione.value = null
  try {
    try {
      valutazione.value = await api.get<Valutazione>(`/diari/${props.id}/valutazione`)
    } catch (e) {
      if (!(e instanceof ErroreApi) || e.stato !== 404) throw e
      // Nessuna valutazione ancora (o diario inesistente: lo dice la richiesta delle azioni)
      valutazione.value = null
      azioniSenzaValutazione.value = await api.get<AzioniValutazione>(`/diari/${props.id}/valutazione/azioni`)
    }
    diario.value = await api.get<DiarioDettaglio>(`/diari/${props.id}`).catch(() => null)
  } catch (e) {
    valutazione.value = null
    errore.value =
      e instanceof ErroreApi ? messaggioAccessoValutazione(e.stato, e.message) : 'Valutazione non caricata.'
  } finally {
    inCorso.value = false
  }
}
onMounted(() => {
  void carica()
  void leggiCoda()
})
watch(
  () => props.id,
  () => {
    diario.value = null
    pgv.value = null
    notaSporca.value = false
    void carica()
  },
)

/** Deciso l'esito: avanti con il prossimo diario, o alla Home se erano finiti. */
async function prosegui(fatto: string): Promise<void> {
  await leggiCoda()
  const prossimo = coda.value.find((d) => d.id !== props.id)
  avvisi.mostra(`${diario.value?.squadriglia ?? 'Diario'}: ${fatto}.${prossimo ? ` Ecco il prossimo: ${prossimo.squadriglia}.` : ''}`)
  await router.push(prossimo ? `/diari/${prossimo.id}/valutazione` : '/')
}

/** Esegue un'azione che restituisce la valutazione aggiornata. */
async function esegui(nome: string, percorso: string, corpo: unknown, messaggio = ''): Promise<boolean> {
  occupato.value = nome
  try {
    valutazione.value = await api.post<Valutazione>(`/diari/${props.id}/valutazione/${percorso}`, corpo)
    azioniSenzaValutazione.value = null
    if (nome === 'esito') notaSporca.value = false
    if (messaggio) avvisi.mostra(messaggio)
    return true
  } catch (e) {
    avvisi.mostra(e instanceof Error ? e.message : 'Operazione non riuscita.', 'danger')
    return false
  } finally {
    occupato.value = ''
  }
}

/** Note scritte e non inviate: prima di lasciare il diario si chiede conferma. */
const notaSporca = ref(false)
const guardia = async (): Promise<boolean> =>
  !notaSporca.value ||
  conferma('Le note che hai scritto non sono state inviate. Uscire comunque?', {
    titolo: 'Note non inviate',
    testoConferma: 'Esci senza inviare',
    pericolosa: true,
  })
onBeforeRouteLeave(guardia)
onBeforeRouteUpdate(guardia)
// Anche per le ricariche della pagina, compresa quella di «Aggiorna»
const primaDiChiudere = (e: BeforeUnloadEvent): void => {
  if (notaSporca.value) e.preventDefault()
}
window.addEventListener('beforeunload', primaDiChiudere)
onBeforeUnmount(() => window.removeEventListener('beforeunload', primaDiChiudere))

type Scelta = { esito: string; note: string }
const etichetta = (esito: string) => ESITI.find((e) => e.valore === esito)?.etichetta.toLowerCase() ?? esito

/** Che cosa può decidere chi legge: una sola domanda alla volta. */
const modo = computed(() => {
  const a = azioni.value
  if (a?.puo_proporre) return 'proposta'
  if (a?.puo_confermare || a?.puo_valutare_direttamente) return 'valutazione'
  return a?.puo_modificare ? 'modifica' : null
})

async function decidi(d: Scelta): Promise<void> {
  // Stesso esito della proposta: è una conferma, resta il nome di chi l'ha proposta
  const comeProposto = azioni.value?.puo_confermare && d.esito === valutazione.value?.proposta_esito
  const ok = comeProposto
    ? await esegui('esito', 'conferma', d)
    : await esegui('esito', 'valuta', d)
  if (ok) return prosegui(etichetta(d.esito))
  // Forse nel frattempo la proposta o l'esito sono cambiati: si mostra com'è adesso
  valutazione.value = await api.get<Valutazione>(`/diari/${props.id}/valutazione`).catch(() => valutazione.value)
}
async function proponi(d: Scelta): Promise<void> {
  if (await esegui('esito', 'proposta', d)) await prosegui(`proposta inviata (${etichetta(d.esito)})`)
}
const modifica = (d: Scelta) => esegui('esito', 'modifica', d, 'Esito aggiornato.')

/** Sul telefono il pannello sta sotto il diario. */
function vaiAllaValutazione(): void {
  const titolo = document.getElementById('titolo-valutazione')
  titolo?.scrollIntoView({ block: 'start' })
  titolo?.focus({ preventScroll: true })
}

async function rigettaProposta(): Promise<void> {
  const ok = await conferma('La proposta viene scartata e la Pattuglia GV può farne un’altra.', {
    titolo: 'Rimandare alla Pattuglia GV?',
    testoConferma: 'Rimanda',
    pericolosa: true,
  })
  if (ok && (await esegui('rigetta', 'rigetta', undefined))) await prosegui('rimandato alla Pattuglia GV')
}

const pgv = ref<SocioAutocomplete | null>(null)
const selettore = ref<InstanceType<typeof ValutazioniSelettorePgv>>()
async function assegna(): Promise<void> {
  if (!pgv.value?.user_pk) return
  const nome = pgv.value.label
  if (await esegui('assegna', 'assegna-pgv', { pgv_pk: pgv.value.user_pk }, `Diario assegnato a ${nome}.`)) {
    selettore.value?.azzera()
  }
}

async function pubblica(): Promise<void> {
  const ok = await conferma(
    "L'esito diventa visibile al Capo Reparto e non si può più modificare.",
    { titolo: "Pubblicare l'esito?", testoConferma: 'Pubblica' },
  )
  if (!ok) return
  occupato.value = 'pubblica'
  try {
    await api.post(`/diari/${props.id}/valutazione/pubblica`)
    avvisi.mostra('Esito pubblicato.')
    await carica()
  } catch (e) {
    avvisi.mostra(e instanceof Error ? e.message : 'Pubblicazione non riuscita.', 'danger')
  } finally {
    occupato.value = ''
  }
}
</script>

<template>
  <RouterLink to="/" class="plancia-indietro"><IconaBs nome="arrow-left" class="me-2" />Torna alle cose da fare</RouterLink>
  <!-- Un solo h1, sempre lo stesso: il focus ci arriva prima che il diario sia caricato -->
  <header class="mb-6">
    <h1 class="mb-1">{{ diario?.squadriglia ?? 'Valutazione' }}</h1>
    <p v-if="diario" class="fg-2 mb-0">
      {{ [diario.reparto, diario.zona, diario.anagrafica?.specialita, diario.tipo_display].filter(Boolean).join(' · ') }}
      <template v-if="posizione >= 0 && modo"> · {{ posizione + 1 }} di {{ coda.length }} da leggere</template>
    </p>
    <button v-if="diario" type="button" class="btn btn-solid theme-primary mt-3 lg:d-none" @click="vaiAllaValutazione">Vai alla valutazione</button>
  </header>

  <StatoCaricamento :in-corso="inCorso && !diario" :errore="errore" @riprova="carica">
    <div class="plancia-affiancati">
      <div v-if="diario" class="min-w-0">
        <DiariContenutoModuli :diario="diario" lettura />
      </div>

      <section class="plancia-pannello" aria-labelledby="titolo-valutazione">
        <h2 id="titolo-valutazione" class="h4" tabindex="-1">Valutazione</h2>

        <p v-if="valutazione?.pubblicata" class="alert theme-success" role="status">
          <template v-if="diario && !STATI_DOPO_INVIO.has(diario.stato)">Il diario è stato riaperto: questo è l’esito precedente. Il nuovo si decide dopo il nuovo invio.</template>
          <template v-else>Esito pubblicato: non si può più cambiare.</template>
        </p>
        <dl v-if="valutazione?.esito" class="plancia-dati">
          <dt>Esito</dt>
          <dd>{{ valutazione.esito_display }}</dd>
        </dl>

        <div v-if="inRevisione && valutazione?.proposta_esito" class="plancia-riquadro mt-0">
          <p class="mb-0">
            <strong>{{ modo === 'proposta' ? 'La tua proposta' : 'La Pattuglia GV propone' }}: {{ valutazione.proposta_esito_display }}</strong>
          </p>
          <p v-if="valutazione.note" class="mt-2 mb-0 plancia-a-capo">{{ valutazione.note }}</p>
          <p v-if="modo === 'proposta'" class="mt-2 mb-0">È in attesa di un Incaricato EG. Puoi ancora cambiarla.</p>
        </div>

        <template v-if="modo === 'proposta'">
          <ValutazioniFormEsito
            :key="id"
            v-model:sporco="notaSporca"
            domanda="Che esito proponi?"
            :esiti="ESITI_PROPOSTA"
            testo-invio="Invia la proposta"
            :esito-iniziale="valutazione?.proposta_esito"
            :in-corso="occupato === 'esito'"
            @invia="proponi"
          />
          <p class="form-text">Un Incaricato EG leggerà la proposta e deciderà.</p>
        </template>
        <template v-else-if="modo === 'valutazione'">
          <ValutazioniFormEsito
            :key="id"
            v-model:sporco="notaSporca"
            :domanda="azioni?.puo_confermare ? 'Sei d’accordo?' : 'Qual è l’esito?'"
            :esiti="ESITI"
            testo-invio="Conferma l’esito"
            :esito-iniziale="azioni?.puo_confermare ? valutazione?.proposta_esito : ''"
            :proposto="azioni?.puo_confermare ? valutazione?.proposta_esito : null"
            :in-corso="occupato === 'esito'"
            @invia="decidi"
          />
          <button
            v-if="azioni?.puo_rigettare"
            type="button"
            class="btn btn-outline theme-primary plancia-btn-largo mt-3"
            :disabled="!!occupato"
            @click="rigettaProposta"
          >
            Rimanda alla Pattuglia GV
          </button>
          <p class="form-text">Puoi cambiare l’esito finché non viene pubblicato.</p>
        </template>
        <template v-else-if="modo === 'modifica'">
          <ValutazioniFormEsito
            :key="id"
            v-model:sporco="notaSporca"
            domanda="Cambia l’esito"
            :esiti="ESITI"
            testo-invio="Salva il nuovo esito"
            :esito-iniziale="valutazione?.esito"
            :note-iniziali="valutazione?.note"
            :in-corso="occupato === 'esito'"
            @invia="modifica"
          />
          <p class="form-text">Puoi cambiare l’esito finché non viene pubblicato.</p>
        </template>
        <template v-else>
          <p v-if="valutazione?.note" class="plancia-a-capo">{{ valutazione.note }}</p>
          <p v-if="!valutazione" class="fg-2">Il diario non è ancora stato valutato.</p>
        </template>

        <button
          v-if="azioni?.puo_pubblicare"
          type="button"
          class="btn btn-outline theme-primary plancia-btn-largo mt-3"
          :disabled="!!occupato"
          @click="pubblica"
        >
          Pubblica questo esito
        </button>

        <details v-if="azioni?.puo_assegnare_pgv" class="plancia-spunti mt-4" :open="!!valutazione?.assegnazioni.length">
          <summary>Pattuglia GV</summary>
          <template v-if="valutazione?.assegnazioni.length">
            <p class="mb-1">Assegnato a:</p>
            <ul>
              <li v-for="a in valutazione.assegnazioni" :key="a.pgv_pk">{{ a.pgv_nome }}</li>
            </ul>
          </template>
          <p v-else>Nessuno della Pattuglia GV sta leggendo questo diario.</p>
          <form class="d-grid gap-3" @submit.prevent="assegna">
            <ValutazioniSelettorePgv ref="selettore" v-model="pgv" />
            <button type="submit" class="btn btn-outline theme-primary" :disabled="!pgv || occupato === 'assegna'">Assegna</button>
          </form>
        </details>

        <details v-if="valutazione?.valutatore || valutazione?.confermata_da" class="plancia-spunti mt-3">
          <summary>Chi ha deciso e quando</summary>
          <dl class="plancia-dati">
            <template v-if="valutazione.valutatore">
              <dt>Valutato da</dt>
              <dd>{{ valutazione.valutatore }}</dd>
            </template>
            <template v-if="valutazione.confermata_da">
              <dt>Confermato da</dt>
              <dd>{{ valutazione.confermata_da }}</dd>
            </template>
            <template v-if="valutazione.aggiornata_at">
              <dt>Ultima modifica</dt>
              <dd>{{ formatoDataOra(valutazione.aggiornata_at) }}</dd>
            </template>
          </dl>
        </details>
        <p v-if="diario" class="mt-4 mb-0">
          <BadgeStato :stato="diario.stato" :etichetta="diario.stato_display" class="me-3" />
          <RouterLink :to="`/diari/${id}`">Pagina del diario</RouterLink>
        </p>
      </section>
    </div>
  </StatoCaricamento>
</template>
