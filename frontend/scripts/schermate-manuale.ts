/**
 * Screenshot del manuale d'uso (docs/manuale/screenshots/*.png) contro uno stack locale.
 *
 * Prerequisiti (vedi docs/manuale/admin.md § "Per gli sviluppatori: rigenerare gli screenshot"):
 *   uv run python manage.py popola_demo --password '<pwd>' --disattiva-rate-limit --ricrea
 *     (--ricrea a ogni giro: il gruppo csq modifica il diario Pantere)
 *   uv run python manage.py runserver            # Django (DEBUG=True: bypass TOTP 000000)
 *   npm run dev                                  # Vite, con PLANCIA_BACKEND se Django non è su :8000
 * Uso:
 *   PLANCIA_DEMO_PASSWORD='<pwd>' npm run manuale:schermate
 *   PLANCIA_MANUALE_URL=http://localhost:5210 PLANCIA_DEMO_PASSWORD=… npm run manuale:schermate -- csq crp
 *
 * Script Node (TypeScript eseguito direttamente da Node ≥ 23, niente tsx): usa la libreria di
 * Playwright, non il test runner, perché è una sequenza di pagine da fotografare e non di test.
 * Se Playwright non trova il suo Chromium, PLANCIA_CHROMIUM indica l'eseguibile da usare.
 * Gli argomenti (facoltativi) limitano i gruppi: comune, csq, crp, pgv, incaricato, segreteria, admin.
 * I nomi dei file sono stabili: li usano i capitoli in docs/manuale/*.md.
 */
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

import {
  chromium,
  devices,
  type Browser,
  type BrowserContext,
  type Locator,
  type Page,
} from '@playwright/test'

const BASE = process.env.PLANCIA_MANUALE_URL ?? 'http://localhost:5173'
const PASSWORD = process.env.PLANCIA_DEMO_PASSWORD ?? ''
const USCITA = fileURLToPath(new URL('../../docs/manuale/screenshots/', import.meta.url))
const CODICE_MFA = '000000' // MFA_TOTP_INSECURE_BYPASS_CODE di config/settings/dev.py
const TOKEN_INVITO = '5e1f0c2a-7d1b-4c55-9a7e-2b6f3f1d0a01' // popola_demo.TOKEN_INVITO_DEMO

/** Credenziali create da `manage.py popola_demo` (il Capo Squadriglia entra con il codice socio). */
const UTENTI = {
  admin: 'admin@example.org',
  segreteria: 'segreteria@example.org',
  incaricato: 'incaricato@example.org',
  pgv: 'pgv@example.org',
  crp: 'crp@example.org',
  csq: '990101',
} as const
type Ruolo = keyof typeof UTENTI

const DESKTOP = { viewport: { width: 1280, height: 820 }, deviceScaleFactor: 1, locale: 'it-IT' }
const IPHONE = { ...devices['iPhone 15'], deviceScaleFactor: 2, locale: 'it-IT' }

let browser: Browser

async function contesto(mobile = false): Promise<BrowserContext> {
  const ctx = await browser.newContext({ ...(mobile ? IPHONE : DESKTOP), baseURL: BASE })
  // Sidebar sempre espansa negli scatti desktop (preferenza salvata nel browser)
  await ctx.addInitScript(() => localStorage.setItem('plancia:sidebar-compressa', '0'))
  return ctx
}

async function pronta(page: Page): Promise<void> {
  await page.waitForLoadState('networkidle').catch(() => undefined)
  await page
    .locator('.spinner-border')
    .first()
    .waitFor({ state: 'hidden', timeout: 10_000 })
    .catch(() => undefined)
  await page.waitForTimeout(350)
}

async function scatta(
  bersaglio: Page | Locator,
  nome: string,
  opzioni: { pagina?: boolean } = {},
): Promise<void> {
  const percorso = `${USCITA}${nome}.png`
  if ('goto' in bersaglio) {
    await pronta(bersaglio)
    await bersaglio.screenshot({
      path: percorso,
      fullPage: opzioni.pagina ?? false,
      animations: 'disabled',
    })
  } else {
    await bersaglio.scrollIntoViewIfNeeded()
    await bersaglio.page().waitForTimeout(250)
    await bersaglio.screenshot({ path: percorso, animations: 'disabled' })
  }
  console.log(`  ${nome}.png`)
}

