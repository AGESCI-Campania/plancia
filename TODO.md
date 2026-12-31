# TODO — Plancia

## Errori preesistenti / Bug noti

- [ ] **Import dal pannello admin** (`apps/siteconfig/admin.py`, `lancia_import_view`): accoda
  `task_lancia_import` senza il file, quindi il task risponde sempre "File non trovato" mentre
  l'admin mostra "Import accodato". L'import dalla SPA funziona. Togliere la vista o passarle il file.
- [ ] **Impersonazione e password**: chi impersona un utente senza password può impostargliene una
  (`/_allauth/…/account/password/change` non chiede riconferma). Proposta: vietare durante
  l'impersonazione le modifiche su `/_allauth/…/account/`. Approvata per la 3.2.0.
- [ ] **`scripts/aggiorna.sh`**: se fallisce il `git checkout` del tag (o la lettura delle migrazioni
  subito dopo il backup) lo script si chiude con la manutenzione ancora attiva.

## Entro la 3.2.0 (deroga a termine alle linee guida, § 6.3 e § 8)

- [ ] **Storico delle transizioni** dei diari: chi, quando, da quale stato a quale (oggi non si registra).
- [ ] **`Valutazione.modifica`** (`apps/evaluations/models.py`): riporta il diario in valutazione
  scrivendo `diario.stato` direttamente; deve passare da una transizione della FSM.
- [ ] **`import_risposte_eg`**: riporta in blocco a "Non iniziato" i diari assenti dal file con
  `.update(stato=…)`; deve passare da una transizione registrata.
- [ ] **Admin Django** (`ValutazioneAdmin`): esito e stato della valutazione si modificano a mano,
  senza passare da `actions.py`; renderli in sola lettura.
