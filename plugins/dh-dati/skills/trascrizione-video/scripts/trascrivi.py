#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "faster-whisper>=1.1,<2",
#     "nvidia-cublas-cu12",
#     "nvidia-cudnn-cu12>=9,<10",
#     "numpy",
# ]
# ///
"""Trascrive il parlato di un video o di una registrazione con Whisper sulla GPU locale (large-v3 se non si indica altro).

Scrive un file Markdown con intestazione YAML e i minuti [mm:ss] per segmento e un file
WebVTT. Il generato in automatico resta etichettato «non verificato» finché una persona (o il
persona, contro il copione) non lo controlla. Non sposta né modifica il file d'origine.

Esempi:
    trascrivi.py capitolo.mpg --id capitolo-04 --sha256 <hash dal catalogo> \\
        --md trascrizione.md --vtt sottotitoli.vtt --glossario "Nome1, Toponimo2, parola rara"
    trascrivi.py ripresa.MP4 --md /tmp/ripresa.md     # solo il Markdown

Se non c'è parlato (zero segmenti), il Markdown lo dice e il .vtt non viene scritto.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sostituzioni_parlato  # noqa: E402

NOTA_NON_VERIFICATO = "generato con Whisper large-v3, non verificato"
# Campi di verifica (#58, regola C3): chi ha prodotto il testo e se una persona l'ha controllato.
# Una persona che ascolta il video aggiunge a mano «verifica: persona: Nome, data, che cosa» in testa al
# .md e nel blocco «NOTE verifica:» del .vtt; lo script non la scrive mai da solo.
PRODOTTO_DA = "programma (Whisper, faster-whisper)"
VERIFICA = "nessuna"


def assicura_librerie_cuda() -> None:
    """ctranslate2 apre cuBLAS e cuDNN con dlopen: servono in LD_LIBRARY_PATH già all'avvio."""
    cartelle = []
    for modulo in ("nvidia.cublas", "nvidia.cudnn"):
        spec = importlib.util.find_spec(modulo)
        posizioni = (spec.submodule_search_locations or []) if spec else []
        cartelle += [str(Path(p) / "lib") for p in posizioni if (Path(p) / "lib").is_dir()]
    attuale = [p for p in os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep) if p]
    mancanti = [c for c in cartelle if c not in attuale]
    if mancanti and "_TRASCRIVI_RILANCIO" not in os.environ:
        env = {**os.environ, "LD_LIBRARY_PATH": os.pathsep.join(mancanti + attuale), "_TRASCRIVI_RILANCIO": "1"}
        os.execve(sys.executable, [sys.executable, *sys.argv], env)


