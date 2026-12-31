<script setup lang="ts">
// Passi 3 e 4 — prima e seconda impresa: racconto, posti d'azione, specialità e brevetti, foto.
import { computed } from 'vue'

import type { components } from '@/api/schema'
import { nuovaRiga } from '@/composables/moduloDiario'
import { usePaginaModulo } from '@/composables/paginaModulo'
import { passo } from '@/domande'

import CampoModulo from './CampoModulo.vue'
import GalleriaFoto from './GalleriaFoto.vue'
import PaginaModulo from './PaginaModulo.vue'
import RigheRipetute from './RigheRipetute.vue'

type Schemi = components['schemas']
type Posto = Omit<Schemi['PostoAzioneSchema'], 'id'> & { id: number | null; _k?: string }
type Esito = Omit<Schemi['EsitoSpecialitaSchema'], 'id' | 'tipo'> & { id: number | null; tipo?: string; _k?: string }
type Impresa = Omit<Schemi['ImpresaSchema'], 'posti_azione' | 'specialita' | 'brevetti'> & {
  posti_azione: Posto[]
  specialita: Esito[]
  brevetti: Esito[]
}

const props = defineProps<{ id: string; numero: 1 | 2 }>()
const chiave = props.numero === 1 ? 'impresa_1' : 'impresa_2'
const DOMANDE = passo(chiave).domande
const pagina = usePaginaModulo<Impresa>(props.id, chiave, {
  righeVuote: {
    posti_azione: (r) => !String(r.chi ?? '').trim() && !String(r.cosa ?? '').trim(),
    // Specialità e brevetti si inviano quando è scelto il nome
    specialita: (r) => !r.nome,
    brevetti: (r) => !r.nome,
  },
})
const { diario, opzioni, modulo, solaLettura } = pagina
const { dati } = modulo
// Alias non nullo per il template (usato solo dentro `v-if="dati"`)
const d = computed(() => dati.value as Impresa)

const facoltativa = computed(() => props.numero === 2 && diario.value?.stato_moduli?.impresa_2_obbligatoria === false)
const scelte = (valori: string[] | undefined) => (valori ?? []).map((v) => ({ valore: v, etichetta: v }))
const specialita = computed(() => scelte(opzioni.value?.specialita_individuali))
const brevetti = computed(() => scelte(opzioni.value?.brevetti))
const nuovoPosto = (): Posto => nuovaRiga({ id: null, chi: '', cosa: '' })
const nuovoEsito = (): Esito => nuovaRiga({ id: null, chi: '', nome: '', stato: 'in_cammino' })

const ESITI = [
  {
    lista: 'specialita',
    titolo: 'Specialità individuali',
    spiegazione: 'Quelle conquistate durante questa impresa, o su cui qualcuno sta lavorando.',
    etichetta: 'Specialità',
    aggiungi: 'Aggiungi una specialità',
    nomeRiga: 'specialità',
  },
  {
    lista: 'brevetti',
    titolo: 'Brevetti di competenza',
    spiegazione: 'Quelli conquistati durante questa impresa, o su cui qualcuno sta lavorando.',
    etichetta: 'Brevetto',
    aggiungi: 'Aggiungi un brevetto',
    nomeRiga: 'brevetto',
  },
] as const
</script>

