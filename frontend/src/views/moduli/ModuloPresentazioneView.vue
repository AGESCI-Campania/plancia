<script setup lang="ts">
// Passo 2 — Chi siamo: che cosa sappiamo fare e membri.
import { computed } from 'vue'

import type { components } from '@/api/schema'
import CampoModulo from '@/components/moduli/CampoModulo.vue'
import PaginaModulo from '@/components/moduli/PaginaModulo.vue'
import RigheRipetute from '@/components/moduli/RigheRipetute.vue'
import { nuovaRiga } from '@/composables/moduloDiario'
import { usePaginaModulo } from '@/composables/paginaModulo'
import { idCampo, passo } from '@/domande'

type Membro = Omit<components['schemas']['MembroSqSchema'], 'id'> & { id: number | null; _k?: string }
type Presentazione = { cosa_sappiamo_fare: string; membri: Membro[] }

const DOMANDE = passo('presentazione').domande
const props = defineProps<{ id: string }>()
const pagina = usePaginaModulo<Presentazione>(props.id, 'presentazione', {
  // Una riga aggiunta e lasciata senza nome non si invia
  righeVuote: { membri: (r) => !String(r.nome ?? '').trim() },
})
const { diario, opzioni, modulo, solaLettura } = pagina
const { dati } = modulo
// Alias non nullo per il template (usato solo dentro `v-if="dati"`)
const d = computed(() => dati.value as Presentazione)
const nuovoMembro = (): Membro => nuovaRiga({ id: null, nome: '', ruolo: '', sentiero: 'non_specificato' })
</script>

<template>
  <PaginaModulo
    :diario-id="id"
    chiave="presentazione"
    :diario="diario"
    :errore-diario="pagina.errore.value"
    :in-corso-diario="pagina.inCorso.value"
    :copia-locale="pagina.copiaLocale.value"
    :modulo="modulo"
    :sola-lettura="solaLettura"
    :avviso-sola-lettura="pagina.avvisoSolaLettura.value"
    @ricarica-diario="pagina.ricaricaDiario()"
  >
    <template v-if="dati">
      <div class="mb-6">
        <CampoModulo
          v-model="d.cosa_sappiamo_fare"
          tipo="textarea"
          :righe="5"
          :maxlength="10000"
          campo="cosa_sappiamo_fare"
          :domanda="DOMANDE.cosa_sappiamo_fare"
          :errori="modulo.erroriDi('cosa_sappiamo_fare')"
          :sola-lettura="solaLettura"
        />
      </div>

      <fieldset class="mb-4">
        <legend class="plancia-domanda">{{ DOMANDE.membri!.testo }}</legend>
        <p class="form-text mt-0 mb-4">{{ DOMANDE.membri!.aiuto }}</p>
        <RigheRipetute
          v-model="d.membri"
          :nuova="nuovoMembro"
          nome-riga="persona"
          etichetta-aggiungi="Aggiungi una persona"
          :id-aggiungi="idCampo('membri')"
          :sola-lettura="solaLettura"
        >
          <template #default="{ riga }">
            <div class="col-12 md:col-6">
              <CampoModulo
                v-model="riga.nome"
                etichetta="Nome e cognome"
                :maxlength="120"
                :errori="modulo.erroriRiga('membri', riga).nome"
                :sola-lettura="solaLettura"
              />
            </div>
            <div class="col-12 sm:col-6 md:col-3">
              <CampoModulo
                v-model="riga.ruolo"
                tipo="select"
                etichetta="Ruolo in squadriglia"
                vuota="Scegli"
                :opzioni="opzioni?.ruoli_squadriglia ?? []"
                :errori="modulo.erroriRiga('membri', riga).ruolo"
                :sola-lettura="solaLettura"
              />
            </div>
            <div class="col-12 sm:col-6 md:col-3">
              <CampoModulo
                v-model="riga.sentiero"
                tipo="select"
                etichetta="Tappa del sentiero"
                :opzioni="opzioni?.sentieri ?? []"
                :errori="modulo.erroriRiga('membri', riga).sentiero"
                :sola-lettura="solaLettura"
              />
            </div>
          </template>
        </RigheRipetute>
      </fieldset>
    </template>
  </PaginaModulo>
</template>
