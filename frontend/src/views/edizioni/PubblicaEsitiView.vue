<script setup lang="ts">
/**
 * Pubblicazione degli esiti di un'edizione: prima l'elenco esatto, poi un solo pulsante. Si
 * pubblica solo ciò che si vede: un esito cambiato o aggiunto nel frattempo resta fuori.
 */
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/http'
import type { components } from '@/api/schema'
import type { PubblicaEsiti } from '@/api/tipi-edizioni'
import IconaBs from '@/components/IconaBs.vue'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { conferma } from '@/composables/conferma'
import { coloreEsito } from '@/composables/edizioni'
import { useRichiesta } from '@/composables/richiesta'
import { useAvvisiStore } from '@/stores/avvisi'

type Esito = components['schemas']['EsitoDaPubblicareSchema']
const props = defineProps<{ id: number }>()
const avvisi = useAvvisiStore()
const elenco = useRichiesta(() => api.get<Esito[]>(`/edizioni/${props.id}/esiti-da-pubblicare`))
onMounted(elenco.esegui)
watch(() => props.id, elenco.esegui)

const scadenza = ref('')
const scadenze = computed(() => [
  ...new Map((elenco.dati.value ?? []).map((e) => [e.scadenza, e.scadenza_display])).entries(),
])
const esiti = computed(() => (elenco.dati.value ?? []).filter((e) => !scadenza.value || e.scadenza === scadenza.value))
const quanti = (n: number) => (n === 1 ? '1 esito' : `${n} esiti`)

const inCorso = ref(false)
async function pubblica(): Promise<void> {
  const visti = esiti.value.map((e) => ({ diario_id: e.diario_id, esito: e.esito }))
  const ok = await conferma('I Capi Reparto li vedranno subito e non si potranno più cambiare.', {
    titolo: `Pubblicare ${quanti(visti.length)}?`,
    testoConferma: 'Pubblica',
  })
  if (!ok) return
  inCorso.value = true
  try {
    const { pubblicati } = await api.post<PubblicaEsiti>(`/edizioni/${props.id}/esiti-da-pubblicare`, { esiti: visti })
    const esclusi = visti.length - pubblicati
    avvisi.mostra(
      `${quanti(pubblicati)} ${pubblicati === 1 ? 'pubblicato' : 'pubblicati'}.${esclusi ? ` ${quanti(esclusi)} nel frattempo ${esclusi === 1 ? 'è cambiato' : 'sono cambiati'}: controlla di nuovo l’elenco.` : ''}`,
      esclusi ? 'warning' : 'success',
      esclusi ? 0 : 5000,
    )
    scadenza.value = ''
    await elenco.esegui()
  } catch (e) {
    avvisi.mostra(e instanceof Error ? e.message : 'Pubblicazione non riuscita.', 'danger')
  } finally {
    inCorso.value = false
  }
}
</script>

<template>
  <RouterLink to="/" class="plancia-indietro"><IconaBs nome="arrow-left" class="me-2" />Torna alle cose da fare</RouterLink>
  <h1>Pubblica gli esiti</h1>
  <StatoCaricamento
    :in-corso="elenco.inCorso.value && !elenco.dati.value"
    :errore="elenco.errore.value"
    @riprova="elenco.esegui"
  >
    <p v-if="!elenco.dati.value?.length">Non ci sono esiti da pubblicare.</p>
    <template v-else>
      <p>Controlla l’elenco. Dopo la pubblicazione i Capi Reparto vedono l’esito e non si può più cambiare.</p>
      <div v-if="scadenze.length > 1" class="mb-4 plancia-campo-stretto">
        <label for="esiti-scadenza" class="form-label fw-semibold">Quali esiti</label>
        <select id="esiti-scadenza" v-model="scadenza" class="form-control">
          <option value="">Tutti</option>
          <option v-for="[chiave, nome] in scadenze" :key="chiave" :value="chiave">{{ nome }}</option>
        </select>
      </div>
      <div class="table-responsive">
        <table class="table md:table-stacked align-middle">
          <caption class="visually-hidden">Esiti da pubblicare</caption>
          <thead>
            <tr>
              <th scope="col">Squadriglia</th>
              <th scope="col">Capo Reparto</th>
              <th scope="col">Esito</th>
              <th scope="col"><span class="visually-hidden">Azioni</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in esiti" :key="e.diario_id">
              <td data-cell="Squadriglia">
                <strong>{{ e.squadriglia }}</strong>
                <span class="d-block fg-2 fw-normal">{{ e.reparto }}, {{ e.zona }}</span>
              </td>
              <td data-cell="Capo Reparto">{{ e.capo_reparto ?? '—' }}</td>
              <td data-cell="Esito"><span class="badge" :class="`theme-${coloreEsito(e.esito)}`">{{ e.esito_display }}</span></td>
              <td class="plancia-azioni-riga">
                <RouterLink :to="`/diari/${e.diario_id}/valutazione`" class="btn btn-outline theme-primary">
                  Cambia esito<span class="visually-hidden">: {{ e.squadriglia }}</span>
                </RouterLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <button type="button" class="btn btn-solid theme-primary mt-4" :disabled="inCorso || !esiti.length" @click="pubblica">
        <span v-if="inCorso" class="spinner-border spinner-sm me-2" aria-hidden="true" />Pubblica {{ quanti(esiti.length) }}
      </button>
    </template>
  </StatoCaricamento>
</template>
