<script setup lang="ts">
/**
 * Controllo prima dell'invio: le risposte che mancano, ognuna con il link alla sua domanda, poi la
 * conferma. Vale per il Capo Squadriglia (cinque passi → Capo Reparto) e per il Capo Reparto
 * (relazione finale → Incaricati regionali). La regola la applica il backend.
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { api, ErroreApi } from '@/api/http'
import IconaBs from '@/components/IconaBs.vue'
import StatoCaricamento from '@/components/StatoCaricamento.vue'
import { fraseMancanti, inCompilazione, nomeCapoReparto } from '@/components/ragazzi/percorso'
import { useDiarioCompilazione } from '@/composables/diarioCompilazione'
import { idCampo, passo, PASSI, percorsoPasso, RELAZIONE } from '@/domande'
import { sincronizzaCoda, sincronizzazioneInCorso, voci } from '@/offline/coda'
import { useAvvisiStore } from '@/stores/avvisi'
import { useSessioneStore } from '@/stores/sessione'

const props = defineProps<{ id: string }>()
const router = useRouter()
const avvisi = useAvvisiStore()
const sessione = useSessioneStore()
const { diario, errore, inCorso, copiaLocale, carica } = useDiarioCompilazione(props.id)
onMounted(carica)

const csq = computed(() => sessione.me?.ruolo.chiave === 'csq')
const crp = computed(() => (diario.value && nomeCapoReparto(diario.value)) || 'il Capo Reparto')
const relazione = computed(() => diario.value?.stato === 'relazione_finale')
/** Chi può scrivere questa parte può anche inviarla. */
const puoInviare = computed(() => {
  const d = diario.value
  if (relazione.value) return Boolean(d?.permessi?.puo_modificare_relazione)
  return Boolean(d && inCompilazione(d) && d.permessi?.puo_modificare_moduli)
})

const incompleti = computed(() =>
  (diario.value?.stato_moduli?.passi ?? [])
    .filter((p) => (p.chiave === RELAZIONE.chiave) === relazione.value && p.obbligatorio && p.stato !== 'completo')
    .map((p) => ({
      nome: passo(p.chiave).nome,
      domande: p.mancanti.map((campo) => ({
        campo,
        testo: passo(p.chiave).domande[campo]?.testo ?? campo,
        to: { path: percorsoPasso(props.id, p.chiave), hash: `#${idCampo(campo)}` },
      })),
    })),
)
const quanteMancano = computed(() => incompleti.value.reduce((n, p) => n + p.domande.length, 0))
/** Modifiche o foto di questo diario ancora sul dispositivo. */
const inCoda = computed(() => voci.value.filter((v) => v.diarioId === String(props.id)))
const daSpedire = computed(() => inCoda.value.filter((v) => v.stato === 'attesa').length)
/** Rifiutate o cambiate altrove: non partono da sole, si sistemano nella loro pagina. */
const daSistemare = computed(() => {
  const chiavi = inCoda.value
    .filter((v) => v.stato !== 'attesa')
    .map((v) => v.modulo ?? [...PASSI, RELAZIONE].find((p) => v.percorso === percorsoPasso(props.id, p.chiave))?.chiave)
  return [...new Set(chiavi)]
    .map((c) => [...PASSI, RELAZIONE].find((p) => p.chiave === c))
    .filter((p) => p !== undefined)
    .map((p) => ({ nome: p.nome, to: percorsoPasso(props.id, p.chiave) }))
})
const bloccato = computed(() => inCoda.value.length > 0 || copiaLocale.value)

async function spedisci(): Promise<void> {
  await sincronizzaCoda()
  await carica()
}