/** Pagina a tutta altezza su desktop: lo scroll è dentro `.ag-scroll-area`, si allunga il viewport. */
async function scattaLunga(page: Page, nome: string, altezzaMax = 2000): Promise<void> {
  await pronta(page)
  const altezza = await page.evaluate(() => {
    const area = document.querySelector('.ag-scroll-area')
    const header = document.querySelector('header')
    return (area?.scrollHeight ?? 800) + (header?.getBoundingClientRect().height ?? 0)
  })
  const prima = page.viewportSize()!
  await page.setViewportSize({
    width: prima.width,
    height: Math.min(Math.max(altezza, prima.height), altezzaMax),
  })
  await scatta(page, nome)
  await page.setViewportSize(prima)
}

async function accedi(page: Page, ruolo: Ruolo): Promise<void> {
  await page.goto('/accesso')
  await page.getByLabel('Email o codice socio').fill(UTENTI[ruolo])
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Accedi', exact: true }).click()
  const mfa = page.getByRole('heading', { name: 'Verifica in due passaggi' })
  const home = page.getByRole('heading', { level: 1, name: /^Ciao/ })
  await mfa.or(home).waitFor()
  if (await mfa.isVisible()) {
    await page.getByLabel('Codice').fill(CODICE_MFA)
    await page.getByRole('button', { name: 'Verifica' }).click()
    await home.waitFor()
  }
}

async function sessione(ruolo: Ruolo, mobile = false): Promise<Page> {
  const page = await (await contesto(mobile)).newPage()
  await accedi(page, ruolo)
  return page
}

async function idDiario(page: Page, squadriglia: string): Promise<number> {
  const r = await page.request.get(`/api/v1/diari?q=${encodeURIComponent(squadriglia)}&limit=5`)
  const dati = (await r.json()) as { items: { id: number; squadriglia: string }[] }
  const d = dati.items.find((x) => x.squadriglia === squadriglia)
  if (!d) throw new Error(`Diario ${squadriglia} non trovato: hai eseguito popola_demo?`)
  return d.id
}

async function apriMenuMobile(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Apri menu' }).click()
  await page.waitForTimeout(400)
}

// --- Gruppi di screenshot --------------------------------------------------------------

