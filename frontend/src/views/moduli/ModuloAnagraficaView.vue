<script setup lang="ts">
// Passo 1 — La squadriglia: squadriglia, Capo Reparto, Capo Squadriglia, specialità, note da import.
import { computed, useId } from 'vue'

import type { components } from '@/api/schema'
import CampoModulo from '@/components/moduli/CampoModulo.vue'
import PaginaModulo from '@/components/moduli/PaginaModulo.vue'
import { usePaginaModulo } from '@/composables/paginaModulo'
import { passo } from '@/domande'
import { useSessioneStore } from '@/stores/sessione'

type Anagrafica = components['schemas']['AnagraficaSchema']

const DOMANDE = passo('anagrafica').domande
const props = defineProps<{ id: string }>()
const pagina = usePaginaModulo<Anagrafica>(props.id, 'anagrafica')
const { diario, opzioni, modulo, solaLettura } = pagina
const { dati } = modulo
// Alias non nullo per il template (usato solo dentro `v-if="dati"`)
const d = computed(() => dati.value as Anagrafica)
const sessione = useSessioneStore()
// Le email dei referenti le cambia solo lo staff (il backend ignora le altre modifiche)
const staff = computed(() => Boolean(sessione.me?.is_staff_plancia || sessione.me?.is_superuser))
const specialita = computed(() => (opzioni.value?.specialita_squadriglia ?? []).map((s) => ({ valore: s, etichetta: s })))
const idEvento = useId()
const REFERENTI = [
  { titolo: 'Chi è il vostro Capo Reparto?', cognome: 'crp_cognome', nome: 'crp_nome', cell: 'crp_cell', email: 'crp_email', facoltativo: false },
  { titolo: 'Chi è il Capo Squadriglia?', cognome: 'csq_cognome', nome: 'csq_nome', cell: 'csq_cell', email: 'csq_email', facoltativo: true },
] as const
/** Quello che la squadriglia aveva scritto all'iscrizione (import): solo da rileggere. */
const iscrizione = computed(() =>
  [
    { titolo: 'Prima impresa', testo: d.value.desc_prima_impresa },
    { titolo: 'Seconda impresa', testo: d.value.desc_seconda_impresa },
    { titolo: 'Tecniche da imparare', testo: d.value.tecniche },
  ].filter((v) => v.testo?.trim()),
)
</script>

<template>
  <PaginaModulo
    :diario-id="id"
    chiave="anagrafica"
    :diario="diario"
    :errore-diario="pagina.errore.value"
    :in-corso-diario="pagina.inCorso.value"
    :copia-locale="pagina.copiaLocale.value"
    :modulo="modulo"
    :sola-lettura="solaLettura"
    :avviso-sola-lettura="pagina.avvisoSolaLettura.value"
    descrizione="I contatti li vedono solo i Capi Reparto e chi segue i Guidoncini Verdi in Regione."
    @ricarica-diario="pagina.ricaricaDiario()"
  >
    <template v-if="dati">
      <div class="d-grid gap-6 mb-6">
        <CampoModulo
          v-model="d.squadriglia_nome"
          campo="squadriglia_nome"
          :domanda="DOMANDE.squadriglia_nome"
          :maxlength="120"
          :errori="modulo.erroriDi('squadriglia_nome')"
          :sola-lettura="solaLettura"
        />
        <CampoModulo
          v-model="d.specialita"
          tipo="select"
          campo="specialita"
          :domanda="DOMANDE.specialita"
          vuota="Scegli"
          :opzioni="specialita"
          :errori="modulo.erroriDi('specialita')"
          :sola-lettura="solaLettura"
        />
        <CampoModulo
          v-model="d.tipo_diario"
          tipo="select"
          campo="tipo_diario"
          :domanda="DOMANDE.tipo_diario"
          :opzioni="opzioni?.tipi_diario ?? []"
          :errori="modulo.erroriDi('tipo_diario')"
          :sola-lettura="solaLettura"
        />
        <div>
          <div class="form-field">
            <input :id="idEvento" v-model="d.partecipa_evento" type="checkbox" class="check" :disabled="solaLettura" />
            <label :for="idEvento">Parteciperemo all’evento Guidoncini Verdi</label>
          </div>
          <div v-for="e in modulo.erroriDi('partecipa_evento')" :key="e" class="invalid-feedback">{{ e }}</div>
        </div>
      </div>

      <fieldset v-for="r in REFERENTI" :key="r.titolo" class="mb-6">
        <legend class="plancia-domanda mb-4">
          {{ r.titolo }} <span v-if="r.facoltativo" class="fw-normal fg-2">(se volete)</span>
        </legend>
        <div class="row g-4">
          <div class="col-12 md:col-6">
            <CampoModulo
              v-model="d[r.nome]"
              :campo="r.nome"
              etichetta="Nome"
              :maxlength="120"
              :errori="modulo.erroriDi(r.nome)"
              :sola-lettura="solaLettura"
            />
          </div>
          <div class="col-12 md:col-6">
            <CampoModulo
              v-model="d[r.cognome]"
              :campo="r.cognome"
              etichetta="Cognome"
              :maxlength="120"
              :errori="modulo.erroriDi(r.cognome)"
              :sola-lettura="solaLettura"
            />
          </div>
          <div class="col-12 md:col-6">
            <CampoModulo
              v-model="d[r.cell]"
              tipo="tel"
              etichetta="Cellulare"
              :facoltativo="!r.facoltativo"
              :maxlength="30"
              :errori="modulo.erroriDi(r.cell)"
              :sola-lettura="solaLettura"
            />
          </div>
          <div class="col-12 md:col-6">
            <CampoModulo
              v-model="d[r.email]"
              tipo="email"
              etichetta="Email"
              :maxlength="254"
              :aiuto="staff ? '' : 'La può cambiare solo chi segue i Guidoncini Verdi in Regione.'"
              :errori="modulo.erroriDi(r.email)"
              :sola-lettura="solaLettura || !staff"
            />
          </div>
        </div>
      </fieldset>

      <details v-if="iscrizione.length" class="plancia-spunti mb-4">
        <summary>Che cosa avevate scritto all’iscrizione</summary>
        <dl>
          <template v-for="v in iscrizione" :key="v.titolo">
            <dt>{{ v.titolo }}</dt>
            <dd class="plancia-a-capo">{{ v.testo }}</dd>
          </template>
        </dl>
      </details>
    </template>
  </PaginaModulo>
</template>
