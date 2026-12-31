<script setup lang="ts">
/** Foto di una parte del diario con la didascalia; con `lettura` non si possono eliminare. */
import { computed } from 'vue'

import { api, ErroreApi } from '@/api/http'
import IconaBs from '@/components/IconaBs.vue'
import { conferma } from '@/composables/conferma'
import type { DiarioDettaglio } from '@/components/diari/diari'
import { useAvvisiStore } from '@/stores/avvisi'

const props = defineProps<{ diario: DiarioDettaglio; modulo: string; lettura?: boolean }>()
const emit = defineEmits<{ eliminato: [] }>()
const avvisi = useAvvisiStore()

const allegati = computed(() => props.diario.allegati.filter((a) => a.modulo === props.modulo))
const puoEliminare = computed(() => !props.lettura && Boolean(props.diario.permessi?.puo_eliminare_allegati))

async function elimina(id: number, nome: string): Promise<void> {
  const ok = await conferma(`Eliminare la foto «${nome}»?`, {
    titolo: 'Elimina foto',
    testoConferma: 'Elimina',
    pericolosa: true,
  })
  if (!ok) return
  try {
    await api.delete(`/diari/${props.diario.id}/allegati/${id}`)
    avvisi.mostra('Foto eliminata.')
    emit('eliminato')
  } catch (e) {
    avvisi.mostra(e instanceof ErroreApi ? e.message : 'Eliminazione non riuscita.', 'danger')
  }
}
</script>

<template>
  <template v-if="allegati.length">
    <h3>Foto</h3>
    <ul class="plancia-foto-lettura">
      <li v-for="a in allegati" :key="a.id">
        <a v-if="a.mime.startsWith('image/')" :href="a.anteprima_url" target="_blank" rel="noopener">
          <img :src="a.miniatura_url" loading="lazy" :alt="a.didascalia || `Foto ${a.nome}`" width="160" height="120" />
        </a>
        <a v-else :href="a.download_url"><IconaBs nome="file-earmark" class="me-1" />{{ a.nome }}</a>
        <p v-if="a.didascalia" aria-hidden="true">{{ a.didascalia }}</p>
        <button v-if="puoEliminare" type="button" class="btn btn-text theme-danger" @click="elimina(a.id, a.nome)">
          Elimina<span class="visually-hidden"> la foto {{ a.didascalia || a.nome }}</span>
        </button>
      </li>
    </ul>
  </template>
</template>
