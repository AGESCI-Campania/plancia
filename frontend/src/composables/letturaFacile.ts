/**
 * Preferenza «testo più grande e spaziato», salvata sul dispositivo. Mette la classe
 * `plancia-lettura-facile` su <html> (stili in theme/plancia.scss); importare il modulo
 * all'avvio basta ad applicarla.
 */
import { ref, watch } from 'vue'

const CHIAVE = 'plancia:lettura-facile'
const CLASSE = 'plancia-lettura-facile'

function leggi(): boolean {
  try {
    return localStorage.getItem(CHIAVE) === '1'
  } catch {
    return false
  }
}

export const letturaFacile = ref(leggi())

function applica(attiva: boolean): void {
  document.documentElement.classList.toggle(CLASSE, attiva)
}

applica(letturaFacile.value)
watch(
  letturaFacile,
  (attiva) => {
    applica(attiva)
    try {
      localStorage.setItem(CHIAVE, attiva ? '1' : '0')
    } catch {
      // preferenza non salvata: vale fino alla chiusura
    }
  },
  { flush: 'sync' },
)
