<script setup lang="ts">
/**
 * Risultato di un import: riepilogo, righe da abbinare (Capo Reparto) con selettore Socio,
 * "Riprova ad abbinare" per gli import squadriglie, righe non importate e il loro CSV.
 */
import { reactive, ref, watch } from 'vue'

import { api, ErroreApi } from '@/api/http'
import IconaBs from '@/components/IconaBs.vue'
import {
  campiValorizzati,
  dataOra,
  etichettaEdizione,
  messaggioRiprova,
  righeScartate,
  tipoAvvisoRiprova,
  type EsitoRiconcilia,
  type EsitoRiprova,
  type LogImportazioneDettaglio,
  type SocioAutocomplete,
} from '@/components/importazioni/importazioni'
import ImportazioniSelettoreSocio from '@/components/importazioni/ImportazioniSelettoreSocio.vue'
import { mostraEmail } from '@/components/utenti/formato'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { scaricaESalva } from '@/composables/file'
import { useRichiesta } from '@/composables/richiesta'
import { useAvvisiStore } from '@/stores/avvisi'

const props = defineProps<{ id: string }>()
const avvisi = useAvvisiStore()

const log = useRichiesta(() => api.get<LogImportazioneDettaglio>(`/importazioni/log/${props.id}`))
watch(() => props.id, () => void log.esegui(), { immediate: true })

// --- Abbinamento a mano ------------------------------------------------------------------
const scelte = reactive<Record<number, SocioAutocomplete | null>>({})
const erroriRiga = reactive<Record<number, string[]>>({})
const inAssociazione = ref<number | null>(null)

async function associa(rigaId: number, numero: number): Promise<void> {
  const socio = scelte[rigaId]
  if (!socio) {
    erroriRiga[rigaId] = ['Scegli un capo.']
    return
  }
  erroriRiga[rigaId] = []
  inAssociazione.value = rigaId
  try {
    await api.post<EsitoRiconcilia>(`/importazioni/righe/${rigaId}/riconcilia`, { socio_pk: socio.id })
    avvisi.mostra(`Riga ${numero} abbinata a ${socio.label}.`)
    delete scelte[rigaId]
    await log.esegui()
  } catch (e) {
    const err = e instanceof ErroreApi ? e : null
    erroriRiga[rigaId] = err ? (Object.values(err.errori).flat().length ? Object.values(err.errori).flat() : [err.message]) : ['Errore imprevisto.']
  } finally {
    inAssociazione.value = null
  }
}

// --- Riprova ad abbinare ---------------------------------------------------------------------
const inRiprova = ref(false)
async function riprova(): Promise<void> {
  inRiprova.value = true
  try {
    const esito = await api.post<EsitoRiprova>(`/importazioni/log/${props.id}/riprova`)
    avvisi.mostra(messaggioRiprova(esito.risolte, esito.ancora_aperte), tipoAvvisoRiprova(esito.risolte, esito.ancora_aperte), 8000)
    await log.esegui()
  } catch (e) {
    avvisi.mostra(e instanceof ErroreApi ? e.message : 'Errore imprevisto.', 'danger')
  } finally {
    inRiprova.value = false
  }
}

// --- CSV delle righe non importate -----------------------------------------------------------------------
const inScarico = ref(false)
async function scaricaScarti(): Promise<void> {
  inScarico.value = true
  try {
    await scaricaESalva(`/api/v1/importazioni/log/${props.id}/scarti.csv`)
  } catch (e) {
    avvisi.mostra(e instanceof ErroreApi ? e.message : 'Scaricamento non riuscito.', 'danger')
  } finally {
    inScarico.value = false
  }
}
</script>

