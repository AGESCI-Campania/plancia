# TODO — Plancia

## Errori preesistenti / Bug noti

Trovati lavorando alla 3.2.0 e riprodotti con un test; correzione da confermare:

- [ ] **Riapertura di un diario pubblicato**: `Diario.riapri` lascia `pubblicato_at`. Dopo il nuovo
  invio il Capo Reparto vede subito il nuovo esito, prima della pubblicazione, e l'Incaricato non può
  più modificarlo. Proposta: azzerare `pubblicato_at` alla riapertura.
- [ ] **Proposta della Pattuglia GV su un diario riaperto dopo «Maggiori informazioni»**: il vecchio
  esito resta sulla valutazione e il diario torna a «Maggiori informazioni» invece di «In revisione»
  (`Valutazione._sync_diario_stato`). Proposta: azzerare esito e proposta alla riapertura (lo
  storico li conserva).

## Entro la 3.2.0 (deroga a termine alle linee guida, § 6.3 e § 8)

- [x] Storico di transizioni e valutazioni, stati cambiati solo dalla FSM, `ValutazioneAdmin` in sola
  lettura (`apps/diaries/storico.py`). Manca la vista nella pagina del diario. Alla release: togliere
  la deroga da `CLAUDE.md`.

## Altro deciso per la 3.2.0

- [ ] **Codice per l'app mobile** (non si fa più): togliere l'accesso con token (`X-Session-Token`,
  client *app* di allauth headless), il CORS (`django-cors-headers`) e il controllo di versione
  (`AppVersionMiddleware`, `app_versione_minima`/`app_versione_deprecata`), con test e documentazione.
  La migrazione va insieme a quella dello storico.

## Interfaccia per la 3.2.0 (bozze ragazzi e adulti approvate dall'utente il 31/12/2026)

- [ ] **Tema 3.0.0a9** (contrasto dei testi) e correzioni di accessibilità per tutti i ruoli: nome del
  logo, errori collegati ai campi (`CampoForm`), focus al cambio pagina, «Salta al contenuto»,
  pulsanti di almeno 44 px, niente testi sotto i 13 px. Caratteri serviti da Plancia, non da Google.
- [ ] **Percorso del Capo Squadriglia**: Home con un solo «Continua» e i giorni che mancano; diario in
  cinque passi; domande al posto delle etichette, istruzioni sempre visibili e spunti; Avanti e
  Indietro; menu in basso (Home, Diario, Foto, Aiuto); didascalia facoltativa delle foto; «Testo più
  grande e spaziato».
- [ ] **Regola di «Completo»** (decisa): un passo è completo quando tutte le domande non facoltative
  hanno una risposta. Facoltativi: foto, video, posti d'azione, specialità e brevetti; per i rinnovi
  anche 2ª impresa e missione. L'invio al Capo Reparto richiede tutti i passi obbligatori completi,
  controllato **anche dal backend**; se manca qualcosa si mostra l'elenco che porta alla domanda.
- [ ] **Pagine degli adulti**, con la stessa cura (tutti i ruoli):
  - Home che apre con «Da fare», diversa per ruolo, un solo pulsante per riga; poi l'elenco;
  - valutazione nella stessa pagina del diario, con passaggio al prossimo da valutare;
  - elenco diari: tre fasi al posto di nove riquadri, ricerca visibile, altri filtri richiusi,
    pulsanti con testo, schede sul telefono;
  - relazione finale con domande e istruzioni sempre visibili;
  - pubblicazione con l'elenco esatto degli esiti (resta la scelta per scadenza);
  - Segreteria e Admin: stessa Home dell'Incaricato, più inviti da mandare e anomalie degli import;
  - utenti: «Nessuna email» al posto di `@noemail.internal`, `AnonymousUser` nascosto;
  - import a passi guidati; impostazioni: accessibilità e testi più chiari.
- [ ] Relazione finale: nella bozza l'invio richiede tutte le risposte (per i rinnovi 2ª impresa e
  missione solo se svolte). Regola da confermare.
- [ ] Prima della release: prova con 3-5 Capi Squadriglia, un Capo Reparto, un membro della Pattuglia
  GV e un Incaricato, e con un lettore di schermo.
