#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "pillow",
#     "numpy",
#     "imagehash",
#     "opencv-python-headless",
# ]
# ///
"""Riconosce quali immagini e quali riprese compaiono in ogni scena di un video.

Passi (ognuno si può rifare, i risultati intermedi stanno in --lavoro):
  1. scene: cambi di scena con ffmpeg (select='gt(scene,S)') uniti a un campionamento regolare
     (1 fotogramma al secondo), perché le dissolvenze non superano la soglia. Tre fotogrammi
     chiave per scena (al 20, 50 e 80%).
  2. candidati: immagini dei percorsi indicati (JPG, PNG, TIFF...) e fotogrammi, uno ogni
     --passo secondi, dei video indicati (render e riprese convertiti in H.264). Per ognuno
     una impronta percettiva (dHash 16x16 e pHash) calcolata una volta sola e tenuta in cache.
  3. abbinamento: per ogni fotogramma chiave si cercano i candidati più vicini per impronta;
     sui primi --top si fa il confronto di caratteristiche ORB con RANSAC (utile per immagini
     ritagliate, ingrandite, in panoramica o incorporate in una slide). Niente servizi esterni.
  4. tabella CSV: scena, inizio, fine, fotogramma, file_trovato, tipo, somiglianza, metodo,
     segnatura, parlato, verificato, note. Gli abbinamenti automatici hanno verificato=no.

L'esito automatico è solo una proposta: va controllato guardando fotogramma e candidato.
Lo script non modifica né sposta i file d'origine. È idempotente: rilanciato sugli stessi
ingressi riscrive gli stessi file (la cache delle impronte si riusa se i file non cambiano).

Esempio:
    riconosci.py capitolo.mpg --media /cartella/dei/media --immagini /cartella/dei/media/immagini \\
        --video /cartella/dei/media/video /cartella/dei/media/render \\
        --vtt sottotitoli.vtt --lavoro lavoro/capitolo --cache lavoro/indice --uscita scene.csv

Sottocomandi con -p/--solo-scene: si ferma dopo le scene e scrive solo l'elenco.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import configurazione  # stessa cartella: configurazione.escluso()

Image.MAX_IMAGE_PIXELS = None

# l'indice delle impronte sta nel modulo condiviso del plugin (scripts/ accanto a skills/)
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from indice_immagini import (ESTENSIONI_IMMAGINE, ESTENSIONI_VIDEO, _hash_da_immagine, analizza,  # noqa: E402,F401
                             caratteristiche_orb, costruisci_indice, distanze, durata, esegui,
                             fotogrammi_video, orb_inlier, sigla)

COLONNE = ["scena", "inizio", "fine", "fotogramma", "file_trovato", "tipo", "somiglianza",
           "metodo", "segnatura", "parlato", "verificato", "note"]


# ---------------------------------------------------------------- tempi e comandi

def mmss(t: float) -> str:
    t = max(0.0, t)
    return f"{int(t // 60):02d}:{t % 60:05.2f}"




# ---------------------------------------------------------------- 1. scene


def raffina(video: Path, a: float, b: float) -> float:
    """Tra a e b (un secondo) cerca a 10 fotogrammi al secondo dove l'impronta cambia di più."""
    with tempfile.TemporaryDirectory() as tmp:
        esegui(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(a, 0):.2f}", "-t", f"{b - a + 0.1:.2f}",
                "-i", str(video), "-vf", "fps=10,scale=360:-2", "-q:v", "3", f"{tmp}/r%03d.jpg"])
        fs = sorted(Path(tmp).glob("r*.jpg"))
        hs = []
        for f in fs:
            with Image.open(f) as im:
                hs.append(_hash_da_immagine(im)[0])
    if len(hs) < 2:
        return b
    salti = [int((hs[i] != hs[i - 1]).sum()) for i in range(1, len(hs))]
    k = int(np.argmax(salti)) + 1
    return max(a, 0) + k / 10.0


