# Installazione di Plancia sul server

Guida per chi amministra il server. Alla prima installazione seguila dall'inizio alla fine. I
capitoli su aggiornamento, backup e ripristino servono anche dopo.

Regole del server:
[`INTEGRAZIONE.md` del frontend](https://raw.githubusercontent.com/AGESCI-Campania/agesci-campania-web-frontend/main/docs/INTEGRAZIONE.md)
e
[`INTEGRAZIONE-SSO.md` di Sestante](https://raw.githubusercontent.com/AGESCI-Campania/sestante/main/docs/INTEGRAZIONE-SSO.md).

## In breve

| | |
|---|---|
| Indirizzo | `https://plancia.agescicampania.net` |
| Repo sul server | `/opt/plancia`, utente `agesci` (gruppo `docker`, senza sudo) |
| Ingresso | servizio `nginx` (solo HTTP) sulla rete `agesci-proxy`, alias `plancia-nginx:80`; nessuna porta pubblicata |
| Servizi | `nginx` (SPA e proxy), `web` (Django e gunicorn), `worker`, `beat`, `db` (PostgreSQL 18), `redis`; facoltativi `mailpit` e `flower` |
| Variabili | `/opt/plancia/.env` (da `.env.template`, `chmod 600`, mai nel repo) |
| Avvio al boot | unit `plancia.service`, dopo `agesci-campania-web-frontend.service` |
| Backup | ogni notte alle 02:30 (`plancia-backup.timer`) in `backups/` |
| Versione | sempre una release (tag `vX.Y.Z`) |

Ogni servizio ha un `healthcheck` e `restart: unless-stopped`.

!!! warning "Con quale utente"
    Gli script si eseguono come utente `agesci`, dalla cartella `/opt/plancia`. **Mai** con `sudo`
    e mai da root: git si fermerebbe con «dubious ownership». Serve `sudo` solo per i comandi delle
    unit systemd che gli script stampano.

## Prerequisiti

- Server Ubuntu 26.04 con Docker e Docker Compose v2.
- `git`, `openssl`, `gzip`, `tar`. Per l'aggiornamento dal web anche `python3` e `flock`.
- [`agesci-campania-web-frontend`](https://github.com/AGESCI-Campania/agesci-campania-web-frontend)
  già installato: esiste la rete `agesci-proxy` (`docker network inspect agesci-proxy`).
- Utente `agesci` nel gruppo `docker`, senza sudo. Un utente amministratore con sudo.
- Record DNS di `plancia.agescicampania.net` verso il server.
- Accesso amministrativo a Sestante (`https://auth.agescicampania.net`).

## Installazione

Come **amministratore**, crea la cartella:

```bash
sudo install -d -o agesci -g agesci /opt/plancia
```

Come **`agesci`**, scarica il codice, passa all'ultima release e installa:

```bash
sudo -iu agesci
git clone https://github.com/AGESCI-Campania/plancia.git /opt/plancia
cd /opt/plancia
git checkout "$(git tag -l 'v[0-9]*' --sort=-v:refname | head -1)"
scripts/installa.sh
```

Per non rispondere alla domanda sull'email dell'amministratore:
`PLANCIA_ADMIN_EMAIL=<email> scripts/installa.sh`.

Lo script:

1. controlla i comandi richiesti e la rete `agesci-proxy`;
2. se `.env` non esiste, lo crea da `.env.template` e genera `DJANGO_SECRET_KEY` e
   `POSTGRES_PASSWORD` (un `.env` esistente non viene modificato);
3. avvisa se il repo non è su una release;
4. costruisce le immagini, avvia i servizi e aspetta che siano `healthy` (le migrazioni del
   database le applica il container `web` all'avvio);
5. imposta il dominio del *Site* di Django dal primo valore di `ALLOWED_HOSTS`;
6. crea il primo amministratore, se non ce n'è uno. La password compare **una sola volta**:
   annotala subito;
7. installa le unit systemd;
8. stampa i passi manuali e le variabili ancora vuote.

Lo script si può rilanciare: non rigenera segreti né amministratori.

### Unit systemd

`agesci` non ha sudo. In questo caso lo script stampa i comandi che un amministratore deve
eseguire. Sono tre:

| Unit | Cosa fa |
|---|---|
| `plancia.service` | avvia i servizi al boot, dopo il reverse proxy |
| `plancia-backup.timer` | backup ogni notte alle 02:30 |
| `plancia-aggiorna.path` | esegue gli aggiornamenti richiesti dal web |

Usa i comandi **stampati dallo script**. Poi verifica:

```bash
systemctl status plancia plancia-backup.timer plancia-aggiorna.path
```

## Passi manuali

### Caddy (repo del frontend)

Nel repo `agesci-campania-web-frontend` aggiungi `caddy/sites/plancia.caddy`:

```caddy
# Plancia — Guidoncini Verdi (Branca E/G)
# Repo: https://github.com/AGESCI-Campania/plancia
plancia.agescicampania.net {
	import comune
	reverse_proxy plancia-nginx:80
}
```

Fai commit e push. Poi sul server lancia
`/opt/agesci-campania-web-frontend/scripts/aggiorna.sh`.

### Provider in Sestante

1. Il provider di Plancia è un blueprint del repo `sestante`
   (`blueprints/provider-plancia.yaml`).
2. La callback è `https://plancia.agescicampania.net/accounts/oidc/sestante/login/callback/`.
   La Launch URL è `https://plancia.agescicampania.net/accesso/sso`.
3. Copia client ID e secret da
   <https://auth.agescicampania.net/if/admin/#/core/providers> → **Plancia AGESCI Campania** →
   modifica.
4. Scrivili in `.env` come `SOCIAL_SESTANTE_CLIENT_ID` e `SOCIAL_SESTANTE_CLIENT_SECRET`, poi
   `docker compose up -d`.

Dettagli: [SSO Sestante](guide/sso_sestante.md).

### OAuth di Google Drive, Gmail e social login

Le credenziali si scrivono in `.env`. Gli indirizzi da registrare presso i provider sono:

| Uso | Variabili | URI di reindirizzamento |
|---|---|---|
| Google Drive | `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI` | `https://plancia.agescicampania.net/drive/oauth/callback/` |
| Gmail SMTP | stesso client di Drive, `GOOGLE_GMAIL_SMTP_REDIRECT_URI` | `https://plancia.agescicampania.net/impostazioni/gmail-smtp/oauth/callback/` |
| Google, Microsoft, Apple (facoltativi) | `SOCIAL_GOOGLE_*`, `SOCIAL_MICROSOFT_*`, `SOCIAL_APPLE_*` | `https://plancia.agescicampania.net/accounts/<google\|microsoft\|apple>/login/callback/` |

Poi `docker compose up -d`. Drive e Gmail si collegano dall'interfaccia di Plancia. Guide:
[Google Drive](guide/google_drive_oauth.md), [social login](guide/social_auth.md).

### Email e notifiche di errore

- Provider e credenziali si configurano in **Impostazioni**. Le variabili `EMAIL_*` di `.env`
  sono la riserva per la prima configurazione. Vedi [Configurazione email](guide/email_provider.md).
- `ADMIN_EMAILS`: indirizzi che ricevono gli errori, separati da virgola.

Dopo ogni modifica a `.env` lancia `docker compose up -d`. `restart` non rilegge le variabili.

### Primo accesso

Apri `https://plancia.agescicampania.net`, entra con l'amministratore e configura la verifica in
due passaggi. Poi completa le **Impostazioni** (email, Drive).

## Aggiornamento

### Da terminale

```bash
sudo -iu agesci
cd /opt/plancia && scripts/aggiorna.sh            # ultima release
cd /opt/plancia && scripts/aggiorna.sh v3.4.2     # una release precisa
```

Lo script:

1. si ferma se ci sono modifiche locali;
2. mostra le novità di `CHANGELOG.md`;
3. si ferma se la release richiede variabili nuove in `.env`;
4. mette Plancia in manutenzione e salva il database in
   `backups/plancia-db-AAAAMMGG-HHMMSS-pre-X.Y.Z.sql.gz` (tiene gli ultimi 10);
5. costruisce le immagini, tenendo quelle in uso come «precedenti»;
6. riavvia e aspetta che i servizi siano `healthy`.

### Dal web

Gli Admin aggiornano da **Impostazioni → Aggiornamenti**. Parte lo stesso `aggiorna.sh`.

- Django scrive solo `aggiornamenti/richiesta.json`. Il container non ha accesso a Docker.
- La unit `plancia-aggiorna.path` avvia `scripts/esegui-aggiornamento.sh` come `agesci`.
- I log sono in `aggiornamenti/log/`.
- Se un aggiornamento si interrompe e resta `aggiornamenti/in-corso.json`, controlla il log e
  rimuovi il file a mano.

Dettagli: [API degli aggiornamenti](api/aggiornamenti.md).

### Ritorno automatico

Se la versione nuova non risponde, lo script torna da solo alla precedente, senza ricostruire le
immagini.

Se però il database è già stato migrato, lo script **non** riavvia la versione precedente. Resta
in manutenzione e indica il backup da ripristinare.

### Aggiornamento non riuscito con il database cambiato

`aggiorna.sh` ha già rimesso il codice e le immagini della versione precedente. Ha fermato `web`,
`worker`, `beat` (e `flower`) e ha lasciato acceso `nginx`. Non riavviare i servizi prima di aver
ripristinato il backup indicato nel messaggio:

```bash
sudo -iu agesci
cd /opt/plancia
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
gunzip -c backups/<file indicato> | docker compose exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose up -d --wait
docker compose exec -T web uv run python manage.py manutenzione disattiva
```

Il backup è stato fatto con la manutenzione già attiva: l'ultimo comando serve sempre. Poi
segnala il problema, con il log dell'aggiornamento.

### Ruoli comunicati a Timone (facoltativo)

La variabile `TIMONE_RUOLI_TOKEN` va aggiunta a `.env` anche vuota: vuota, l'indirizzo resta spento.
Per attivarlo:

1. genera il token con `openssl rand -hex 32` e scrivilo in `.env`;
2. lancia `docker compose up -d`;
3. consegna il token a chi configura Timone, su un canale riservato;
4. se hai modificato l'informativa da Impostazioni, controlla che parli di Timone.

Dettagli e prova: [Ruoli comunicati a Timone](guide/ruoli_timone.md).

### Dalla 3.1.x alla 3.2.0

!!! warning "La 3.2.0 modifica il database"
    Per tornare alla 3.1.x non basta `scripts/aggiorna.sh v3.1.1`: bisogna ripristinare il dump
    `backups/plancia-db-…-pre-3.2.0.sql.gz` (vedi
    [Aggiornamento non riuscito con il database cambiato](#aggiornamento-non-riuscito-con-il-database-cambiato)).
    Le modifiche fatte dopo l'aggiornamento si perdono.

Non ci sono variabili nuove. `CORS_ALLOWED_ORIGINS`, se c'è in `.env`, si può togliere.

### Alla 3.4.2: volume nuovo per Redis

La 3.4.2 passa a Redis 8.12 con un volume nuovo (`plancia_redis_8_12`), vuoto al primo avvio: contiene
solo la cache e le attività in coda. Un PDF o un'email in coda proprio in quel momento vanno richiesti
di nuovo. Il volume vecchio resta, perché serve se si torna alla versione precedente. Quando la
3.4.2 funziona si può togliere:

```bash
docker volume rm plancia_plancia_redis
```

### Dalla 3.0.x alla 3.1.0

!!! warning "La 3.1.0 modifica il database"
    La 3.1.0 contiene una migrazione. Se la nuova versione non parte, per tornare alla precedente
    bisogna ripristinare il database (vedi
    [Aggiornamento non riuscito con il database cambiato](#aggiornamento-non-riuscito-con-il-database-cambiato)).

    Vale anche se la 3.1.0 era partita: `scripts/aggiorna.sh v3.0.8` da solo non basta, perché la
    3.0.x non funziona con il database nuovo. Serve il dump `backups/plancia-db-…-pre-3.1.0.sql.gz`,
    e le modifiche fatte dopo l'aggiornamento si perdono.

Il primo aggiornamento lo esegue l'`aggiorna.sh` vecchio, che non installa il timer nuovo del
backup. Dopo l'aggiornamento un amministratore lancia **una volta**:

```bash
sudo bash -c 'cd /opt/plancia && source scripts/_comune.sh && installa_timer_systemd plancia-backup backup\ di\ Plancia \*-\*-\*\ 02:30 scripts/backup.sh plancia.service'
```

Lo script vecchio non controlla `beat`: verifica con `docker compose ps` che sia `healthy` (serve
circa un minuto).

Se il vecchio `aggiorna.sh` stampa un comando con `installa_backup_systemd`, ignoralo: quella
funzione non esiste più. Finché non lanci il comando qui sopra, il backup notturno continua a
funzionare con le unit vecchie.

## Backup

Ogni notte alle 02:30, con un ritardo casuale fino a 5 minuti, `scripts/backup.sh` crea
`backups/plancia-AAAAMMGG-HHMMSS.tar.gz`. A mano: `scripts/backup.sh`.

| Contenuto | Cos'è |
|---|---|
| `database.sql` | dump del database |
| `env` | copia di `.env` |
| `versione` | versione di Plancia che ha fatto il backup |
| `media.tar` | file caricati non ancora su Drive, immagini e foto profilo |

L'archivio contiene segreti: conservalo con cura.

| Variabile in `.env` | A cosa serve | Se manca |
|---|---|---|
| `BACKUP_DIR` | cartella degli archivi (relativa al repo o assoluta) | `backups` |
| `BACKUP_GIORNI` | giorni di conservazione | `14` |

Gli archivi fino alla 3.0.x si chiamano `plancia-AAAAMMGG-HHMMSS-X.Y.Z.tar.gz`. Si cancellano da
soli alla scadenza. Chi copia la cartella altrove non deve copiare i file che iniziano con `.`
(sono archivi a metà).

## Ripristino

Su un **server nuovo**, scarica il codice come in [Installazione](#installazione). Prima di
lanciare `scripts/installa.sh`, copia il file `env` dell'archivio in `.env` (`chmod 600`): così il
database nasce con la stessa `POSTGRES_PASSWORD`.

Come `agesci`, da `/opt/plancia`. Se `psql` segnala un errore, fermati: il database è incompleto.

```bash
mkdir -m 700 /tmp/ripristino && tar -xzf <archivio> -C /tmp/ripristino
cat /tmp/ripristino/versione    # serve la stessa versione di Plancia o una successiva; negli archivi fino alla 3.0.x la versione è nel nome del file
docker compose stop web worker beat
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$POSTGRES_DB"' < /tmp/ripristino/database.sql
docker compose up -d --wait web
docker compose exec -T web tar -C /app -xf - < /tmp/ripristino/media.tar
docker compose up -d && rm -rf /tmp/ripristino
```

## Manutenzione e diagnostica

```bash
cd /opt/plancia
docker compose ps                         # stato e salute dei servizi
docker compose logs --tail 100 web worker # gunicorn e celery
tail -f logs/plancia.log                  # log di Django
systemctl status plancia plancia-backup.timer plancia-aggiorna.path
docker compose exec web uv run python manage.py manutenzione attiva
docker compose exec web uv run python manage.py manutenzione disattiva
docker compose stop                       # ferma tutto; al boot la unit lo riavvia
```
