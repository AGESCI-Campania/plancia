<script setup lang="ts">
/** Storico del diario (solo staff): si legge quando si apre, contiene esiti non pubblicati. */
import { api } from '@/api/http'
import type { components } from '@/api/schema'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { formatoDataOra } from '@/composables/edizioni'
import { useRichiesta } from '@/composables/richiesta'

const props = defineProps<{ id: number }>()
type Voce = components['schemas']['VoceStoricoSchema']
const storico = useRichiesta(() => api.get<Voce[]>(`/diari/${props.id}/storico`))

function apri(evento: Event): void {
  if ((evento.target as HTMLDetailsElement).open) void storico.esegui()
}
const passaggio = (v: Voce) => {
  const esito = v.esito_a_display && v.esito_a_display !== v.esito_da_display ? `Esito: ${v.esito_a_display}` : ''
  const stato = v.stato_a !== v.stato_da ? `Da «${v.stato_da_display}» a «${v.stato_a_display}»` : ''
  return [stato, esito].filter(Boolean).join('. ')
}
</script>

<template>
  <details class="plancia-spunti" @toggle="apri">
    <summary>Storico del diario</summary>
    <StatoCaricamento
      :in-corso="storico.inCorso.value && !storico.dati.value"
      :errore="storico.errore.value"
      :vuoto="storico.dati.value?.length === 0"
      messaggio-vuoto="Nessun passaggio registrato."
      @riprova="storico.esegui"
    >
      <ol class="plancia-storico">
        <li v-for="v in storico.dati.value ?? []" :key="v.id">
          <strong>{{ v.azione_display }}</strong>
          <span class="d-block fg-2">
            {{ formatoDataOra(v.creato_at) }}, {{ v.autore ?? 'operazione automatica' }}
            <template v-if="v.operatore">(operava {{ v.operatore }})</template>
          </span>
          <span v-if="passaggio(v)" class="d-block">{{ passaggio(v) }}</span>
          <span v-if="v.nota" class="d-block plancia-a-capo">{{ v.nota }}</span>
        </li>
      </ol>
    </StatoCaricamento>
    <p class="form-text">Lo storico parte dalla versione 3.2.0: i passaggi precedenti non ci sono.</p>
  </details>
</template>
