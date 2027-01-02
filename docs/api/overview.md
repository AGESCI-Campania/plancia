# API REST Plancia — Panoramica

Base URL: `/api/v1/`  
Schema interattivo (Swagger UI): `/api/v1/docs`  
Schema OpenAPI JSON: `/api/v1/openapi.json`

---

## Autenticazione

L'API si usa con il cookie di sessione Django, come fa la SPA. Esegui il login dalla pagina
`/accesso` o direttamente con `/_allauth/browser/v1/auth/login` (allauth headless): il browser
invia poi il cookie da solo. Le richieste non GET richiedono l'header `X-CSRFToken` (cookie
`csrftoken`).

```
POST /_allauth/browser/v1/auth/login
Content-Type: application/json
X-CSRFToken: <csrftoken>

{"email": "utente@esempio.it", "password": "..."}
```

Con il codice socio si invia `username` al posto di `email`.

### MFA

Se l'utente ha MFA attivo, il login risponde con `401` e `meta.is_authenticated: false`.
Completa il secondo fattore:

```
POST /_allauth/browser/v1/auth/2fa/authenticate
Content-Type: application/json
X-CSRFToken: <csrftoken>

{"code": "123456"}
```

---

## Ruoli e visibilità

| Ruolo | Cosa può vedere/fare tramite API |
|---|---|
| `csq` (Capo Squadriglia) | Solo il proprio diario (moduli 1–5); valutazione solo se pubblicata |
| `crp` (Capo Reparto) | I diari del proprio reparto; relazione finale |
| `pgv` (Pattuglia GV) | Solo i diari assegnati; può proporre valutazione |
| `incaricato_eg` | Tutti i diari; tutte le azioni di valutazione |
| `segreteria` | Tutti i diari; tutte le azioni (eccetto conferma proposta PGV) |
| `admin` | Accesso completo |

La relazione finale (modulo 6) **non è mai visibile** al Capo Squadriglia.  
La valutazione **non è visibile** al Capo Squadriglia finché non pubblicata.

---

## Paginazione

Gli endpoint di lista paginati (es. `GET /diari`, i log delle Impostazioni, lo storico degli
aggiornamenti) usano `LimitOffsetPagination` di django-ninja e restituiscono:

```json
{
  "items": [...],
  "count": 42
}
```

Parametri `limit` (default 100) e `offset` (default 0), es. `GET /api/v1/diari?limit=50&offset=50`.
Le altre liste restituiscono un array semplice.

---

## Rate limiting

Le chiamate a `/api/v1/` sono soggette a rate limiting basato su Redis (fixed window).  
Il client è identificato dalla sessione (cookie, solo se la sessione esiste) e altrimenti dall'IP reale dietro Caddy + nginx (penultimo `X-Forwarded-For`, come per axes): più utenti dietro lo stesso NAT non si bloccano a vicenda.

I limiti si configurano nell'admin Django (**Impostazioni** → sezione *API — rate limiting*; nella SPA non c'è una scheda dedicata):

| Parametro | Default |
|---|---|
| Max richieste al minuto | 60 |
| Max richieste all'ora | 1000 |

Quando il limite viene superato la risposta è `429 Too Many Requests` con header `Retry-After`:

```
HTTP/1.1 429 Too Many Requests
Retry-After: 23
Content-Type: application/json

{"detail": "Troppe richieste. Riprova tra 23 secondi.", "retry_after": 23}
```

Il rate limiting si disabilita globalmente dalla stessa sezione (`api_ratelimit_abilitato = false`).

---

## Gestione errori

| HTTP | Significato | Struttura risposta |
|---|---|---|
| `400` | Dati non validi nei `PUT` dei moduli e della relazione finale | `{"error": "validation", "errors": {campo: [msg]}}` |
| `401` | Non autenticato | `{"detail": "..."}` |
| `403` | Permesso negato | `{"detail": "..."}` |
| `403` | MFA da configurare (vedi sotto) | `{"detail": "...", "mfa_da_configurare": true}` |
| `404` | Risorsa non trovata | `{"detail": "..."}` |
| `409` | Conflitto versione (optimistic lock) | `{"error": "conflict", "server_version": N}` |
| `422` | Dati non validi (validazione dei servizi) | `{"detail": "Dati non validi.", "errori": {campo: [msg]}}` |
| `422` | Stato non valido per l'azione | `{"detail": "..."}` |
| `429` | Rate limit superato | `{"detail": "...", "retry_after": N}` |
| `503` | Manutenzione | `{"detail": "<messaggio di manutenzione>", "maintenance": true}` |

Nei router basta sollevare le eccezioni: `PermessoNegato`/`PermissionDenied` → 403,
`StatoNonValido`/`AzioneNonConsentita` → 422, `ObjectDoesNotExist` → 404, `ValidationError` → 422
con `errori` per campo (`apps/api/errors.py`).

### MFA obbligatoria

La verifica in due passaggi è obbligatoria per tutti i ruoli attivi tranne il Capo Squadriglia (e per
i superuser). Chi ha un ruolo che la richiede e non l'ha ancora
configurata riceve
`403` con `"mfa_da_configurare": true` su tutto `/api/v1/`, tranne `/api/v1/me…` (serve alla SPA
per mostrare la configurazione in Profilo → Sicurezza). Regola unica: `adapters.mfa_da_configurare`.

### Manutenzione

Con la manutenzione attiva, `/api/v1/` risponde `503` a tutti tranne gli Admin (ruolo attivo
Admin o superuser). Restano raggiungibili `GET /api/v1/sito` (dice alla SPA che c'è manutenzione
e con quale messaggio), `/api/v1/aggiornamenti` e il login headless `/_allauth/`: chi non è Admin
può entrare ma riceve comunque `503`. Chi ha il permesso tecnico (D-11) legge anche `GET /api/v1/me`.

### Optimistic locking (moduli write)

I moduli 1–5 hanno un campo `version`. Per aggiornare un modulo:

1. `GET /api/v1/diari/{id}` → leggi `anagrafica.version` (o `presentazione.version`, ecc.)
2. `PUT /api/v1/diari/{id}/anagrafica` con body `{"version": N, "data": {...}}`
3. Se nel frattempo qualcun altro ha salvato → `409 Conflict` con `server_version`
4. Ricarica, mostra conflitto all'utente, riprova

Anche la relazione finale (`PUT /api/v1/diari/{id}/relazione-finale`) ha `version`: è facoltativa,
ma se la invii il server risponde `409` in caso di conflitto.

---

## Versioning

L'API è versionata nel path (`/api/v1/`). Breaking changes richiedono una nuova versione major.
La versione corrente è `1.0.0` (campo `info.version` nello schema OpenAPI).
