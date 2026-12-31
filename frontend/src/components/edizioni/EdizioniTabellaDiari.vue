<script setup lang="ts">
/**
 * Diari dell'edizione visibili all'utente (`GET /diari?edizione_id=`): ricerca sempre in vista,
 * altri filtri richiusi, ordinamento e paginazione lato server. Sul telefono una scheda per diario.
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api, ErroreApi, type Pagina } from '@/api/http'
import type { DiarioRiga, FiltriDiari } from '@/api/tipi-edizioni'
import BadgeStato from '@/components/BadgeStato.vue'
import IconaBs from '@/components/IconaBs.vue'
import PaginazioneElenco from '@/components/PaginazioneElenco.vue'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { STATI_DOPO_INVIO } from '@/components/diari/diari'
import { direzioneOrdinamento, ordinamentoSuccessivo } from '@/composables/edizioni'
import { FASI } from '@/composables/fasi'
import { scaricaESalva } from '@/composables/file'
import { useRichiesta } from '@/composables/richiesta'
import { useAvvisiStore } from '@/stores/avvisi'
import { useSessioneStore } from '@/stores/sessione'

const props = defineProps<{ edizioneId: number; mostraValutazione?: boolean }>()
/** Filtro per stato, condiviso con i pulsanti delle fasi. */
const stati = defineModel<string[]>('stati', { default: () => [] })
/** Uno stato solo, per il menu a tendina (una fase intera non è una sua voce). */
const stato = computed({
  get: () => (stati.value.length === 1 ? stati.value[0]! : ''),
  set: (v) => (stati.value = v ? [v] : []),
})

const avvisi = useAvvisiStore()
const PER_PAGINA = [5, 10, 25, 50, 100, 200]
const TUTTI = 10000

const q = ref('')
const zona = ref('')
const gruppo = ref('')
const specialita = ref('')
const tipo = ref('')
const limite = ref(25)
const offset = ref(0)
const ordina = ref('')

const filtri = useRichiesta(() =>
  api.get<FiltriDiari>('/diari/filtri', { edizione_id: props.edizioneId }),
)
const elenco = useRichiesta(() =>
  api.get<Pagina<DiarioRiga>>('/diari', {
    edizione_id: props.edizioneId,
    q: q.value.trim(),
    zona_id: zona.value,
    gruppo_id: gruppo.value,
    specialita: specialita.value,
    stato: stati.value.join(','),
    tipo: tipo.value,
    ordina: ordina.value,
    limit: limite.value,
    offset: offset.value,
  }),
)
const righe = computed(() => elenco.dati.value?.items ?? [])
const totale = computed(() => elenco.dati.value?.count ?? 0)
const filtriAttivi = computed(() =>
  Boolean(q.value || zona.value || gruppo.value || specialita.value || stati.value.length || tipo.value),
)
// Con pochi diari (il Capo Squadriglia ne vede uno) i filtri sono solo rumore: compaiono
// quando l'elenco senza filtri supera la pagina più piccola.
const totaleSenzaFiltri = ref<number | null>(null)
watch(
  () => elenco.dati.value,
  (dati) => {
    if (dati && !filtriAttivi.value) totaleSenzaFiltri.value = dati.count
  },
)
const mostraFiltri = computed(() => filtriAttivi.value || (totaleSenzaFiltri.value ?? 0) > PER_PAGINA[0]!)

onMounted(() => {
  void filtri.esegui()
  void elenco.esegui()
})

// I filtri riportano alla prima pagina; la ricerca testuale aspetta che si smetta di scrivere.
let attesa: ReturnType<typeof setTimeout> | undefined
watch(q, () => {
  clearTimeout(attesa)
  attesa = setTimeout(ricarica, 300)
})
onBeforeUnmount(() => clearTimeout(attesa))
watch([zona, gruppo, specialita, stati, tipo, limite, ordina], ricarica)
watch(offset, () => void elenco.esegui())
watch(
  () => props.edizioneId,
  () => {
    totaleSenzaFiltri.value = null
    void filtri.esegui()
    ricarica()
  },
)