async function comune(): Promise<void> {
  // Pagina di accesso con il pulsante SSO (in sviluppo i provider non sono configurati: si simula)
  const ctx = await contesto()
  await ctx.route('**/api/v1/sito', async (route) => {
    const r = await route.fetch()
    const dati = await r.json()
    dati.login.provider = [{ id: 'sestante', nome: 'SSO AGESCI Campania' }]
    await route.fulfill({ response: r, json: dati })
  })
  const page = await ctx.newPage()
  await page.goto('/accesso')
  await scatta(page, 'accesso')
  await page.getByLabel('Email o codice socio').fill(UTENTI.incaricato)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Accedi', exact: true }).click()
  await page.getByRole('heading', { name: 'Verifica in due passaggi' }).waitFor()
  await scatta(page, 'verifica_due_passaggi')
  await ctx.close()

  const mobile = await (await contesto(true)).newPage()
  await mobile.goto('/accesso')
  await scatta(mobile, 'accesso_iphone')
  await mobile.goto(`/invito/${TOKEN_INVITO}`)
  await mobile.getByLabel('Codice socio AGESCI').waitFor()
  await scatta(mobile, 'attivazione_invito_iphone')
  await mobile.context().close()

  // Aggiornamento disponibile: il server dichiara una versione più recente di quella dell'app
  // (la modale compare su ogni pagina, anche su quella di accesso: si entra prima)
  const ctxAgg = await contesto()
  const agg = await ctxAgg.newPage()
  await accedi(agg, 'crp')
  await ctxAgg.route('**/api/v1/sito', async (route) => {
    const r = await route.fetch()
    const dati = await r.json()
    const [maj, min, pat] = String(dati.versione).split('.').map(Number)
    dati.versione = `${maj}.${min}.${(pat ?? 0) + 1}`
    await route.fulfill({ response: r, json: dati })
  })
  await agg.reload()
  const modale = agg.getByRole('dialog', { name: 'Aggiornamento disponibile' })
  await modale.waitFor()
  await scatta(agg, 'aggiornamento_disponibile')
  await agg.getByRole('button', { name: 'Più tardi' }).click()
  await agg.waitForTimeout(400)
  await scatta(agg.locator('footer'), 'footer_versioni')
  await ctxAgg.close()

  // Menu laterale su iPhone e menu utente
  const crp = await sessione('crp', true)
  await apriMenuMobile(crp)
  await scatta(crp, 'menu_iphone')
  await crp.context().close()

  const desk = await sessione('crp')
  // Il pannello utente è in fondo alla sidebar: viewport alto quanto la pagina perché sia visibile
  await desk.goto('/helpdesk')
  await pronta(desk)
  const alta = await desk.evaluate(() => document.documentElement.scrollHeight)
  await desk.setViewportSize({ width: DESKTOP.viewport.width, height: alta })
  await desk.locator('.ag-sidebar__user-toggle').click()
  await desk.waitForTimeout(500)
  await scatta(desk, 'menu_utente')
  await desk.keyboard.press('Escape')
  await desk.setViewportSize(DESKTOP.viewport)
  await desk.goto('/profilo/sicurezza')
  await scattaLunga(desk, 'sicurezza')
  await desk.goto('/profilo')
  await scattaLunga(desk, 'profilo', 1500)
  await desk.context().close()
}

type Missione = { titolo: string; descrizione: string }

async function leggiMissione(page: Page, id: number): Promise<Missione> {
  await page.goto(`/diari/${id}/missione`)
  const campo = page.locator('#campo-descrizione_svolgimento')
  await campo.waitFor()
  return {
    titolo: await page.locator('#campo-titolo').inputValue(),
    descrizione: await campo.inputValue(),
  }
}

async function scriviMissione(page: Page, id: number, m: Missione): Promise<void> {
  await page.goto(`/diari/${id}/missione`)
  await page.locator('#campo-titolo').fill(m.titolo)
  await page.locator('#campo-descrizione_svolgimento').fill(m.descrizione)
  await salvato(page)
}

const salvato = (page: Page) =>
  page
    .getByTestId('salvataggio')
    .filter({ hasText: /^Salvato$/ })
    .waitFor({ timeout: 15_000 })

