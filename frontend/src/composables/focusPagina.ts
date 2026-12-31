/**
 * Al cambio di pagina porta il focus sull'h1 della nuova pagina, così chi usa tastiera o
 * lettore di schermo riparte dal contenuto. Non agisce al primo caricamento né quando cambiano
 * solo query o hash. L'h1 può arrivare dopo i dati: lo si aspetta fino a `ATTESA_MS`.
 */
import { nextTick } from 'vue'
import { START_LOCATION, type Router } from 'vue-router'

export const ATTESA_MS = 5000

const CAMPI = 'input, textarea, select, [contenteditable]:not([contenteditable="false"])'
// Se l'utente agisce durante l'attesa, il focus resta dov'è
const AZIONI = ['keydown', 'pointerdown', 'wheel', 'touchstart'] as const

export function installaFocusPagina(router: Router): void {
  let annulla = (): void => {}

  router.afterEach((to, from, fallita) => {
    if (fallita || from === START_LOCATION || to.path === from.path) return
    annulla()
    // Il DOM è ancora quello della pagina precedente
    const prima = document.activeElement
    let finita = false
    let osservatore: MutationObserver | undefined
    let limite: number | undefined

    const fine = (): void => {
      finita = true
      osservatore?.disconnect()
      window.clearTimeout(limite)
      AZIONI.forEach((a) => window.removeEventListener(a, fine, true))
    }
    annulla = fine

    const prova = (): void => {
      const h1 = document.querySelector<HTMLElement>('main h1')
      if (!h1) return
      fine()
      const attivo = document.activeElement
      // Una vista ha già scelto un campo, o è aperta una finestra: non si ruba il focus
      if (attivo && attivo !== prima && attivo.matches(CAMPI)) return
      if (attivo?.closest('dialog[open]:not(#agSidebar)')) return
      h1.setAttribute('tabindex', '-1')
      h1.focus()
    }

    AZIONI.forEach((a) => window.addEventListener(a, fine, { capture: true, passive: true }))
    void nextTick(() => {
      if (finita) return
      prova()
      // prova() può aver concluso
      if (document.querySelector('main h1')) return
      osservatore = new MutationObserver(prova)
      osservatore.observe(document.body, { childList: true, subtree: true })
      limite = window.setTimeout(fine, ATTESA_MS)
    })
  })
}
