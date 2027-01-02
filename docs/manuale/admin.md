# Guida — Amministratore

L'Admin ha accesso completo: oltre a tutte le funzioni di gestione (vedi la
[guida della Segreteria](segreteria.md) e quella dell'[Incaricato EG](incaricato.md)) configura la
piattaforma, l'accesso, Google Drive e la posta, segue i PDF e aggiorna il server dal web.

> La **verifica in due passaggi** è obbligatoria per l'Admin e per tutti i ruoli tranne il Capo
> Squadriglia (salvo accesso con SSO AGESCI Campania, dove la chiede l'SSO).

---

## Il menu Sistema

Oltre a *Gestione* (Edizioni, Utenti, Inviti, Importa dati, Statistiche), l'Admin trova nel menu
la sezione **Sistema** (le sezioni si aprono toccando il titolo):

| Voce | Cosa contiene |
|---|---|
| **Impostazioni** | Le impostazioni della piattaforma, divise in schede |
| **PDF dei diari** | I PDF già pronti: prepararli tutti insieme o eliminarli |
| **Registro PDF ed Excel** | Che cosa è stato generato, con gli errori |
| **Aggiornamenti** | Versione del server e aggiornamento dal web |
| **Pannello admin** | L'amministrazione Django (`/admin/`), per interventi di basso livello |
| **Attività in background** | I lavori che Plancia fa dietro le quinte (PDF, email in blocco, export, controllo aggiornamenti): in corso, riusciti, falliti. È il pannello Flower di Celery, in inglese. Compare solo se il servizio è attivo (sotto) |
| **Mailpit** | Le email intercettate in modalità di prova. Compare solo se il servizio è attivo |

La Home è come quella dell'[Incaricato EG](incaricato.md#la-home), con tutte le cose da fare.

![Home dell'Admin](screenshots/admin_home.png)

Attività in background e Mailpit sono servizi facoltativi: si attivano sul server con
`COMPOSE_PROFILES=flower,mailpit` (uno o tutti e due) nel file `.env`, poi `docker compose up -d`.
Senza, voci e pulsanti non compaiono.

Pannello admin, Attività in background e Mailpit si aprono in una nuova scheda con la stessa sessione di Plancia
(senza sessione portano alla pagina di accesso). Usa il Pannello admin solo per emergenze non
gestibili dall'app.

---

## Impostazioni

La pagina **Impostazioni della piattaforma** ha sei schede; ogni riquadro ha il proprio pulsante
di salvataggio. Sotto ogni campo una riga spiega che effetto ha.

### Identità e footer

- **Identità**: **Titolo** e **Sottotitolo** della piattaforma, poi **Salva identità**.
- **Footer**: **Testo del footer**, con l'editor (*Visuale*, *HTML*, *Anteprima*) e i campi
  `{{ titolo }}`, `{{ sottotitolo }}`, `{{ versione }}`, `{{ commit }}`, poi **Salva testo del
  footer**.
- **Link del footer** (fino a 4): **Aggiungi link**, poi **Tipo**, **Testo del link** e
  **Indirizzo**; **Sposta su**, **Sposta giù**, **Elimina**.

Il link al manuale e quelli alle pagine legali compaiono da soli.

![Identità e footer](screenshots/impostazioni_generale.png)

### Posta elettronica

- **Modalità di invio**: *Invio reale*, *Simulato (solo log su file)*, *Simulato + invio reale*,
  *Mailpit*. Con *Simulato* non parte niente.
- **Nome mittente** e **Indirizzo mittente**.
- **Email normali: come spedirle** (password, verifica, avvisi singoli) e **Inviti in blocco: come
  spedirli**: SMTP o provider.
- **Server SMTP**: host, porta, **Usa TLS**, utente e password; in alternativa **Gmail OAuth2**
  (**Collega Gmail** / **Scollega**, vedi sotto). Se il server di posta rifiuta il nome con cui
  Plancia si presenta (EHLO), il nome del server va nella variabile `EMAIL_EHLO` del `.env`.
- **Provider di posta** (Brevo, Mailgun…): provider, API key, webhook secret e l'indirizzo
  (webhook) da scrivere nel provider per sapere se le email arrivano.

Premi **Salva posta elettronica**. Poi, in **Prova l'invio**, **Prova SMTP** e **Prova il
provider** mandano un'email al tuo indirizzo, che parte davvero anche in modalità simulata.

![Posta elettronica](screenshots/impostazioni_email.png)

Guida completa: **[Configurazione email](../guide/email_provider.md)**.

**Gmail OAuth2 SMTP.** Per usare Gmail senza password: nel client OAuth di Google Cloud (lo stesso
di Drive) aggiungi come URI di reindirizzamento
`https://plancia.agescicampania.net/impostazioni/gmail-smtp/oauth/callback/` (la pagina mostra
l'indirizzo esatto), poi premi **Collega Gmail** e autorizza l'account da cui inviare. Il token si
rinnova da solo.

### Sicurezza

- **Verifica in due passaggi (MFA)**: obbligatoria per tutti i ruoli tranne il Capo Squadriglia. Non
  si può disattivare.
- **Protezione dai tentativi di accesso**: *Tentativi prima del blocco*, *Minuti di blocco
  automatico* (0 = blocco fino allo sblocco a mano), *Scadenza dei tentativi*, poi **Salva
  sicurezza**.
- **Indirizzi IP bloccati**: elenco con **Sblocca** e **Sblocca tutti**.

![Sicurezza](screenshots/impostazioni_sicurezza.png)

**Telefono perso.** Chi perde il telefono e i codici di recupero non riesce più a entrare con la
password. Verifica prima l'identità della persona, poi apri **Pannello admin** → *Authenticators* ed
elimina le voci di quell'utente: al prossimo accesso configurerà di nuovo la verifica. Chi entra con
SSO AGESCI Campania la recupera dall'SSO.

### Sistema

- **Allegati**: *Lato maggiore delle immagini (px)*; le foto più grandi vengono rimpicciolite
  quando si caricano; nel PDF sono comunque ridotte a 480 px. Poi **Salva allegati**.
- **Stato e diagnostica**: **Modalità manutenzione** con il messaggio da mostrare (solo gli Admin
  possono usare Plancia: chi ha il ruolo Admin attivo, anche da SSO, e i superuser; l'accesso
  resta aperto a tutti, ma gli altri non possono lavorare), **Debug toolbar**, **Log
  diagnostico**, poi **Salva stato e diagnostica**. Qui sotto compaiono i collegamenti ad Attività
  in background e Mailpit, se attivi.
- **Strumenti**: collegamenti a PDF dei diari, Registro dei PDF ed Excel, Google Drive,
  Aggiornamenti del server e Importa dati.

![Sistema](screenshots/impostazioni_sistema.png)

### Template email

L'elenco delle email automatiche (inviti, password, avvisi…) con i **Campi** tra doppie graffe,
che si riempiono quando l'email parte. Finché non cambi un testo parte quello predefinito. Per un
testo predefinito: **Importa da file** parte da quello di partenza, **Crea nuovo** apre l'editor
vuoto. Per un testo già salvato: **Modifica** (*Oggetto email*, *Attivo*, *Corpo HTML*, **Salva
template**). Nell'editor trovi anche **Crea nuovo da attuale**, che lo copia su un'altra email, ed
**Elimina (ripristina predefinito)**.

![Template email](screenshots/impostazioni_template_email.png)

### Pagine legali

**Privacy Policy** e **Condizioni del Servizio**, pubblicate su `/pagine/<nome>` e linkate in
fondo a ogni pagina; le può leggere chiunque. Finché non le modifichi si legge il testo predefinito. **Visualizza**, **Carica predefinito** (sostituisce
il testo attuale con quello di partenza: **personalizzalo**) e **Modifica** (*Titolo*,
*Contenuto*, **Salva**).

![Pagine legali](screenshots/impostazioni_pagine.png)

---

## Accesso con SSO AGESCI Campania (Sestante)

Il pulsante **Accedi con SSO AGESCI Campania** usa l'account regionale di
`https://auth.agescicampania.net`. Compare solo quando nel file `.env` del server sono valorizzati
`SOCIAL_SESTANTE_CLIENT_ID` e `SOCIAL_SESTANTE_CLIENT_SECRET` (si trovano in
<https://auth.agescicampania.net/if/admin/#/core/providers> → **Plancia AGESCI Campania** →
modifica; dopo averli inseriti: `docker compose up -d`). Guida tecnica:
[SSO Sestante](../guide/sso_sestante.md).

Al login con SSO:

- l'account Plancia con la stessa email viene **collegato**; se non esiste viene **creato** senza
  ruoli locali;
- i gruppi dell'SSO `admin-multipiattaforma` e `segreteria` danno i ruoli **Admin** e
  **Segreteria** in Plancia, aggiornati a ogni accesso (tolti nell'SSO → revocati qui). I ruoli
  assegnati in Plancia non vengono mai toccati;
- la **verifica in due passaggi** la chiede l'SSO: Plancia non la richiede a chi è entrato con SSO,
  ma continua a richiederla a chi entra con email e password;
- account SSO senza email, o email usata da più account Plancia: l'accesso viene rifiutato con un
  messaggio nella pagina di accesso. In caso di doppioni unifica gli account prima di riprovare.

Il login con email e password resta disponibile accanto all'SSO.

---

I ruoli assegnati in Sestante (Admin, Segreteria, Tecnico) si usano solo entrando da lì, e Plancia li
riconferma ogni 4 ore. Quando serve compare in alto «Per usare il ruolo … entra con Sestante»: premi **Entra
con Sestante** e torni a Plancia, di solito senza ridare la password. Se entri con la password usi solo i ruoli
assegnati in Plancia. Anche l'amministrazione, la posta di prova e le attività in background, se serve, mostrano
**Entra con Sestante** e poi riportano alla pagina.

Dopo 30 giorni senza un accesso con Sestante il ruolo è **sospeso**: nella scheda dell'utente la nomina appare
«Sospesa» e la persona non riceve più le email di gestione. Torna tutto al suo primo accesso con Sestante.

Tieni sempre almeno un Admin nominato in Plancia, che possa entrare anche quando Sestante non risponde.

## Accesso con Google, Microsoft e Apple

Per i pulsanti *Accedi con Google / Microsoft / Apple* segui la guida
**[Autenticazione social](../guide/social_auth.md)**. In sintesi:

1. crea le credenziali OAuth presso il provider con redirect URI
   `https://plancia.agescicampania.net/accounts/<google|microsoft|apple>/login/callback/`;
2. imposta le variabili nel `.env` del server (`SOCIAL_GOOGLE_CLIENT_ID`,
   `SOCIAL_GOOGLE_CLIENT_SECRET`, …);
3. applica con `docker compose up -d`. I pulsanti compaiono solo per i provider configurati.

> I provider social **non creano nuovi utenti**: l'email deve corrispondere a un account già
> esistente e il provider deve confermarla (Microsoft non lo fa). Solo l'SSO AGESCI Campania crea gli account mancanti.

---

## Google Drive

Plancia può archiviare foto e PDF dei diari su **Google Drive**. Serve un client OAuth separato
da quello del login con Google (gli scope sono diversi):

| Scopo | Variabili | Scope |
|---|---|---|
| Login con Google | `SOCIAL_GOOGLE_CLIENT_ID/SECRET` | `email`, `profile`, `openid` |
| Google Drive | `GOOGLE_OAUTH_CLIENT_ID/SECRET`, `GOOGLE_OAUTH_REDIRECT_URI` | `drive` |

### 1. Credenziali

In [Google Cloud Console](https://console.cloud.google.com): abilita la **Google Drive API**, crea
un **ID client OAuth 2.0** di tipo *Applicazione web* con URI di reindirizzamento
`https://plancia.agescicampania.net/drive/oauth/callback/` (in sviluppo
`http://localhost:8000/drive/oauth/callback/`) e metti ID e secret nel `.env`:

```bash
GOOGLE_OAUTH_CLIENT_ID=xxxxx.apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=GOCSPX-xxxxx
GOOGLE_OAUTH_REDIRECT_URI=https://plancia.agescicampania.net/drive/oauth/callback/
```

Guida completa: **[Google Drive OAuth](../guide/google_drive_oauth.md)**.

### 2. Collegare l'account

Da **Impostazioni → Sistema → Google Drive** (pagina *Google Drive*) premi **Collega un account
Google Drive** e autorizza l'account Google che contiene le cartelle. La pagina elenca gli
**Account collegati** (*Attivo* o *Autorizzazione scaduta*: in quel caso ripeti il collegamento
con lo stesso account). Conviene un account dedicato (es. `archivio@…`) per non esporre file
personali.

![Google Drive](screenshots/impostazioni_drive.png)

### 3. Cartelle dell'edizione

Nella pagina dell'edizione, riquadro **Google Drive**:

1. **Connetti account Google Drive** (o **Cambia account Drive**);
2. **Cartella Allegati** e **Cartella Output**: incolla l'ID o premi **Sfoglia** per sceglierla;
3. **Formato nome cartella diario**, con l'anteprima. Variabili: `{id_univoco}` (obbligatoria,
   5 cifre), `{edizione}`, `{nome_gruppo}`, `{nome_zona}`, `{nome_reparto}`, `{nome_squadriglia}`,
   `{specialita}`. Predefinito:
   `{id_univoco}_{edizione}_{nome_gruppo}_{nome_reparto}_{nome_squadriglia}_{specialita}`;
4. **Salva e blocca configurazione**.

> **Configurazione irreversibile**: con le due cartelle e il formato salvati la configurazione si
> blocca. Le sottocartelle di ogni diario vengono create al primo caricamento di una foto o di un
> PDF; cambiando il nome della squadriglia nell'anagrafica vengono rinominate.

---

## PDF dei diari

### I PDF pronti

**PDF dei diari** elenca, per ogni edizione, i PDF già pronti (squadriglia, nome del file,
dimensione, data): **Elimina** il singolo PDF, **Apri su Drive**, **Elimina tutti** per
un'edizione o **Elimina tutti i PDF pronti**.

In **Genera tutti i PDF di un'edizione** scegli l'**Edizione** e premi **Prepara tutti i PDF**.
Plancia prepara il PDF di tutti i diari inviati, lo salva su Drive e ti manda un'email ogni 10
diari. Una barra mostra l'avanzamento e **Interrompi** ferma il lavoro dopo il diario in corso.
Finché non finisce, per quell'edizione non si possono creare PDF uno alla volta.

![PDF dei diari](screenshots/cache_pdf.png)

### Registro dei PDF ed Excel

**Registro PDF ed Excel** mostra che cosa è stato generato: data, tipo, stato, diario o edizione,
utente e messaggio. **Aggiorna** ricarica l'elenco. Per gli errori, **Dettagli dell'errore** mostra
il testo tecnico, da mandare a chi gestisce il server se l'errore si ripete. Gli errori arrivano
anche per email a chi ha chiesto il file e agli Admin.

![Registro dei PDF ed Excel](screenshots/log_export.png)

---

## Aggiornare il server dal web

**Aggiornamenti** mostra la **Versione installata**, l'**Ultima versione uscita** su GitHub (con
le novità) e l'**Ultimo controllo**; **Controlla ora** ripete il controllo.

![Aggiornamenti del server](screenshots/aggiornamenti.png)

Quando c'è una versione nuova:

1. premi **Aggiorna a vX.Y.Z** e conferma: Plancia andrà in manutenzione per qualche minuto
   (backup, costruzione e riavvio); ti viene chiesto di confermare la tua identità;
2. la pagina segue l'avanzamento (fasi, percentuale e registro tecnico), anche durante
   il riavvio del server, quando Plancia per qualche istante non risponde;
3. a fine aggiornamento l'app si ricarica da sola, appena il server serve di nuovo le pagine. Se qualcosa va storto il server torna alla
   versione precedente; l'Admin riceve comunque un'email con l'esito e il log completo resta sul
   server in `aggiornamenti/log/`.

Se sei Admin o **Tecnico** tramite Sestante, l'identità si conferma lì: Plancia ti porta a Sestante, che
ti chiede di nuovo le credenziali, e poi ti riporta su questa pagina, dove premi ancora **Aggiorna**.

Il ruolo **Tecnico** si assegna solo in Sestante (gruppo `tecnici`) e apre soltanto questa pagina: chi ha
solo quello trova nel menu Aggiornamenti, Messaggi e Profilo, non vede diari, persone né impostazioni e
nello storico non legge gli indirizzi email degli altri. Tolto il gruppo, il permesso sparisce al suo
accesso successivo.

Finché il server non ha preso in carico la richiesta, **Annulla la richiesta** la ritira. Lo
**Storico degli aggiornamenti** elenca le richieste fatte dal web con esito e log.

Dopo l'aggiornamento del server l'app si aggiorna da sola, su ogni dispositivo, la prima volta che si
riapre; chi la sta usando vede la finestra **Aggiornamento disponibile** (vedi la
[panoramica](index.md#aggiornamenti-dellapp)).

---

## Archiviazione di un'edizione

Al termine dell'edizione, dal server:

```bash
# Genera i PDF di tutti i diari e l'Excel degli esiti e li carica su Drive
docker compose exec web uv run python manage.py archivia_edizione --edizione 1 --genera

# (Dopo la verifica) elimina le foto e segna l'edizione come archiviata
docker compose exec web uv run python manage.py archivia_edizione --edizione 1 --purga --conferma
```

`--purga` elimina fisicamente le foto (dati di minori) mantenendo i link esterni come testo; PDF
ed Excel restano su Drive.

---

## Backup

Ogni notte alle 02:30 il server esegue `scripts/backup.sh` (timer `plancia-backup.timer`): un
archivio con dump del database, file `.env`, versione di Plancia e file caricati, nella
cartella `backups/`, conservato 14 giorni (`BACKUP_DIR` e `BACKUP_GIORNI` in `.env`). Ogni
aggiornamento salva anche un dump del database. Stato: `systemctl status plancia-backup.timer`. Ripristino: [guida di installazione](../installazione.md#ripristino).

---

## Per gli sviluppatori: rigenerare gli screenshot del manuale

Gli screenshot di questo manuale (`docs/manuale/screenshots/`) si rigenerano con Playwright
contro uno stack locale, su dati **sintetici**:

```bash
# 1. dati dimostrativi (idempotente; --ricrea riporta i diari allo stato iniziale)
uv run python manage.py popola_demo --password 'Demo-Plancia-2027' --disattiva-rate-limit --ricrea
# 2. Django in sviluppo (DEBUG: codice di verifica 000000) e la SPA
uv run python manage.py runserver
cd frontend && npm run dev
# 3. gli screenshot (tutti, o solo alcuni gruppi: comune csq crp pgv incaricato segreteria admin)
PLANCIA_DEMO_PASSWORD='Demo-Plancia-2027' npm run manuale:schermate
PLANCIA_DEMO_PASSWORD='Demo-Plancia-2027' npm run manuale:schermate -- csq crp
```

Lo script è `frontend/scripts/schermate-manuale.ts` (eseguito direttamente da Node); usa
`PLANCIA_MANUALE_URL` se la SPA non è su `http://localhost:5173`. Se Playwright non trova il suo
Chromium, la variabile facoltativa `PLANCIA_CHROMIUM` indica il percorso di un Chromium già
installato. Su macOS la generazione dei PDF
richiede le librerie di WeasyPrint (es. `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` per
Django). Il PDF del manuale si genera con `make manual`; alla pubblicazione di una release il
workflow `release-manual.yml` allega i PDF alla release.