function ricarica(): void {
  if (offset.value !== 0) offset.value = 0 // il watch su offset ricarica
  else void elenco.esegui()
}

function azzera(): void {
  q.value = zona.value = gruppo.value = specialita.value = tipo.value = ''
  stati.value = []
}

function ordinaPer(campo: string): void {
  ordina.value = ordinamentoSuccessivo(ordina.value, campo)
}

const referente = (r: DiarioRiga['csq']) => (r ? `${r.cognome} ${r.nome}` : '—')

const scaricando = ref<number | null>(null)
async function scaricaPdf(d: DiarioRiga): Promise<void> {
  scaricando.value = d.id
  try {
    await scaricaESalva(`/api/v1/diari/${d.id}/pdf`)
  } catch (e) {
    // 202 (PDF in preparazione) arriva come JSON: il messaggio spiega lo stato
    const corpo = e instanceof ErroreApi ? (e.corpo as { messaggio?: string } | null) : null
    avvisi.mostra(corpo?.messaggio ?? (e instanceof Error ? e.message : 'PDF non disponibile.'), 'warning')
  } finally {
    scaricando.value = null
  }
}

const STATI_VALUTATI = new Set(FASI.find((f) => f.chiave === 'valutati')!.stati)

const COLONNE = [
  { campo: 'squadriglia', etichetta: 'Squadriglia' },
  { campo: 'csq', etichetta: 'Capi' },
  { campo: 'stato', etichetta: 'Stato' },
]
/** Pulsante della riga: valuta chi può, gli altri aprono il diario. */
const sessione = useSessioneStore()
const daValutare = (d: DiarioRiga) =>
  props.mostraValutazione &&
  !d.pubblicato &&
  STATI_DOPO_INVIO.has(d.stato) &&
  // Un esito già deciso lo cambiano solo Incaricati EG e Admin
  !(STATI_VALUTATI.has(d.stato) && sessione.me?.ruolo.chiave === 'segreteria')
</script>

