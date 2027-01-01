/**
 * Aggiornamento automatico (D-10): l'app installa da sola la versione nuova quando si apre, prima
 * di mostrare le pagine, e quando ci si torna mentre è ferma sulla pagina di accesso. Mai mentre
 * qualcuno la usa, qui o in un'altra scheda, né con modifiche ancora da inviare: lì resta la
 * finestra di `AggiornamentoApp.vue`. Dal sistema di Quaderno di Caccia 2.39.0 (MIT).
 *
 * Il service worker resta in modalità "prompt": questo modulo dice solo di sì al posto
 * dell'utente. Non si mette mai tra l'app e chi la usa: senza rete, con il server lento o se lo
 * scaricamento non riesce si apre la versione che c'è già.
 */
import { createApp, reactive, ref, type App } from 'vue'
import type { Router } from 'vue-router'

import { api } from '@/api/http'
import type { Sito } from '@/api/tipi'
import SchermataAggiornamento from '@/components/SchermataAggiornamento.vue'
import { db } from '@/offline/db'

import { versioneInferiore } from './aggiornamento'

/** Quanto si aspetta, all'apertura, per sapere se c'è una versione nuova. */
export const ATTESA_CONTROLLO_MS = 2_500
/** Dopo questo tempo si può continuare senza aggiornare. */
export const ATTESA_SCELTA_MS = 10_000
/** Lo stesso sotto la versione minima: solo se lo scaricamento è fermo da questo tempo. */
export const ATTESA_FERMO_MS = 30_000
/** La versione nuova subentra entro questo tempo, altrimenti la pagina si ricarica comunque. */
const ATTESA_CAMBIO_MS = 5_000
/** Ogni domanda al browser (service worker, lock, IndexedDB): se non risponde, l'app si apre. */
const ATTESA_BROWSER_MS = 1_000
/** Dopo un aggiornamento il prossimo aspetta: nessun guasto deve ricaricare la pagina all'infinito. */
const PAUSA_MS = 60_000
const SEGNO = 'plancia:aggiornato-alle'
/** Chi ha continuato senza aggiornare non viene fermato di nuovo dallo stesso scaricamento. */
const PAUSA_RINUNCIA_MS = 10 * 60_000
const SEGNO_RINUNCIA = 'plancia:aggiornamento-rimandato-alle'
const LUCCHETTO = 'plancia-in-uso'

export interface StatoAggiornamento {
  /** 0–100; `null` finché non si sa. */
  percento: number | null
  puoContinuare: boolean
}

/** La schermata dell'aggiornamento è aperta: la finestra «Aggiornamento disponibile» aspetta. */
export const schermataAperta = ref(false)

const attesa = (ms: number) => new Promise<void>((risolvi) => setTimeout(risolvi, ms))

/** `domanda`, oppure `altrimenti` se non risponde in tempo o dà errore: l'avvio non si ferma mai. */
function entro<T>(domanda: () => PromiseLike<T>, altrimenti: T): Promise<T> {
  const risposta = Promise.resolve().then(domanda)
  return Promise.race([risposta, attesa(ATTESA_BROWSER_MS).then(() => altrimenti)]).catch(() => altrimenti)
}

function recente(segno: string, pausa: number): boolean {
  try {
    return Math.abs(Date.now() - Number(sessionStorage.getItem(segno) ?? 0)) < pausa
  } catch {
    return false
  }
}

function segna(segno: string): boolean {
  try {
    sessionStorage.setItem(segno, String(Date.now()))
    return true
  } catch {
    return false // senza il segno niente fermerebbe un ciclo: si lascia al pulsante
  }
}

/** L'utente ha appena scelto «Continua senza aggiornare». */
export const rinunciaRecente = (): boolean => recente(SEGNO_RINUNCIA, PAUSA_RINUNCIA_MS)

let rilascia: (() => void) | null = null
/** Dice alle altre schede se qui l'app è in uso: l'aggiornamento le ricaricherebbe tutte. */
export function segnaInUso(inUso: boolean): void {
  if (!navigator.locks || inUso === !!rilascia) return
  if (!inUso) {
    rilascia?.()
    rilascia = null
    return
  }
  const finoAlRilascio = new Promise<void>((risolvi) => (rilascia = risolvi))
  navigator.locks.request(LUCCHETTO, { mode: 'shared' }, () => finoAlRilascio).catch(() => {})
}

