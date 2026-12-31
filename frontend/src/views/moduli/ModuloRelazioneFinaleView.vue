<script setup lang="ts">
// Relazione finale del Capo Reparto (mai visibile al Capo Squadriglia).
import { computed } from 'vue'

import type { components } from '@/api/schema'
import IconaBs from '@/components/IconaBs.vue'
import CampoModulo from '@/components/moduli/CampoModulo.vue'
import PaginaModulo from '@/components/moduli/PaginaModulo.vue'
import { usePaginaModulo } from '@/composables/paginaModulo'
import { RELAZIONE } from '@/domande'

type Relazione = components['schemas']['RelazioneFinaleSchema']

const props = defineProps<{ id: string }>()
const pagina = usePaginaModulo<Relazione>(props.id, 'relazione_finale')
const { diario, modulo, solaLettura, nonVisibile } = pagina
const { dati } = modulo
// Alias non nullo per il template (usato solo dentro `v-if="dati"`)
const d = computed(() => dati.value as Relazione)

// Scelta a tre valori come il NullBooleanSelect del form web
const SCELTE_CONQUISTATA = [
  { valore: 'true', etichetta: 'Sì' },
  { valore: 'false', etichetta: 'No' },
]
const conquistata = computed<string | null | undefined>({
  get: () => {
    const v = dati.value?.specialita_conquistata
    return v === null || v === undefined ? '' : String(v)
  },
  set: (v) => {
    if (dati.value) dati.value.specialita_conquistata = v === 'true' ? true : v === 'false' ? false : null
  },
})

type CampoTesto = 'sintesi_impresa_1' | 'sintesi_impresa_2' | 'sintesi_missione' | 'considerazioni'
const CAMPI: CampoTesto[] = ['sintesi_impresa_1', 'sintesi_impresa_2', 'sintesi_missione', 'considerazioni']
/** Seconda impresa e missione si commentano solo se dovute o svolte (stessa regola del backend). */
const campi = computed(() => {
  const passi = diario.value?.stato_moduli?.passi ?? []
  const serve = (chiave: string) => passi.some((p) => p.chiave === chiave && (p.obbligatorio || p.stato !== 'vuoto'))
  return CAMPI.filter((campo) => {
    const passo = /^sintesi_(impresa_2|missione)$/.exec(campo)?.[1]
    return !passo || serve(passo) || Boolean(d.value[campo])
  })
})
</script>

<template>
  <div v-if="nonVisibile" class="alert theme-warning" role="alert">
    La relazione finale del Capo Reparto non è visibile al Capo Squadriglia.
    <RouterLink :to="`/diari/${id}`">Torna al diario</RouterLink>
  </div>
  <PaginaModulo
    v-else
    :diario-id="id"
    chiave="relazione_finale"
    :diario="diario"
    :errore-diario="pagina.errore.value"
    :in-corso-diario="pagina.inCorso.value"
    :copia-locale="pagina.copiaLocale.value"
    :modulo="modulo"
    :sola-lettura="solaLettura"
    :avviso-sola-lettura="pagina.avvisoSolaLettura.value"
    @ricarica-diario="pagina.ricaricaDiario()"
  >
    <div class="alert theme-warning d-flex align-items-center gap-2 small" role="note">
      <IconaBs nome="lock-fill" />
      Il Capo Squadriglia non vede questa pagina.
    </div>
    <template v-if="dati">
      <div class="row g-4 mb-4">
        <div v-for="campo in campi" :key="campo" class="col-12">
          <CampoModulo
            v-model="d[campo]"
            tipo="textarea"
            :maxlength="10000"
            :campo="campo"
            :domanda="RELAZIONE.domande[campo]"
            :errori="modulo.erroriDi(campo)"
            :sola-lettura="solaLettura"
          />
        </div>
        <div class="col-12 md:col-8">
          <CampoModulo
            v-model="conquistata"
            tipo="select"
            campo="specialita_conquistata"
            :etichetta="RELAZIONE.domande.specialita_conquistata!.testo"
            vuota="Non ancora deciso"
            :opzioni="SCELTE_CONQUISTATA"
            :errori="modulo.erroriDi('specialita_conquistata')"
            :sola-lettura="solaLettura"
          />
        </div>
      </div>
    </template>
  </PaginaModulo>
</template>
