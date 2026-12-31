<script setup lang="ts">
/**
 * Il diario da leggere: le risposte sotto le stesse domande a cui ha risposto la squadriglia, una
 * colonna sola, con i salti alle parti. La relazione finale arriva dall'API solo a chi può
 * vederla (mai al Capo Squadriglia). Con `lettura` niente pulsanti di modifica (valutazione).
 */
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import DiariAllegatiModulo from '@/components/diari/DiariAllegatiModulo.vue'
import {
  ETICHETTE_ESITO_SPECIALITA,
  ETICHETTE_RUOLO_SQ,
  ETICHETTE_SENTIERO,
  formattaData,
  type DiarioDettaglio,
} from '@/components/diari/diari'
import { mostraEmail } from '@/components/utenti/formato'
import { passo, percorsoPasso } from '@/domande'

const props = defineProps<{ diario: DiarioDettaglio; lettura?: boolean }>()
defineEmits<{ aggiorna: [] }>()

interface Risposta {
  domanda: string
  testo?: string | null
  elenco?: string[]
  link?: string
}
interface Parte {
  chiave: string
  titolo: string
  sottotitolo: string
  facoltativa: boolean
  risposte: Risposta[]
  modificabile: boolean
}

const unisci = (...parti: (string | null | undefined)[]) => parti.filter(Boolean).join(', ')
const domande = (chiave: string) => passo(chiave).domande

