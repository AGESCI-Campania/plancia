import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const leggi = vi.hoisted(() => vi.fn())
vi.mock('@/api/http', async (originale) => ({
  ...(await originale<typeof import('@/api/http')>()),
  api: { get: leggi },
}))

const conta = vi.hoisted(() => vi.fn())
vi.mock('@/offline/db', () => ({
  db: { coda: { where: () => ({ equals: () => ({ count: conta }) }), orderBy: () => ({ toArray: async () => [] }) } },
}))

class Lavoratore extends EventTarget {
  postMessage = vi.fn()
  constructor(public state: string) {
    super()
  }
  passaA(stato: string) {
    this.state = stato
    this.dispatchEvent(new Event('statechange'))
  }
}

interface Registrazione {
  waiting: Lavoratore | null
  installing: Lavoratore | null
  update: ReturnType<typeof vi.fn>
}

let registrazione: Registrazione
let contenitore: EventTarget & { controller: unknown; getRegistration: () => Promise<Registrazione> }
let usataAltrove = false
const ricarica = vi.fn()

const testo = () => document.body.textContent ?? ''
const continua = () => [...document.querySelectorAll('button')].find((b) => b.textContent?.includes('Continua senza'))
const inLinea = (value: boolean) => Object.defineProperty(navigator, 'onLine', { value, configurable: true })

async function modulo() {
  vi.resetModules()
  return import('@/pwa/aggiornamentoAutomatico')
}

