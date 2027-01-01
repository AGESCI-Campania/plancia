# Guida — Segreteria

La Segreteria gestisce le edizioni, gli utenti e le nomine, gli inviti, gli import delle
anagrafiche, i cambi di referente e i messaggi di assistenza, e consulta le **Statistiche**. Le
stesse funzioni di gestione sono disponibili agli Incaricati EG (tranne **Impersona utente**) e
agli Admin; la pubblicazione degli esiti spetta a Incaricati EG e Admin, le **Impostazioni** della
piattaforma solo agli Admin.

> La Segreteria deve usare la **verifica in due passaggi**: al primo accesso Plancia porta alla
> pagina *Password e sicurezza* per configurarla (salvo accesso con SSO AGESCI Campania).

Nel menu laterale trovi **Home**, **Diari** e **Messaggi**; aprendo la sezione **Gestione**,
**Edizioni**, **Utenti**, **Inviti**, **Importa dati** e **Statistiche** (descritte nella
[guida dell'Incaricato EG](incaricato.md#statistiche); il pulsante **Controlla e pubblica gli
esiti**, in fondo alla pagina, compare solo a Incaricati EG e Admin).

---

## Home

In alto leggi quanti giorni mancano alla prossima scadenza, con il collegamento **Gestisci
edizione**. **Da fare** ha un pulsante per ogni cosa in attesa:

| Riga | Pulsante |
|---|---|
| Diari da valutare | **Inizia a valutare** |
| Inviti da mandare | **Vai agli inviti** |
| Righe importate da sistemare | **Vai agli import** |

La Segreteria può decidere l'esito di un diario inviato e assegnarlo alla Pattuglia GV, come
spiegato nella [guida dell'Incaricato EG](incaricato.md#la-pagina-di-valutazione). Confermare le
proposte, cambiare un esito già deciso e pubblicare spettano a Incaricati EG e Admin.

In **Tutti i diari** i pulsanti **In mano ai reparti**, **In valutazione** e **Valutati** filtrano
per fase; puoi cercare in **Cerca squadriglia o capo**, aprire **Altri filtri** e tornare a vedere
tutto con **Togli i filtri**. Se non c'è un'edizione aperta o in valutazione la Home propone
**Elenco edizioni** e **Nuova edizione**.

![Home della Segreteria con le cose da fare, le tre fasi e l'elenco dei diari](screenshots/segreteria_home.png)

---

## Edizioni

**Edizioni** elenca le edizioni (bozza, aperta, in valutazione, chiusa) con scadenze e date
dell'evento; ogni scheda ha **Apri** e **Modifica**. **Nuova edizione** crea un'edizione.

![Elenco edizioni](screenshots/edizioni.png)

Nel modulo dell'edizione: **Anno**, **Stato**, **1ª scadenza (evento)**, **2ª scadenza
(assemblea)**, **Inizio evento**, **Fine evento**, **Comune** (con suggerimenti) e **Località**;
poi **Salva edizione**.

### Dettaglio dell'edizione

![Dettaglio edizione](screenshots/edizione_dettaglio.png)

La barra in alto contiene:

- **Modifica**;
- **Esiti Excel**: il file con gli esiti di tutti i diari dell'edizione;
- **Esporta diari** → *Excel (xlsx)*, *Calc (ods)* o *CSV*: un foglio unico con il contenuto di
  tutti i moduli. Con molti diari il file viene preparato in background e arriva per email;
- **Pubblica esiti**, solo per Incaricati EG e Admin (vedi la
  [guida dell'Incaricato EG](incaricato.md#pubblicare-gli-esiti));
- il pulsante del prossimo stato: **Apri edizione** (da bozza: Capi Squadriglia e Capi Reparto
  possono compilare), **Avvia valutazione**, **Chiudi edizione** (non si può annullare).

Sotto ci sono i dati dell'edizione (numero di diari, scadenze, evento), i pulsanti **In mano ai
reparti**, **In valutazione** e **Valutati** per filtrare, l'elenco dei **Diari** con ricerca e
**Altri filtri**, le **Dilazioni** e il riquadro **Google Drive**.

### Dilazioni

Nel riquadro **Dilazioni** premi **Concedi dilazione**, scegli il **Diario** (solo quelli non
ancora inviati), la **Nuova scadenza** e la **Motivazione**, poi **Concedi**. La dilazione si può
concedere anche dal diario (**Concedi dilazione** nel riquadro Azioni).

![Dilazioni](screenshots/edizione_dilazioni.png)

### Google Drive dell'edizione

Gli allegati e i PDF di ogni edizione possono finire in due cartelle Google Drive: **Cartella
Allegati** e **Cartella Output**. Il riquadro **Google Drive** permette di **Connettere un account
Google Drive**, scegliere le cartelle con **Sfoglia** e impostare il **Formato nome cartella
diario** (con anteprima). Al salvataggio di tutti e tre i valori la configurazione viene
**bloccata** e non si può più cambiare. I dettagli sono nella
[guida dell'Amministratore](admin.md#google-drive).

![Google Drive dell'edizione](screenshots/edizione_drive.png)

---

## Utenti e nomine

**Utenti** elenca gli account. Cerca per nome, cognome o email, scegli un **Ruolo** e, per tornare
a vedere tutti, **Togli i filtri**. Premi il nome o **Apri scheda**. Chi non può più entrare ha la
scritta *Disattivato*; chi non ha un indirizzo ha *Nessuna email*.

![Elenco utenti con ricerca, filtro per ruolo e pulsante Apri scheda](screenshots/utenti.png)

### Nuovo utente

**Nuovo utente** offre due tipi:

- **Utente di staff** (Admin, Segreteria, Incaricato EG): non serve un codice socio. Inserisci
  *Nome*, *Cognome*, *Email* e *Ruolo*, poi **Crea utente e invia l'email**: la persona riceve il
  link per impostare la password. Se l'email non arriva può usare *Password dimenticata*.
- **Da Socio importato**: scegli un capo tra i soci importati e il ruolo, poi **Crea account**;
  l'invito si manda poi dalla pagina **Inviti**.

![Nuovo utente di staff](screenshots/utente_nuovo.png)

La Segreteria può nominare Incaricati EG, Pattuglia GV, Capi Reparto e Capi Squadriglia; Admin e
Segreteria li nomina solo un Admin.

### La scheda di un utente

La scheda mostra i **Dati** (email, codice socio, categoria, gruppo, zona, ruoli attivi), lo
**Storico nomine** (con **Revoca**: la nomina resta nello storico) e gli **Ultimi accessi**.
In **Assegna ruolo** scegli *Ruolo*, se serve *Edizione* (solo per Capo Reparto e Capo
Squadriglia) e *Scadenza*, poi **Conferma nomina**. **Torna agli utenti** riporta all'elenco.

Un ruolo revocato o scaduto smette di valere subito, anche per chi è già dentro Plancia. Chi non ha
altri ruoli può ancora entrare, ma vede solo il profilo e i messaggi alla Segreteria. Con una nuova
nomina ritrova tutto.

Per chi non è collegato a un socio AGESCI (lo staff creato a mano o entrato con l'SSO) Admin e
Segreteria trovano **Modifica nome**, con Nome e Cognome. La Segreteria non può modificare il nome
di chi ha il ruolo Admin.

![Scheda di un utente con dati, assegnazione del ruolo e storico nomine](screenshots/utente_dettaglio.png)

### Impersonare un utente

**Impersona utente** (in alto nella scheda) fa vedere Plancia come la vede quella persona, utile
per l'assistenza. In cima a ogni pagina compare la fascia *"Stai operando come …"* con **Torna al
tuo account**. La Segreteria non può impersonare chi ha il ruolo Admin; ogni impersonazione viene
registrata. Mentre impersoni un Capo Squadriglia non puoi cambiargli l'email dal suo profilo.

---

## Inviti

**Inviti** (sezione Gestione) apre **Gestione inviti** per l'edizione attiva, con due riquadri,
**Capi Reparto** e **Capi Squadriglia**: *Totale*, *Da invitare*, *Invitati*, *Attivati*, la scelta
**Come inviare le email** (di solito va bene *Predefinito*) e il pulsante di invio.

![Gestione inviti](screenshots/inviti_gestione.png)

### Sequenza consigliata

1. Importa i capi e le squadriglie iscritte e sistema le righe da abbinare.
2. **Invia inviti ai Capi Reparto**: ogni Capo Reparto riceve il proprio link di attivazione.
3. **Invia inviti ai Capi Squadriglia**: ogni Capo Reparto riceve un'**email riepilogativa** con i
   link dei propri Capi Squadriglia, da consegnare ai ragazzi; chi ha un'email nel file degli
   iscritti ne riceve una anche direttamente.
4. Il Capo Squadriglia attiva l'account confermando **codice socio AGESCI** ed **email**.

### Dettaglio per squadriglia

Più in basso, per ogni squadriglia vedi Capo Squadriglia, Capo Reparto e i due inviti. Puoi cercare
per nome, filtrare per **Zona** e **Gruppo** e usare **Togli i filtri**.

Ogni invito è *Non inviato*, *Inviato*, *Attivato* o scaduto, con una frase che dice che cosa è
successo (per esempio se l'email è arrivata o è tornata indietro).

- **Reinvia al Capo Squadriglia** / **Reinvia al Capo Reparto**: manda un link nuovo; quello
  vecchio non funziona più.
- **Invia gli inviti mancanti**: scegli i destinatari e premi **Invia**.

Se il Capo Reparto è da abbinare a un socio, la riga lo dice: controlla il risultato dell'import.

---

## Importa dati

**Importa dati** ti guida in quattro passi, uno alla volta. Sotto c'è lo **Storico import**.

![Importa dati: il primo passo e lo storico](screenshots/import.png)

1. **Scegli che cosa importare**, poi **Avanti**:

    | Scelta | File | Che cosa fa |
    |---|---|---|
    | Capi (Co.Ca.) | `.csv` da BuonaStrada | Aggiunge o aggiorna i capi. Va fatto prima delle squadriglie |
    | Squadriglie iscritte | `.csv` da BuonaCaccia | Crea squadriglie, Capi Squadriglia e diari, e abbina il Capo Reparto |
    | Ragazzi *(facoltativo)* | `.csv` da BuonaStrada | Completa i dati dei Capi Squadriglia tramite il codice socio |
    | Risposte EG (Jotform) | `.xlsx` da Jotform | Crea i diari dalle risposte del modulo |

2. **Controlla il file**: Plancia elenca le colonne (o i fogli) che il file deve avere. Non c'è un
   modello da scaricare: usa il file così come esce dal programma. Poi **Il file è pronto,
   avanti**.

    ![Secondo passo: le colonne da controllare nel file delle squadriglie iscritte](screenshots/import_controlla.png)

3. **Carica il file**: scegli l'**Edizione** se richiesta (obbligatoria per le squadriglie
   iscritte) e il file, poi **Importa il file**.
4. **Controlla il risultato**: dopo qualche istante l'import compare nello storico. Se non lo vedi
   premi **Aggiorna**, poi **Apri**. Per le **Risposte EG** il risultato arriva invece per email
   agli amministratori. **Importa un altro file** ricomincia.

> I file veri contengono dati di minorenni: non vanno condivisi né conservati fuori dalla
> piattaforma.

### Il risultato di un import

**Apri** mostra quante righe c'erano nel file, quante sono state importate, quante no e quante
sono da abbinare.

- **Righe da abbinare al Capo Reparto**: Plancia non ha capito chi è il Capo Reparto. Intanto crea
  un **Capo Reparto provvisorio** (codice socio temporaneo `tmpNNNNN`), così il diario ha un
  referente. Se hai importato i capi dopo, premi **Riprova ad abbinare**. Per le righe che restano
  cerca il capo in **Scegli il Capo Reparto** e premi **Abbina**. Se il provvisorio aveva già
  attivato l'account, l'account passa al socio vero senza perdere dati.
- **Righe non importate**: il motivo è nella colonna **Errore**. **Scarica queste righe (CSV)**,
  correggile nel file e importalo di nuovo.

![Risultato di un import con una riga da abbinare e una non importata](screenshots/import_dettaglio.png)

---

## Cambio dei referenti

### Capo Squadriglia o Capo Reparto di un diario

Dal diario, nel riquadro Azioni, **Cambia Capo Squadriglia** o **Cambia Capo Reparto**: cerca la
nuova persona (almeno 2 caratteri) e premi **Conferma cambio**. Lo staff può farlo finché il
diario non è stato inviato (stati *Non iniziato*, *In compilazione*, *Relazione finale*).

### Capo Reparto di tutto il reparto

Quando un Capo Reparto viene sostituito su tutte le squadriglie, dal diario premi **Cambia il Capo
Reparto di tutto il reparto**. La pagina elenca i **Diari coinvolti** (solo quelli non ancora
inviati); scegli il **Nuovo Capo Reparto** e premi **Conferma cambio per tutti i diari**.

![Cambia Capo Reparto del reparto](screenshots/cambia_crp_reparto.png)

I diari già inviati non vengono toccati: per quelli serve un intervento dell'Admin.

---

## Riapertura e storico di un diario

Un diario *Non approvato* o con *Maggiori informazioni richieste* si può riaprire con **Riapri per
integrazioni** (riquadro Azioni), se è stato valutato sulla 1ª scadenza e la 2ª non è ancora
passata. Il diario torna *In compilazione*; il Capo Reparto rilegge esito e note
fino al nuovo invio, che **annulla la pubblicazione**. I dettagli sono nella
[guida dell'Incaricato EG](incaricato.md#riapertura-per-integrazioni).

In fondo alla pagina di un diario, **Storico del diario** mostra ogni passaggio di stato e ogni
decisione sull'esito, con data e autore. Lo vedono solo Admin, Segreteria e Incaricati EG.

---

## Messaggi

**Messaggi** raccoglie tutte le richieste di assistenza; puoi filtrarle per **Stato**. **Scrivi un
messaggio** ne apre una nuova.

![Messaggi di assistenza](screenshots/helpdesk.png)

Aprendo un messaggio trovi chi l'ha scritto, l'argomento, il diario collegato e le risposte.
Scrivi in **La tua risposta** e premi **Rispondi**. **Prendi in carico** lo assegna a te,
**Chiudi la conversazione** lo chiude.

![Un messaggio con la risposta](screenshots/helpdesk_ticket.png)