<template>
  <div>
    <form v-if="mostraFiltri" class="mb-5" role="search" aria-label="Filtri dei diari" @submit.prevent>
      <label for="diari-cerca" class="form-label fw-semibold">Cerca squadriglia o capo</label>
      <input id="diari-cerca" v-model="q" type="search" class="form-control" autocomplete="off" />
      <details class="plancia-spunti">
        <summary>Altri filtri</summary>
        <div class="row g-4 mt-0">
          <div class="col-12 sm:col-6 lg:col-4">
            <label for="diari-zona" class="form-label">Zona</label>
            <select id="diari-zona" v-model="zona" class="form-control">
              <option value="">Tutte</option>
              <option v-for="z in filtri.dati.value?.zone ?? []" :key="z.id" :value="String(z.id)">{{ z.nome }}</option>
            </select>
          </div>
          <div class="col-12 sm:col-6 lg:col-4">
            <label for="diari-gruppo" class="form-label">Gruppo</label>
            <select id="diari-gruppo" v-model="gruppo" class="form-control">
              <option value="">Tutti</option>
              <option v-for="g in filtri.dati.value?.gruppi ?? []" :key="g.id" :value="String(g.id)">{{ g.nome }}</option>
            </select>
          </div>
          <div class="col-12 sm:col-6 lg:col-4">
            <label for="diari-specialita" class="form-label">Specialità</label>
            <select id="diari-specialita" v-model="specialita" class="form-control">
              <option value="">Tutte</option>
              <option v-for="s in filtri.dati.value?.specialita ?? []" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <div class="col-12 sm:col-6 lg:col-4">
            <label for="diari-stato" class="form-label">Stato</label>
            <select id="diari-stato" v-model="stato" class="form-control">
              <option value="">Tutti</option>
              <option v-for="s in filtri.dati.value?.stati ?? []" :key="s.valore" :value="s.valore">{{ s.etichetta }}</option>
            </select>
          </div>
          <div class="col-12 sm:col-6 lg:col-4">
            <label for="diari-tipo" class="form-label">Nuovo o rinnovo</label>
            <select id="diari-tipo" v-model="tipo" class="form-control">
              <option value="">Tutti</option>
              <option v-for="t in filtri.dati.value?.tipi ?? []" :key="t.valore" :value="t.valore">{{ t.etichetta }}</option>
            </select>
          </div>
          <div class="col-12 sm:col-6 lg:col-4">
            <label for="diari-per-pagina" class="form-label">Diari per pagina</label>
            <select id="diari-per-pagina" v-model.number="limite" class="form-control">
              <option v-for="n in PER_PAGINA" :key="n" :value="n">{{ n }}</option>
              <option :value="TUTTI">Tutti</option>
            </select>
          </div>
        </div>
      </details>
    </form>

    <StatoCaricamento
      :in-corso="elenco.inCorso.value && !elenco.dati.value"
      :errore="elenco.errore.value"
      @riprova="elenco.esegui"
    >
      <p class="d-flex flex-wrap align-items-center gap-3 mb-3">
        <span role="status">{{ totale === 1 ? '1 diario' : `${totale} diari` }}</span>
        <button v-if="filtriAttivi" type="button" class="btn btn-text theme-primary" @click="azzera">Togli i filtri</button>
      </p>
      <p v-if="!righe.length" class="fg-2">
        {{ filtriAttivi ? 'Nessun diario trovato con questi filtri.' : 'Non ci sono ancora diari.' }}
      </p>
      <div v-else class="table-responsive" :aria-busy="elenco.inCorso.value">
        <table class="table md:table-stacked align-middle">
          <caption class="visually-hidden">Diari dell'edizione</caption>
          <thead>
            <tr>
              <th v-for="c in COLONNE" :key="c.campo" scope="col" :aria-sort="direzioneOrdinamento(ordina, c.campo)">
                <button type="button" class="btn btn-text p-0 fw-semibold text-nowrap" @click="ordinaPer(c.campo)">
                  {{ c.etichetta }}
                  <IconaBs
                    :nome="direzioneOrdinamento(ordina, c.campo) === 'ascending' ? 'chevron-up' : direzioneOrdinamento(ordina, c.campo) === 'descending' ? 'chevron-down' : 'chevron-expand'"
                    class="ms-1 fg-2"
                  />
                </button>
              </th>
              <th scope="col"><span class="visually-hidden">Azioni</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in righe" :key="d.id">
              <td data-cell="Squadriglia">
                <RouterLink :to="`/diari/${d.id}`" class="fw-semibold">{{ d.squadriglia }}</RouterLink>
                <span class="d-block fg-2 fw-normal">{{ d.reparto }}, {{ d.gruppo }}</span>
                <span class="d-block fg-2 fw-normal">{{ [d.specialita, d.tipo_display, d.zona].filter(Boolean).join(' · ') }}</span>
              </td>
              <td data-cell="Capi">
                {{ referente(d.csq) }}
                <span class="d-block fg-2 fw-normal">{{ referente(d.crp) }}</span>
              </td>
              <td data-cell="Stato"><BadgeStato :stato="d.stato" :etichetta="d.stato_display" /></td>
              <td class="plancia-azioni-riga">
                <button
                  v-if="d.puo_pdf"
                  type="button"
                  class="btn btn-text theme-secondary"
                  :disabled="scaricando === d.id"
                  @click="scaricaPdf(d)"
                >
                  PDF<span class="visually-hidden"> di {{ d.squadriglia }}</span>
                </button>
                <RouterLink v-if="daValutare(d)" :to="`/diari/${d.id}/valutazione`" class="btn btn-solid theme-primary">
                  {{ STATI_VALUTATI.has(d.stato) ? 'Cambia esito' : 'Valuta' }}<span class="visually-hidden">: {{ d.squadriglia }}</span>
                </RouterLink>
                <RouterLink v-else :to="`/diari/${d.id}`" class="btn btn-outline theme-primary">
                  Apri<span class="visually-hidden"> {{ d.squadriglia }}</span>
                </RouterLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <PaginazioneElenco v-if="limite !== TUTTI && righe.length" v-model:offset="offset" :totale="totale" :limite="limite" />
    </StatoCaricamento>
  </div>
</template>
