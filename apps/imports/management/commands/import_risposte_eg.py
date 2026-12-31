# apps/imports/management/commands/import_risposte_eg.py
"""Import diari da Excel Jotform 'EG - Diario della Specialità di Squadriglia'.

Fogli:
  Risposte EG  → Anagrafica, Presentazione, MembroSq, Impresa 1/2, Missione,
                 PostoAzione, EsitoSpecialita; stato → RELAZIONE_FINALE
  Risposte staff → RelazioneFinale; stato → INVIATO

Opzione --importa-foto:
  Legge le sottocartelle Drive sorgente (una per diario, formato
  'Zona X_Gruppo_Reparto_NomeSquadriglia'), **copia** i file nella cartella
  allegati del diario su Drive (files.copy API) e crea record Allegato.
  La cartella allegati del diario viene creata automaticamente se non esiste.

Uso:
  uv run python manage.py import_risposte_eg /percorso/file.xlsx
  uv run python manage.py import_risposte_eg /percorso/file.xlsx --dry-run
  uv run python manage.py import_risposte_eg /percorso/file.xlsx --solo-staff
  uv run python manage.py import_risposte_eg /percorso/file.xlsx --edizione 1
  uv run python manage.py import_risposte_eg /percorso/file.xlsx \\
    --importa-foto --foto-folder-id <DRIVE_FOLDER_ID> --foto-account <EMAIL>
  uv run python manage.py import_risposte_eg --versione

Opzione --importa-foto:
  Scarica ogni immagine da Drive, la ridimensiona secondo Impostazioni.allegati_max_px
  (default 1024px, JPEG quality 85) e la carica nella cartella allegati del diario.
  Il file sorgente non viene mai modificato.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

# ---------------------------------------------------------------------------
# Mappature
# ---------------------------------------------------------------------------

_RUOLO_MAP = {
    "capo sq": "csq",
    "vice capo sq": "vcsq",
    "squadrigliere": "squadrigliere",
}

_SENTIERO_MAP = {
    "responsabilità": "responsabilita",
    "responsabilita": "responsabilita",
    "competenza": "competenza",
    "scoperta": "scoperta",
}

_STATO_SPECIALITA_MAP = {
    "conquistata": "conquistata",
    "incammino": "in_cammino",
    "in cammino": "in_cammino",
    "non conquistata": "non_conquistata",
}


# ---------------------------------------------------------------------------
# Helpers parsing
# ---------------------------------------------------------------------------


def _val(row: tuple, idx: int) -> str:
    """Restituisce il valore della colonna (1-based) come stringa pulita."""
    v = row[idx - 1]
    if v is None:
        return ""
    # openpyxl legge celle numeriche (es. telefoni) come float: 3288682706.0 → "3288682706"
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _date(row: tuple, idx: int) -> date | None:
    v = row[idx - 1]
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.date() if isinstance(v, datetime) else v
    try:
        return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_blocchi(testo: str) -> list[dict]:
    """Parsa righe del tipo 'Chiave: valore, Chiave2: valore2' separate da \\n."""
    risultati: list[dict] = []
    if not testo:
        return risultati
    for riga in testo.split("\n"):
        riga = riga.strip()
        if not riga:
            continue
        d: dict[str, str] = {}
        # Trova tutte le coppie chiave: valore
        for m in re.finditer(r"([A-Za-zÀ-ÿ' ]+?):\s*([^,]+?)(?=,\s*[A-Za-zÀ-ÿ' ]+?:|$)", riga):
            d[m.group(1).strip().lower()] = m.group(2).strip()
        if d:
            risultati.append(d)
    return risultati


def _primo_url(testo: str) -> str:
    """Estrae il primo URL da una stringa che può contenere URL multipli."""
    if not testo:
        return ""
    urls = [u.strip() for u in testo.split("\n") if u.strip().startswith("http")]
    return urls[0] if urls else ""


# ---------------------------------------------------------------------------
# Ricerca Diario
# ---------------------------------------------------------------------------


def _parse_drive_folder_name(nome: str) -> tuple[str, str, str, str] | None:
    """Parsa 'Zona X_Gruppo_Reparto_Squadriglia' → (zona_core, gruppo, reparto, sq).

    Split su '_' con maxsplit=3: zona (prima parte), gruppo, reparto, squadriglia.
    """
    parts = nome.split("_", 3)
    if len(parts) != 4:
        return None
    zona_raw, gruppo, reparto, squadriglia = parts
    zona_core = re.sub(r"^zona\s+", "", zona_raw.strip(), flags=re.IGNORECASE).strip()
    return zona_core, gruppo.strip(), reparto.strip(), squadriglia.strip()


def _normalizza_zona(zona: str) -> str:
    """Rimuove il prefisso 'Zona'/'ZONA' per il confronto."""
    return re.sub(r"^zona\s+", "", zona.strip(), flags=re.IGNORECASE).strip()


def _trova_diario(nome_sq: str, reparto: str, gruppo: str, zona: str, edizione):
    """Cerca il Diario con matching case-insensitive.

    Il nome della zona può avere prefisso 'Zona'/'ZONA' sia nell'Excel che nel DB;
    il matching usa icontains sulla parte significativa del nome.
    """

    from apps.diaries.models import Diario

    zona_core = _normalizza_zona(zona)

    qs = (
        Diario.objects.filter(
            edizione=edizione,
            squadriglia__nome__iexact=nome_sq,
            squadriglia__reparto__nome__iexact=reparto,
            squadriglia__reparto__gruppo__nome__iexact=gruppo,
        )
        .filter(
            # icontains gestisce sia "Salerno" che "ZONA SALERNO"
            squadriglia__reparto__gruppo__zona__nome__icontains=zona_core,
        )
        .select_related(
            "squadriglia__reparto__gruppo__zona",
            "csq",
            "crp",
        )
    )

    if qs.count() > 1:
        # Preferisce il match con nome esatto (es. evita "Zona Salerno Nord" per "Salerno")
        exact = qs.filter(squadriglia__reparto__gruppo__zona__nome__iexact=zona_core)
        if exact.exists():
            return exact.first()

    return qs.first()


# ---------------------------------------------------------------------------
# Import Risposte EG
# ---------------------------------------------------------------------------


def _import_riga_eg(row: tuple, edizione, dry_run: bool, verbosity: int) -> tuple[str, int | None]:
    """Processa una riga del foglio Risposte EG. Restituisce (esito, diario_pk|None)."""
    from apps.diaries.models import (
        Anagrafica,
        AzioneDiario,
        MembroSq,
        Missione,
        Presentazione,
        StatoDiario,
        TipoDiario,
    )
    from apps.diaries.storico import registra

    nome_sq = _val(row, 2)
    reparto = _val(row, 4)
    gruppo = _val(row, 5)
    zona = _val(row, 6)

    diario = _trova_diario(nome_sq, reparto, gruppo, zona, edizione)
    if not diario:
        return f"err:diario non trovato ({zona} / {gruppo} / {reparto} / {nome_sq})", None

    if dry_run:
        return f"ok (dry-run): {diario}", diario.pk

    try:
        with transaction.atomic():
            # --- Anagrafica ---
            ana, _ = Anagrafica.objects.get_or_create(diario=diario)
            ana.specialita = _val(row, 7)
            ana.crp_nome = _val(row, 13)
            ana.crp_cognome = _val(row, 14)
            ana.crp_email = _val(row, 15)
            ana.crp_cell = _val(row, 16)
            ana.save()

            # Tipo diario
            tipo_raw = _val(row, 8).lower()
            diario.tipo = TipoDiario.RINNOVO if tipo_raw == "rinnovo" else TipoDiario.NUOVO
            diario.save(update_fields=["tipo"])

            # --- Presentazione ---
            pres, _ = Presentazione.objects.get_or_create(diario=diario)
            pres.cosa_sappiamo_fare = _val(row, 18)
            pres.save()

            # --- Membri ---
            MembroSq.objects.filter(presentazione=pres).delete()
            for b in _parse_blocchi(_val(row, 17)):
                ruolo_raw = b.get("ruolo", "").lower()
                sentiero_raw = b.get("sentiero", "").lower()
                nome_completo = b.get("nome", "").strip()
                MembroSq.objects.create(
                    presentazione=pres,
                    nome=nome_completo,
                    cognome="",
                    ruolo=_RUOLO_MAP.get(ruolo_raw, "altro"),
                    sentiero=_SENTIERO_MAP.get(sentiero_raw, "non_specificato"),
                )

            # --- Impresa 1 ---
            _import_impresa(
                diario,
                numero=1,
                row=row,
                col_titolo=19,
                col_inizio=20,
                col_fine=21,
                col_perche=22,
                col_come=23,
                col_cosa=24,
                col_posti=25,
                col_specialita=27,
                col_brevetti=28,
                col_foto=29,
                col_video=30,
            )

            # --- Impresa 2 (solo se c'è titolo) ---
            if _val(row, 31):
                _import_impresa(
                    diario,
                    numero=2,
                    row=row,
                    col_titolo=31,
                    col_inizio=32,
                    col_fine=33,
                    col_perche=34,
                    col_come=35,
                    col_cosa=36,
                    col_posti=37,
                    col_specialita=39,
                    col_brevetti=40,
                    col_foto=41,
                    col_video=42,
                )

            # --- Missione (solo se c'è titolo) ---
            if _val(row, 43):
                miss, _ = Missione.objects.get_or_create(diario=diario)
                miss.titolo = _val(row, 43)[:200]
                miss.data = _date(row, 44)
                miss.descrizione_svolgimento = _val(row, 45)
                miss.save()

            # --- Transizione stato ---
            if diario.stato in (StatoDiario.NON_INIZIATO, StatoDiario.IN_COMPILAZIONE):
                with registra(diario, AzioneDiario.IMPORT, None):
                    if diario.stato == StatoDiario.NON_INIZIATO:
                        diario.inizia()
                    diario.csq_invia()

        return f"ok: {diario}", diario.pk

    except Exception as exc:
        return f"err:{exc}", None


def _import_impresa(
    diario,
    numero: int,
    row: tuple,
    col_titolo,
    col_inizio,
    col_fine,
    col_perche,
    col_come,
    col_cosa,
    col_posti,
    col_specialita,
    col_brevetti,
    col_foto,
    col_video,
):
    from apps.diaries.models import (
        EsitoSpecialita,
        Impresa,
        PostoAzione,
        TipoEsito,
    )

    imp, _ = Impresa.objects.get_or_create(diario=diario, numero=numero)
    imp.titolo = _val(row, col_titolo)
    imp.data_inizio = _date(row, col_inizio)
    imp.data_fine = _date(row, col_fine)
    imp.perche = _val(row, col_perche)
    imp.come = _val(row, col_come)
    imp.cosa = _val(row, col_cosa)
    url_video = _primo_url(_val(row, col_video))
    if not url_video:
        url_video = _primo_url(_val(row, col_foto))
    # Non importare link Jotform (sono URL temporanei, non contenuto utile)
    if url_video and url_video.startswith("https://www.jotform.com"):
        url_video = ""
    imp.link_esterno = url_video[:199] if url_video else ""
    imp.save()

    # Posti d'azione: "Nome: chi, Posto d'azione: cosa"
    PostoAzione.objects.filter(impresa=imp).delete()
    for b in _parse_blocchi(_val(row, col_posti)):
        cosa = b.get("posto d'azione", b.get("posto", "")).strip()
        chi = b.get("nome", "").strip()
        if cosa:
            PostoAzione.objects.create(impresa=imp, chi=chi[:200], cosa=cosa[:300])

    # Specialità individuali: "Specialità: nome, Nome: chi, Conquistata: stato"
    EsitoSpecialita.objects.filter(impresa=imp, tipo=TipoEsito.SPECIALITA).delete()
    for b in _parse_blocchi(_val(row, col_specialita)):
        specialita_nome = b.get("specialità", "").strip()
        chi = b.get("nome", "").strip() if specialita_nome else ""
        nome = specialita_nome or b.get("nome", "").strip()
        stato_raw = b.get("conquistata", "").strip().lower()
        stato = _STATO_SPECIALITA_MAP.get(stato_raw, "in_cammino")
        if nome:
            EsitoSpecialita.objects.create(
                impresa=imp,
                tipo=TipoEsito.SPECIALITA,
                chi=chi,
                nome=nome,
                stato=stato,
            )

    # Brevetti: "Brevetto: nome, Nome: chi, Conquistata: stato"
    EsitoSpecialita.objects.filter(impresa=imp, tipo=TipoEsito.BREVETTO).delete()
    for b in _parse_blocchi(_val(row, col_brevetti)):
        brevetto_nome = b.get("brevetto", "").strip()
        chi = b.get("nome", "").strip() if brevetto_nome else ""
        nome = brevetto_nome or b.get("nome", "").strip()
        stato_raw = b.get("conquistata", "").strip().lower()
        stato = _STATO_SPECIALITA_MAP.get(stato_raw, "in_cammino")
        if nome:
            EsitoSpecialita.objects.create(
                impresa=imp,
                tipo=TipoEsito.BREVETTO,
                chi=chi,
                nome=nome,
                stato=stato,
            )


# ---------------------------------------------------------------------------
# Import Risposte staff
# ---------------------------------------------------------------------------


def _import_riga_staff(row: tuple, edizione, dry_run: bool, verbosity: int) -> str:
    from apps.diaries.models import RelazioneFinale, StatoDiario

    nome_sq = _val(row, 5)
    reparto = _val(row, 7)
    gruppo = _val(row, 8)
    zona = _val(row, 9)

    diario = _trova_diario(nome_sq, reparto, gruppo, zona, edizione)
    if not diario:
        return f"err:diario non trovato ({zona} / {gruppo} / {reparto} / {nome_sq})"

    if dry_run:
        return f"ok (dry-run): {diario}"

    try:
        with transaction.atomic():
            rel, _ = RelazioneFinale.objects.get_or_create(diario=diario)
            rel.sintesi_impresa_1 = _val(row, 11)
            rel.sintesi_impresa_2 = _val(row, 12)
            rel.sintesi_missione = _val(row, 13)
            rel.considerazioni = _val(row, 14)
            conquistata_raw = _val(row, 15).strip().lower()
            if conquistata_raw == "si":
                rel.specialita_conquistata = True
            elif conquistata_raw == "no":
                rel.specialita_conquistata = False
            rel.save()

            if diario.stato == StatoDiario.RELAZIONE_FINALE:
                diario.invia()

        return f"ok: {diario}"

    except Exception as exc:
        return f"err:{exc}"


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = "Importa diari da Excel Jotform 'EG - Diario della Specialità di Squadriglia'."

    def add_arguments(self, parser):
        parser.add_argument("file", nargs="?", help="Percorso del file Excel (.xlsx)")
        parser.add_argument(
            "--edizione",
            type=int,
            default=None,
            help="PK dell'edizione target (default: edizione aperta più recente).",
        )
        parser.add_argument(
            "--solo-staff",
            action="store_true",
            help="Importa solo il foglio 'Risposte staff' (relazioni finali).",
        )
        parser.add_argument(
            "--solo-eg",
            action="store_true",
            help="Importa solo il foglio 'Risposte EG' (diari squadriglia).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Stampa le operazioni senza salvare nulla.",
        )
        parser.add_argument(
            "--importa-foto",
            action="store_true",
            help="Importa le foto da Google Drive (richiede --foto-folder-id e --foto-account).",
        )
        parser.add_argument(
            "--foto-folder-id",
            help="ID cartella Drive padre contenente le sottocartelle per diario.",
        )
        parser.add_argument(
            "--foto-account",
            help="Email account Google Drive (deve essere in DriveCredenziali).",
        )
        parser.add_argument(
            "--versione",
            action="store_true",
            help="Stampa la versione dell'applicazione e il commit corrente, poi esce.",
        )

    def handle(self, *args, **options):
        if options["versione"]:
            from django.conf import settings

            versione = getattr(settings, "APP_VERSION", "?")
            commit = getattr(settings, "APP_COMMIT", "?")
            self.stdout.write(f"{versione} ({commit})")
            return

        if not options["file"]:
            raise CommandError("Fornisci il percorso del file Excel oppure usa --versione.")

        import openpyxl

        from apps.editions.models import Edizione, StatoEdizione

        file_path = options["file"]
        dry_run = options["dry_run"]
        verbosity = options["verbosity"]

        # Edizione
        if options["edizione"]:
            try:
                edizione = Edizione.objects.get(pk=options["edizione"])
            except Edizione.DoesNotExist:
                raise CommandError(f"Edizione {options['edizione']} non trovata.") from None
        else:
            edizione = (
                Edizione.objects.filter(
                    stato__in=[StatoEdizione.APERTA, StatoEdizione.IN_VALUTAZIONE]
                )
                .order_by("-anno")
                .first()
            )
            if not edizione:
                raise CommandError("Nessuna edizione aperta trovata. Usa --edizione <pk>.")

        self.stdout.write(f"Edizione: {edizione}")
        if dry_run:
            self.stdout.write(self.style.WARNING("DRY-RUN: nessun dato verrà salvato."))

        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
        except FileNotFoundError:
            raise CommandError(f"File non trovato: {file_path}") from None
        except Exception as exc:
            raise CommandError(f"Errore apertura file: {exc}") from exc

        solo_staff = options["solo_staff"]
        solo_eg = options["solo_eg"]

        # --- Foglio Risposte EG ---
        matched_pks: set[int] = set()
        if not solo_staff:
            ws = wb["Risposte EG"]
            rows = list(ws.iter_rows(min_row=2, values_only=True))
            ok = err = skip = 0
            self.stdout.write(f"\n→ Risposte EG ({len(rows)} righe)…")
            for i, row in enumerate(rows, 2):
                if not row[1]:  # Squadriglia vuota → riga vuota
                    continue
                risultato, diario_pk = _import_riga_eg(row, edizione, dry_run, verbosity)
                if risultato.startswith("ok"):
                    ok += 1
                    if diario_pk:
                        matched_pks.add(diario_pk)
                    if verbosity >= 2:
                        self.stdout.write(f"  riga {i}: {risultato}")
                elif risultato.startswith("skip"):
                    skip += 1
                    if verbosity >= 2:
                        self.stdout.write(f"  riga {i}: {risultato}")
                else:
                    err += 1
                    self.stdout.write(self.style.ERROR(f"  riga {i}: {risultato}"))
            self.stdout.write(
                self.style.SUCCESS(f"  Risposte EG: {ok} importate, {skip} saltate, {err} errori.")
            )

            # Diari non presenti nel file → torna a NON_INIZIATO se erano IN_COMPILAZIONE
            if not dry_run:
                from apps.diaries.models import Diario, StatoDiario

                resettati = 0
                with transaction.atomic():
                    for d in Diario.objects.filter(
                        edizione=edizione, stato=StatoDiario.IN_COMPILAZIONE
                    ).exclude(pk__in=matched_pks):
                        d.azzera()
                        resettati += 1
                if resettati:
                    self.stdout.write(
                        self.style.WARNING(
                            f"  {resettati} diari senza risposta nel file reimpostati a 'Non iniziato'."
                        )
                    )
            elif verbosity >= 1:
                from apps.diaries.models import Diario, StatoDiario

                da_resettare = (
                    Diario.objects.filter(edizione=edizione, stato=StatoDiario.IN_COMPILAZIONE)
                    .exclude(pk__in=matched_pks)
                    .count()
                )
                if da_resettare:
                    self.stdout.write(
                        self.style.WARNING(
                            f"  (dry-run) {da_resettare} diari verrebbero reimpostati a 'Non iniziato'."
                        )
                    )

        # --- Foglio Risposte staff ---
        if not solo_eg:
            ws2 = wb["Risposte staff"]
            rows2 = list(ws2.iter_rows(min_row=2, values_only=True))
            ok2 = err2 = skip2 = 0
            self.stdout.write(f"\n→ Risposte staff ({len(rows2)} righe)…")
            for i, row in enumerate(rows2, 2):
                if not row[4]:  # Squadriglia vuota
                    continue
                risultato = _import_riga_staff(row, edizione, dry_run, verbosity)
                if risultato.startswith("ok"):
                    ok2 += 1
                    if verbosity >= 2:
                        self.stdout.write(f"  riga {i}: {risultato}")
                elif risultato.startswith("skip"):
                    skip2 += 1
                else:
                    err2 += 1
                    self.stdout.write(self.style.ERROR(f"  riga {i}: {risultato}"))
            self.stdout.write(
                self.style.SUCCESS(
                    f"  Risposte staff: {ok2} importate, {skip2} saltate, {err2} errori."
                )
            )

        # --- Foto da Google Drive ---
        if options["importa_foto"]:
            if not options["foto_folder_id"] or not options["foto_account"]:
                raise CommandError("--importa-foto richiede --foto-folder-id e --foto-account.")
            self._importa_foto(
                wb=wb,
                edizione=edizione,
                folder_id=options["foto_folder_id"],
                account_email=options["foto_account"],
                dry_run=dry_run,
                verbosity=verbosity,
            )

        self.stdout.write(self.style.SUCCESS("\nImport completato."))

    # ------------------------------------------------------------------
    # Import foto da Google Drive (copia sorgente → cartella allegati diario)
    # ------------------------------------------------------------------

    def _importa_foto(self, wb, edizione, folder_id, account_email, dry_run, verbosity):
        import io

        from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

        from apps.diaries.models import Allegato, StatoSync
        from apps.diaries.service import ridimensiona_immagine
        from apps.siteconfig.models import Impostazioni
        from apps.storage_drive.models import DriveCredenziali
        from apps.storage_drive.service import _build_drive_service, assicura_cartelle_diario

        try:
            cred = DriveCredenziali.objects.get(account_email=account_email)
        except DriveCredenziali.DoesNotExist:
            raise CommandError(
                f"Account Drive '{account_email}' non trovato in DriveCredenziali. "
                "Connetti prima l'account da Impostazioni → Drive o dalla pagina dell'edizione."
            ) from None

        max_px: int = Impostazioni.get().allegati_max_px or 1024
        service = _build_drive_service(cred)
        modulo_map = self._build_filename_modulo_map(wb)
        self.stdout.write(f"  Ridimensionamento immagini: max {max_px}px.")
        self.stdout.write(f"\n→ Foto Drive (sorgente: {folder_id}, account: {account_email})…")

        sottocartelle = self._lista_sottocartelle(service, folder_id)
        self.stdout.write(f"  {len(sottocartelle)} sottocartelle trovate.")

        ok = err = 0
        for cartella in sottocartelle:
            nome_cartella = cartella["name"]
            parsed = _parse_drive_folder_name(nome_cartella)
            if not parsed:
                self.stdout.write(
                    self.style.WARNING(
                        f"  Cartella ignorata (formato non riconosciuto): {nome_cartella}"
                    )
                )
                continue

            zona_core, gruppo, reparto, nome_sq = parsed
            diario = _trova_diario(nome_sq, reparto, gruppo, zona_core, edizione)
            if not diario:
                err += 1
                self.stdout.write(self.style.ERROR(f"  Diario non trovato per: {nome_cartella}"))
                continue

            # Assicura che la sottocartella allegati del diario esista su Drive
            if not dry_run:
                assicura_cartelle_diario(diario)
                diario.refresh_from_db(fields=["drive_folder_allegati_id"])
            dest_folder_id = (
                diario.drive_folder_allegati_id or edizione.drive_folder_allegati_id or None
            )

            files = self._lista_file(service, cartella["id"])
            importati = 0
            # Traccia i filename già processati in questa run per evitare duplicati
            # da sottocartelle multiple di JotForm (una per ogni re-submission).
            visti_in_run: set[str] = set()
            for f in files:
                filename = f["name"]

                # Salta se già visto in questa run (stessa cartella, submission multipla)
                if filename in visti_in_run:
                    if verbosity >= 2:
                        self.stdout.write(f"    {filename}: già processato in questa run, salto.")
                    continue
                visti_in_run.add(filename)

                # Importa solo immagini (no PDF, no documenti)
                mime = f.get("mimeType", "")
                if not mime.startswith("image/"):
                    if verbosity >= 2:
                        self.stdout.write(f"    {filename}: ignorato ({mime})")
                    continue

                modulo = modulo_map.get(filename)
                if not modulo:
                    for k, v in modulo_map.items():
                        if filename in k or k in filename:
                            modulo = v
                            break
                if not modulo:
                    modulo = "impresa_1"  # fallback

                if dry_run:
                    importati += 1
                    if verbosity >= 2:
                        self.stdout.write(f"    {filename} → {modulo} (dry-run)")
                    continue

                # Idempotenza: salta se già presente in DB per questo diario
                if Allegato.objects.filter(diario=diario, nome=filename).exists():
                    if verbosity >= 2:
                        self.stdout.write(f"    {filename}: già presente in DB, salto.")
                    continue

                if not dest_folder_id:
                    self.stdout.write(
                        self.style.WARNING(
                            f"    {filename}: nessuna cartella allegati configurata, salto."
                        )
                    )
                    continue

                # Download → resize → upload.
                # Il file sorgente NON viene mai modificato/spostato/eliminato.
                try:
                    buf = io.BytesIO()
                    dl = MediaIoBaseDownload(buf, service.files().get_media(fileId=f["id"]))
                    done = False
                    while not done:
                        _, done = dl.next_chunk()
                    buf.seek(0)

                    # Usa un oggetto file-like con .name per ridimensiona_immagine
                    buf.name = filename
                    buf.content_type = mime
                    resized_bytes, new_mime, new_name = ridimensiona_immagine(buf, max_px)

                    media = MediaIoBaseUpload(
                        io.BytesIO(resized_bytes), mimetype=new_mime, resumable=False
                    )
                    uploaded = (
                        service.files()
                        .create(
                            body={"name": new_name, "parents": [dest_folder_id]},
                            media_body=media,
                            fields="id,name,size,mimeType",
                        )
                        .execute()
                    )
                except Exception as exc:
                    self.stdout.write(self.style.ERROR(f"    Errore upload {filename}: {exc}"))
                    continue

                Allegato.objects.create(
                    diario=diario,
                    modulo=modulo,
                    nome=uploaded.get("name", new_name),
                    mime=uploaded.get("mimeType", new_mime),
                    dimensione=int(uploaded.get("size", 0) or 0),
                    drive_file_id=uploaded["id"],
                    stato_sync=StatoSync.CARICATO,
                    caricato_da=None,
                )
                importati += 1
                if verbosity >= 2:
                    self.stdout.write(f"    {filename} → {modulo} (caricato: {uploaded['id']})")

            ok += 1
            dr = " (dry-run)" if dry_run else ""
            self.stdout.write(f"  {nome_cartella}: {importati} file{dr}")

        self.stdout.write(
            self.style.SUCCESS(f"  Foto: {ok} cartelle elaborate, {err} non trovate.")
        )

    def _build_filename_modulo_map(self, wb) -> dict[str, str]:
        """Costruisce {filename → modulo} dagli URL foto dell'Excel."""
        ws = wb["Risposte EG"]
        mapping: dict[str, str] = {}
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row[1]:
                continue
            for col_idx, modulo in [(29, "impresa_1"), (41, "impresa_2"), (46, "missione")]:
                cell_val = row[col_idx - 1]
                if not cell_val:
                    continue
                for url in str(cell_val).split("\n"):
                    url = url.strip()
                    if url.startswith("http"):
                        filename = url.rstrip("/").split("/")[-1]
                        if filename:
                            mapping[filename] = modulo
        return mapping

    @staticmethod
    def _lista_sottocartelle(service, folder_id: str) -> list[dict]:
        """Lista ricorsiva delle sottocartelle (una pagina alla volta)."""
        risultati = []
        page_token = None
        while True:
            kwargs: dict = {
                "q": (
                    f"'{folder_id}' in parents "
                    "and mimeType='application/vnd.google-apps.folder' "
                    "and trashed=false"
                ),
                "pageSize": 500,
                "fields": "nextPageToken, files(id, name)",
            }
            if page_token:
                kwargs["pageToken"] = page_token
            resp = service.files().list(**kwargs).execute()
            risultati.extend(resp.get("files", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return risultati

    @staticmethod
    def _lista_file(service, folder_id: str, _depth: int = 0) -> list[dict]:
        """Lista ricorsivamente i file (non cartelle) in una cartella Drive.

        JotForm può creare sottocartelle per ogni domanda del form, quindi
        occorre scendere nei livelli interni per trovare i file effettivi.
        Limite di profondità: 5 livelli.
        """
        if _depth > 5:
            return []

        risultati: list[dict] = []

        # File diretti nella cartella
        page_token = None
        while True:
            kwargs: dict = {
                "q": (
                    f"'{folder_id}' in parents "
                    "and mimeType!='application/vnd.google-apps.folder' "
                    "and trashed=false"
                ),
                "pageSize": 200,
                "fields": "nextPageToken, files(id, name, size, mimeType)",
            }
            if page_token:
                kwargs["pageToken"] = page_token
            resp = service.files().list(**kwargs).execute()
            risultati.extend(resp.get("files", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        # Sottocartelle (ricorsione)
        page_token = None
        while True:
            kwargs = {
                "q": (
                    f"'{folder_id}' in parents "
                    "and mimeType='application/vnd.google-apps.folder' "
                    "and trashed=false"
                ),
                "pageSize": 100,
                "fields": "nextPageToken, files(id, name)",
            }
            if page_token:
                kwargs["pageToken"] = page_token
            resp = service.files().list(**kwargs).execute()
            for sub in resp.get("files", []):
                risultati.extend(Command._lista_file(service, sub["id"], _depth + 1))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        return risultati
