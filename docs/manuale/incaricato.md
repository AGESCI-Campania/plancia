# Guida — Incaricato EG

L'Incaricato EG guida la valutazione: decide l'esito o coinvolge la Pattuglia GV, può cambiare
qualunque esito fino alla pubblicazione e pubblica gli esiti ufficiali. Ha anche accesso alla
gestione (edizioni, utenti, inviti, import: vedi la [guida della Segreteria](segreteria.md),
tranne **Impersona utente**, riservato a Segreteria e Admin) e alle **Statistiche**.

> L'Incaricato EG deve usare la **verifica in due passaggi**: al primo accesso Plancia porta alla
> pagina *Password e sicurezza* per configurarla (salvo accesso con SSO AGESCI Campania).

---

## Flussi di valutazione

Per ogni diario puoi scegliere il flusso più adatto, senza configurazioni preventive:

**Flusso diretto**

```
Diario inviato → Esito dell'Incaricato → Pubblicazione
```

**Flusso con la Pattuglia GV**

```
Diario inviato → Assegnazione (il diario passa In valutazione)
              → Proposta della Pattuglia GV (In revisione)
              → Decisione dell'Incaricato → Pubblicazione
```

---

## La Home

In alto leggi quanti giorni mancano alla prossima scadenza, con il collegamento **Gestisci
edizione**. **Da fare** ha un pulsante per ogni cosa in attesa:

| Riga | Pulsante |
|---|---|
| Proposte da confermare | **Leggi e conferma** |
| Diari da valutare | **Inizia a valutare** |
| Esiti da pubblicare | **Controlla e pubblica** |
| Inviti da mandare | **Vai agli inviti** |
| Righe importate da sistemare | **Vai agli import** |

In **Tutti i diari** i pulsanti **In mano ai reparti**, **In valutazione** e **Valutati** filtrano
per fase; puoi cercare in **Cerca squadriglia o capo**, aprire **Altri filtri** e tornare a vedere
tutto con **Togli i filtri**. Accanto a ogni diario: **Valuta**, **Cambia esito** o **Apri**.

![Home dell'Incaricato EG con le cose da fare, le tre fasi e l'elenco dei diari](screenshots/incaricato_home.png)

La voce **Diari** apre l'elenco completo di tutte le squadriglie, con più colonne e filtri.

![Elenco Diari di bordo di tutte le squadriglie](screenshots/incaricato_diari.png)

---

## La pagina di valutazione

Si apre da **Da fare**, dal pulsante **Valuta** dell'elenco o da **Apri la valutazione** nella
pagina del diario. A sinistra c'è il diario da leggere, con le foto e la relazione finale; a
destra il pannello **Valutazione** (sul telefono sta sotto: **Vai alla valutazione**). Deciso un
esito, Plancia passa al diario successivo da leggere; finiti i diari, torna alla Home.

### Decidere l'esito

In **Qual è l'esito?** scegli *Approvata*, *Non approvata* o *Maggiori informazioni richieste*,
aggiungi le **Note** se vuoi e premi **Conferma l'esito**. Funziona anche con il diario ancora
*Inviato*: la valutazione si avvia da sola.

