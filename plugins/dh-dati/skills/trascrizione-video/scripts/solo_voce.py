#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""Rifà un video con la sola voce narrante, senza la musica (per esempio perché la musica non è riutilizzabile).

Se la voce esiste a parte come file audio, ma nel video il parlato è rimontato (silenzi più lunghi e ritardo
non costante), lo script ricostruisce la traccia a tratti: ogni tratto della voce è messo sulla linea del tempo del video con il suo ritardo, e
il flusso video si copia senza ricodificarlo. Gli originali si leggono soltanto.

Esempio:

    solo_voce.py --video capitolo.mp4 --voce voce-narrante.wav --uscita capitolo-voce.mp4 \\
        --tratti 0:5.92,6.9:6.48,10.4:6.10
    solo_voce.py ... --verifica     # misura anche lo scarto su tre punti del parlato

I tratti `--tratti inizio:ritardo,...` sono in secondi: `inizio` è il punto della voce (in un silenzio)
da cui vale il ritardo, `ritardo` è quanto si sposta in avanti nel video. Idempotente: se l'uscita è
più recente di video e voce non rifà nulla (`--forza` per rifarla).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 44100
# La voce registrata a parte è di solito molto più bassa del video con la musica (-35 LUFS contro -14): la si porta a -18 LUFS
# con un solo passaggio di loudnorm, e il picco non supera -1,5 dBFS.
FILTRO_LIVELLO = "loudnorm=I=-18:TP=-1.5:LRA=11"
DISSOLVENZA = 0.015  # s, per non fare click ai tagli


def esegui(cmd: list[str]) -> bytes:
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        sys.exit(f"errore: {' '.join(cmd[:3])}…\n{r.stderr.decode(errors='replace')[-600:]}")
    return r.stdout


def leggi_mono(percorso: Path, sr: int = SR) -> np.ndarray:
    """Decodifica qualunque file audio in float32 mono a `sr` Hz."""
    dati = esegui(["ffmpeg", "-v", "error", "-i", str(percorso), "-vn", "-ac", "1", "-ar", str(sr),
                   "-f", "f32le", "-"])
    return np.frombuffer(dati, np.float32)


def durata(percorso: Path) -> float:
    return float(esegui(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                         "-of", "csv=p=0", str(percorso)]))


def tratti_da_testo(testo: str) -> list[tuple[float, float]]:
    tratti = sorted((float(a), float(b)) for a, b in (t.split(":") for t in testo.split(",")))
    if not tratti or tratti[0][0] != 0:
        sys.exit("il primo tratto deve cominciare a 0")
    return tratti


def costruisci(voce: np.ndarray, tratti: list[tuple[float, float]], lunghezza: float) -> np.ndarray:
    """Linea del tempo del video con la voce a tratti. Un tratto successivo copre la coda del precedente."""
    out = np.zeros(int(lunghezza * SR), np.float32)
    f = int(DISSOLVENZA * SR)
    for k, (inizio, ritardo) in enumerate(tratti):
        fine = tratti[k + 1][0] if k + 1 < len(tratti) else len(voce) / SR
        a, b = int(inizio * SR), int(fine * SR)
        pezzo = voce[a:b].copy()
        # la coda del tratto può sovrapporsi al successivo: si accorcia al suo inizio, in un silenzio
        if k + 1 < len(tratti):
            fine_video = (inizio + ritardo) + (fine - inizio)
            inizio_succ = tratti[k + 1][0] + tratti[k + 1][1]
            if fine_video > inizio_succ:
                pezzo = pezzo[: max(0, len(pezzo) - int((fine_video - inizio_succ) * SR))]
        if len(pezzo) > 2 * f:
            pezzo[:f] *= np.linspace(0, 1, f, dtype=np.float32)
            pezzo[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
        p = int((inizio + ritardo) * SR)
        e = min(len(out), p + len(pezzo))
        out[p:e] = pezzo[: e - p]
    return out


def scrivi_wav(percorso: Path, x: np.ndarray) -> None:
    with wave.open(str(percorso), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def scarto(a: np.ndarray, b: np.ndarray, centro: float, finestra: float = 3.0, massimo: float = 1.0) -> float:
    """Ritardo (s) con cui la finestra di `b` torna in `a` attorno a `centro`, per cross-correlazione."""
    s0 = int((centro - finestra / 2) * SR)
    seg = b[s0: s0 + int(finestra * SR)]
    m = int(massimo * SR)
    ref = a[max(0, s0 - m): s0 + len(seg) + m]
    n = 1 << int(np.ceil(np.log2(len(ref) + len(seg))))
    c = np.fft.irfft(np.fft.rfft(ref, n) * np.conj(np.fft.rfft(seg, n)), n)[: len(ref) - len(seg) + 1]
    return (int(c.argmax()) - (s0 - max(0, s0 - m))) / SR


def verifica(video: Path, nuovo: Path, punti: list[float]) -> float:
    """Scarto tra il parlato del video originale e quello del file nuovo su più punti (s)."""
    a, b = leggi_mono(video), leggi_mono(nuovo)
    peggiore = 0.0
    for p in punti:
        s = scarto(a, b, p)
        peggiore = max(peggiore, abs(s))
        print(f"  punto {p:5.1f} s: scarto {s:+.3f} s")
    return peggiore


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", type=Path, required=True, help="il video con la musica (le immagini e i tempi)")
    ap.add_argument("--voce", type=Path, required=True, help="la voce narrante senza musica (WAV del DVD)")
    ap.add_argument("--uscita", type=Path, required=True, help="il file nuovo (non sovrascrive il video)")
    ap.add_argument("--tratti", required=True, help="inizio:ritardo,… in secondi, misurati sul video")
    ap.add_argument("--forza", action="store_true", help="rifà il file anche se è aggiornato")
    ap.add_argument("--verifica", action="store_true", help="misura lo scarto su tre punti del parlato")
    ap.add_argument("--punti", default="15,35,65", help="secondi del video su cui misurare lo scarto")
    ap.add_argument("--soglia", type=float, default=0.2, help="scarto massimo accettato, in secondi")
    a = ap.parse_args()

    if a.uscita.resolve() == a.video.resolve():
        sys.exit("l'uscita non può essere il video di partenza")
    aggiornato = a.uscita.exists() and a.uscita.stat().st_mtime > max(a.video.stat().st_mtime, a.voce.stat().st_mtime)
    if aggiornato and not a.forza:
        print(f"{a.uscita} è già aggiornato (--forza per rifarlo)")
    else:
        a.uscita.parent.mkdir(parents=True, exist_ok=True)
        traccia = costruisci(leggi_mono(a.voce), tratti_da_testo(a.tratti), durata(a.video))
        with tempfile.TemporaryDirectory() as t:
            wav, tmp = Path(t) / "voce.wav", a.uscita.with_name(a.uscita.name + ".parziale.mp4")
            scrivi_wav(wav, traccia)
            esegui(["ffmpeg", "-v", "error", "-y", "-i", str(a.video), "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-af", FILTRO_LIVELLO, "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-shortest",
                    "-movflags", "+faststart", str(tmp)])
            tmp.replace(a.uscita)
        print(f"scritto {a.uscita} ({durata(a.uscita):.1f} s)")

    if a.verifica:
        print("scarto del parlato rispetto al video con la musica:")
        peggiore = verifica(a.video, a.uscita, [float(x) for x in a.punti.split(",")])
        print(f"scarto massimo {peggiore:.3f} s (soglia {a.soglia} s)")
        sys.exit(0 if peggiore < a.soglia else 1)


if __name__ == "__main__":
    main()