/** Nel dubbio sì: meglio non aggiornare che ricaricare una pagina in cui qualcuno scrive. */
function inUsoAltrove(): Promise<boolean> {
  return entro(
    () => navigator.locks.query().then(({ held }) => !!held?.some((l) => l.name === LUCCHETTO)),
    true,
  )
}

/** Modifiche fatte offline ancora da inviare: prima partono, poi si aggiorna. Nel dubbio sì. */
async function modificheDaInviare(): Promise<boolean> {
  return (await entro(() => db.coda.where('stato').equals('attesa').count(), 1)) > 0
}

/** I file della versione descritta da `testo` (sw.js), con le chiavi che Workbox usa in cache. */
export function chiaviPrecache(testo: string, origine: string): string[] {
  const voci = testo.matchAll(/\{url:"([^"]+)",revision:(?:"([^"]+)"|null)\}/g)
  return [...voci].map(([, url, revisione]) => {
    const chiave = new URL(url!, origine)
    if (revisione) chiave.searchParams.set('__WB_REVISION__', revisione)
    return chiave.href
  })
}

/** Aggiorna `stato.percento` fino a `finito`. Se non si riesce resta `null`: la barra si muove. */
async function segui(stato: StatoAggiornamento, finito: () => boolean): Promise<void> {
  try {
    const risposta = await fetch('/sw.js', { cache: 'no-store' })
    const chiavi = chiaviPrecache(await risposta.text(), location.origin)
    const nome = (await caches.keys()).find((c) => c.startsWith('workbox-precache-'))
    if (!risposta.ok || !chiavi.length || !nome) return
    const cache = await caches.open(nome)
    const mancanti = async () => {
      const presenti = new Set((await cache.keys()).map((r) => r.url))
      return chiavi.filter((c) => !presenti.has(c)).length
    }
    // I file che non cambiano ci sono già: conta solo il resto
    const daScaricare = await mancanti()
    while (!finito()) {
      const restano = daScaricare ? await mancanti() : 0
      if (finito()) return
      stato.percento = daScaricare ? Math.round((1 - restano / daScaricare) * 100) : 100
      await attesa(250)
    }
  } catch {
    // Basta la barra senza numero
  }
}

/** `true` quando `nuova` è pronta a subentrare, `false` se l'installazione non è riuscita. */
function installata(nuova: ServiceWorker): Promise<boolean> {
  return new Promise((risolvi) => {
    const controlla = () => {
      if (nuova.state === 'installing') return
      nuova.removeEventListener('statechange', controlla)
      risolvi(nuova.state !== 'redundant')
    }
    nuova.addEventListener('statechange', controlla)
    controlla()
  })
}

/** Decide quando mostrare «Continua senza aggiornare». */
function sceltaPossibile(stato: StatoAggiornamento, finito: () => boolean): void {
  let obbligatorio = false
  void api
    .get<Sito>('/sito')
    .then((sito) => {
      obbligatorio = versioneInferiore(__VERSIONE_APP__, sito.versione_minima ?? '')
      // Con la rete lenta la risposta può arrivare dopo il pulsante: la regola giusta è l'altra
      if (obbligatorio) stato.puoContinuare = false
    })
    .catch(() => {})
  const inizio = Date.now()
  let mossa = inizio
  let ultimo = stato.percento
  const timer = setInterval(() => {
    if (finito()) return clearInterval(timer)
    if (stato.percento !== ultimo) {
      ultimo = stato.percento
      mossa = Date.now()
    }
    const fermo = Date.now() - mossa > ATTESA_FERMO_MS
    stato.puoContinuare =
      stato.puoContinuare ||
      !navigator.onLine ||
      (obbligatorio ? fermo : Date.now() - inizio >= ATTESA_SCELTA_MS)
  }, 500)
}

/** La versione nuova subentra e la pagina si ricarica: dopo non succede più nulla. */
async function passa(registrazione: ServiceWorkerRegistration): Promise<void> {
  const cambiata = new Promise<void>((risolvi) =>
    navigator.serviceWorker.addEventListener('controllerchange', () => risolvi(), { once: true }),
  )
  registrazione.waiting?.postMessage({ type: 'SKIP_WAITING' })
  await Promise.race([cambiata, attesa(ATTESA_CAMBIO_MS)])
  window.location.reload()
  // La pagina sta per sparire: intanto l'app non deve partire
  await new Promise(() => {})
}