async function csq(): Promise<void> {
  const page = await sessione('csq')
  const id = await idDiario(page, 'Pantere')
  const tel = await sessione('csq', true)
  // Per la Home e il controllo prima dell'invio serve un passo a metà: si svuotano due risposte
  // della missione e si rimettono subito dopo
  const missione = await leggiMissione(page, id)
  await scriviMissione(page, id, { titolo: '', descrizione: '' })
  await page.goto('/')
  await page.getByRole('link', { name: 'Continua' }).waitFor()
  await scattaLunga(page, 'csq_home')
  await tel.goto('/')
  await tel.getByRole('link', { name: 'Continua' }).waitFor()
  await scatta(tel, 'csq_home_iphone')
  await page.goto(`/diari/${id}`)
  await page.getByRole('heading', { name: 'Il vostro diario' }).waitFor()
  await scattaLunga(page, 'csq_diario')
  await page.goto(`/diari/${id}/invia`)
  await page.getByRole('heading', { name: 'Manca ancora qualcosa' }).waitFor()
  await scattaLunga(page, 'csq_invia')
  await scriviMissione(page, id, missione)
  await page.goto(`/diari/${id}/anagrafica`)
  await page.locator('#campo-squadriglia_nome').waitFor()
  await scatta(page, 'csq_anagrafica')
  await page.goto(`/diari/${id}/presentazione`)
  await page.locator('#campo-cosa_sappiamo_fare').waitFor()
  await scattaLunga(page, 'csq_presentazione', 1700)
  await page.goto(`/diari/${id}/imprese/1`)
  await page.locator('#campo-perche').waitFor()
  await scatta(page, 'csq_impresa')
  const galleria = page.locator('.galleria-foto').first()
  await galleria.locator('img').first().waitFor()
  await scatta(galleria, 'csq_impresa_foto')
  // Salvataggio automatico: modifica in attesa di invio
  await page.locator('#campo-titolo').fill('Un rifugio nel bosco di castagni')
  await scatta(page.locator('.plancia-salvataggio'), 'csq_salvataggio_in_corso')
  await salvato(page)
  await scatta(page.locator('.plancia-salvataggio'), 'csq_salvataggio_fatto')
  await page.goto(`/diari/${id}/missione`)
  await page.locator('#campo-descrizione_svolgimento').waitFor()
  await scatta(page, 'csq_missione')
  await page.goto('/helpdesk/nuovo')
  await page.getByLabel('Di che cosa si tratta?').waitFor()
  await scatta(page, 'helpdesk_nuovo')
  await page.context().close()

  // Telefono: foto, aiuto, modifica offline in coda
  await tel.goto(`/diari/${id}/allegati`)
  await tel.locator('.galleria-foto img').first().waitFor()
  await scatta(tel, 'csq_foto_iphone')
  await tel.goto('/aiuto')
  await tel.getByRole('heading', { name: 'Domande frequenti' }).waitFor()
  await scatta(tel, 'csq_aiuto_iphone')
  await tel.goto(`/diari/${id}/presentazione`)
  const campo = tel.locator('#campo-cosa_sappiamo_fare')
  await campo.waitFor()
  await tel.context().setOffline(true)
  await tel.evaluate(() => window.dispatchEvent(new Event('offline')))
  await campo.fill(`${await campo.inputValue()} Abbiamo anche imparato a fare i nodi marinari.`)
  await tel.getByRole('button', { name: /da inviare/ }).waitFor({ timeout: 20_000 })
  await tel.evaluate(() => window.scrollTo(0, 0))
  await scatta(tel, 'csq_offline_iphone')
  await tel.context().setOffline(false)
  await tel.evaluate(() => window.dispatchEvent(new Event('online')))
  await tel
    .getByRole('button', { name: /da inviare/ })
    .waitFor({ state: 'hidden', timeout: 20_000 })
  await tel.context().close()
}

/** Home degli adulti: si aspettano le cose da fare, poi la pagina intera. */
async function scattaHome(page: Page, nome: string): Promise<void> {
  await page.getByRole('heading', { name: 'Da fare' }).waitFor()
  await page.locator('.plancia-da-fare li').first().waitFor()
  await scattaLunga(page, nome, 1500)
}

async function crp(): Promise<void> {
  const page = await sessione('crp')
  await scattaHome(page, 'crp_home')
  await page.goto('/diari')
  await page.getByRole('table').waitFor()
  await scatta(page, 'crp_diari')
  const aquile = await idDiario(page, 'Aquile')
  await page.goto(`/diari/${aquile}`)
  await page.getByRole('heading', { name: 'A che punto è' }).waitFor()
  await scatta(page, 'crp_diario')
  await page.goto(`/diari/${aquile}/relazione-finale`)
  await page.locator('#campo-sintesi_impresa_1').waitFor()
  await scattaLunga(page, 'crp_relazione_finale', 1600)
  const pantere = await idDiario(page, 'Pantere')
  await page.goto(`/diari/${pantere}`)
  await page.getByRole('button', { name: 'Cambia Capo Squadriglia' }).click()
  const dialogo = page.locator('dialog[open]') // su desktop anche la sidebar è un <dialog>
  await dialogo.waitFor()
  await dialogo.getByRole('combobox', { name: 'Nuovo Capo Squadriglia' }).fill('Fe')
  await page.waitForTimeout(900)
  await scatta(page, 'crp_cambia_csq')
  await page.keyboard.press('Escape')
  const volpi = await idDiario(page, 'Volpi')
  await page.goto(`/diari/${volpi}`)
  await page.getByText('Esito pubblicato').waitFor()
  await scatta(page, 'crp_esito_pubblicato')
  await page.goto(`/diari/${volpi}/pdf`)
  await page.locator('iframe').waitFor()
  await page.waitForTimeout(3000) // il visore PDF del browser disegna dopo il caricamento
  await scatta(page, 'crp_pdf')
  await page.goto('/inviti')
  await page.getByRole('table').waitFor()
  await scatta(page, 'crp_inviti')
  await page.context().close()
}

