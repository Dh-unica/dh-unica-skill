"""Indice delle impronte delle immagini, condiviso tra le skill di dh-dati.

Per ogni immagine (e per i fotogrammi dei video) calcola un'impronta percettiva (dHash 16x16 e pHash 8x8) e
le caratteristiche ORB, le tiene in una cache su disco e permette di cercare le immagini più somiglianti
(`distanze`) o coerenti per punti caratteristici (`orb_inlier`, con RANSAC). Niente servizi esterni, niente
GPU. Lo usano `trascrizione-video` (scene e riprese) e `abbinamento-immagini` (foto e doppioni).

Dipendenze: numpy, Pillow, imagehash, opencv-python-headless (le porta `uv run --script`).
Non modifica né sposta i file d'origine.
"""
from __future__ import annotations

import hashlib
import os
import pickle
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

ESTENSIONI_IMMAGINE = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif"}
ESTENSIONI_VIDEO = {".mp4", ".mpg", ".avi", ".mov", ".mkv"}

def esegui(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"errore in {' '.join(cmd[:3])}...: {r.stderr[-400:]}")
    return r.stderr + r.stdout


def durata(video: Path) -> float:
    out = esegui(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                  "-of", "csv=p=0", str(video)])
    return float(out.strip().splitlines()[-1])

# ---------------------------------------------------------------- impronte

def _hash_da_immagine(im: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """dHash 16x16 (256 bit) e pHash 8x8 (64 bit) come vettori di bool."""
    import imagehash
    g = im.convert("L")
    d = imagehash.dhash(g, hash_size=16).hash.flatten()
    p = imagehash.phash(g, hash_size=8).hash.flatten()
    return d, p


def caratteristiche_orb(grigio: np.ndarray):
    """Punti ORB (coordinate e descrittori) su un'immagine in grigi di lato massimo 640."""
    import cv2
    orb = cv2.ORB_create(nfeatures=1000)
    kp, de = orb.detectAndCompute(grigio, None)
    if de is None or len(kp) < 10:
        return None
    return np.float32([k.pt for k in kp]), de


def analizza(percorso: str):
    """Impronta, dimensioni e caratteristiche ORB di un file immagine."""
    try:
        with Image.open(percorso) as im:
            im.draft("RGB", (1280, 1280))  # lettura veloce dei JPEG grandi
            dim = im.size
            im.load()
            h = _hash_da_immagine(im)
            g = im.convert("L")
            g.thumbnail((640, 640))
            return percorso, h, dim, caratteristiche_orb(np.array(g))
    except Exception:
        return percorso, None, (0, 0), None


def fotogrammi_video(video: Path, passo: float, cartella: Path, larghezza: int = 480) -> list[tuple[float, Path]]:
    """Estrae un fotogramma ogni `passo` secondi e restituisce (tempo, file)."""
    cartella.mkdir(parents=True, exist_ok=True)
    modello = cartella / "f%05d.jpg"
    if not list(cartella.glob("f*.jpg")):
        esegui(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                f"fps=1/{passo},scale={larghezza}:-2", "-q:v", "4", str(modello)])
    files = sorted(cartella.glob("f*.jpg"))
    return [(i * passo, f) for i, f in enumerate(files)]

def sigla(testo: str) -> str:
    return hashlib.sha1(testo.encode()).hexdigest()[:10]


# ---------------------------------------------------------------- 2. candidati

