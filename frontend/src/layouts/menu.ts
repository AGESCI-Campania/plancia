import type { FlagMenu, Me } from '@/api/tipi'

export interface VoceMenu {
  etichetta: string
  icona: string
  to: string
  /** Link a una pagina servita da Django (admin, proxy): fuori dal router della SPA. */
  esterno?: boolean
}

export interface SezioneMenu {
  titolo?: string
  /** Icona del titolo di sezione (bootstrap-icons). */
  icona?: string
  voci: VoceMenu[]
}

/**
 * Le quattro voci del Capo Squadriglia (barra in basso sul telefono, sidebar sul computer).
 * Senza un diario nell'edizione attiva «Diario» porta all'elenco dei suoi diari.
 */
export function vociSquadriglia(diarioId: number | null): VoceMenu[] {
  return [
    { etichetta: 'Home', icona: 'house', to: '/' },
    { etichetta: 'Diario', icona: 'journal-text', to: diarioId ? `/diari/${diarioId}` : '/diari' },
    ...(diarioId ? [{ etichetta: 'Foto', icona: 'images', to: `/diari/${diarioId}/allegati` }] : []),
    { etichetta: 'Aiuto', icona: 'question-circle', to: '/aiuto' },
  ]
}

/** Percorso della voce attiva: la più precisa tra quelle che contengono la pagina corrente. */
export function voceAttiva(voci: VoceMenu[], percorso: string): string | undefined {
  // Messaggi e profilo si aprono da «Aiuto»
  const p = /^\/(helpdesk|profilo)(\/|$)/.test(percorso) && voci.some((v) => v.to === '/aiuto') ? '/aiuto' : percorso
  return voci
    .filter((v) => !v.esterno && (v.to === '/' ? p === '/' : p === v.to || p.startsWith(`${v.to}/`)))
    .sort((a, b) => b.to.length - a.to.length)[0]?.to
}

/**
 * Voci della sidebar per il ruolo attivo. Le condizioni sono i flag calcolati dal backend
 * (`/api/v1/me`, `puo_*`): qui solo la presentazione, nessuna regola di permesso.
 */
export function vociMenu(me: Me, diarioId: number | null = null): SezioneMenu[] {
  if (me.ruolo.chiave === 'csq') return [{ voci: vociSquadriglia(diarioId) }]
  // Solo il permesso tecnico di Sestante (D-11): Aggiornamenti, messaggi e profilo
  if (me.solo_tecnico) {
    return [
      {
        voci: [
          ...(me.menu?.puo_aggiornare_server
            ? [{ etichetta: 'Aggiornamenti', icona: 'cloud-arrow-down', to: '/impostazioni/aggiornamenti' }]
            : []),
          { etichetta: 'Messaggi', icona: 'headset', to: '/helpdesk' },
          { etichetta: 'Profilo', icona: 'person', to: '/profilo' },
        ],
      },
    ]
  }
  const flag = (nome: FlagMenu) => me.menu?.[nome] ?? false
  const ruolo = me.ruolo.chiave
  const principali: VoceMenu[] = [{ etichetta: 'Home', icona: 'house-fill', to: '/' }]
  if (ruolo === 'pgv') {
    principali.push({ etichetta: 'Diari assegnati', icona: 'journal-check', to: '/diari' })
  } else if (flag('puo_vedere_diari')) {
    principali.push({ etichetta: 'Diari', icona: 'journal-text', to: '/diari' })
  }
  if (flag('puo_gestire_inviti_crp')) {
    principali.push({ etichetta: 'Inviti', icona: 'envelope', to: '/inviti' })
  }
  principali.push({ etichetta: 'Messaggi', icona: 'headset', to: '/helpdesk' })

  const gestione: VoceMenu[] = []
  if (flag('puo_gestire_edizioni')) gestione.push({ etichetta: 'Edizioni', icona: 'calendar3', to: '/edizioni' })
  if (flag('puo_vedere_utenti')) gestione.push({ etichetta: 'Utenti', icona: 'people', to: '/utenti' })
  if (flag('puo_gestire_inviti')) gestione.push({ etichetta: 'Inviti', icona: 'envelope', to: '/gestione/inviti' })
  if (flag('puo_importare')) gestione.push({ etichetta: 'Importa dati', icona: 'upload', to: '/import' })
  if (flag('puo_vedere_statistiche')) gestione.push({ etichetta: 'Statistiche', icona: 'bar-chart', to: '/statistiche' })

  const sistema: VoceMenu[] = []
  if (flag('puo_vedere_impostazioni')) {
    sistema.push(
      { etichetta: 'Impostazioni', icona: 'sliders', to: '/impostazioni' },
      { etichetta: 'PDF dei diari', icona: 'file-earmark-pdf', to: '/impostazioni/cache-pdf' },
      { etichetta: 'Registro PDF ed Excel', icona: 'journal-text', to: '/impostazioni/log-export' },
    )
  }
  if (flag('puo_aggiornare_server')) {
    sistema.push({ etichetta: 'Aggiornamenti', icona: 'cloud-arrow-down', to: '/impostazioni/aggiornamenti' })
  }
  if (flag('puo_usare_admin_django')) {
    sistema.push({ etichetta: 'Pannello admin', icona: 'shield-lock', to: '/admin/', esterno: true })
  }
  if (flag('puo_usare_flower')) {
    sistema.push({ etichetta: 'Attività in background', icona: 'activity', to: '/celery/', esterno: true })
  }
  if (flag('puo_usare_mailpit')) {
    sistema.push({ etichetta: 'Mailpit', icona: 'envelope-open', to: '/mailadmin/', esterno: true })
  }

  return [
    { voci: principali },
    ...(gestione.length ? [{ titolo: 'Gestione', icona: 'briefcase', voci: gestione }] : []),
    ...(sistema.length ? [{ titolo: 'Sistema', icona: 'gear', voci: sistema }] : []),
  ]
}
