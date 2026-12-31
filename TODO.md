# TODO — Plancia

## Errori preesistenti / Bug noti

Trovati lavorando alla 3.2.0 e riprodotti con un test; correzione da confermare:

- [ ] **Riapertura di un diario pubblicato**: `Diario.riapri` lascia `pubblicato_at`. Dopo il nuovo
  invio il Capo Reparto vede subito il nuovo esito, prima della pubblicazione, e l'Incaricato non può
  più modificarlo. Proposta: azzerare `pubblicato_at` alla riapertura.
- [ ] **Ricerca in Utenti**: chi non ha un Socio (utenti di staff) non si trova per nome, solo per
  email (`accounts.services.utenti_filtrati`). Proposta: cercare anche in `first_name`/`last_name`.
- [ ] **Proposta della Pattuglia GV su un diario riaperto dopo «Maggiori informazioni»**: il vecchio
  esito resta sulla valutazione e il diario torna a «Maggiori informazioni» invece di «In revisione»
  (`Valutazione._sync_diario_stato`). Proposta: azzerare esito e proposta alla riapertura (lo
  storico li conserva).

## Entro la 3.2.0 (deroga a termine alle linee guida, § 6.3 e § 8)

- [x] Storico di transizioni e valutazioni, stati cambiati solo dalla FSM, `ValutazioneAdmin` in sola
  lettura (`apps/diaries/storico.py`), vista nella pagina del diario. Alla release: togliere la deroga
  da `CLAUDE.md`.

## Interfaccia per la 3.2.0 (bozze ragazzi e adulti approvate dall'utente il 31/12/2026)

- [x] Tema 3.0.0a9 e accessibilità di base, percorso del Capo Squadriglia, regola di «Completo»,
  Home, valutazione e pubblicazione per gli adulti.
- [ ] Tabelle, utenti, inviti, import a passi, impostazioni; poi manuale e revisione indipendente.
- [ ] Prima della release: prova con 3-5 Capi Squadriglia, un Capo Reparto, un membro della Pattuglia
  GV e un Incaricato, e con un lettore di schermo.
