import type { RouteRecordRaw } from 'vue-router'

/** Rotte del dominio "importazioni" (figlie del layout dell'app: percorsi relativi senza "/" iniziale). */
export const rotte: RouteRecordRaw[] = [
  {
    path: 'import',
    name: 'importazioni',
    component: () => import('@/views/importazioni/ImportazioniView.vue'),
    meta: { titolo: 'Importa dati', breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Importa dati' }] },
  },
  {
    path: 'import/:id(\\d+)',
    name: 'importazioni-dettaglio',
    component: () => import('@/views/importazioni/ImportazioniDettaglioView.vue'),
    props: true,
    meta: {
      titolo: 'Dettaglio import',
      breadcrumb: [
        { label: 'Home', to: '/' },
        { label: 'Importa dati', to: '/import' },
        { label: 'Dettaglio import' },
      ],
    },
  },
]
