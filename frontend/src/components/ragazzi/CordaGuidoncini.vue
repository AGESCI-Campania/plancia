<script setup lang="ts">
/** I cinque guidoncini sulla corda: vuoto, a metà o pieno secondo lo stato del passo. */
import { computed } from 'vue'

import type { PassoDiario } from './percorso'

const props = defineProps<{ passi: PassoDiario[] }>()

const ALTEZZE = [24, 29, 31, 29, 24]
const guidoncini = computed(() =>
  props.passi.map((p, i) => ({ ...p, x: 22 + i * 66, y: ALTEZZE[i] ?? 24 })),
)
const completi = computed(() => props.passi.filter((p) => p.stato === 'completo').length)
</script>

<template>
  <svg
    viewBox="0 0 360 118"
    role="img"
    :aria-label="`${completi} ${completi === 1 ? 'passo completo' : 'passi completi'} su ${passi.length}`"
    class="corda"
  >
    <path d="M0 16Q180 44 360 16" fill="none" stroke="#fff" stroke-width="3" />
    <g v-for="g in guidoncini" :key="g.chiave" :transform="`translate(${g.x} ${g.y})`">
      <path
        d="M0 0h52l-26 74z"
        :fill="g.stato === 'completo' ? '#fff' : 'var(--gv-scuro)'"
        stroke="#fff"
        stroke-width="2.5"
        stroke-linejoin="round"
      />
      <path v-if="g.stato === 'iniziato'" d="M0 0h52l-10.5 30h-31z" fill="var(--gv-oro)" />
      <path
        v-if="g.stato === 'completo'"
        d="M16 20l7 8 13-15"
        fill="none"
        stroke="var(--gv)"
        stroke-width="5"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <text
        v-else
        x="26"
        y="22"
        text-anchor="middle"
        font-size="18"
        font-weight="700"
        :fill="g.stato === 'iniziato' ? '#1e2420' : '#fff'"
      >
        {{ g.numero }}
      </text>
    </g>
  </svg>
</template>

<style scoped>
.corda {
  display: block;
  width: 100%;
  max-width: 30rem;
  height: auto;
}
</style>