async function conSchermata(registrazione: ServiceWorkerRegistration): Promise<void> {
  const stato = reactive<StatoAggiornamento>({ percento: null, puoContinuare: false })
  let finito = false
  let schermata: App | null = null
  const posto = document.createElement('div')
  const rinuncia = new Promise<'rinuncia'>((risolvi) => {
    schermata = createApp(SchermataAggiornamento, { stato, onContinua: () => risolvi('rinuncia') })
  })
  const sotto = document.getElementById('app')
  const fuoco = document.activeElement as HTMLElement | null
  schermataAperta.value = true
  sotto?.setAttribute('inert', '')
  document.body.append(posto)
  schermata!.mount(posto)
  try {
    const nuova = registrazione.installing
    if (nuova) {
      void segui(stato, () => finito)
      sceltaPossibile(stato, () => finito)
      const esito = await Promise.race([installata(nuova), rinuncia])
      if (esito === 'rinuncia') segna(SEGNO_RINUNCIA)
      if (esito !== true) return
    }
    finito = true
    stato.percento = 100
    stato.puoContinuare = false
    // Durante lo scaricamento un'altra scheda può essere entrata in uso
    if (await inUsoAltrove()) return
    if (segna(SEGNO)) await passa(registrazione)
  } finally {
    finito = true
    schermata!.unmount()
    posto.remove()
    sotto?.removeAttribute('inert')
    fuoco?.focus?.()
    schermataAperta.value = false
  }
}

let inCorso: Promise<void> | null = null

/**
 * Cerca una versione nuova e, se c'è, la installa dietro una schermata che lo dice; poi la pagina
 * si ricarica e la promessa non finisce. In ogni altro caso finisce, entro `ATTESA_CONTROLLO_MS`
 * se non c'è niente di nuovo. `ancora` si chiede dopo il controllo: `false` se intanto qualcuno ha
 * cominciato a usare l'app.
 */
export function aggiornaDaSola(ancora: () => boolean = () => true): Promise<void> {
  inCorso ??= prova(ancora)
    .catch(() => {})
    .finally(() => (inCorso = null))
  return inCorso
}

async function prova(ancora: () => boolean): Promise<void> {
  // Nessun service worker al comando: prima visita, o sviluppo. Niente da aggiornare.
  if (!navigator.serviceWorker?.controller || recente(SEGNO, PAUSA_MS)) return
  const registrazione = await entro(() => navigator.serviceWorker.getRegistration(), undefined)
  if (!registrazione) return
  // Una versione già scaricata entra subito, anche senza rete; una da scaricare ha bisogno della
  // rete, e non torna a fermare chi ha appena scelto di continuare.
  if (!registrazione.waiting) {
    if (!navigator.onLine || rinunciaRecente()) return
  }
  if (!registrazione.waiting && !registrazione.installing) {
    await Promise.race([registrazione.update(), attesa(ATTESA_CONTROLLO_MS)])
  }
  if (!registrazione.waiting && !registrazione.installing) return
  if ((await inUsoAltrove()) || (await modificheDaInviare()) || !ancora()) return
  await conSchermata(registrazione)
}

let accessiInCorso = 0
let rivaluta = (): void => {}

/** Un accesso in corso (password o passkey): la pagina non è ferma finché non finisce. */
export async function duranteAccesso(accesso: () => Promise<void>): Promise<void> {
  accessiInCorso++
  rivaluta()
  try {
    await accesso()
  } finally {
    accessiInCorso--
    rivaluta()
  }
}

/**
 * Da chiamare dopo il montaggio. L'app è «ferma» solo sulla pagina di accesso, con i campi vuoti e
 * nessun accesso in corso; in ogni altro caso è in uso, e lo sanno anche le altre schede.
 */
export function seguiUso(router: Router): void {
  const ferma = () =>
    router.currentRoute.value.name === 'accesso' &&
    accessiInCorso === 0 &&
    ![...document.querySelectorAll<HTMLInputElement>('main input')].some((i) => i.value)

  rivaluta = () => segnaInUso(!ferma())
  rivaluta()
  // `currentRoute` e non la destinazione: una navigazione annullata lascia la pagina dov'è
  router.afterEach(() => rivaluta())
  document.addEventListener('input', rivaluta)
  document.addEventListener('change', rivaluta)
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return
    rivaluta()
    if (ferma()) void aggiornaDaSola(ferma)
  })
  // Una scheda ferma segue quella che ha aggiornato, anche quando vite-plugin-pwa non se ne accorge
  navigator.serviceWorker?.addEventListener('controllerchange', () => {
    if (ferma()) window.location.reload()
  })
}