def costruisci_indice(cartelle_img: list[Path], cartelle_video: list[Path], passo: float,
                      min_byte: int, lavoro: Path) -> list[dict]:
    cache = lavoro / "indice.pkl"
    # la chiave non dipende dalle cartelle: aggiungere una cartella non fa rifare le impronte già fatte
    chiave = sigla(f"v2|{passo}|{min_byte}")
    vecchio: dict = {}
    if cache.exists():
        with open(cache, "rb") as fh:
            vecchio = pickle.load(fh)
    if vecchio.get("chiave") != chiave:
        vecchio = {"chiave": chiave, "voci": {}}
    voci: dict = vecchio["voci"]

    # immagini
    files = []
    for c in cartelle_img:
        for p in sorted(c.rglob("*")):
            if p.suffix.lower() in ESTENSIONI_IMMAGINE and p.is_file() and p.stat().st_size >= min_byte:
                files.append(p)
    nuovi = [str(p) for p in files if str(p) not in voci or voci[str(p)]["mtime"] != p.stat().st_mtime]
    if nuovi:
        print(f"impronte di {len(nuovi)} immagini (su {len(files)})...", file=sys.stderr)
        with ProcessPoolExecutor() as ex:
            for perc, h, dim, orb in ex.map(analizza, nuovi, chunksize=8):
                if h is None:
                    continue
                voci[perc] = {"tipo": "immagine", "tempo": None, "dhash": h[0], "phash": h[1],
                              "dim": dim, "mtime": Path(perc).stat().st_mtime, "orb": orb}
    # video
    for c in cartelle_video:
        for v in sorted(c.rglob("*")):
            if v.suffix.lower() not in ESTENSIONI_VIDEO or not v.is_file():
                continue
            marca = f"{v}@{v.stat().st_mtime}"
            if marca in voci:
                continue
            cart = lavoro / "frame-candidati" / sigla(str(v))
            print(f"fotogrammi di {v.name}...", file=sys.stderr)
            fr = fotogrammi_video(v, passo, cart)
            with ProcessPoolExecutor() as ex:
                for (t, f), (_, h, dim, orb) in zip(fr, ex.map(analizza, [str(f) for _, f in fr], chunksize=8)):
                    if h is None:
                        continue
                    voci[f"{v}#{t:.1f}"] = {"tipo": "video", "tempo": t, "file": str(v), "dhash": h[0],
                                           "phash": h[1], "dim": dim, "mtime": 0, "frame": str(f), "orb": orb}
            voci[marca] = {"tipo": "marca"}
    vecchio["voci"] = voci
    with open(cache, "wb") as fh:
        pickle.dump(vecchio, fh)
    # dell'indice si usano solo i file sotto le cartelle richieste
    radici_img = [str(c.resolve()) + os.sep for c in cartelle_img]
    radici_vid = [str(c.resolve()) + os.sep for c in cartelle_video]
    out = []
    for k, v in voci.items():
        if v["tipo"] == "marca":
            continue
        radici, perc = (radici_img, k) if v["tipo"] == "immagine" else (radici_vid, v["file"])
        if any(str(Path(perc).resolve()).startswith(r) for r in radici):
            out.append({"chiave": k, **v})
    return out

# ---------------------------------------------------------------- 3. abbinamento

def distanze(d: np.ndarray, p: np.ndarray, indice: list[dict]) -> np.ndarray:
    """Somiglianza 0..1 = 1 - (hamming dHash/256 * 0.7 + hamming pHash/64 * 0.3)."""
    D = np.stack([e["dhash"] for e in indice])
    P = np.stack([e["phash"] for e in indice])
    hd = (D != d).sum(axis=1) / 256.0
    hp = (P != p).sum(axis=1) / 64.0
    return 1.0 - (0.7 * hd + 0.3 * hp)


def orb_inlier(qa, cb) -> int:
    """Corrispondenze ORB coerenti (test del rapporto + RANSAC con omografia) tra due immagini."""
    import cv2
    if qa is None or cb is None:
        return 0
    pa, da = qa
    pb, db = cb
    bf = cv2.BFMatcher(cv2.NORM_HAMMING)
    buone = []
    for c in bf.knnMatch(da, db, k=2):
        if len(c) == 2 and c[0].distance < 0.75 * c[1].distance:
            buone.append(c[0])
    if len(buone) < 12:
        return 0
    src = pa[[m.queryIdx for m in buone]].reshape(-1, 1, 2)
    dst = pb[[m.trainIdx for m in buone]].reshape(-1, 1, 2)
    # trasformazione di similitudine (scala, rotazione, spostamento): meno gradi di libertà
    # dell'omografia, quindi meno falsi positivi su immagini povere di dettagli
    m, mask = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=4.0)
    if m is None:
        return 0
    scala = float(np.hypot(m[0, 0], m[1, 0]))
    return int(mask.sum()) if 0.1 < scala < 10 else 0