const invio = ref(false)
const erroreInvio = ref('')
async function invia(): Promise<void> {
  invio.value = true
  erroreInvio.value = ''
  try {
    await api.post(`/diari/${props.id}/azioni/${relazione.value ? 'invia' : 'csq-invia'}`)
    avvisi.mostra(relazione.value ? 'Diario inviato agli Incaricati regionali.' : 'Diario inviato al Capo Reparto.')
    await router.push(csq.value ? '/' : `/diari/${props.id}`)
  } catch (e) {
    erroreInvio.value = e instanceof ErroreApi ? e.message : 'Invio non riuscito. Riprova tra poco.'
  } finally {
    invio.value = false
  }
}
</script>

<template>
  <div class="plancia-colonna">
    <RouterLink :to="`/diari/${id}`" class="plancia-indietro">
      <IconaBs nome="arrow-left" class="me-2" />{{ relazione ? 'Torna al diario' : 'Tutti i passi' }}
    </RouterLink>
    <StatoCaricamento :in-corso="inCorso && !diario" :errore="errore" @riprova="carica">
      <template v-if="diario">
        <template v-if="!puoInviare">
          <h1>Non c’è niente da inviare</h1>
          <p>Il diario è nello stato «{{ diario.stato_display }}».</p>
        </template>

        <!-- Prima ciò che sta solo su questo dispositivo: le risposte che sembrano mancare
             possono essere già scritte qui -->
        <template v-else-if="bloccato">
          <h1>Prima di inviare</h1>
          <div v-if="daSistemare.length" class="alert theme-warning" role="status">
            <div>
              <p class="mb-2">Alcune modifiche fatte senza rete non sono state accettate. Aprite queste pagine e scegliete che cosa tenere:</p>
              <ul class="mb-0">
                <li v-for="p in daSistemare" :key="p.to"><RouterLink :to="p.to">{{ p.nome }}</RouterLink></li>
              </ul>
            </div>
          </div>
          <div v-if="daSpedire || copiaLocale" class="alert theme-warning" role="status">
            <div>
              <p class="mb-3">
                Alcune modifiche sono ancora su questo dispositivo. Prima di inviare serve la rete.
              </p>
              <button type="button" class="btn btn-solid theme-primary" :disabled="sincronizzazioneInCorso" @click="spedisci">
                Riprova adesso
              </button>
            </div>
          </div>
        </template>

        <template v-else-if="incompleti.length">
          <h1>Manca ancora qualcosa</h1>
          <p>{{ fraseMancanti(quanteMancano) }}. Tocca una riga per andarci.</p>
          <section v-for="p in incompleti" :key="p.nome" class="mt-5">
            <h2 class="h4">{{ p.nome }}</h2>
            <ul class="plancia-mancanti">
              <li v-for="d in p.domande" :key="d.campo">
                <RouterLink :to="d.to">{{ d.testo }}</RouterLink>
              </li>
            </ul>
          </section>
        </template>

        <template v-else>
          <h1>Tutto pronto!</h1>
          <div class="plancia-riquadro">
            <p v-if="relazione" class="mb-0">
              <strong>Dopo l’invio il diario non si può più modificare</strong> e passa agli Incaricati regionali.
            </p>
            <p v-else class="mb-0">
              <strong>Dopo l’invio non potete più modificarlo.</strong> Rileggetelo insieme prima di mandarlo a
              {{ crp }}.
            </p>
          </div>
          <div v-if="erroreInvio" class="alert theme-danger" role="alert">{{ erroreInvio }}</div>
          <div class="d-grid gap-4">
            <button
              type="button"
              class="btn btn-solid theme-primary plancia-btn-largo"
              :disabled="invio"
              @click="invia"
            >
              <span v-if="invio" class="spinner-border spinner-border-sm me-2" aria-hidden="true" />
              {{ relazione ? 'Sì, invia agli Incaricati regionali' : `Sì, invia a ${crp}` }}
            </button>
            <RouterLink :to="`/diari/${id}`" class="btn btn-outline theme-primary plancia-btn-largo">
              {{ relazione ? 'No, voglio rileggerlo' : 'No, vogliamo rileggerlo' }}
            </RouterLink>
          </div>
        </template>
      </template>
    </StatoCaricamento>
  </div>
</template>
