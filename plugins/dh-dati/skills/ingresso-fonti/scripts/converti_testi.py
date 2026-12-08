#!/usr/bin/env python3
"""Converte in Markdown i testi di una ricerca passata, uno per riga di un manifesto CSV.

Per ogni riga del manifesto converte il file d'origine (.doc, .docx, .odt, .rtf con LibreOffice
headless; .pdf con `pdftotext -layout`; .txt così com'è), calcola lo SHA-256 dell'origine e scrive
un file Markdown con un'intestazione YAML e il testo. Il testo non si corregge mai: si tolgono solo il
segno di ordine dei byte (BOM), gli a capo diversi e gli spazi a inizio e fine riga. Refusi, grafie e
punteggiatura restano quelli dell'origine.

Colonne del manifesto: id, file, titolo, data, segnatura, lingua, forma, istituto, capitolo, note.
Colonne facoltative: data_incerta, trascrizione, prodotto_da, verifica, destinazione (percorso del
file Markdown dentro la cartella di uscita, di norma <id>.md). Altre colonne si possono usare come campi
dell'intestazione elencandole in `campi` nella configurazione.

La configurazione è un file JSON (default: ingresso-fonti.json nella radice del progetto), tutte le
chiavi sono facoltative: manifesto, origine, uscita, campi, obbligatori, prodotto_da, verifica,
conversione_chi, testo_vuoto.

Uso:
  python3 -I converti_testi.py --radice /progetto                    # tutte le righe
  python3 -I converti_testi.py --radice /progetto --solo ID          # una riga
  python3 -I converti_testi.py --radice /progetto --verifica         # controlla, non scrive
  python3 -I converti_testi.py --radice /progetto --elenco           # id e file d'origine

Solo libreria standard, più `soffice` (LibreOffice) e `pdftotext` (poppler) se servono.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

COLONNE_OBBLIGATORIE = ["id", "file", "titolo", "data", "segnatura", "lingua", "forma",
                        "istituto", "capitolo", "note"]
COLONNE_FACOLTATIVE = ["data_incerta", "trascrizione", "prodotto_da", "verifica", "destinazione"]
CAMPI_DEFAULT = ["id", "titolo", "data", "data_incerta", "segnatura", "istituto", "lingua", "forma",
                 "capitolo", "fonte_file", "fonte_sha256", "conversione", "parole", "note",
                 "prodotto_da", "verifica"]
# campi che l'intestazione deve avere anche se vuoti (con --verifica, mancanza = errore)
OBBLIGATORI_DEFAULT = ["id", "titolo", "fonte_file", "fonte_sha256", "conversione", "parole",
                       "prodotto_da", "verifica"]
CONFIG_DEFAULT = {
    "manifesto": "manifesto-testi.csv",
    "origine": ".",
    "uscita": "testi",
    "campi": CAMPI_DEFAULT,
    "obbligatori": OBBLIGATORI_DEFAULT,
    "prodotto_da": "programma (conversione automatica, senza interpretazione)",
    "verifica": "non verificato",
    "conversione_chi": "conversione automatica",
    "testo_vuoto": "*(Il file d'origine non contiene testo: nessuna trascrizione disponibile.)*",
}
NOTE_SOFFICE = "solo BOM, a capo e spazi ai margini normalizzati, testo non corretto"
NOTE_PDF = ("righi del PDF mantenuti, tolti gli spazi ai margini, trattino debole U+00AD riportato "
            "a «-»; testo non corretto")
ESTENSIONI_SOFFICE = {".doc", ".docx", ".odt", ".rtf"}
CAMPI_NUMERICI = ("data_incerta", "parole")  # senza virgolette in YAML


class ErroreManifesto(ValueError):
    """Manifesto o configurazione non validi."""


def leggi_config(percorso):
    """Configurazione del progetto sopra i default; percorso None o assente = solo default."""
    config = dict(CONFIG_DEFAULT)
    if percorso and Path(percorso).is_file():
        try:
            config.update(json.loads(Path(percorso).read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            raise ErroreManifesto(f"{percorso}: JSON non valido ({e})") from e
    return config


def leggi_manifesto(percorso):
    """Righe del manifesto come dizionari; controlla colonne, id unici e campi che servono."""
    with open(percorso, newline="", encoding="utf-8-sig") as f:
        lettore = csv.DictReader(f)
        mancanti = [c for c in COLONNE_OBBLIGATORIE if c not in (lettore.fieldnames or [])]
        if mancanti:
            raise ErroreManifesto(f"{percorso}: mancano le colonne {', '.join(mancanti)}")
        righe = [{k: (v or "").strip() for k, v in r.items() if k} for r in lettore]
    visti = set()
    for n, r in enumerate(righe, 2):
        for c in ("id", "file", "titolo", "istituto"):
            if not r[c]:
                raise ErroreManifesto(f"{percorso}:{n}: colonna «{c}» vuota (istituto: scrivere «non indicato»)")
        if r["id"] in visti:
            raise ErroreManifesto(f"{percorso}:{n}: id doppio «{r['id']}»")
        visti.add(r["id"])
    return righe


def sha256(percorso):
    h = hashlib.sha256()
    with Path(percorso).open("rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def normalizza(testo):
    """Solo operazioni meccaniche: BOM, a capo, spazi ai margini, un paragrafo per riga piena."""
    testo = testo.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    return "\n\n".join(p for p in (riga.strip() for riga in testo.split("\n")) if p)


def righe_pdf(testo_pdftotext):
    """Righi del PDF con un marcatore `<!-- p. N -->` a ogni pagina; il trattino debole diventa «-»."""
    pagine = testo_pdftotext.split("\f")
    if pagine and not pagine[-1].strip():
        pagine.pop()
    righe = []
    for n, pagina in enumerate(pagine, 1):
        righe.append(f"<!-- p. {n} -->")
        corpo = pagina.split("\n")
        if corpo and corpo[-1] == "":
            corpo.pop()
        righe += [x.strip().replace("­", "-") for x in corpo]
    return righe


def conta_parole(righe_o_testo):
    testo = righe_o_testo if isinstance(righe_o_testo, str) else "\n".join(righe_o_testo)
    return len(" ".join(r for r in testo.split("\n") if not r.startswith("<!--")).split())


def scalare(valore):
    """Valore YAML: nudo se semplice, altrimenti tra virgolette (JSON)."""
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]*", valore) and valore.strip() == valore:
        return valore
    return json.dumps(valore, ensure_ascii=False)


def costruisci_intestazione(riga, calcolati, config):
    """Intestazione YAML. I valori vengono dai campi calcolati, dalla riga o dai default di progetto."""
    obbligatori = set(config["obbligatori"])
    corpo = []
    for chiave in config["campi"]:
        if chiave in calcolati:
            valore = str(calcolati[chiave])
        elif chiave in ("prodotto_da", "verifica"):
            valore = riga.get(chiave) or config[chiave]
        else:
            valore = riga.get(chiave, "")
        if valore == "" and chiave not in obbligatori:
            continue
        corpo.append(f"{chiave}: {valore if chiave in CAMPI_NUMERICI else scalare(valore)}")
    return "---\n" + "\n".join(corpo) + "\n---\n"


def leggi_intestazione(testo):
    """Coppie chiave: valore dell'intestazione YAML di un file prodotto; {} se manca."""
    if not testo.startswith("---\n"):
        return {}
    fine = testo.find("\n---\n", 4)
    if fine < 0:
        return {}
    campi = {}
    for riga in testo[4:fine].split("\n"):
        chiave, sep, valore = riga.partition(": ")
        if sep:
            valore = valore.strip()
            if valore.startswith('"'):
                try:
                    valore = json.loads(valore)
                except json.JSONDecodeError:
                    pass
            campi[chiave] = valore
    return campi


