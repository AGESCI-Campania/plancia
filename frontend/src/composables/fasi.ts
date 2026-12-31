/** I nove stati del diario raccolti nelle tre fasi che servono agli adulti. */
export interface Fase {
  chiave: 'reparti' | 'valutazione' | 'valutati'
  etichetta: string
  stati: string[]
}

export const FASI: Fase[] = [
  { chiave: 'reparti', etichetta: 'In mano ai reparti', stati: ['non_iniziato', 'in_compilazione', 'relazione_finale'] },
  { chiave: 'valutazione', etichetta: 'In valutazione', stati: ['inviato', 'in_valutazione', 'in_revisione'] },
  { chiave: 'valutati', etichetta: 'Valutati', stati: ['approvato', 'non_approvato', 'maggiori_info'] },
]

/** La fase che corrisponde esattamente a un filtro per stati, se c'è. */
export const faseDegliStati = (stati: string[]): Fase | undefined =>
  FASI.find((f) => f.stati.length === stati.length && f.stati.every((s) => stati.includes(s)))