<template>
  <StatoCaricamento :in-corso="log.inCorso.value && !log.dati.value" :errore="log.errore.value" @riprova="log.esegui()">
    <template v-if="log.dati.value">
      <RouterLink :to="{ name: 'importazioni' }" class="plancia-indietro">
        <IconaBs nome="arrow-left" class="me-2" />Torna a Importa dati
      </RouterLink>
      <h1 class="mb-4">Risultato: {{ log.dati.value.tipo_display }} del {{ dataOra(log.dati.value.creato_at) }}</h1>

      <dl class="plancia-dati mb-6">
        <dt>File</dt>
        <dd class="text-break">{{ log.dati.value.file_nome }}</dd>
        <template v-if="log.dati.value.edizione_anno">
          <dt>Edizione</dt>
          <dd>{{ etichettaEdizione({ anno: log.dati.value.edizione_anno }) }}</dd>
        </template>
        <template v-if="log.dati.value.creato_da">
          <dt>Avviato da</dt>
          <dd class="text-break">{{ mostraEmail(log.dati.value.creato_da) }}</dd>
        </template>
        <dt>Righe nel file</dt>
        <dd>{{ log.dati.value.totale }}</dd>
        <dt>Importate</dt>
        <dd>{{ log.dati.value.ok }}</dd>
        <dt>Non importate</dt>
        <dd>{{ log.dati.value.scartati }}</dd>
        <dt>Da abbinare</dt>
        <dd>{{ log.dati.value.da_riconciliare || 'Nessuna' }}</dd>
      </dl>

      <!-- Righe da abbinare -->
      <section v-if="log.dati.value.righe_da_riconciliare.length" aria-labelledby="titolo-anomalie" class="mb-7">
        <h2 id="titolo-anomalie" class="h4">Righe da abbinare al Capo Reparto</h2>
        <p>
          Plancia non ha capito chi è il Capo Reparto.
          <template v-if="log.dati.value.e_squadriglie">
            Se hai appena importato i capi, premi «Riprova ad abbinare». Per le righe che restano,
          </template>
          <template v-else>Per ogni riga,</template>
          scegli il capo giusto e premi «Abbina». Puoi cercarlo per nome, cognome, gruppo, zona o codice socio.
        </p>
        <button
          v-if="log.dati.value.e_squadriglie"
          type="button"
          class="btn btn-outline theme-primary mb-4"
          :disabled="inRiprova"
          @click="riprova"
        >
          <span v-if="inRiprova" class="spinner-border spinner-sm me-1" aria-hidden="true" />
          <IconaBs v-else nome="arrow-repeat" class="me-1" />Riprova ad abbinare
        </button>

        <article
          v-for="riga in log.dati.value.righe_da_riconciliare"
          :key="riga.id"
          class="card mb-4 plancia-riga-anomalia"
          :aria-labelledby="`riga-${riga.id}-titolo`"
        >
          <div class="card-body">
            <h3 :id="`riga-${riga.id}-titolo`" class="h6">
              Riga {{ riga.numero }}
              <span v-if="riga.note" class="d-block fw-normal">{{ riga.note }}</span>
            </h3>
            <div class="row g-4 align-items-start">
              <dl class="col-12 md:col-5 plancia-dati mb-0">
                <template v-for="[k, v] in campiValorizzati(riga.dati_grezzi)" :key="k">
                  <dt>{{ k }}</dt>
                  <dd class="text-break">{{ mostraEmail(v) }}</dd>
                </template>
              </dl>
              <form class="col-12 md:col-7" novalidate @submit.prevent="associa(riga.id, riga.numero)">
                <ImportazioniSelettoreSocio
                  v-model="scelte[riga.id]"
                  etichetta="Scegli il Capo Reparto"
                  categoria="capo"
                  :errori="erroriRiga[riga.id]"
                />
                <button type="submit" class="btn btn-solid theme-primary mt-2" :disabled="inAssociazione === riga.id">
                  <span v-if="inAssociazione === riga.id" class="spinner-border spinner-sm me-1" aria-hidden="true" />
                  Abbina<span class="visually-hidden"> la riga {{ riga.numero }}</span>
                </button>
              </form>
            </div>
          </div>
        </article>
      </section>
      <p v-else role="status">Non ci sono righe da abbinare.</p>

      <!-- Righe non importate -->
      <div v-if="log.dati.value.scartati && !log.dati.value.righe_scartate.length" class="alert theme-warning mt-6" role="alert">
        <IconaBs nome="exclamation-triangle" class="me-1" />
        <strong>{{ righeScartate(log.dati.value.scartati) }}</strong>, ma Plancia non ha salvato i dettagli.
        Importa di nuovo il file per vederli.
      </div>
      <section v-else-if="log.dati.value.righe_scartate.length" class="mt-6" aria-labelledby="titolo-scartate">
        <h2 id="titolo-scartate" class="h4">Righe non importate ({{ log.dati.value.righe_scartate.length }})</h2>
        <p>Correggi queste righe nel file, poi importalo di nuovo. Il motivo è scritto nella colonna «Errore».</p>
        <button type="button" class="btn btn-outline theme-secondary mb-4" :disabled="inScarico" @click="scaricaScarti">
          <span v-if="inScarico" class="spinner-border spinner-sm me-1" aria-hidden="true" />
          <IconaBs v-else nome="download" class="me-1" />Scarica queste righe (CSV)
        </button>
        <div class="table-responsive">
          <table class="table md:table-stacked align-middle">
            <caption class="visually-hidden">Righe non importate e motivo</caption>
            <thead>
              <tr>
                <th scope="col" class="text-nowrap">Riga</th>
                <th scope="col">Dati principali</th>
                <th scope="col">Errore</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="riga in log.dati.value.righe_scartate" :key="riga.id">
                <td data-cell="Riga"><span class="md:d-none">Riga </span>{{ riga.numero }}</td>
                <td class="plancia-dati-scarto text-break" data-cell="Dati principali">
                  <span v-for="[k, v] in campiValorizzati(riga.dati_grezzi)" :key="k" class="me-2 d-inline-block">
                    <span class="fg-2">{{ k }}:</span> {{ mostraEmail(v) }}
                  </span>
                </td>
                <td data-cell="Errore"><span class="fg-danger">{{ riga.note || '—' }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </StatoCaricamento>
</template>

<style scoped>
.plancia-riga-anomalia {
  border-color: var(--bs-warning-border, #ffc107);
}
.plancia-dati-scarto {
  min-width: 16rem;
}
</style>
