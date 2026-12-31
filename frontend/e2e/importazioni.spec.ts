import { expect, test, type Page } from '@playwright/test'

import { attendiHome } from './attendi-home'

/**
 * Import tracciati (utente di staff). Richiedono lo stack di sviluppo e:
 * - PLANCIA_E2E_STAFF_EMAIL / PLANCIA_E2E_STAFF_PASSWORD: Admin, Segreteria o Incaricato EG;
 * - PLANCIA_E2E_IMPORT_LOG: id di un log squadriglie con almeno una riga da riconciliare
 *   e una scartata (facoltativo: senza, si salta il test del dettaglio);
 * - PLANCIA_E2E_SOCIO_CAPO: testo che trova un Socio capo nella ricerca (es. un cognome).
 * Gli screenshot finiscono in PLANCIA_E2E_SCREENSHOT (cartella), se impostata.
 */
const email = process.env.PLANCIA_E2E_STAFF_EMAIL
const password = process.env.PLANCIA_E2E_STAFF_PASSWORD
const logId = process.env.PLANCIA_E2E_IMPORT_LOG
const ricercaCapo = process.env.PLANCIA_E2E_SOCIO_CAPO
const cartellaScreenshot = process.env.PLANCIA_E2E_SCREENSHOT

async function accedi(page: Page): Promise<void> {
  await page.goto('/accesso')
  await page.getByLabel('Email').fill(email!)
  await page.getByLabel('Password', { exact: true }).fill(password!)
  await page.getByRole('button', { name: 'Accedi', exact: true }).click()
  await attendiHome(page)
}

async function foto(page: Page, nome: string, progetto: string): Promise<void> {
  if (cartellaScreenshot) await page.screenshot({ path: `${cartellaScreenshot}/${nome}-${progetto}.png`, fullPage: true })
}

test.describe('importazioni', () => {
  test.skip(!email || !password, 'credenziali di staff non impostate')

  test.beforeEach(async ({ page }) => {
    await accedi(page)
  })

  test('lancio: percorso a passi, controllo estensione, storico filtrabile', async ({ page }, info) => {
    await page.goto('/import')
    await expect(page.getByRole('heading', { name: 'Importa dati' })).toBeVisible()
    await expect(page.getByRole('heading', { name: '1. Scegli che cosa importare' })).toBeVisible()
    await page.getByRole('radio', { name: /Capi/ }).first().check()
    await page.getByRole('button', { name: 'Avanti', exact: true }).click()
    await page.getByRole('button', { name: 'Il file è pronto, avanti' }).click()

    // File con estensione sbagliata: errore immediato, nessun invio
    await page.getByLabel('File .csv').setInputFiles({ name: 'capi.xlsx', mimeType: 'application/octet-stream', buffer: Buffer.from('x') })
    await expect(page.getByText('Il file deve essere in formato .csv.')).toBeVisible()
    await page.getByRole('button', { name: 'Indietro' }).click()
    await page.getByRole('button', { name: 'Indietro' }).click()

    // Squadriglie senza edizione: errore lato client
    await page.getByRole('radio', { name: /Squadriglie iscritte/ }).check()
    await page.getByRole('button', { name: 'Avanti', exact: true }).click()
    await page.getByRole('button', { name: 'Il file è pronto, avanti' }).click()
    await page.getByLabel('File .csv').setInputFiles({ name: 'sq.csv', mimeType: 'text/csv', buffer: Buffer.from('a;b\n') })
    await page.getByRole('button', { name: 'Importa il file' }).click()
    await expect(page.getByText("Seleziona un'edizione per l'import squadriglie iscritte.")).toBeVisible()

    await expect(page.getByRole('heading', { name: 'Storico import' })).toBeVisible()
    await page.getByLabel('Tipo di file').selectOption('coca')
    await expect(page).toHaveURL(/tipo=coca/)
    await foto(page, 'import', info.project.name)
  })

  test('risultato: abbinamento con selettore Socio, righe non importate, CSV', async ({ page }, info) => {
    test.skip(!logId || !ricercaCapo, 'log di prova o socio capo non impostati')
    await page.goto(`/import/${logId}`)
    await expect(page.getByRole('heading', { name: /Risultato: Squadriglie iscritte del/ })).toBeVisible()
    await expect(page.getByRole('heading', { name: /Righe non importate/ })).toBeVisible()
    await foto(page, 'import-dettaglio', info.project.name)

    const download = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Scarica queste righe (CSV)' }).click()
    expect((await download).suggestedFilename()).toMatch(/^scarti_import_\d+\.csv$/)

    const riga = page.getByRole('article').first()
    const prima = await page.getByRole('article').count()
    const campo = riga.getByRole('combobox', { name: 'Scegli il Capo Reparto' })
    await campo.fill(ricercaCapo!)
    await riga.getByRole('option').first().click()
    await riga.getByRole('button', { name: /Abbina/ }).click()
    await expect(page.getByText(/abbinata a/)).toBeVisible()
    await expect(page.getByRole('article')).toHaveCount(prima - 1)
  })
})