function rispostePasso(chiave: string): { sottotitolo: string; risposte: Risposta[] } {
  const d = props.diario
  const q = domande(chiave)
  if (chiave === 'anagrafica') {
    const a = d.anagrafica
    if (!a) return { sottotitolo: '', risposte: [] }
    return {
      sottotitolo: '',
      risposte: [
        { domanda: 'Specialità', testo: a.specialita },
        { domanda: 'Nuova o rinnovo', testo: d.tipo_display },
        { domanda: 'Partecipa all’evento Guidoncini Verdi', testo: a.partecipa_evento ? 'Sì' : 'No' },
        { domanda: 'Capo Reparto', testo: unisci(`${a.crp_nome} ${a.crp_cognome}`.trim(), a.crp_email && mostraEmail(a.crp_email), a.crp_cell) },
        { domanda: 'Capo Squadriglia', testo: unisci(`${a.csq_nome} ${a.csq_cognome}`.trim(), a.csq_email && mostraEmail(a.csq_email), a.csq_cell) },
        { domanda: 'All’iscrizione, prima impresa', testo: a.desc_prima_impresa },
        { domanda: 'All’iscrizione, seconda impresa', testo: a.desc_seconda_impresa },
        { domanda: 'All’iscrizione, tecniche', testo: a.tecniche },
      ],
    }
  }
  if (chiave === 'presentazione') {
    return {
      sottotitolo: '',
      risposte: [
        { domanda: q.cosa_sappiamo_fare!.testo, testo: d.presentazione?.cosa_sappiamo_fare },
        {
          domanda: q.membri!.testo,
          elenco: d.presentazione?.membri.map((m) =>
            unisci(m.nome, ETICHETTE_RUOLO_SQ[m.ruolo] ?? m.ruolo, ETICHETTE_SENTIERO[m.sentiero] ?? m.sentiero),
          ),
        },
      ],
    }
  }
  if (chiave === 'missione') {
    const m = d.missione
    return {
      sottotitolo: [m?.titolo, formattaData(m?.data)].filter(Boolean).join(' · '),
      risposte: [{ domanda: q.descrizione_svolgimento!.testo, testo: m?.descrizione_svolgimento }],
    }
  }
  if (chiave === 'relazione_finale') {
    const r = d.relazione_finale
    if (!r) return { sottotitolo: '', risposte: [] }
    const conquistata = r.specialita_conquistata
    return {
      sottotitolo: '',
      risposte: [
        { domanda: q.sintesi_impresa_1!.testo, testo: r.sintesi_impresa_1 },
        { domanda: q.sintesi_impresa_2!.testo, testo: r.sintesi_impresa_2 },
        { domanda: q.sintesi_missione!.testo, testo: r.sintesi_missione },
        { domanda: q.considerazioni!.testo, testo: r.considerazioni },
        { domanda: 'La specialità è stata conquistata?', testo: conquistata == null ? 'Non indicato' : conquistata ? 'Sì' : 'No' },
      ],
    }
  }
  const i = d.imprese.find((x) => x.numero === Number(chiave.slice(-1)))
  if (!i) return { sottotitolo: '', risposte: [] }
  const date = [formattaData(i.data_inizio), formattaData(i.data_fine)].filter(Boolean).join(' – ')
  const esiti = (voci: typeof i.specialita) =>
    voci.map((e) => `${unisci(e.chi, e.nome)} (${(ETICHETTE_ESITO_SPECIALITA[e.stato] ?? e.stato).toLowerCase()})`)
  return {
    sottotitolo: [i.titolo, date].filter(Boolean).join(' · '),
    risposte: [
      { domanda: q.perche!.testo, testo: i.perche },
      { domanda: q.come!.testo, testo: i.come },
      { domanda: q.cosa!.testo, testo: i.cosa },
      { domanda: 'Chi ha fatto che cosa', elenco: i.posti_azione.map((p) => (p.chi ? `${p.chi}: ${p.cosa}` : p.cosa)) },
      { domanda: 'Specialità individuali', elenco: esiti(i.specialita) },
      { domanda: 'Brevetti di competenza', elenco: esiti(i.brevetti) },
      // Un link si apre solo se è un indirizzo web: gli altri testi si leggono e basta
      { domanda: 'Video o altro materiale', ...(/^https?:\/\//i.test(i.link_esterno) ? { link: i.link_esterno } : { testo: i.link_esterno }) },
    ],
  }
}

const parti = computed<Parte[]>(() =>
  (props.diario.stato_moduli?.passi ?? []).map((p) => {
    const { sottotitolo, risposte } = rispostePasso(p.chiave)
    const relazione = p.chiave === 'relazione_finale'
    const puo = props.diario.permessi
    return {
      chiave: p.chiave,
      titolo: relazione ? 'Relazione del Capo Reparto' : passo(p.chiave).nome,
      sottotitolo,
      facoltativa: !p.obbligatorio,
      risposte: risposte.filter((r) => r.testo?.trim() || r.elenco?.length || r.link),
      modificabile: !props.lettura && Boolean(relazione ? puo?.puo_modificare_relazione : puo?.puo_modificare_moduli),
    }
  }),
)
const conFoto = (chiave: string) => /^(impresa_[12]|missione)$/.test(chiave)

function salta(chiave: string): void {
  const titolo = document.getElementById(`parte-${chiave}`)
  titolo?.scrollIntoView({ block: 'start' })
  titolo?.focus({ preventScroll: true })
}
</script>

<template>
  <div>
    <div class="plancia-salti" role="group" aria-label="Vai a">
      <button v-for="p in parti" :key="p.chiave" type="button" class="btn btn-outline theme-primary" @click="salta(p.chiave)">
        {{ p.titolo }}
      </button>
    </div>

    <section v-for="p in parti" :key="p.chiave" class="plancia-parte" :aria-labelledby="`parte-${p.chiave}`">
      <div class="d-flex flex-wrap align-items-center justify-content-between gap-3">
        <h2 :id="`parte-${p.chiave}`" class="h4 mb-0" tabindex="-1">{{ p.titolo }}</h2>
        <RouterLink v-if="p.modificabile" :to="percorsoPasso(diario.id, p.chiave)" class="btn btn-outline theme-primary">
          Scrivi<span class="visually-hidden">: {{ p.titolo }}</span>
        </RouterLink>
      </div>
      <p v-if="p.sottotitolo" class="fw-semibold mt-1 mb-0">{{ p.sottotitolo }}</p>
      <template v-for="r in p.risposte" :key="r.domanda">
        <h3>{{ r.domanda }}</h3>
        <ul v-if="r.elenco">
          <li v-for="(v, i) in r.elenco" :key="i">{{ v }}</li>
        </ul>
        <p v-else-if="r.link"><a :href="r.link" target="_blank" rel="noopener noreferrer">Apri il link in un’altra scheda</a></p>
        <p v-else class="plancia-a-capo">{{ r.testo }}</p>
      </template>
      <p v-if="!p.risposte.length" class="fg-2 mt-3">
        {{ p.facoltativa ? 'Non svolta: per questo diario non è obbligatoria.' : 'Ancora nessuna risposta.' }}
      </p>
      <DiariAllegatiModulo v-if="conFoto(p.chiave)" :diario="diario" :modulo="p.chiave" :lettura="lettura" @eliminato="$emit('aggiorna')" />
    </section>
  </div>
</template>
