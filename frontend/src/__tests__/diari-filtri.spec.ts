import { describe, expect, it } from 'vitest'

import {
  filtriAttivi,
  filtriDaQuery,
  filtriVuoti,
  formattaData,
  nomeReferente,
  parametriApi,
  prossimoOrdinamento,
  queryDaFiltri,
  versoOrdinamento,
} from '@/components/diari/diari'

describe('filtri dell’elenco diari', () => {
  it('legge la query string e ignora i valori non validi', () => {
    const f = filtriDaQuery({
      edizione: '3',
      zona: 'abc',
      gruppo: '-2',
      reparto: ['7', '8'],
      stato: 'inviato, approvato,,',
      tipo: 'nuovo',
      q: '  rossi ',
      ordina: '-squadriglia',
      pagina: '0',
      per_pagina: '33',
    })
    expect(f).toEqual({
      ...filtriVuoti(),
      edizione: 3,
      reparto: 7,
      stati: ['inviato', 'approvato'],
      tipo: 'nuovo',
      q: 'rossi',
      ordina: '-squadriglia',
    })
  })

  it('andata e ritorno tra filtri e query string', () => {
    const f = {
      ...filtriVuoti(),
      zona: 2,
      stati: ['in_compilazione', 'inviato'],
      specialita: 'Natura',
      pagina: 3,
      perPagina: 50,
    }
    const query = queryDaFiltri(f)
    expect(query).toEqual({
      zona: '2',
      stato: 'in_compilazione,inviato',
      specialita: 'Natura',
      pagina: '3',
      per_pagina: '50',
    })
    expect(filtriDaQuery(query as Record<string, string>)).toEqual(f)
  })

  it('la query string dei filtri predefiniti è vuota', () => {
    expect(queryDaFiltri(filtriVuoti())).toEqual({})
  })

  it('traduce i filtri nei parametri dell’API con limit e offset', () => {
    const p = parametriApi({
      ...filtriVuoti(),
      edizione: 1,
      stati: ['inviato'],
      q: ' x ',
      pagina: 3,
      perPagina: 10,
    })
    expect(p).toEqual({
      edizione_id: 1,
      zona_id: undefined,
      gruppo_id: undefined,
      reparto_id: undefined,
      stato: 'inviato',
      tipo: undefined,
      specialita: undefined,
      q: 'x',
      ordina: undefined,
      limit: 10,
      offset: 20,
    })
  })

  it('riconosce i filtri attivi (non l’ordinamento né la pagina)', () => {
    expect(filtriAttivi({ ...filtriVuoti(), ordina: 'stato', pagina: 4 })).toBe(false)
    expect(filtriAttivi({ ...filtriVuoti(), stati: ['inviato'] })).toBe(true)
    expect(filtriAttivi({ ...filtriVuoti(), q: '   ' })).toBe(false)
  })

  it('alterna l’ordinamento di una colonna', () => {
    expect(prossimoOrdinamento('', 'stato')).toBe('stato')
    expect(prossimoOrdinamento('stato', 'stato')).toBe('-stato')
    expect(prossimoOrdinamento('-stato', 'stato')).toBe('stato')
    expect(prossimoOrdinamento('-stato', 'tipo')).toBe('tipo')
    expect(versoOrdinamento('-stato', 'stato')).toBe('descending')
    expect(versoOrdinamento('stato', 'stato')).toBe('ascending')
    expect(versoOrdinamento('tipo', 'stato')).toBe('none')
  })
})

describe('presentazione', () => {
  it('formatta date e referenti', () => {
    expect(formattaData('2026-03-09')).toBe('09/03/2026')
    expect(formattaData('2026-03-09T10:00:00Z')).toBe('09/03/2026')
    expect(formattaData(null)).toBe('')
    expect(nomeReferente({ id: 1, nome: 'Mario', cognome: 'Rossi' })).toBe('Rossi Mario')
    expect(nomeReferente(null)).toBe('')
  })
})