async function pgv(): Promise<void> {
  const page = await sessione('pgv')
  await scattaHome(page, 'pgv_home')
  await page.goto('/diari')
  await page.getByRole('table').waitFor()
  await scatta(page, 'pgv_diari')
  const falchi = await idDiario(page, 'Falchi')
  await page.goto(`/diari/${falchi}/valutazione`)
  await page.getByRole('group', { name: 'Che esito proponi?' }).waitFor()
  await scatta(page, 'pgv_valutazione')
  await page.context().close()
}

async function incaricato(): Promise<void> {
  const page = await sessione('incaricato')
  await scattaHome(page, 'incaricato_home')
  await page.goto('/diari')
  await page.getByRole('table').waitFor()
  await scatta(page, 'incaricato_diari')
  const castori = await idDiario(page, 'Castori')
  await page.goto(`/diari/${castori}/valutazione`)
  await page.getByRole('group', { name: 'Qual è l’esito?' }).waitFor()
  await scatta(page, 'incaricato_valuta')
  const lupi = await idDiario(page, 'Lupi')
  await page.goto(`/diari/${lupi}/valutazione`)
  await page.getByRole('group', { name: 'Sei d’accordo?' }).waitFor()
  await scatta(page, 'incaricato_revisione')
  const cervi = await idDiario(page, 'Cervi')
  await page.goto(`/diari/${cervi}`)
  await page.getByRole('button', { name: 'Riapri per integrazioni' }).waitFor()
  await scatta(page, 'incaricato_riapri')
  await page.goto('/')
  await page.getByRole('link', { name: 'Controlla e pubblica' }).click()
  await page.getByRole('heading', { name: 'Pubblica gli esiti' }).waitFor()
  await page.getByRole('table').waitFor()
  await scatta(page, 'incaricato_pubblica')
  await page.goto('/statistiche')
  await page.getByRole('heading', { name: 'Per zona' }).waitFor()
  await scattaLunga(page, 'statistiche', 1700)
  await page.context().close()
}

