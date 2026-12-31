import { passo } from '@/domande'

/** I passi che hanno foto (`Allegato.modulo`). */
export const MODULI_FOTO = (['impresa_1', 'impresa_2', 'missione'] as const).map((valore) => ({
  valore,
  etichetta: passo(valore).nome,
}))
