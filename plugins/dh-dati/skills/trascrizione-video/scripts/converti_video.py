#!/usr/bin/env python3
"""Converte un video in H.264 MP4 alla risoluzione nativa (nessun upscaling).

Deinterlaccia solo se il controllo `idet` trova più della soglia di fotogrammi interlacciati: il flag di
campo del contenitore non basta (un `.mpg` può dichiararsi «bottom first» e avere contenuto progressivo).
Audio AAC se c'è, `+faststart`. L'originale si legge soltanto. Stampa una riga JSON con l'esito.

    converti_video.py originale.mpg uscita.mp4 [--crf 19] [--preset medium] [--soglia 0.15]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path


def quota_da_idet(testo: str) -> float:
    """Quota di fotogrammi interlacciati dall'ultima riga «Multi frame detection» di idet."""
    m = re.findall(r"Multi frame detection: TFF:\s*(\d+)\s+BFF:\s*(\d+)\s+Progressive:\s*(\d+)", testo)
    if not m:
        return 0.0
    tff, bff, prog = map(int, m[-1])
    tot = tff + bff + prog
    return (tff + bff) / tot if tot else 0.0


def filtri(quota: float, soglia: float, metodo: str = "bwdif") -> str:
    deint = []
    if quota > soglia:
        deint.append("bwdif=mode=send_frame:parity=auto:deint=all" if metodo == "bwdif" else "yadif=mode=0:parity=auto")
    return ",".join(deint + ["format=yuv420p"])


def quota_interlacciata(src: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-map", "0:v:0", "-vf", "idet",
                        "-frames:v", "1500", "-f", "null", "-"], capture_output=True, text=True)
    return quota_da_idet(r.stderr)


def converti(src: Path, dst: Path, crf: int, preset: str, filtro: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".parziale.mp4")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a?",
                    "-vf", filtro, "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-c:a", "aac", "-b:a", "128k",
                    "-movflags", "+faststart", "-f", "mp4", str(tmp)], check=True)
    tmp.replace(dst)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("origine", type=Path)
    ap.add_argument("uscita", type=Path)
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--soglia", type=float, default=0.15, help="quota minima di fotogrammi interlacciati")
    ap.add_argument("--deint", choices=["bwdif", "yadif"], default="bwdif")
    a = ap.parse_args()
    if not a.origine.exists():
        sys.exit(f"manca {a.origine}")
    t0 = time.monotonic()
    quota = quota_interlacciata(a.origine)
    converti(a.origine, a.uscita, a.crf, a.preset, filtri(quota, a.soglia, a.deint))
    print(json.dumps({"interlacciati_idet": round(quota, 3), "deinterlaccio": a.deint if quota > a.soglia else "no",
                      "byte_in": a.origine.stat().st_size, "byte_out": a.uscita.stat().st_size,
                      "secondi": round(time.monotonic() - t0, 1)}))


if __name__ == "__main__":
    main()