describe('aggiornaDaSola (D-10)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    sessionStorage.clear()
    document.body.innerHTML = '<div id="app"></div>'
    ricarica.mockClear()
    usataAltrove = false
    conta.mockReset().mockResolvedValue(0)
    leggi.mockReset().mockResolvedValue({ versione_minima: '3.0.0' })
    registrazione = { waiting: null, installing: null, update: vi.fn(async () => {}) }
    contenitore = Object.assign(new EventTarget(), { controller: {}, getRegistration: async () => registrazione })
    const finti = {
      onLine: true,
      serviceWorker: contenitore,
      locks: {
        query: async () => ({ held: usataAltrove ? [{ name: 'plancia-in-uso' }] : [] }),
        request: vi.fn(async () => {}),
      },
    }
    for (const [nome, value] of Object.entries(finti)) Object.defineProperty(navigator, nome, { value, configurable: true })
    vi.stubGlobal('location', { origin: 'https://plancia.test', reload: ricarica })
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new Error('no'))))
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    for (const nome of ['onLine', 'serviceWorker', 'locks']) Reflect.deleteProperty(navigator, nome)
  })

  it('senza novità l’app si apre e non si vede niente', async () => {
    await (await modulo()).aggiornaDaSola()
    expect(registrazione.update).toHaveBeenCalledOnce()
    expect(testo()).toBe('')
    expect(ricarica).not.toHaveBeenCalled()
  })

  it('un server che non risponde fa aspettare poco', async () => {
    registrazione.update = vi.fn(() => new Promise(() => {}))
    const { aggiornaDaSola, ATTESA_CONTROLLO_MS } = await modulo()
    let aperta = false
    void aggiornaDaSola().then(() => (aperta = true))
    await vi.advanceTimersByTimeAsync(ATTESA_CONTROLLO_MS - 100)
    expect(aperta).toBe(false)
    await vi.advanceTimersByTimeAsync(200)
    expect(aperta).toBe(true)
  })

  it('un controllo che fallisce apre la versione che c’è', async () => {
    registrazione.update = vi.fn(async () => Promise.reject(new TypeError('sw.js 502')))
    await (await modulo()).aggiornaDaSola()
    expect(ricarica).not.toHaveBeenCalled()
  })

  it('senza rete non controlla nemmeno', async () => {
    inLinea(false)
    await (await modulo()).aggiornaDaSola()
    expect(registrazione.update).not.toHaveBeenCalled()
  })

  it('una versione già scaricata subentra e la pagina si ricarica una volta', async () => {
    const pronta = new Lavoratore('installed')
    registrazione.waiting = pronta
    void (await modulo()).aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(10)
    expect(pronta.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    contenitore.dispatchEvent(new Event('controllerchange'))
    await vi.advanceTimersByTimeAsync(10_000)
    expect(ricarica).toHaveBeenCalledOnce()
  })

  it('mostra la schermata mentre scarica, poi ricarica', async () => {
    const nuova = new Lavoratore('installing')
    registrazione.update = vi.fn(async () => void (registrazione.installing = nuova))
    const { aggiornaDaSola, schermataAperta } = await modulo()
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(1_000)
    expect(testo()).toContain('Sto aggiornando Plancia')
    expect(schermataAperta.value).toBe(true)
    expect(document.getElementById('app')!.hasAttribute('inert')).toBe(true)
    expect(continua()).toBeUndefined()
    registrazione.waiting = nuova
    nuova.passaA('installed')
    await vi.advanceTimersByTimeAsync(6_000)
    expect(nuova.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    expect(ricarica).toHaveBeenCalledOnce()
  })

  it('dopo dieci secondi si può continuare, e non si viene fermati di nuovo', async () => {
    registrazione.installing = new Lavoratore('installing')
    const { aggiornaDaSola, rinunciaRecente, ATTESA_SCELTA_MS } = await modulo()
    let aperta = false
    void aggiornaDaSola().then(() => (aperta = true))
    await vi.advanceTimersByTimeAsync(ATTESA_SCELTA_MS + 1_000)
    continua()!.click()
    await vi.advanceTimersByTimeAsync(10)
    expect(aperta).toBe(true)
    expect(rinunciaRecente()).toBe(true)
    expect(testo()).toBe('')
    expect(document.getElementById('app')!.hasAttribute('inert')).toBe(false)
    await aggiornaDaSola()
    expect(testo()).toBe('')
    expect(ricarica).not.toHaveBeenCalled()
  })

  it('sotto la versione minima si può continuare solo se lo scaricamento è fermo', async () => {
    leggi.mockResolvedValue({ versione_minima: '3.0.1' }) // l'app di prova è la 3.0.0
    registrazione.installing = new Lavoratore('installing')
    const { aggiornaDaSola, ATTESA_SCELTA_MS, ATTESA_FERMO_MS } = await modulo()
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(ATTESA_SCELTA_MS + 2_000)
    expect(continua()).toBeUndefined()
    await vi.advanceTimersByTimeAsync(ATTESA_FERMO_MS)
    expect(continua()).toBeDefined()
  })

  it('sotto la versione minima il pulsante sparisce se la risposta arriva dopo', async () => {
    leggi.mockReturnValue(new Promise((ok) => setTimeout(() => ok({ versione_minima: '3.0.1' }), 12_000)))
    registrazione.installing = new Lavoratore('installing')
    const { aggiornaDaSola, ATTESA_SCELTA_MS } = await modulo()
    void aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(ATTESA_SCELTA_MS + 1_000)
    expect(continua()).toBeDefined()
    await vi.advanceTimersByTimeAsync(2_000)
    expect(continua()).toBeUndefined()
  })

  it('un browser che non risponde non ferma l’avvio', async () => {
    const mai = () => new Promise<never>(() => {})
    registrazione.waiting = new Lavoratore('installed')
    const { aggiornaDaSola } = await modulo()
    for (const [oggetto, nome] of [[contenitore, 'getRegistration'], [navigator.locks, 'query']] as const) {
      const vera = Reflect.get(oggetto, nome)
      Reflect.set(oggetto, nome, mai)
      const fine = aggiornaDaSola()
      await vi.advanceTimersByTimeAsync(1_100)
      await fine
      Reflect.set(oggetto, nome, vera)
    }
    expect(registrazione.waiting.postMessage).not.toHaveBeenCalled()
  })

  it('uno scaricamento fallito apre la versione che c’è', async () => {
    const nuova = new Lavoratore('installing')
    registrazione.installing = nuova
    const fine = (await modulo()).aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(100)
    nuova.passaA('redundant')
    await fine
    expect(testo()).toBe('')
    expect(ricarica).not.toHaveBeenCalled()
  })

  it('mai due volte di seguito: nessun guasto ricarica all’infinito', async () => {
    sessionStorage.setItem('plancia:aggiornato-alle', String(Date.now()))
    registrazione.waiting = new Lavoratore('installed')
    await (await modulo()).aggiornaDaSola()
    expect(registrazione.waiting.postMessage).not.toHaveBeenCalled()
  })

  it('non con un’altra scheda in uso, né se intanto qui si è cominciato', async () => {
    registrazione.waiting = new Lavoratore('installed')
    usataAltrove = true
    const { aggiornaDaSola } = await modulo()
    await aggiornaDaSola()
    usataAltrove = false
    await aggiornaDaSola(() => false)
    expect(registrazione.waiting.postMessage).not.toHaveBeenCalled()
  })

  it('non se un’altra scheda entra in uso durante lo scaricamento', async () => {
    const nuova = new Lavoratore('installing')
    registrazione.installing = nuova
    const fine = (await modulo()).aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(100)
    usataAltrove = true
    registrazione.waiting = nuova
    nuova.passaA('installed')
    await fine
    expect(nuova.postMessage).not.toHaveBeenCalled()
    expect(testo()).toBe('')
  })

  it('non con modifiche da inviare, né se la coda non si riesce a leggere', async () => {
    registrazione.waiting = new Lavoratore('installed')
    const { aggiornaDaSola } = await modulo()
    conta.mockResolvedValueOnce(2)
    await aggiornaDaSola()
    conta.mockRejectedValueOnce(new Error('IndexedDB'))
    await aggiornaDaSola()
    conta.mockReturnValueOnce(new Promise(() => {}))
    const fine = aggiornaDaSola()
    await vi.advanceTimersByTimeAsync(1_100)
    await fine
    expect(registrazione.waiting.postMessage).not.toHaveBeenCalled()
  })
})

