import type { RouteRecordRaw } from 'vue-router'

/** Rotte del dominio "helpdesk" (figlie del layout dell'app: percorsi relativi senza "/" iniziale). */
export const rotte: RouteRecordRaw[] = [
  {
    path: 'helpdesk',
    name: 'helpdesk-elenco',
    component: () => import('@/views/helpdesk/HelpdeskElencoView.vue'),
    meta: { titolo: 'Messaggi', breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Messaggi' }] },
  },
  {
    path: 'helpdesk/nuovo',
    name: 'helpdesk-nuovo',
    component: () => import('@/views/helpdesk/HelpdeskNuovoView.vue'),
    meta: {
      titolo: 'Scrivi un messaggio',
      breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Messaggi', to: '/helpdesk' }, { label: 'Scrivi un messaggio' }],
    },
  },
  {
    path: 'helpdesk/:id(\\d+)',
    name: 'helpdesk-dettaglio',
    component: () => import('@/views/helpdesk/HelpdeskDettaglioView.vue'),
    props: (to) => ({ id: Number(to.params.id) }),
    meta: {
      titolo: 'Messaggio',
      breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Messaggi', to: '/helpdesk' }, { label: 'Messaggio' }],
    },
  },
]
