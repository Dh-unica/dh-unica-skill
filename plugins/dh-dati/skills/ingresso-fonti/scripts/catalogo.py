#!/usr/bin/env python3
"""Catalogo dei file di una ricerca: percorso, tipo, impronta SHA-256, durata e codec.

Legge una lista di selezione (righe con `@tipo` e percorsi o glob) e scrive un CSV. Non modifica mai i
file d'origine. È idempotente: a parità di file produce lo stesso CSV (le impronte già calcolate si
riusano se dimensione e data di modifica non sono cambiate). Con `--controlla` rifà le impronte e segnala
i file cambiati o spariti rispetto al CSV.

Uso:
  python3 -I catalogo.py --selezione selezione.txt --origine /cartella/dei/file --csv catalogo.csv
  python3 -I catalogo.py --origine … --csv catalogo.csv --controlla      # --selezione non serve

Solo libreria standard, più `ffprobe` (pacchetto ffmpeg) per la durata e il codec dei media.
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

COLONNE = ["percorso", "tipo", "formato", "dimensione_byte", "sha256",
           "data_modifica", "durata_s", "larghezza", "altezza", "codec", "note"]
TIPI = {"documento", "schema", "modello", "pianta", "render", "video", "ripresa",
        "foto", "copione", "saggio", "altro"}
IMMAGINI = {".jpg", ".jpeg", ".png", ".gif", ".tif", ".tiff"}
ESTENSIONI_FFPROBE = IMMAGINI | {".avi", ".mpg", ".mpeg", ".mp4", ".mov", ".mkv", ".wav", ".mp3"}


class ErroreSelezione(ValueError):
    """Riga della selezione non valida."""


def leggi_selezione(percorso, tipi=TIPI):
    """Restituisce voci (modello, tipo, nota, esclusione, n_riga).

    Sintassi: `@tipo <tipo>` imposta il tipo delle righe seguenti; una riga
    `percorso-o-glob | nota` aggiunge file; `!percorso-o-glob` li esclude;
    `#` apre un commento (solo a inizio riga).
    """
    voci, tipo = [], None
    for n, riga in enumerate(Path(percorso).read_text(encoding="utf-8").splitlines(), 1):
        riga = riga.strip()
        if not riga or riga.startswith("#"):
            continue
        if riga.startswith("@tipo"):
            parti = riga.split(None, 1)
            tipo = parti[1].strip() if len(parti) > 1 else ""
            if tipo not in tipi:
                raise ErroreSelezione(f"{percorso}:{n}: tipo sconosciuto «{tipo}» (ammessi: {', '.join(sorted(tipi))})")
            continue
        modello, _, nota = riga.partition(" | ")
        esclusione = modello.startswith("!")
        modello = modello.lstrip("!").strip()
        if tipo is None and not esclusione:
            raise ErroreSelezione(f"{percorso}:{n}: manca una riga @tipo prima di questa voce")
        voci.append((modello, tipo, nota.strip(), esclusione, n))
    return voci


def espandi(origine, voci, avviso=lambda m: print(m, file=sys.stderr)):
    """Risolve i modelli in file reali; restituisce {percorso_rel: (tipo, [note])}."""
    scelti, esclusi = {}, set()
    for modello, tipo, nota, esclusione, n in voci:
        trovati = sorted(glob.glob(os.path.join(glob.escape(str(origine)), modello), recursive=True))
        trovati = [p for p in trovati if os.path.isfile(p)]
        if not trovati:
            avviso(f"avviso: riga {n}: nessun file per «{modello}»")
        for p in trovati:
            rel = os.path.relpath(p, origine)
            if esclusione:
                esclusi.add(rel)
            else:
                _, note = scelti.setdefault(rel, (tipo, []))
                if nota and nota not in note:
                    note.append(nota)
    for rel in esclusi:
        scelti.pop(rel, None)
    return scelti


def sha256(percorso):
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(8 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def ffprobe(percorso):
    cmd = ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", percorso]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=True).stdout
        return json.loads(out)
    except (subprocess.SubprocessError, json.JSONDecodeError, FileNotFoundError):
        return None


def dati_ffprobe(percorso):
    """Durata, larghezza, altezza, codec, formato e ordine dei campi."""
    info = ffprobe(percorso)
    if not info:
        return {}
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    r = {"formato_probe": info.get("format", {}).get("format_name", "")}
    dur = info.get("format", {}).get("duration")
    if not video:
        if dur:
            r["durata_s"] = f"{float(dur):.2f}"
            r["codec"] = next((s.get("codec_name", "") for s in info.get("streams", [])), "")
        return r
    r["larghezza"] = video.get("width", "")
    r["altezza"] = video.get("height", "")
    r["codec"] = video.get("codec_name", "")
    r["campo"] = video.get("field_order", "")
    dur = dur or video.get("duration")
    if dur and Path(percorso).suffix.lower() not in IMMAGINI:
        r["durata_s"] = f"{float(dur):.2f}"
    return r


def leggi_csv_esistente(csv_path):
    if not Path(csv_path).exists():
        return {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        return {r["percorso"]: r for r in csv.DictReader(f)}


def segna_doppioni(righe, tieni_doppioni=False):
    """Annota i file con lo stesso sha256. Di norma tiene la prima copia della selezione.

    Restituisce (righe_tenute_ordinate, percorsi_scartati, numero_gruppi_di_doppioni).
    """
    per_sha = {}
    for r in righe:
        per_sha.setdefault(r["sha256"], []).append(r)
    scartati = []
    for gruppo in per_sha.values():
        canonica, copie = gruppo[0], gruppo[1:]
        if not copie:
            continue
        if tieni_doppioni:
            for r in gruppo:
                r["note"].append("doppione (stesso sha256) di: " + "; ".join(
                    q["percorso"] for q in gruppo if q is not r))
        else:
            canonica["note"].append("stesso sha256 (file identici, non catalogati): "
                                    + "; ".join(c["percorso"] for c in copie))
            scartati.extend(c["percorso"] for c in copie)
    tenute = sorted((r for r in righe if r["percorso"] not in scartati), key=lambda r: r["percorso"])
    for r in tenute:
        r["note"] = " · ".join(r["note"])
    return tenute, scartati, sum(1 for g in per_sha.values() if len(g) > 1)


def controlla(origine, csv_path):
    """Rifà le impronte dei file del CSV. Restituisce i problemi come lista di stringhe."""
    problemi = []
    for rel, riga in leggi_csv_esistente(csv_path).items():
        p = Path(origine) / rel
        if not p.is_file():
            problemi.append(f"MANCA    {rel}")
        elif str(p.stat().st_size) != riga["dimensione_byte"]:
            problemi.append(f"CAMBIATO {rel} (dimensione {riga['dimensione_byte']} → {p.stat().st_size})")
        elif sha256(p) != riga["sha256"]:
            problemi.append(f"CAMBIATO {rel} (impronta diversa)")
    return problemi


def costruisci_righe(origine, scelti, precedente):
    righe = []
    for rel in scelti:  # ordine della selezione: la prima copia identica è quella canonica
        tipo, note_sel = scelti[rel]
        p = Path(origine) / rel
        st = p.stat()
        data = datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        vecchia = precedente.get(rel)
        if vecchia and vecchia["dimensione_byte"] == str(st.st_size) and vecchia["data_modifica"] == data:
            digest = vecchia["sha256"]
        else:
            digest = sha256(p)
        ext = p.suffix.lower()
        usa_probe = ext in ESTENSIONI_FFPROBE or (not ext and tipo in {"render", "video", "ripresa"})
        pr = dati_ffprobe(str(p)) if usa_probe else {}
        formato = ext.lstrip(".") or pr.get("formato_probe", "").split(",")[0]
        note = list(note_sel)
        if pr.get("campo") and pr["campo"] != "progressive":
            note.append(f"interlacciato ({pr['campo']})")
        if "autosave" in rel.lower():
            note.append("versione autosave")
        righe.append({
            "percorso": rel, "tipo": tipo, "formato": formato,
            "dimensione_byte": st.st_size, "sha256": digest, "data_modifica": data,
            "durata_s": pr.get("durata_s", ""), "larghezza": pr.get("larghezza", ""),
            "altezza": pr.get("altezza", ""), "codec": pr.get("codec", ""), "note": note,
        })
        print(f"  {rel}", file=sys.stderr)
    return righe


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Catalogo CSV dei file di una ricerca (impronte, date, durate, codec).")
    ap.add_argument("--origine", default=".", help="cartella con i file da catalogare (default: cartella corrente)")
    ap.add_argument("--selezione", help="elenco dei file e dei glob da catalogare (obbligatorio tranne con --controlla)")
    ap.add_argument("--csv", default="catalogo.csv", help="CSV di uscita (default: catalogo.csv)")
    ap.add_argument("--tipi", default="", help="tipi in più oltre a quelli di base, separati da virgola")
    ap.add_argument("--ricalcola", action="store_true", help="ricalcola tutte le impronte")
    ap.add_argument("--tieni-doppioni", action="store_true",
                    help="cataloga anche le copie con lo stesso sha256 (di norma si tiene solo la prima)")
    ap.add_argument("--controlla", action="store_true",
                    help="non scrive: rifà le impronte dei file del CSV (non serve --selezione) e segnala i cambiati o mancanti")
    args = ap.parse_args(argv)
    if not args.controlla and not args.selezione:
        ap.error("--selezione è obbligatorio, tranne con --controlla")

    origine = Path(args.origine).resolve()
    if not origine.is_dir():
        print(f"errore: cartella d'origine inesistente: {origine}", file=sys.stderr)
        return 1
    if args.controlla:
        problemi = controlla(origine, args.csv)
        for p in problemi:
            print(p)
        n = len(leggi_csv_esistente(args.csv))
        print(f"{n} file controllati, {len(problemi)} con problemi")
        return 1 if problemi else 0
    tipi = TIPI | {t.strip() for t in args.tipi.split(",") if t.strip()}
    try:
        voci = leggi_selezione(args.selezione, tipi)
    except ErroreSelezione as e:
        print(f"errore: {e}", file=sys.stderr)
        return 1
    scelti = espandi(origine, voci)
    precedente = {} if args.ricalcola else leggi_csv_esistente(args.csv)

    t0 = time.time()
    righe = costruisci_righe(origine, scelti, precedente)
    righe, scartati, doppioni = segna_doppioni(righe, args.tieni_doppioni)

    Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
    with open(args.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNE, lineterminator="\n")
        w.writeheader()
        w.writerows(righe)
    totale = sum(r["dimensione_byte"] for r in righe)
    print(f"{len(righe)} file, {totale / 1e9:.2f} GB, {doppioni} gruppi di doppioni "
          f"({len(scartati)} copie non catalogate), {time.time() - t0:.0f} s -> {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