def problemi_riga(riga, origine, uscita, config):
    """Controlli di --verifica per una riga: origine invariata, intestazione completa, file presenti."""
    sorgente = Path(origine) / riga["file"]
    prodotto = Path(uscita) / (riga.get("destinazione") or f'{riga["id"]}.md')
    problemi = []
    if not sorgente.is_file():
        problemi.append(f"file d'origine mancante: {sorgente}")
    if not prodotto.is_file():
        problemi.append(f"file Markdown mancante: {prodotto}")
        return problemi
    campi = leggi_intestazione(prodotto.read_text(encoding="utf-8"))
    for c in config["obbligatori"]:
        if c not in campi or (campi[c] == "" and c != "parole"):
            problemi.append(f"intestazione senza «{c}»: {prodotto}")
    if sorgente.is_file() and campi.get("fonte_sha256") and sha256(sorgente) != campi["fonte_sha256"]:
        problemi.append(f"origine cambiata dopo la conversione (impronta diversa): {sorgente}")
    return problemi


def senza_data_conversione(contenuto):
    return re.sub(r"^conversione: .*$", "conversione: -", contenuto, flags=re.M)


def versione(comando, cerca):
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=60)
        m = re.search(cerca, r.stdout + r.stderr)
        return m.group(1) if m else "?"
    except (OSError, subprocess.SubprocessError):
        return "?"


def converti_soffice(origine, soffice, profilo):
    with tempfile.TemporaryDirectory(prefix="ingresso-fonti-") as tmp:
        comando = [soffice, f"-env:UserInstallation=file://{profilo}", "--headless",
                   "--convert-to", "txt:Text", "--outdir", tmp, str(origine)]
        r = subprocess.run(comando, capture_output=True, text=True, timeout=300)
        prodotti = list(Path(tmp).glob("*.txt"))
        if r.returncode != 0 or not prodotti:
            raise RuntimeError(f"conversione fallita per {origine}: {r.stderr.strip() or r.stdout.strip()}")
        return prodotti[0].read_bytes().decode("utf-8")


