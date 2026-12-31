<script setup lang="ts">
/**
 * Stato dell'ultimo invito (Non inviato, Inviato, Attivato, Scaduto) e, per gli inviti in
 * attesa di attivazione, lo stato di consegna dell'email (webhook del provider): sempre
 * spiegato con parole, non solo con colore e icona.
 */
import { computed } from 'vue'

import IconaBs from '@/components/IconaBs.vue'
import { badgeConsegna, dataOra, mostraEmail } from '@/components/utenti/formato'
import type { Invito } from '@/components/utenti/tipi'

const props = defineProps<{ invito: Invito | null | undefined }>()

const stato = computed(() => {
  const inv = props.invito
  if (!inv) return null
  if (inv.stato === 'attivato') {
    const frase = `Ha attivato l’accesso il ${dataOra(inv.attivato_at)}.`
    return { colore: 'success', icona: 'check-circle', testo: 'Attivato', frase }
  }
  const quando = inv.inviato_at ? `Inviato il ${dataOra(inv.inviato_at)}. ` : ''
  if (inv.stato === 'inviato') {
    const frase = `${quando}Non ha ancora attivato l’accesso.`
    return { colore: 'primary', icona: 'envelope', testo: 'Inviato', frase }
  }
  const frase = `${quando}Il link non vale più: reinvia l’invito.`
  return { colore: 'secondary', icona: 'clock-history', testo: inv.stato_display, frase }
})

const SPIEGAZIONI: Record<string, string> = {
  in_attesa: 'Non sappiamo ancora se l’email è arrivata.',
  inviato: 'L’email è partita: l’arrivo non è ancora confermato.',
  consegnato: 'L’email è arrivata nella casella.',
  bounce: 'L’email è tornata indietro: controlla l’indirizzo e reinvia.',
  spam: 'È stata segnata come posta indesiderata: avvisa la persona.',
  fallito: 'L’email non è partita: prova a reinviare più tardi.',
}
const inAttivazione = computed(() => props.invito?.stato === 'inviato')
const consegna = computed(() => (inAttivazione.value ? badgeConsegna(props.invito!.delivery_status) : null))
const spiegazione = computed(() => (inAttivazione.value ? SPIEGAZIONI[props.invito!.delivery_status] : undefined))
</script>

<template>
  <span v-if="!stato" class="fg-2">Non inviato</span>
  <span v-else class="d-inline-flex flex-column align-items-start gap-1">
    <span class="badge" :class="`theme-${stato.colore}`">
      <IconaBs :nome="stato.icona" class="me-1" />{{ stato.testo }}
    </span>
    <span>{{ stato.frase }}</span>
    <span v-if="consegna" class="badge" :class="`theme-${consegna.colore}`">
      <IconaBs :nome="consegna.icona" class="me-1" />{{ consegna.testo }}
    </span>
    <span v-if="spiegazione">{{ spiegazione }}</span>
    <span v-if="consegna && invito?.delivery_error" class="text-break">Errore ricevuto: {{ mostraEmail(invito.delivery_error) }}</span>
  </span>
</template>
