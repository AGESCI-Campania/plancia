<script setup lang="ts">
/**
 * Importa dati: un percorso in quattro passi (che cosa, quale file, carica, risultato), una cosa
 * alla volta, e sotto lo storico paginato dei log con filtro per tipo.
 */
import { computed, nextTick, onMounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, type Pagina } from '@/api/http'
import IconaBs from '@/components/IconaBs.vue'
import ImportazioniSchedaTracciato from '@/components/importazioni/ImportazioniSchedaTracciato.vue'
import {
  dataOra,
  descrizione,
  etichettaEdizione,
  ordinaTracciati,
  type EdizioneBreve,
  type EsitoLancio,
  type LogImportazione,
  type Tracciato,
} from '@/components/importazioni/importazioni'
import PaginazioneElenco from '@/components/PaginazioneElenco.vue'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { useRichiesta } from '@/composables/richiesta'

const LIMITE = 30
const route = useRoute()
const router = useRouter()

// --- Tracciati ed edizioni per il percorso --------------------------------------------------
const tracciati = useRichiesta(async () => ordinaTracciati(await api.get<Tracciato[]>('/importazioni/tracciati')))
const edizioni = useRichiesta(async () =>
  (await api.get<EdizioneBreve[]>('/edizioni')).sort((a, b) => b.anno - a.anno),
)

// --- Storico (filtro e pagina nella query string: link condivisibili, "indietro" funziona) --
const tipo = ref(typeof route.query.tipo === 'string' ? route.query.tipo : '')
const offset = ref(Number(route.query.offset) || 0)
const storico = useRichiesta(() =>
  api.get<Pagina<LogImportazione>>('/importazioni/log', { tipo: tipo.value, limit: LIMITE, offset: offset.value }),
)
/** Tipi con uno storico: i tracciati che scrivono un log (Risposte EG invia una email). */
const tipiStorico = computed(() => (tracciati.dati.value ?? []).filter((t) => t.chiave !== 'risposte_eg'))

watch(tipo, () => {
  offset.value = 0
})
watch([tipo, offset], () => {
  void router.replace({ query: { ...route.query, tipo: tipo.value || undefined, offset: offset.value || undefined } })
  void storico.esegui()
})

onMounted(() => {
  void tracciati.esegui()
  void edizioni.esegui()
  void storico.esegui()
})

// --- Percorso a passi ------------------------------------------------------------------------
const TITOLI = {
  1: 'Scegli che cosa importare',
  2: 'Controlla il file',
  3: 'Carica il file',
  4: 'Controlla il risultato',
} as const
const passo = ref<keyof typeof TITOLI>(1)
const chiave = ref('')
const scelto = computed(() => tracciati.dati.value?.find((t) => t.chiave === chiave.value))
const messaggio = ref('')

const titoloPasso = useTemplateRef<HTMLElement>('titoloPasso')
async function vai(n: keyof typeof TITOLI): Promise<void> {
  passo.value = n
  await nextTick()
  titoloPasso.value?.focus()
}

function avviato(esito: EsitoLancio): void {
  messaggio.value = esito.messaggio
  void vai(4)
  // Il task parte in background: il log compare quando il worker lo crea.
  void storico.esegui()
  setTimeout(() => void storico.esegui(), 3000)
}

function ricomincia(): void {
  chiave.value = ''
  void vai(1)
}
</script>