def costruisci(riga, origine, config, soffice, profilo, oggi):
    """Contenuto completo (intestazione e testo) del file Markdown di una riga."""
    sorgente = Path(origine) / riga["file"]
    if not sorgente.is_file():
        raise FileNotFoundError(sorgente)
    ext = sorgente.suffix.lower()
    if ext == ".pdf":
        r = subprocess.run(["pdftotext", "-layout", str(sorgente), "-"], capture_output=True, text=True, check=True)
        righe = righe_pdf(r.stdout)
        corpo, parole = "\n".join(righe) + "\n", conta_parole(righe)
        strumento = f'pdftotext -layout {versione(["pdftotext", "-v"], r"version ([\d.]+)")}'
        nota = NOTE_PDF
    elif ext in ESTENSIONI_SOFFICE or ext == ".txt":
        testo = (sorgente.read_text(encoding="utf-8-sig") if ext == ".txt"
                 else converti_soffice(sorgente, soffice, profilo))
        testo = normalizza(testo)
        parole = len(testo.split())
        corpo = (testo if parole else config["testo_vuoto"]) + "\n"
        strumento = ("lettura diretta" if ext == ".txt" else
                     f'soffice {versione([soffice, "--version"], r"(\d+\.\d+\.\d+)")} --convert-to txt:Text')
        nota = NOTE_SOFFICE
    else:
        raise ValueError(f"formato non gestito: {ext} ({riga['file']})")
    calcolati = {
        "fonte_file": riga["file"], "fonte_sha256": sha256(sorgente), "parole": parole,
        "conversione": f'{strumento}, {oggi}, {config["conversione_chi"]}; {nota}',
    }
    return costruisci_intestazione(riga, calcolati, config) + "\n" + corpo


def main(argv=None):
    ap = argparse.ArgumentParser(description="Converte in Markdown i testi elencati in un manifesto CSV.")
    ap.add_argument("--radice", type=Path, default=Path("."), help="radice del progetto (default: cartella corrente)")
    ap.add_argument("--config", type=Path, default=None, help="configurazione JSON (default: <radice>/ingresso-fonti.json)")
    ap.add_argument("--manifesto", type=Path, default=None, help="manifesto CSV (default: dalla configurazione)")
    ap.add_argument("--origine", type=Path, default=None, help="cartella con i file d'origine (default: dalla configurazione)")
    ap.add_argument("--uscita", type=Path, default=None, help="cartella di uscita (default: dalla configurazione)")
    ap.add_argument("--solo", metavar="ID", help="converte solo la riga con questo id")
    ap.add_argument("--elenco", action="store_true", help="stampa id e file d'origine ed esce")
    ap.add_argument("--verifica", action="store_true",
                    help="non scrive: controlla origine invariata, intestazione completa, file presenti")
    ap.add_argument("--soffice", default=shutil.which("soffice") or "soffice", help="eseguibile di LibreOffice")
    ap.add_argument("--profilo", type=Path, default=None, help="profilo LibreOffice (default: cartella temporanea)")
    a = ap.parse_args(argv)

    radice = a.radice.resolve()
    try:
        config = leggi_config(a.config or radice / "ingresso-fonti.json")
        manifesto = a.manifesto or radice / config["manifesto"]
        righe = leggi_manifesto(manifesto)
    except (ErroreManifesto, OSError) as e:
        print(f"errore: {e}", file=sys.stderr)
        return 2
    origine = (a.origine or radice / config["origine"]).resolve()
    uscita = (a.uscita or radice / config["uscita"]).resolve()

    scelte = [r for r in righe if not a.solo or r["id"] == a.solo]
    if not scelte:
        print(f"id sconosciuto: {a.solo}", file=sys.stderr)
        return 2
    if a.elenco:
        for r in scelte:
            print(f'{r["id"]}\t{r["file"]}')
        return 0
    if a.verifica:
        totale = 0
        for r in scelte:
            problemi = problemi_riga(r, origine, uscita, config)
            totale += len(problemi)
            print(f'{"OK  " if not problemi else "DIFF"} {r["id"]}')
            for p in problemi:
                print(f"     {p}")
        return 1 if totale else 0

    oggi = date.today().isoformat()
    errori = 0
    with tempfile.TemporaryDirectory(prefix="ingresso-fonti-profilo-") as tmpprof:
        profilo = a.profilo or Path(tmpprof)
        for r in scelte:
            try:
                contenuto = costruisci(r, origine, config, a.soffice, profilo, oggi)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
                print(f'errore {r["id"]}: {e}', file=sys.stderr)
                errori += 1
                continue
            destinazione = uscita / (r.get("destinazione") or f'{r["id"]}.md')
            if destinazione.exists() and senza_data_conversione(destinazione.read_text(encoding="utf-8")) == senza_data_conversione(contenuto):
                print(f"invariato {destinazione}")
                continue
            destinazione.parent.mkdir(parents=True, exist_ok=True)
            destinazione.write_text(contenuto, encoding="utf-8")
            print(f"scritto   {destinazione}")
    return 1 if errori else 0


if __name__ == "__main__":
    sys.exit(main())
