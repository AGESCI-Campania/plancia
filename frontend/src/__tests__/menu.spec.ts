import { describe, expect, it } from 'vitest'

import type { Me, Menu } from '@/api/tipi'
import { voceAttiva, vociMenu, vociSquadriglia } from '@/layouts/menu'

const nessunFlag: Menu = {
  puo_vedere_diari: false,
  puo_gestire_edizioni: false,
  puo_vedere_utenti: false,
  puo_gestire_inviti: false,
  puo_gestire_inviti_crp: false,
  puo_importare: false,
  puo_vedere_statistiche: false,
  puo_vedere_impostazioni: false,
  puo_aggiornare_server: false,
  puo_vedere_helpdesk: true,
  puo_gestire_helpdesk: false,
  puo_usare_admin_django: false,
  puo_usare_flower: false,
  puo_usare_mailpit: false,
}

function utente(ruolo: string, flag: Partial<Menu> = {}): Me {
  return {
    id: 1,
    email: 'x@test.it',
    first_name: '',
    last_name: '',
    nome_completo: 'X',
    ruolo: { chiave: ruolo, etichetta: ruolo },
    ruoli_attivi: [],
    is_staff_plancia: false,
    is_superuser: false,
    solo_tecnico: false,
    ruoli_da_riverificare: [],
    mfa_attiva: false,
    mfa_richiesta: false,
    mfa_da_configurare: false,
    puo_modificare_email: false,
    puo_modificare_nome: false,
    menu: { ...nessunFlag, ...flag },
  }
}

describe('vociMenu', () => {
  it('il Capo Squadriglia non vede gestione né sistema', () => {
    const sezioni = vociMenu(utente('csq', { puo_vedere_diari: true }), 7)
    expect(sezioni).toHaveLength(1)
    expect(sezioni[0]!.voci.map((v) => v.to)).toEqual(['/', '/diari/7', '/diari/7/allegati', '/aiuto'])
  })

  it('senza un diario nell’edizione attiva niente foto', () => {
    expect(vociSquadriglia(null).map((v) => v.to)).toEqual(['/', '/diari', '/aiuto'])
  })

  it.each([
    ['/', '/'],
    ['/diari/7', '/diari/7'],
    ['/diari/7/imprese/1', '/diari/7'],
    ['/diari/7/allegati', '/diari/7/allegati'],
    ['/helpdesk/nuovo', '/aiuto'],
    ['/profilo', '/aiuto'],
    ['/diari/71', undefined],
  ])('voce attiva di %s: %s', (percorso, attesa) => {
    expect(voceAttiva(vociSquadriglia(7), percorso)).toBe(attesa)
  })

  it('la Pattuglia vede i diari assegnati', () => {
    const sezioni = vociMenu(utente('pgv'))
    expect(sezioni[0]!.voci[1]!.etichetta).toBe('Diari assegnati')
  })

  it("le voci di sistema seguono il flag del backend", () => {
    const sezioni = vociMenu(utente('admin', { puo_vedere_impostazioni: true }))
    expect(sezioni.find((s) => s.titolo === 'Sistema')?.voci.length).toBeGreaterThan(0)
  })

  it('chi ha solo il permesso tecnico vede Aggiornamenti, Messaggi e Profilo', () => {
    const me = { ...utente('', { puo_aggiornare_server: true }), solo_tecnico: true }
    expect(vociMenu(me).flatMap((s) => s.voci.map((v) => v.to))).toEqual([
      '/impostazioni/aggiornamenti',
      '/helpdesk',
      '/profilo',
    ])
  })

  it('il permesso tecnico aggiunge a un altro ruolo solo gli Aggiornamenti', () => {
    const sistema = vociMenu(utente('crp', { puo_aggiornare_server: true })).find((s) => s.titolo === 'Sistema')
    expect(sistema?.voci.map((v) => v.to)).toEqual(['/impostazioni/aggiornamenti'])
  })

  it('Flower e Mailpit solo se il loro profilo compose è attivo', () => {
    const percorsi = (flag: Partial<Menu>) =>
      vociMenu(utente('admin', { puo_usare_admin_django: true, ...flag }))
        .find((s) => s.titolo === 'Sistema')!
        .voci.map((v) => v.to)
    expect(percorsi({})).toEqual(['/admin/'])
    expect(percorsi({ puo_usare_flower: true, puo_usare_mailpit: true })).toEqual(['/admin/', '/celery/', '/mailadmin/'])
  })
})