<template>
  <h1 class="mb-5">Importa dati</h1>

  <section class="mb-8" aria-labelledby="titolo-passo">
    <h2 id="titolo-passo" ref="titoloPasso" tabindex="-1" class="h4 mb-4">{{ passo }}. {{ TITOLI[passo] }}</h2>
    <StatoCaricamento :in-corso="tracciati.inCorso.value" :errore="tracciati.errore.value" @riprova="tracciati.esegui()">
      <form v-if="passo === 1" class="plancia-percorso" novalidate @submit.prevent="scelto && vai(2)">
        <fieldset class="mb-4" aria-labelledby="titolo-passo">
          <label v-for="t in tracciati.dati.value ?? []" :key="t.chiave" class="plancia-scelta">
            <input v-model="chiave" type="radio" class="radio" name="tipo-import" :value="t.chiave" />
            <span>
              <strong class="d-block">{{ t.etichetta }}<template v-if="descrizione(t.chiave).nota"> ({{ descrizione(t.chiave).nota }})</template></strong>
              <span class="fw-normal">{{ descrizione(t.chiave).descrizione }}</span>
            </span>
          </label>
        </fieldset>
        <p>Di solito l’ordine è: prima i capi, poi le squadriglie iscritte, poi, se serve, i ragazzi.</p>
        <button type="submit" class="btn btn-solid theme-primary" :disabled="!scelto">Avanti</button>
      </form>

      <div v-else-if="(passo === 2 || passo === 3) && scelto" class="plancia-percorso">
        <p class="fw-semibold">Stai importando: {{ scelto.etichetta }}</p>
        <div v-if="edizioni.errore.value" class="alert theme-warning" role="alert">
          Elenco delle edizioni non disponibile: {{ edizioni.errore.value }}
        </div>
        <ImportazioniSchedaTracciato
          :key="scelto.chiave"
          :tracciato="scelto"
          :passo="passo"
          :edizioni="edizioni.dati.value ?? []"
          @avanti="vai(3)"
          @indietro="vai(passo === 3 ? 2 : 1)"
          @avviato="avviato"
        />
      </div>

      <div v-else class="plancia-percorso">
        <p role="status">{{ messaggio }}</p>
        <p v-if="chiave !== 'risposte_eg'">
          Tra qualche istante il risultato compare nello storico qui sotto. Se non lo vedi premi «Aggiorna», poi «Apri».
        </p>
        <button type="button" class="btn btn-outline theme-primary" @click="ricomincia">Importa un altro file</button>
      </div>
    </StatoCaricamento>
  </section>

  <section aria-labelledby="titolo-storico">
    <div class="d-flex flex-wrap align-items-end gap-3 mb-4">
      <h2 id="titolo-storico" class="h4 mb-0 me-auto">Storico import</h2>
      <div>
        <label for="filtro-tipo" class="form-label mb-1">Tipo di file</label>
        <select id="filtro-tipo" v-model="tipo" class="form-control">
          <option value="">Tutti</option>
          <option v-for="t in tipiStorico" :key="t.chiave" :value="t.chiave">{{ t.etichetta }}</option>
        </select>
      </div>
      <button type="button" class="btn btn-outline theme-secondary" :disabled="storico.inCorso.value" @click="storico.esegui()">
        <IconaBs nome="arrow-clockwise" class="me-1" />Aggiorna
      </button>
    </div>

    <StatoCaricamento
      :in-corso="storico.inCorso.value && !storico.dati.value"
      :errore="storico.errore.value"
      :vuoto="!storico.dati.value?.items.length"
      messaggio-vuoto="Nessun import eseguito."
      @riprova="storico.esegui()"
    >
      <div class="table-responsive">
        <table class="table md:table-stacked align-middle">
          <caption class="visually-hidden">Storico delle importazioni</caption>
          <thead>
            <tr>
              <th scope="col">Tipo</th>
              <th scope="col">Data</th>
              <th scope="col">Righe</th>
              <th scope="col"><span class="visually-hidden">Azioni</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="log in storico.dati.value?.items" :key="log.id">
              <td data-cell="Tipo">
                <strong>{{ log.tipo_display }}</strong>
                <span class="d-block fg-2 fw-normal text-break">{{ log.file_nome }}</span>
              </td>
              <td data-cell="Data">
                {{ dataOra(log.creato_at) }}
                <span v-if="log.edizione_anno" class="d-block fg-2">{{ etichettaEdizione({ anno: log.edizione_anno }) }}</span>
              </td>
              <td data-cell="Righe">
                {{ log.totale }} in tutto, {{ log.ok }} {{ log.ok === 1 ? 'importata' : 'importate' }}
                <span v-if="log.scartati" class="d-block">{{ log.scartati }} non {{ log.scartati === 1 ? 'importata' : 'importate' }}</span>
                <span v-if="log.da_riconciliare" class="d-block fw-semibold">{{ log.da_riconciliare }} da abbinare</span>
              </td>
              <td class="plancia-azioni-riga">
                <RouterLink :to="{ name: 'importazioni-dettaglio', params: { id: log.id } }" class="btn btn-outline theme-primary">
                  Apri<span class="visually-hidden"> il risultato del {{ dataOra(log.creato_at) }}</span>
                </RouterLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <PaginazioneElenco v-model:offset="offset" :totale="storico.dati.value?.count ?? 0" :limite="LIMITE" />
    </StatoCaricamento>
  </section>
</template>