def trova_scene(video: Path, soglia: float, salto_hash: int, minima: float, lavoro: Path) -> list[tuple[float, float]]:
    """Unisce i cambi di scena di ffmpeg e i salti di impronta tra fotogrammi a 1 al secondo."""
    dur = durata(video)
    cut = []
    out = esegui(["ffmpeg", "-i", str(video), "-vf", f"select='gt(scene,{soglia})',showinfo",
                  "-f", "null", "-"])
    for m in re.finditer(r"pts_time:([0-9.]+)", out):
        cut.append(float(m.group(1)))
    camp = lavoro / "campionamento-1s"
    camp.mkdir(parents=True, exist_ok=True)
    if len(list(camp.glob("c*.jpg"))) < int(dur):
        for f in camp.glob("c*.jpg"):
            f.unlink()
        esegui(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", "fps=1,scale=360:-2",
                "-q:v", "3", str(camp / "c%04d.jpg")])
    hs = []
    for f in sorted(camp.glob("c*.jpg")):
        with Image.open(f) as im:
            hs.append(_hash_da_immagine(im)[0])
    for i in range(1, len(hs)):
        if int((hs[i] != hs[i - 1]).sum()) >= salto_hash:
            cut.append(raffina(video, float(i) - 1.0, float(i)))
    cut = sorted(c for c in cut if 0.3 < c < dur - 0.3)
    # unisce tagli vicini (dissolvenze: ffmpeg ne trova più d'uno)
    uniti: list[float] = []
    for c in cut:
        if not uniti or c - uniti[-1] > minima:
            uniti.append(c)
    bordi = [0.0] + uniti + [dur]
    return [(bordi[i], bordi[i + 1]) for i in range(len(bordi) - 1)]


def fotogrammi_chiave(video: Path, scene, cartella: Path) -> dict[int, list[tuple[float, Path]]]:
    cartella.mkdir(parents=True, exist_ok=True)
    res: dict[int, list[tuple[float, Path]]] = {}
    for n, (a, b) in enumerate(scene, 1):
        res[n] = []
        for k, frac in enumerate((0.2, 0.5, 0.8)):
            t = a + (b - a) * frac
            f = cartella / f"scena{n:02d}_{k}.jpg"
            if not f.exists():
                esegui(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
                        "-frames:v", "1", "-q:v", "2", str(f)])
            res[n].append((t, f))
    return res



_INDICE_ORB: list = []
BLOCCO = 100


def _init_orb(lista):
    global _INDICE_ORB
    _INDICE_ORB = lista


def _orb_blocco(arg):
    qa, i0 = arg
    return np.array([orb_inlier(qa, o) for o in _INDICE_ORB[i0:i0 + BLOCCO]], dtype=int)


def uniforme(f: Path, dev_max: float = 10.0) -> bool:
    """Fotogramma quasi uniforme (nero o bianco): l'impronta lì non dice nulla."""
    with Image.open(f) as im:
        return float(np.asarray(im.convert("L"), dtype=float).std()) < dev_max


def abbina_scena(chiavi: list[tuple[float, Path]], indice: list[dict], pool, top: int,
                 soglia_hash: float, soglia_orb: int) -> dict:
    """Miglior candidato per la scena, sui tre fotogrammi chiave (impronta, poi ORB su tutti)."""
    if all(uniforme(f) for _, f in chiavi):
        return {"e": None, "sim": 0.0, "metodo": "uniforme", "orb": 0, "t": chiavi[1][0], "candidati": []}
    n = len(indice)
    sim = np.zeros(n)
    inl = np.zeros(n, dtype=int)
    tt = np.zeros(n)
    for t, f in chiavi:
        if uniforme(f):
            continue
        with Image.open(f) as im:
            d, p = _hash_da_immagine(im)
            g = im.convert("L")
            g.thumbnail((640, 640))
            qa = caratteristiche_orb(np.array(g))
        s = distanze(d, p, indice)
        migliore = s > sim
        sim = np.where(migliore, s, sim)
        tt = np.where(migliore, t, tt)
        if qa is not None:
            parti = list(pool.map(_orb_blocco, [(qa, i) for i in range(0, n, BLOCCO)]))
            inl = np.maximum(inl, np.concatenate(parti))
    i_s, i_o = int(np.argmax(sim)), int(np.argmax(inl))
    ordine = [indice[i] for i in list(np.argsort(-sim)[:top])]
    if os.environ.get("RICONOSCI_DEBUG"):
        for i in np.argsort(-inl)[:5]:
            e = indice[i]
            print("  ORB", int(inl[i]), f"{sim[i]:.2f}", Path(e.get("file", e["chiave"])).name, e["tempo"], file=sys.stderr)
    if sim[i_s] >= soglia_hash:
        return {"e": indice[i_s], "sim": float(sim[i_s]), "metodo": "dhash+phash", "orb": int(inl[i_s]),
                "t": float(tt[i_s]), "candidati": ordine}
    if inl[i_o] >= soglia_orb:
        return {"e": indice[i_o], "sim": float(sim[i_o]), "metodo": "orb", "orb": int(inl[i_o]),
                "t": float(tt[i_o]), "candidati": ordine}
    return {"e": None, "sim": float(sim[i_s]), "metodo": "nessuno", "orb": int(inl[i_o]),
            "t": float(tt[i_s]), "candidati": [indice[i_o]] + ordine}


