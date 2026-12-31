# TODO — Plancia

## Errori preesistenti / Bug noti

- [ ] **Import dal pannello admin** (`apps/siteconfig/admin.py`, `lancia_import_view`): accoda
  `task_lancia_import` senza il file, quindi il task risponde sempre "File non trovato" mentre
  l'admin mostra "Import accodato". L'import dalla SPA funziona. Deciso per la 3.2.0: togliere
  la vista e il pulsante.
- [ ] **Impersonazione e password**: chi impersona un utente senza password può impostargliene una
  (`/_allauth/…/account/password/change` non chiede riconferma). Proposta: vietare durante
  l'impersonazione le modifiche su `/_allauth/…/account/`. Approvata per la 3.2.0.
- [ ] **`scripts/aggiorna.sh`**: se fallisce il `git checkout` del tag (o la lettura delle migrazioni
  subito dopo il backup) lo script si chiude con la manutenzione ancora attiva. Deciso per la
  3.2.0: toglierla e tornare alla versione precedente.

## Entro la 3.2.0 (deroga a termine alle linee guida, § 6.3 e § 8)

- [ ] **Storico delle transizioni** dei diari e delle valutazioni (oggi non si registra). Deciso:
  - si salvano diario, azione, stato ed esito prima e dopo, autore, operatore che impersona, data;
    anche proposta, rigetto e pubblicazione;
  - **mai** testi dei moduli, foto, PDF o singoli salvataggi (misurati circa 190 byte a riga);
    unico testo libero la nota della valutazione, solo quando un esito è deciso o cambiato;
  - si vede nella pagina del diario, in sola lettura: solo Admin, Segreteria e Incaricati EG;
  - si conserva quanto il diario (eliminato con lui).
- [ ] **`Valutazione.modifica`** (`apps/evaluations/models.py`): riporta il diario in valutazione
  scrivendo `diario.stato` direttamente; deve passare da una transizione della FSM.
- [ ] **`import_risposte_eg`**: riporta in blocco a "Non iniziato" i diari assenti dal file con
  `.update(stato=…)`; deve passare da una transizione registrata.
- [ ] **Admin Django** (`ValutazioneAdmin`): esito e stato della valutazione si modificano a mano,
  senza passare da `actions.py`; renderli in sola lettura.

## Altro deciso per la 3.2.0

- [ ] **Codice per l'app mobile** (non si fa più): togliere l'accesso con token (`X-Session-Token`,
  client *app* di allauth headless), il CORS (`django-cors-headers`) e il controllo di versione
  (`AppVersionMiddleware`, `app_versione_minima`/`app_versione_deprecata`), con test e documentazione.
  La migrazione va insieme a quella dello storico.
