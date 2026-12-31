# TODO — Plancia

## Errori preesistenti / Bug noti

Nessuno al momento.

## Dopo la 3.2.0

- [ ] Unire gli schemi doppi dell'API dei diari: `DiarioListSchema`/`DiarioListaSchema` e
  `DiarioDetailSchema`/`DiarioDettaglioSchema`.

## Entro la 3.2.0 (deroga a termine alle linee guida, § 6.3 e § 8)

- [x] Storico di transizioni e valutazioni, stati cambiati solo dalla FSM, `ValutazioneAdmin` in sola
  lettura (`apps/diaries/storico.py`), vista nella pagina del diario. Alla release: togliere la deroga
  da `CLAUDE.md`.

## Interfaccia per la 3.2.0 (bozze ragazzi e adulti approvate dall'utente il 31/12/2026)

- [x] Tema 3.0.0a9 e accessibilità di base, percorso del Capo Squadriglia, regola di «Completo»,
  Home, valutazione e pubblicazione per gli adulti.
- [x] Tabelle, utenti, inviti, import a passi, impostazioni.
- [ ] Manuale di Segreteria e Admin; revisione indipendente.
- [ ] Prima della release: prova con 3-5 Capi Squadriglia, un Capo Reparto, un membro della Pattuglia
  GV e un Incaricato, e con un lettore di schermo.