async function segreteria(): Promise<void> {
  const page = await sessione('segreteria')
  await page.getByRole('heading', { name: 'Da fare' }).waitFor()
  await page.locator('.plancia-da-fare li').first().waitFor()
  await scatta(page, 'segreteria_home')
  await page.goto('/edizioni')
  await scatta(page, 'edizioni')
  await page.locator('article', { hasText: 'Aperta' }).getByRole('link', { name: /Apri/ }).click()
  await page.getByRole('heading', { level: 1, name: /Guidoncini Verdi/ }).waitFor()
  await scatta(page, 'edizione_dettaglio')
  await scatta(
    page.locator('section', { has: page.getByRole('heading', { name: 'Dilazioni' }) }),
    'edizione_dilazioni',
  )
  await scatta(
    page.locator('section', { has: page.getByRole('heading', { name: 'Google Drive' }) }),
    'edizione_drive',
  )
  await page.goto('/utenti')
  await scatta(page, 'utenti')
  await page.goto('/utenti/nuovo')
  await scattaLunga(page, 'utente_nuovo', 1400)
  await page.goto('/utenti')
  await page.getByRole('link', { name: /Apri scheda di De Luca Paolo/ }).click()
  await page.getByRole('heading', { name: 'Assegna ruolo' }).waitFor()
  await scattaLunga(page, 'utente_dettaglio', 1500)
  await page.goto('/gestione/inviti')
  await scattaLunga(page, 'inviti_gestione', 1700)
  await page.goto('/import')
  await page.getByRole('heading', { name: '1. Scegli che cosa importare' }).waitFor()
  await scattaLunga(page, 'import', 1700)
  // Passo 2: che file serve (nessun file viene caricato)
  await page.getByRole('radio', { name: /Squadriglie iscritte/ }).check()
  await page.getByRole('button', { name: 'Avanti' }).click()
  await page.getByRole('button', { name: 'Il file è pronto, avanti' }).waitFor()
  await scatta(page, 'import_controlla')
  await page
    .getByRole('row', { name: /squadriglie_iscritte_demo/ })
    .getByRole('link', { name: /Apri/ })
    .click()
  await page.getByRole('heading', { name: 'Righe da abbinare al Capo Reparto' }).waitFor()
  await scattaLunga(page, 'import_dettaglio', 1700)
  // Reparto Orsa Maggiore: ha diari non ancora inviati (Pantere, Aquile, Gabbiani)
  const pantere = await idDiario(page, 'Pantere')
  const r = await page.request.get(`/api/v1/diari/${pantere}`)
  const reparto = ((await r.json()) as { reparto_id: number }).reparto_id
  await page.goto(`/reparti/${reparto}/cambia-capo-reparto`)
  await page.getByText('Diari coinvolti').waitFor()
  await page.getByRole('combobox', { name: 'Nuovo Capo Reparto' }).fill('Gal')
  await page.waitForTimeout(900)
  await scatta(page, 'cambia_crp_reparto')
  await page.goto('/helpdesk')
  await scatta(page, 'helpdesk')
  await page.getByRole('link', { name: /Non riesco a caricare/ }).click()
  await page.getByRole('heading', { name: /Messaggio #/ }).waitFor()
  await scatta(page, 'helpdesk_ticket')
  await page.context().close()
}

async function admin(): Promise<void> {
  const page = await sessione('admin')
  await scatta(page, 'admin_home')
  for (const scheda of ['generale', 'email', 'sicurezza', 'sistema', 'template-email', 'pagine']) {
    await page.goto(`/impostazioni/${scheda}`)
    await scattaLunga(page, `impostazioni_${scheda.replace('-', '_')}`, 1800)
  }
  await page.goto('/impostazioni/cache-pdf')
  await scatta(page, 'cache_pdf')
  await page.goto('/impostazioni/log-export')
  await scatta(page, 'log_export')
  await page.goto('/impostazioni/drive')
  await scatta(page, 'impostazioni_drive')
  await page.goto('/impostazioni/aggiornamenti')
  await scattaLunga(page, 'aggiornamenti', 1500)
  await page.context().close()
}

const GRUPPI: Record<string, () => Promise<void>> = {
  comune,
  csq,
  crp,
  pgv,
  incaricato,
  segreteria,
  admin,
}

async function main(): Promise<void> {
  if (!PASSWORD)
    throw new Error('Imposta PLANCIA_DEMO_PASSWORD (la password passata a popola_demo).')
  const scelti = process.argv.slice(2).filter((a) => a !== '--')
  for (const g of scelti) if (!GRUPPI[g]) throw new Error(`Gruppo sconosciuto: ${g}`)
  await mkdir(USCITA, { recursive: true })
  // Chromium completo (headless nuovo): ha il visore PDF, la shell headless no
  browser = await chromium.launch({
    channel: 'chromium',
    executablePath: process.env.PLANCIA_CHROMIUM || undefined,
    // Anche i campi data nativi in italiano (su Linux segue la lingua del processo)
    args: ['--lang=it-IT'],
    env: { ...process.env, LANGUAGE: 'it' },
  })
  try {
    for (const [nome, gruppo] of Object.entries(GRUPPI)) {
      if (scelti.length && !scelti.includes(nome)) continue
      console.log(`[${nome}]`)
      await gruppo()
    }
  } finally {
    await browser.close()
  }
}

await main()