# ---------------------------------------------------------------- metadati

def leggi_vtt(percorso: Path | None) -> list[tuple[float, float, str]]:
    if not percorso or not percorso.exists():
        return []
    righe = percorso.read_text(encoding="utf-8").splitlines()
    cues, i = [], 0
    pat = re.compile(r"(\d+):(\d+):([\d.]+) --> (\d+):(\d+):([\d.]+)")
    while i < len(righe):
        m = pat.match(righe[i])
        if m:
            a = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
            b = int(m[4]) * 3600 + int(m[5]) * 60 + float(m[6])
            testo = []
            i += 1
            while i < len(righe) and righe[i].strip():
                testo.append(righe[i].strip())
                i += 1
            cues.append((a, b, " ".join(testo)))
        i += 1
    return cues


def parlato(cues, a: float, b: float) -> str:
    return " ".join(t for (x, y, t) in cues if x < b and y > a)


def leggi_mappa_fonti(percorso: Path | None) -> tuple[dict[str, str], dict[str, str]]:
    """CSV facoltativo con colonne `file` (nome del file), `segnatura` e `tipo`: segnature e tipi per nome."""
    segn, tipi = {}, {}
    if percorso and percorso.exists():
        with open(percorso, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("segnatura"):
                    segn[r["file"]] = r["segnatura"]
                if r.get("tipo"):
                    tipi[r["file"]] = r["tipo"]
    return segn, tipi


# ---------------------------------------------------------------- principale

def relativo(p: Path, radice: Path) -> str:
    """Percorso relativo alla radice del progetto quando possibile (la tabella resta portabile)."""
    try:
        return str(p.resolve().relative_to(radice.resolve()))
    except ValueError:
        return str(p)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path, help="video da analizzare (anche un .mpg o un .avi)")
    ap.add_argument("--immagini", type=Path, nargs="*", default=[],
                    help="cartelle di immagini candidate (ricorsivo), per esempio la cartella delle immagini d'archivio")
    ap.add_argument("--video-candidati", "--video", dest="vc", type=Path, nargs="*", default=[],
                    help="cartelle di video/render candidati (H.264 convertiti)")
    ap.add_argument("--media", type=Path, default=Path("."),
                    help="radice dei media: i percorsi nella tabella sono relativi a questa cartella")
    ap.add_argument("--mappa-fonti", type=Path,
                    help="CSV facoltativo (file,segnatura,tipo) per riempire segnatura e tipo dei file trovati")
    ap.add_argument("--cache", type=Path,
                    help="cartella dell'indice delle impronte, condivisa tra i capitoli (default: --lavoro)")
    ap.add_argument("--vtt", type=Path, help="sottotitoli per la colonna parlato")
    ap.add_argument("--uscita", type=Path, required=True, help="CSV delle scene")
    ap.add_argument("--lavoro", type=Path, required=True,
                    help="cartella di lavoro (cache, fotogrammi; fuori da Git)")
    ap.add_argument("--soglia-scena", type=float, default=0.1,
                    help="soglia ffmpeg scene (0.3 trova 2 tagli su 10: le dissolvenze non la superano)")
    ap.add_argument("--salto-hash", type=int, default=95,
                    help="bit di dHash (su 256) di differenza tra fotogrammi a 1 s per un taglio")
    ap.add_argument("--scena-minima", type=float, default=1.5, help="secondi: tagli più vicini si uniscono")
    ap.add_argument("--passo", type=float, default=1.0, help="secondi tra i fotogrammi dei video candidati")
    ap.add_argument("--min-byte", type=int, default=15_000, help="ignora immagini più piccole")
    ap.add_argument("--top", type=int, default=6, help="candidati da riportare nelle note")
    ap.add_argument("--soglia-hash", type=float, default=0.88, help="somiglianza per accettare l'impronta")
    ap.add_argument("--soglia-orb", type=int, default=30, help="corrispondenze ORB coerenti per accettare")
    ap.add_argument("--escludi", nargs="*", default=[],
                    help="nomi di file da escludere dai candidati (il video stesso e i suoi montaggi)")
    ap.add_argument("--solo-scene", "-p", action="store_true", help="si ferma dopo le scene")
    ap.add_argument("--scene-file", type=Path,
                    help="CSV inizio,fine con le scene da usare al posto del rilevamento")
    a = ap.parse_args()

    if not a.video.exists():
        sys.exit(f"manca {a.video}")
    a.lavoro.mkdir(parents=True, exist_ok=True)
    if a.scene_file:
        with open(a.scene_file, newline="") as fh:
            scene = [(float(r[0]), float(r[1])) for r in csv.reader(fh) if r and not r[0].startswith("#")]
    else:
        scene = trova_scene(a.video, a.soglia_scena, a.salto_hash, a.scena_minima, a.lavoro)
    print(f"{len(scene)} scene: " + " ".join(mmss(s[0]) for s in scene), file=sys.stderr)
    chiavi = fotogrammi_chiave(a.video, scene, a.lavoro / "chiave")
    if a.solo_scene:
        with open(a.lavoro / "scene.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            for s in scene:
                w.writerow([f"{s[0]:.2f}", f"{s[1]:.2f}"])
        return

    cache = a.cache or a.lavoro
    cache.mkdir(parents=True, exist_ok=True)
    indice = costruisci_indice(a.immagini, a.vc, a.passo, a.min_byte, cache)
    indice = [e for e in indice
              if not configurazione.escluso(e["file"] if e["tipo"] == "video" else e["chiave"], a.escludi)]
    print(f"{len(indice)} candidati in indice", file=sys.stderr)
    cues = leggi_vtt(a.vtt)
    segn, tipi = leggi_mappa_fonti(a.mappa_fonti)

    righe = []
    pool = ProcessPoolExecutor(initializer=_init_orb, initargs=([e.get("orb") for e in indice],))
    for n, (ini, fine) in enumerate(scene, 1):
        r = abbina_scena(chiavi[n], indice, pool, a.top, a.soglia_hash, a.soglia_orb)
        e = r["e"]
        if e is None:
            trovato, tipo = "", ""
            nota = ("fotogramma quasi uniforme (nero o bianco): impronta non significativa"
                    if r["metodo"] == "uniforme"
                    else f"nessun abbinamento; miglior impronta {r['sim']:.2f}, ORB {r['orb']}")
            if r["candidati"]:
                c = r["candidati"][0]
                nota += f"; il più vicino era {Path(c['file'] if c['tipo'] == 'video' else c['chiave']).name}"
        else:
            if e["tipo"] == "video":
                nomef = Path(e["file"])
                trovato = f"{relativo(nomef, a.media)}@{mmss(e['tempo'])}"
                tipo = "frame video"
            else:
                nomef = Path(e["chiave"])
                trovato = relativo(nomef, a.media)
                tipo = tipi.get(nomef.name, "immagine")
            tipo = f"{tipi.get(nomef.name, tipo)}" if e["tipo"] == "video" else tipo
            nota = f"ORB {r['orb']} corrispondenze" if r["metodo"] == "orb" else f"ORB {r['orb']}"
        s = nomef.name if e else ""
        righe.append({
            "scena": n, "inizio": mmss(ini), "fine": mmss(fine),
            "fotogramma": str(chiavi[n][1][1].relative_to(a.lavoro) if chiavi[n][1][1].is_relative_to(a.lavoro) else chiavi[n][1][1]),
            "file_trovato": trovato, "tipo": tipo, "somiglianza": f"{r['sim']:.3f}",
            "metodo": r["metodo"] if e else "nessuno", "segnatura": segn.get(s, ""),
            "parlato": parlato(cues, ini, fine), "verificato": "no", "note": nota,
        })
    a.uscita.parent.mkdir(parents=True, exist_ok=True)
    with open(a.uscita, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLONNE)
        w.writeheader()
        w.writerows(righe)
    print(f"scritto {a.uscita} ({len(righe)} scene)", file=sys.stderr)


if __name__ == "__main__":
    main()