def durata_file(f: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def estrai_wav(f: Path, wav: Path) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(f), "-vn",
                    "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], check=True)


def leggi_wav(wav: Path):
    import wave

    import numpy as np

    with wave.open(str(wav), "rb") as w:
        grezzi = w.readframes(w.getnframes())
    return np.frombuffer(grezzi, dtype=np.int16).astype(np.float32) / 32768.0


def trascrivi(wav: Path, lingua: str, glossario: str | None, nome_modello: str = "large-v3"):
    import ctranslate2
    from faster_whisper import WhisperModel

    dispositivo, calcolo = ("cuda", "float16") if ctranslate2.get_cuda_device_count() > 0 else ("cpu", "int8")
    print(f"Modello {nome_modello} su {dispositivo}", flush=True)
    t0 = time.monotonic()
    modello = WhisperModel(nome_modello, device=dispositivo, compute_type=calcolo)
    t_carico = time.monotonic() - t0
    t1 = time.monotonic()
    segmenti, _ = modello.transcribe(leggi_wav(wav), language=lingua, beam_size=5, vad_filter=True,
                                     vad_parameters={"min_silence_duration_ms": 500}, hotwords=glossario,
                                     condition_on_previous_text=False)  # evita i cicli e le frasi ripetute
    risultato = []
    for s in segmenti:
        if s.text.strip():
            risultato += spezza(s.start, s.end, s.text.strip())
    return risultato, t_carico, time.monotonic() - t1, dispositivo


def spezza(inizio, fine, testo, massimo=84):
    """Un segmento più lungo di `massimo` caratteri si divide in sottotitoli di lunghezza simile; i
    tempi si ripartiscono in proporzione ai caratteri (i tempi per parola di Whisper si allungano
    dentro le pause e non sono più affidabili di così)."""
    n = -(-len(testo) // massimo)
    if n <= 1:
        return [(inizio, fine, testo)]
    parole, gruppi, corrente = testo.split(), [], []
    obiettivo = len(testo) / n
    for w in parole:
        if corrente and len(gruppi) < n - 1 and len(" ".join(corrente + [w])) > obiettivo:
            gruppi.append(" ".join(corrente))
            corrente = []
        corrente.append(w)
    gruppi.append(" ".join(corrente))
    durata, pos, risultato = fine - inizio, 0, []
    for g in gruppi:
        risultato.append((inizio + durata * pos / len(testo), inizio + durata * (pos + len(g)) / len(testo), g))
        pos += len(g) + 1
    return risultato


def mmss(s: float) -> str:
    s = int(s)
    return f"{s // 60:02d}:{s % 60:02d}"


def vtt_ts(s: float) -> str:
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def scrivi_vtt(p: Path, segmenti, nota: str, sostituzioni: str = "") -> None:
    righe = ["WEBVTT", "", f"NOTE {nota}", "", f"NOTE prodotto_da: {PRODOTTO_DA}", "", f"NOTE verifica: {VERIFICA}", ""]
    if sostituzioni:
        righe += [f"NOTE sostituzioni dopo la trascrizione: {sostituzioni}", ""]
    for i, (a, b, t) in enumerate(segmenti, 1):
        righe += [str(i), f"{vtt_ts(a)} --> {vtt_ts(b)}", t, ""]
    p.write_text("\n".join(righe), encoding="utf-8")


def scrivi_md(p: Path, a, segmenti, durata, t_tot, t_trascr, dispositivo) -> None:
    glossario = a.glossario.replace('"', "'") if a.glossario else ""
    testa = ["---", f"id: {a.id}", f"file_origine: \"{a.origine_catalogo or a.file}\"",
             f"sha256: {a.sha256 or 'non indicato'}", f"durata: \"{mmss(durata)}\" ({durata:.2f} s)".replace('" (', '" # ('),
             f"lingua: {a.lingua}", f"modello: Whisper {a.modello} (faster-whisper, float16)" if dispositivo == "cuda"
             else f"modello: Whisper {a.modello} (faster-whisper, CPU int8)",
             f"parole_suggerite: \"{glossario}\"" if glossario else "parole_suggerite: nessuna",
             *([f"sostituzioni: \"{a.sostituzioni_nota.replace(chr(34), chr(39))}\""] if getattr(a, "sostituzioni_nota", "") else []),
             f"segmenti: {len(segmenti)}", f"tempo_elaborazione: \"{t_tot:.0f} s ({t_tot / (durata / 60):.1f} s per minuto di video)\"",
             f"data: {dt.date.today().isoformat()}",
             "stato: generato in automatico, non verificato",
             f"prodotto_da: \"{PRODOTTO_DA}\"", f"verifica: {VERIFICA}",
             "---", ""]
    corpo =[f"# {a.titolo or a.id}", ""]
    if segmenti:
        corpo += [f"[{mmss(s)}] {t}" for s, _, t in segmenti]
    else:
        corpo += ["Nessun parlato riconosciuto: la traccia contiene solo rumore ambientale (Whisper large-v3 con filtro VAD, zero segmenti)."]
    p.write_text("\n".join(testa + corpo) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path, help="video o audio da trascrivere (si legge soltanto)")
    ap.add_argument("--id", help="identificativo (default: nome del file)")
    ap.add_argument("--titolo")
    ap.add_argument("--sha256", help="checksum dal catalogo")
    ap.add_argument("--origine-catalogo", help="percorso relativo come nel catalogo (default: il file dato)")
    ap.add_argument("--md", type=Path, required=True, help="Markdown di uscita")
    ap.add_argument("--vtt", type=Path, help="WebVTT di uscita (non scritto se non c'è parlato)")
    ap.add_argument("--lingua", default="it")
    ap.add_argument("--glossario", help="parole da suggerire a Whisper (nomi propri, toponimi); va dichiarato")
    ap.add_argument("--sostituisci", action="append", default=[], metavar="SBAGLIATO=GIUSTO",
                    help="sostituzione dopo Whisper, a parole intere (ripetibile); si conta e si dichiara")
    ap.add_argument("--nota-vtt", default=NOTA_NON_VERIFICATO, help="testo della riga NOTE del .vtt")
    ap.add_argument("--modello", default="large-v3", help="modello Whisper (default large-v3)")
    a = ap.parse_args()
    a.id = a.id or a.file.stem
    try:
        coppie = sostituzioni_parlato.coppie_da_argomenti(a.sostituisci)
    except ValueError as e:
        ap.error(str(e))
    assicura_librerie_cuda()
    durata = durata_file(a.file)
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        estrai_wav(a.file, wav)
        segmenti, t_carico, t_trascr, dispositivo = trascrivi(wav, a.lingua, a.glossario, a.modello)
    t_tot = time.monotonic() - t0
    segmenti, conteggi = sostituzioni_parlato.applica(segmenti, coppie)
    a.sostituzioni_nota = sostituzioni_parlato.descrivi(conteggi, coppie)
    a.md.parent.mkdir(parents=True, exist_ok=True)
    scrivi_md(a.md, a, segmenti, durata, t_tot, t_trascr, dispositivo)
    if a.vtt and segmenti:
        scrivi_vtt(a.vtt, segmenti, a.nota_vtt, a.sostituzioni_nota)
    if a.sostituzioni_nota:
        print(f"Sostituzioni: {a.sostituzioni_nota}", flush=True)
    print(f"{len(segmenti)} segmenti, durata {durata:.1f} s, caricamento modello {t_carico:.0f} s, "
          f"trascrizione {t_trascr:.0f} s, totale {t_tot:.0f} s ({t_tot / (durata / 60):.1f} s/min)", flush=True)


if __name__ == "__main__":
    main()
