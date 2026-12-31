import { expect, type Page } from '@playwright/test'

/** Dopo «Accedi»: supera la verifica in due passaggi (codice di sviluppo) se chiesta, poi attende la Home. */
export async function attendiHome(page: Page, titolo = /Ciao/): Promise<void> {
  const mfa = page.getByRole('heading', { name: 'Verifica in due passaggi' })
  const home = page.getByRole('heading', { name: titolo })
  await expect(mfa.or(home)).toBeVisible()
  if (await mfa.isVisible()) {
    await page.getByLabel('Codice').fill('000000')
    await page.getByRole('button', { name: 'Verifica' }).click()
    await expect(home).toBeVisible()
  }
}
