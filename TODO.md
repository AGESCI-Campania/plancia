# TODO — Plancia

## Errori preesistenti / Bug noti

Nessuno al momento.

## Dopo la 3.2.0

- [ ] Unire gli schemi doppi dell'API dei diari: `DiarioListSchema`/`DiarioListaSchema` e
  `DiarioDetailSchema`/`DiarioDettaglioSchema`.
- [ ] Raccogliere le difficoltà d'uso nelle prime settimane (richieste di aiuto, diari fermi alla
  stessa domanda): le prove con persone si fanno «in itinere» (deciso dall'utente il 31/12/2026).
  Controllo con un iPhone vero e con un lettore di schermo appena possibile.
- [ ] Pagina di un'importazione inesistente (`/import/<id>`): il messaggio d'errore non ha un titolo
  principale (`h1`), utile a chi usa un lettore di schermo.
- [ ] `npm audit` segnala pacchetti usati solo per sviluppo e build (`cross-spawn`, `glob`,
  `minimatch`, `js-yaml`), senza correzione disponibile al 31/12/2026: ricontrollare.
- [ ] Registrare quando un ruolo viene revocato e chi lo revoca: oggi la nomina conserva solo
  `attiva=False`. Due campi nuovi su `Nomina` (data e autore della revoca) e una migrazione; i punti
  da cambiare sono due, `services.revoca_nomina` e la revoca al login con Sestante in
  `adapters.py` (autore vuoto: la decide Sestante). Le revoche precedenti restano senza data.
