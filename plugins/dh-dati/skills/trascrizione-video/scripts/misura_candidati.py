#!/usr/bin/env python3
"""Precisione e richiamo dei candidati proposti, contro una tabella delle scene verificata da una persona.

    misura_candidati.py scene.csv scene-verificate.csv

Un candidato è giusto se il nome del file (senza il tempo dopo la `@`) coincide con quello verificato.
Precisione = giusti / proposti; richiamo = giusti / scene che hanno un file nella tabella verificata.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def nome(valore: str) -> str:
    return Path((valore or "").split("@")[0].strip()).name


def misura(automatico: list[dict], verificato: list[dict]) -> dict:
    ver = {str(r["scena"]).strip(): nome(r.get("file_trovato", "")) for r in verificato}
    proposti = giusti = 0
    errate = []
    for r in automatico:
        proposta = nome(r.get("file_trovato", ""))
        if not proposta:
            continue
        proposti += 1
        if ver.get(str(r["scena"]).strip()) == proposta:
            giusti += 1
        else:
            errate.append({"scena": r["scena"], "proposto": proposta, "verificato": ver.get(str(r["scena"]).strip()) or ""})
    con_file = sum(1 for v in ver.values() if v)
    return {"proposti": proposti, "giusti": giusti, "con_file_verificato": con_file,
            "precisione": round(giusti / proposti, 3) if proposti else None,
            "richiamo": round(giusti / con_file, 3) if con_file else None, "errate": errate}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("automatico", type=Path)
    ap.add_argument("verificato", type=Path)
    a = ap.parse_args()
    leggi = lambda p: list(csv.DictReader(p.open(newline="", encoding="utf-8")))
    print(json.dumps(misura(leggi(a.automatico), leggi(a.verificato)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