<template>
  <PaginaModulo
    :diario-id="id"
    :chiave="chiave"
    :diario="diario"
    :errore-diario="pagina.errore.value"
    :in-corso-diario="pagina.inCorso.value"
    :copia-locale="pagina.copiaLocale.value"
    :modulo="modulo"
    :sola-lettura="solaLettura"
    :avviso-sola-lettura="pagina.avvisoSolaLettura.value"
    @ricarica-diario="pagina.ricaricaDiario()"
  >
    <div v-if="facoltativa" class="alert theme-info" role="note">
      Per un rinnovo la seconda impresa non è obbligatoria: raccontatela solo se l’avete svolta.
    </div>
    <template v-if="dati">
      <div class="row g-4 mb-6">
        <div class="col-12">
          <CampoModulo
            v-model="d.titolo"
            campo="titolo"
            :domanda="DOMANDE.titolo"
            :maxlength="200"
            :errori="modulo.erroriDi('titolo')"
            :sola-lettura="solaLettura"
          />
        </div>
        <div class="col-12 sm:col-6">
          <CampoModulo v-model="d.data_inizio" tipo="date" campo="data_inizio" :domanda="DOMANDE.data_inizio" :errori="modulo.erroriDi('data_inizio')" :sola-lettura="solaLettura" />
        </div>
        <div class="col-12 sm:col-6">
          <CampoModulo v-model="d.data_fine" tipo="date" campo="data_fine" :domanda="DOMANDE.data_fine" :errori="modulo.erroriDi('data_fine')" :sola-lettura="solaLettura" />
        </div>
        <div class="col-12">
          <CampoModulo
            v-model="d.perche"
            tipo="textarea"
            :maxlength="10000"
            campo="perche"
            :domanda="DOMANDE.perche"
            :errori="modulo.erroriDi('perche')"
            :sola-lettura="solaLettura"
          />
        </div>
        <div class="col-12">
          <CampoModulo
            v-model="d.come"
            tipo="textarea"
            :maxlength="10000"
            campo="come"
            :domanda="DOMANDE.come"
            :errori="modulo.erroriDi('come')"
            :sola-lettura="solaLettura"
          />
        </div>
        <div class="col-12">
          <CampoModulo
            v-model="d.cosa"
            tipo="textarea"
            :maxlength="10000"
            campo="cosa"
            :domanda="DOMANDE.cosa"
            :errori="modulo.erroriDi('cosa')"
            :sola-lettura="solaLettura"
          />
        </div>
        <div class="col-12">
          <CampoModulo
            v-model="d.link_esterno"
            tipo="url"
            campo="link_esterno"
            :domanda="DOMANDE.link_esterno"
            :maxlength="200"
            :errori="modulo.erroriDi('link_esterno')"
            :sola-lettura="solaLettura"
          />
        </div>
      </div>

      <fieldset class="mb-6">
        <legend class="plancia-domanda">Chi ha fatto che cosa? <span class="fw-normal fg-2">(se volete)</span></legend>
        <p class="form-text mt-0 mb-4">Sono i posti d’azione: aggiungete una persona alla volta.</p>
        <RigheRipetute
          v-model="d.posti_azione"
          :nuova="nuovoPosto"
          nome-riga="persona"
          etichetta-aggiungi="Aggiungi una persona"
          :sola-lettura="solaLettura"
        >
          <template #default="{ riga }">
            <div class="col-12 md:col-5">
              <CampoModulo
                v-model="riga.chi"
                etichetta="Nome"
                :maxlength="200"
                :errori="modulo.erroriRiga('posti_azione', riga).chi"
                :sola-lettura="solaLettura"
              />
            </div>
            <div class="col-12 md:col-7">
              <CampoModulo
                v-model="riga.cosa"
                etichetta="Di che cosa si è occupata"
                :maxlength="300"
                :errori="modulo.erroriRiga('posti_azione', riga).cosa"
                :sola-lettura="solaLettura"
              />
            </div>
          </template>
        </RigheRipetute>
      </fieldset>

      <fieldset v-for="e in ESITI" :key="e.lista" class="mb-6">
        <legend class="plancia-domanda">{{ e.titolo }} <span class="fw-normal fg-2">(se volete)</span></legend>
        <p class="form-text mt-0 mb-4">{{ e.spiegazione }}</p>
        <RigheRipetute
          v-model="d[e.lista]"
          :nuova="nuovoEsito"
          :nome-riga="e.nomeRiga"
          :etichetta-aggiungi="e.aggiungi"
          :sola-lettura="solaLettura"
        >
          <template #default="{ riga }">
            <div class="col-12 md:col-4">
              <CampoModulo
                v-model="riga.chi"
                etichetta="Nome"
                :maxlength="120"
                :errori="modulo.erroriRiga(e.lista, riga).chi"
                :sola-lettura="solaLettura"
              />
            </div>
            <div class="col-12 sm:col-7 md:col-5">
              <CampoModulo
                v-model="riga.nome"
                tipo="select"
                :etichetta="e.etichetta"
                vuota="Scegli"
                :opzioni="e.lista === 'brevetti' ? brevetti : specialita"
                :errori="modulo.erroriRiga(e.lista, riga).nome"
                :sola-lettura="solaLettura"
              />
            </div>
            <div class="col-12 sm:col-5 md:col-3">
              <CampoModulo
                v-model="riga.stato"
                tipo="select"
                etichetta="A che punto è"
                :opzioni="opzioni?.stati_specialita ?? []"
                :errori="modulo.erroriRiga(e.lista, riga).stato"
                :sola-lettura="solaLettura"
              />
            </div>
          </template>
        </RigheRipetute>
      </fieldset>

      <GalleriaFoto
        v-if="diario"
        class="mb-4"
        :diario-id="id"
        :modulo="chiave"
        titolo="Foto dell’impresa"
        :livello="2"
        :puo-caricare="Boolean(diario.permessi?.puo_caricare_allegati)"
        :puo-eliminare="Boolean(diario.permessi?.puo_eliminare_allegati)"
        :max-px="opzioni?.allegati_max_px"
        :max-mb="opzioni?.allegati_max_mb"
        :tipi="opzioni?.allegati_tipi"
        @modificata="pagina.aggiorna()"
      />
    </template>
  </PaginaModulo>
</template>