![Diario dei Castori con accanto la scelta dell'esito](screenshots/incaricato_valuta.png)

### Assegnare il diario alla Pattuglia GV

Nel pannello apri **Pattuglia GV**, cerca il membro per nome, cognome o gruppo, sceglilo e premi
**Assegna**. Si possono assegnare più membri; ognuno troverà il diario tra i propri *Diari
assegnati*. Un diario ancora *Inviato* passa **In valutazione** alla prima assegnazione.

### Rispondere a una proposta

Quando la Pattuglia GV propone un esito, il diario va **In revisione**. Nel pannello leggi **La
Pattuglia GV propone** con le note, e la domanda **Sei d'accordo?** con la proposta già scelta
(*come proposto*):

- **Conferma l'esito** con la scelta proposta: la proposta diventa l'esito;
- scegli un altro esito e premi **Conferma l'esito**: vale la tua decisione;
- **Rimanda alla Pattuglia GV**: la proposta viene scartata e il diario torna *In valutazione*.

![Diario dei Lupi con la proposta della Pattuglia GV e la domanda Sei d'accordo](screenshots/incaricato_revisione.png)

### Cambiare un esito

Finché l'esito non è pubblicato, riapri la valutazione: in **Cambia l'esito** scegli e premi
**Salva il nuovo esito**. In **Chi ha deciso e quando** vedi chi ha valutato e confermato.

---

## Pubblicare gli esiti

I Capi Reparto vedono l'esito solo dopo la pubblicazione; fino ad allora il diario per loro, e per
il Capo Squadriglia, è *In valutazione*.

- **Un diario solo**: nella pagina di valutazione, **Pubblica questo esito**.
- **Più diari**: dalla Home **Controlla e pubblica**, o dalla pagina dell'edizione **Pubblica
  esiti**. La pagina **Pubblica gli esiti** elenca squadriglia, Capo Reparto ed esito. Con
  **Quali esiti** scegli, se serve, una sola scadenza; **Cambia esito** riapre la valutazione.
  Quando l'elenco è giusto premi **Pubblica … esiti** e conferma.

Si pubblica solo quello che vedi: un esito cambiato o aggiunto nel frattempo resta fuori e Plancia
te lo dice. Le proposte ancora in revisione non compaiono.

![Pagina Pubblica gli esiti con l'elenco da controllare e il pulsante Pubblica 1 esito](screenshots/incaricato_pubblica.png)

Alla stessa pagina porta anche **Controlla e pubblica gli esiti**, in fondo alle Statistiche.

> Dopo la pubblicazione l'esito non si può più modificare.

---

## Riapertura per integrazioni

Un diario *Non approvato* o con *Maggiori informazioni richieste* si può riaprire con **Riapri per
integrazioni** (riquadro Azioni del diario), purché sia stato valutato sulla **1ª scadenza** e la
2ª non sia ancora passata. Il diario torna *In compilazione* e il Capo Squadriglia può modificarlo
di nuovo. Se l'esito era già pubblicato, il Capo Reparto continua a leggere esito e note
mentre la squadriglia integra; al nuovo invio la pubblicazione **si annulla** e il nuovo esito resta
riservato finché non lo pubblichi.

![Diario dei Cervi con il pulsante Riapri per integrazioni](screenshots/incaricato_riapri.png)

---

## Dilazioni

Dal diario (**Concedi dilazione**) o dalla pagina dell'edizione (riquadro **Dilazioni**) puoi
concedere a una squadriglia una **Nuova scadenza** con la **Motivazione**, finché il diario non è
stato inviato agli Incaricati. Il diario mostra *Dilazione concessa*.

---

## Storico del diario

In fondo alla pagina di un diario, **Storico del diario** mostra ogni passaggio di stato e ogni
decisione sull'esito, con data e autore (e, se qualcuno stava impersonando un utente, chi operava
davvero). Lo vedono solo Admin, Segreteria e Incaricati EG. Parte dalla versione 3.2.0: per i
passaggi precedenti non ci sono dati.

---

## Statistiche

La voce **Statistiche** (sezione *Gestione*) mostra, per l'edizione scelta, gli indicatori
principali (diari totali, approvati, non approvati, pubblicati, inviati, in compilazione), gli
**Esiti per zona**, gli esiti pubblicati sul totale, la tabella **Per zona** e, in fondo, i numeri
dei messaggi di assistenza collegati ai diari, per argomento e per stato. Ogni grafico ha i dati
anche in tabella (*Dati del grafico in tabella*).

![Statistiche dell'edizione con indicatori, grafici e tabella per zona](screenshots/statistiche.png)
