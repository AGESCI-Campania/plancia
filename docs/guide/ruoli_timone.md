# Ruoli comunicati a Timone

Plancia comunica a Timone, in sola lettura, i ruoli che gli adulti hanno qui. Il contratto è
[`INTEGRAZIONE-RUOLI.md`](https://raw.githubusercontent.com/AGESCI-Campania/agesci-campania-linee-guida/main/docs/INTEGRAZIONE-RUOLI.md)
delle linee guida; le scelte di Plancia sono la decisione D-09 della specifica.

## Cosa esce

| Voce | Regola in Plancia |
|---|---|
| Ruoli | Admin, Segreteria, Incaricato EG, Pattuglia GV, Capo Reparto: tutte le nomine valide oggi |
| `origine` | `sestante` per le nomine arrivate dal login SSO, altrimenti `locale` |
| `TECNICO` | chi ha il gruppo `tecnici` di Sestante (D-11), con origine `sestante`; anche senza altri ruoli |
| ruoli da Sestante | solo se Plancia ha letto i gruppi della persona negli ultimi 30 giorni (D-12) |
| `ambito` | per il Capo Reparto gruppo ed edizione, se presenti; altrimenti `null` |
| `dal` | giorno di registrazione della nomina; `null` per i ruoli da Sestante |
| `al` | scadenza della nomina, compresa; `null` se non c'è |

È `non_trovata`, prima di ogni altro esito, chi:

- è registrato come ragazzo, o ha avuto solo nomine da Capo Squadriglia, anche revocate;
- non è riconoscibile come adulto: nessun socio capo e nessuna nomina diversa da Capo Squadriglia,
  neanche passata, né il permesso tecnico di Sestante;
- è un superutente o un account di servizio.

## Attivazione

In `.env`, poi `docker compose up -d`:

```bash
TIMONE_RUOLI_TOKEN=   # openssl rand -hex 32
```

Vuoto, o più corto di 32 caratteri, l'indirizzo risponde 404. Per sostituire il token si cambia il
valore e lo si consegna a chi configura Timone: quello vecchio smette subito di valere.

## Prova

Con un'email inventata la risposta attesa è `non_trovata`. Il token si legge dalla tastiera, così non
resta nella cronologia:

```bash
read -rs TOKEN
curl -sS https://plancia.agescicampania.net/api/integrazioni/v1/ruoli \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"persone": [{"uid": "prova", "email": "nessuno@example.org"}]}'
```

| Errore | Quando |
|---|---|
| 401 | token assente o errato |
| 404 | token non configurato |
| 422 | richiesta errata o più di 100 persone |
| 429 | più di 60 richieste al minuto, o 30 con token errato dallo stesso indirizzo |
| 503 | manutenzione |

Nei log resta solo quante persone sono state chieste.

## Codice

`apps/api/integrazioni.py` (token, limiti, errori) e `apps/accounts/ruoli_timone.py` (riconoscimento,
esclusioni, ruoli). Test: `apps/api/tests/test_ruoli_timone.py`.
