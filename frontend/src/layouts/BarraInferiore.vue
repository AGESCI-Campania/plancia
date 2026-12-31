<script setup lang="ts">
/** Menu del Capo Squadriglia sul telefono: sempre visibile, a portata di pollice. */
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import IconaBs from '@/components/IconaBs.vue'

import { voceAttiva, type VoceMenu } from './menu'

const props = defineProps<{ voci: VoceMenu[] }>()
const route = useRoute()
const attiva = computed(() => voceAttiva(props.voci, route.path))
</script>

<template>
  <nav class="plancia-barra-inferiore" aria-label="Menu principale">
    <RouterLink v-for="v in voci" :key="v.etichetta" :to="v.to" :aria-current="attiva === v.to ? 'page' : undefined">
      <IconaBs :nome="v.icona" />{{ v.etichetta }}
    </RouterLink>
  </nav>
</template>