describe('seguiUso', () => {
  it('solo la pagina di accesso vuota e senza accessi in corso è ferma', async () => {
    const presi: string[] = []
    const request = vi.fn((_n: string, _o: unknown, f: () => Promise<void>) => {
      presi.push('preso')
      return f().then(() => void presi.pop())
    })
    Object.defineProperty(navigator, 'locks', { value: { request }, configurable: true })
    document.body.innerHTML = '<main><input id="email"></main>'
    const { seguiUso, duranteAccesso } = await modulo()
    const rotta = { value: { name: 'home' } }
    let dopo = () => {}
    seguiUso({ currentRoute: rotta, afterEach: (f: () => void) => (dopo = f) } as never)
    const inUso = async () => {
      await new Promise((r) => setTimeout(r))
      return presi.length > 0
    }
    expect(await inUso()).toBe(true)
    dopo() // navigazione annullata: la rotta corrente non cambia
    expect(await inUso()).toBe(true)
    rotta.value = { name: 'accesso' }
    dopo()
    expect(await inUso()).toBe(false)
    const campo = document.querySelector('input')!
    campo.value = 'a'
    campo.dispatchEvent(new Event('input', { bubbles: true }))
    expect(await inUso()).toBe(true)
    campo.value = ''
    campo.dispatchEvent(new Event('input', { bubbles: true }))
    expect(await inUso()).toBe(false)
    let finisci = () => {}
    const accesso = duranteAccesso(() => new Promise<void>((r) => (finisci = r)))
    expect(await inUso()).toBe(true)
    finisci()
    await accesso
    expect(await inUso()).toBe(false)
    Reflect.deleteProperty(navigator, 'locks')
  })
})

describe('chiaviPrecache', () => {
  it('legge i file di una versione come li salva Workbox', async () => {
    const { chiaviPrecache } = await modulo()
    const sw = 's.precacheAndRoute([{url:"assets/a-1.js",revision:null},{url:"index.html",revision:"abc"}],{})'
    expect(chiaviPrecache(sw, 'https://plancia.test')).toEqual([
      'https://plancia.test/assets/a-1.js',
      'https://plancia.test/index.html?__WB_REVISION__=abc',
    ])
    expect(chiaviPrecache('altro', 'https://plancia.test')).toEqual([])
  })
})

describe('avviso fisso sotto la versione minima', () => {
  it('compare solo quando serve', async () => {
    vi.resetModules()
    setActivePinia(createPinia())
    const { default: AvvisoVersione } = await import('@/components/AvvisoVersione.vue')
    const { useSitoStore } = await import('@/stores/sito')
    const avviso = mount(AvvisoVersione)
    expect(avviso.find('[role=alert]').exists()).toBe(false)
    useSitoStore().versioneMinima = '3.0.1'
    await avviso.vm.$nextTick()
    expect(avviso.get('[role=alert]').text()).toContain('finisci quello che stai facendo')
    expect(avviso.get('button').text()).toBe('Aggiorna')
  })
})
