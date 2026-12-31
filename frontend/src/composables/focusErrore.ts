/** Focus sul primo campo con errore di un form, dopo un invio rifiutato. */
export function focusPrimoErrore(form: HTMLElement | undefined): void {
  form?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
}
