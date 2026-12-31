<script setup lang="ts">
/** Il diario visto dal Capo Squadriglia: i cinque passi, l'invio e, dopo, a che punto è. */
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { useDiarioCompilazione } from '@/composables/diarioCompilazione'

import {
  dataEstesa,
  ETICHETTE_PASSO,
  fasiInvio,
  inCompilazione,
  nomeCapoReparto,
  passiDiario,
  sottotitoloPasso,
} from './percorso'

const props = defineProps<{ id: number }>()
const { diario, errore, inCorso, copiaLocale, carica } = useDiarioCompilazione(props.id)
onMounted(carica)

const passi = computed(() => (diario.value ? passiDiario(diario.value) : []))
const completi = computed(() => passi.value.filter((p) => p.stato === 'completo').length)
const compila = computed(() => Boolean(diario.value && inCompilazione(diario.value)))
const crp = computed(() => (diario.value ? nomeCapoReparto(diario.value) : ''))
const foto = computed(() => diario.value?.allegati?.length ?? 0)
const mancaQualcosa = computed(() => passi.value.some((p) => p.obbligatorio && p.stato !== 'completo'))
const PREFISSI = { fatto: 'Fatto:', adesso: 'Adesso:', dopo: '' } as const
</script>

<template>
  <StatoCaricamento :in-corso="inCorso && !diario" :errore="errore" @riprova="carica">
    <template v-if="diario">
      <h1 class="mb-4">Il vostro diario</h1>
      <div v-if="copiaLocale" class="alert theme-info" role="status">
        Sei offline: vedi l’ultima copia salvata su questo dispositivo.
      </div>

      <section v-if="!compila" class="plancia-riquadro">
        <h2 class="h4">A che punto è</h2>
        <ol class="mb-0">
          <li v-for="f in fasiInvio(diario)" :key="f.testo" class="my-3">
            <strong v-if="PREFISSI[f.stato]">{{ PREFISSI[f.stato] }}</strong> {{ f.testo }}
          </li>
        </ol>
      </section>
      <template v-else>
        <div class="plancia-avanzamento" aria-hidden="true">
          <span :style="{ width: `${(completi / (passi.length || 1)) * 100}%` }" />
        </div>
        <p class="mt-2">{{ completi === 1 ? '1 passo completo' : `${completi} passi completi` }} su {{ passi.length }}</p>
      </template>

      <ol class="plancia-passi">
        <li v-for="p in passi" :key="p.chiave">
          <RouterLink :to="p.to">
            <svg viewBox="0 0 34 38" width="34" height="38" aria-hidden="true">
              <path
                d="M2 3h30L17 36z"
                :fill="p.stato === 'completo' ? 'var(--gv)' : p.stato === 'iniziato' ? 'var(--gv-oro)' : '#fff'"
                stroke="var(--gv-scuro)"
                stroke-width="2.5"
                stroke-linejoin="round"
              />
            </svg>
            <span>
              <strong>{{ p.numero }}. {{ p.nome }}</strong>
              <span class="plancia-passi__sotto">{{ sottotitoloPasso(p) }}</span>
            </span>
            <span class="plancia-passi__stato" :class="`plancia-passi__stato--${p.stato}`">{{ ETICHETTE_PASSO[p.stato] }}</span>
          </RouterLink>
        </li>
      </ol>

      <template v-if="compila">
        <RouterLink :to="`/diari/${diario.id}/invia`" class="btn btn-solid theme-primary plancia-btn-largo">
          Invia a {{ crp ? `${crp}, il Capo Reparto` : 'il Capo Reparto' }}
        </RouterLink>
        <p v-if="mancaQualcosa" class="form-text mt-2">Ti mostriamo prima che cosa manca.</p>
      </template>

      <p class="mt-5">
        <RouterLink :to="`/diari/${diario.id}/allegati`">Le vostre foto ({{ foto }})</RouterLink>
      </p>

      <details class="plancia-spunti">
        <summary>Dati del diario</summary>
        <dl class="plancia-dati">
          <dt>Squadriglia</dt>
          <dd>{{ diario.squadriglia }}</dd>
          <dt>Reparto</dt>
          <dd>{{ diario.reparto }}</dd>
          <dt>Gruppo</dt>
          <dd>{{ diario.gruppo }}</dd>
          <dt>Edizione</dt>
          <dd>{{ diario.edizione_anno }}</dd>
          <dt>Specialità</dt>
          <dd>{{ diario.tipo_display }}</dd>
          <dt>Scadenza</dt>
          <dd>{{ dataEstesa(diario.scadenze?.effettiva ?? diario.scadenza) || 'Non ancora decisa' }}</dd>
        </dl>
      </details>
    </template>
  </StatoCaricamento>
</template>
