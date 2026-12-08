#!/usr/bin/env python3
"""Confronta un GLB con il suo inventario CSV, e due GLB tra loro.

Confronto con l'inventario: per ogni nodo del GLB e riga dell'inventario (chiave `oggetto`) controlla i campi
`wiki_id`, `fase`, `tipo`, `certezza`, `fonti` (come insieme) e, per i nodi creati dalla pipeline (tipi in
`--tipi-di-agente`), `autore` e `ai: true`. Segnala i nodi senza riga e le righe senza nodo. Serve contro un GLB
rigenerato senza le fonti da cui prende certezza e fonti: perde i campi e il confronto lo vede.

Confronto tra due GLB (`--con`): dice se i file sono identici byte per byte; se no, se il contenuto è lo stesso
(JSON senza `asset.extras`, che porta commit e data della rigenerazione, e chunk binario).

Uso:
  python3 -I confronto_glb.py --glb fase-4.glb --inventario fase-4.csv
  python3 -I confronto_glb.py --glb cartella/ --inventario cartella-csv/      # fase-*.glb contro fase-*.csv
  python3 -I confronto_glb.py --glb nuovo.glb --con riferimento.glb [--inventario nuovo.csv --con-inventario ref.csv]

Esito: 0 se coincidono, 1 se ci sono differenze, 2 per un errore d'uso. Solo libreria standard.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from modelli3d_comune import ModelloErrore, spacchetta_glb  # noqa: E402

CAMPI_DEL_NODO = ("wiki_id", "fase", "tipo", "certezza")
TIPI_DI_AGENTE = ("volume", "gruppo")


@dataclass(frozen=True)
class Differenza:
    modello: str
    oggetto: str
    campo: str
    glb: str
    inventario: str

    def __str__(self) -> str:
        return f"{self.modello} {self.oggetto}: {self.campo}: GLB «{self.glb}», inventario «{self.inventario}»"


def nodi_del_glb(dati: bytes) -> list[dict]:
    return spacchetta_glb(dati)[0].get("nodes", [])


def _fonti(valore) -> frozenset[str]:
    return frozenset(x.strip() for x in str(valore or "").split(",") if x.strip())


def _vero(valore) -> bool:
    return valore is True or str(valore).strip().lower() in ("true", "1", "sì", "si")


def confronta(nodi: list[dict], inventario: list[dict], modello: str,
              tipi_di_agente=TIPI_DI_AGENTE) -> list[Differenza]:
    righe = {r["oggetto"]: r for r in inventario}
    dei_nodi = {n.get("name", ""): n.get("extras") or {} for n in nodi}
    diff: list[Differenza] = []
    for nome in sorted(set(dei_nodi) | set(righe)):
        if nome not in righe:
            diff.append(Differenza(modello, nome, "presenza", "c'è", "manca"))
            continue
        if nome not in dei_nodi:
            diff.append(Differenza(modello, nome, "presenza", "manca", "c'è"))
            continue
        e, r = dei_nodi[nome], righe[nome]
        for campo in CAMPI_DEL_NODO:
            if str(e.get(campo) or "") != str(r.get(campo) or ""):
                diff.append(Differenza(modello, nome, campo, str(e.get(campo) or ""), str(r.get(campo) or "")))
        if _fonti(e.get("fonti")) != _fonti(r.get("fonti")):
            diff.append(Differenza(modello, nome, "fonti", ",".join(sorted(_fonti(e.get("fonti")))),
                                   ",".join(sorted(_fonti(r.get("fonti"))))))
        if r.get("tipo") in tipi_di_agente or e.get("tipo") in tipi_di_agente:
            diff += _autore_e_ai(modello, nome, e, r)
    return diff


def _autore_e_ai(modello: str, nome: str, e: dict, r: dict) -> list[Differenza]:
    diff = []
    if not str(e.get("autore") or "").strip():
        diff.append(Differenza(modello, nome, "autore", "", "un nodo creato dalla pipeline dice chi l'ha fatto"))
    elif "autore" in r and str(e["autore"]) != str(r["autore"]):
        diff.append(Differenza(modello, nome, "autore", str(e["autore"]), str(r["autore"])))
    if not _vero(e.get("ai")):
        diff.append(Differenza(modello, nome, "ai", str(e.get("ai", "")), "true"))
    elif "ai" in r and _vero(r["ai"]) != _vero(e["ai"]):
        diff.append(Differenza(modello, nome, "ai", str(e["ai"]), str(r["ai"])))
    return diff


def leggi_inventario(percorso) -> list[dict]:
    with Path(percorso).open(encoding="utf-8", newline="") as h:
        return list(csv.DictReader(h))


def controlla_file(glb: Path, inventario: Path, tipi_di_agente=TIPI_DI_AGENTE) -> list[Differenza]:
    modello = glb.stem
    if not inventario.is_file():
        return [Differenza(modello, "-", "inventario", "c'è il GLB", f"manca {inventario}")]
    try:
        nodi = nodi_del_glb(glb.read_bytes())
    except ModelloErrore as e:
        return [Differenza(modello, "-", "glb", str(e), "un GLB")]
    return confronta(nodi, leggi_inventario(inventario), modello, tipi_di_agente)


# ---------------------------------------------------------------- due GLB tra loro

def _senza_asset_extras(j: dict) -> dict:
    j = json.loads(json.dumps(j))
    j.get("asset", {}).pop("extras", None)
    return j


def confronta_glb(a: bytes, b: bytes) -> dict:
    """Dice se due GLB sono identici e, se no, se il contenuto è lo stesso tranne `asset.extras`."""
    ja, ba = spacchetta_glb(a)
    jb, bb = spacchetta_glb(b)
    sa, sb = _senza_asset_extras(ja), _senza_asset_extras(jb)
    diverse = sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k))
    return {"identici_byte": a == b,
            "sha256_a": hashlib.sha256(a).hexdigest(), "sha256_b": hashlib.sha256(b).hexdigest(),
            "binario_uguale": ba == bb, "sha256_binario": hashlib.sha256(ba).hexdigest() if ba == bb else None,
            "json_uguale_senza_asset_extras": sa == sb, "chiavi_json_diverse": diverse,
            "asset_extras_uguali": ja.get("asset", {}).get("extras") == jb.get("asset", {}).get("extras"),
            "contenuto_uguale": ba == bb and sa == sb}


def descrivi_confronto(r: dict) -> str:
    if r["identici_byte"]:
        return "identici byte per byte"
    if r["contenuto_uguale"]:
        return ("file diversi solo in `asset.extras` (commit e data); il contenuto è lo stesso: JSON senza "
                f"asset.extras e chunk binario (SHA-256 {r['sha256_binario'][:12]}…) uguali")
    parti = []
    if not r["binario_uguale"]:
        parti.append("chunk binario diverso")
    if not r["json_uguale_senza_asset_extras"]:
        parti.append("JSON diverso in: " + ", ".join(r["chiavi_json_diverse"]))
    return "contenuto diverso: " + "; ".join(parti)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--glb", type=Path, required=True, help="un GLB o una cartella di GLB")
    ap.add_argument("--inventario", type=Path, help="un CSV o la cartella dei CSV (stesso nome del GLB)")
    ap.add_argument("--con", type=Path, help="un secondo GLB da confrontare con il primo")
    ap.add_argument("--con-inventario", type=Path, help="con --con: l'inventario di riferimento, confrontato byte per byte con --inventario")
    ap.add_argument("--tipi-di-agente", default=",".join(TIPI_DI_AGENTE),
                    help="tipi di nodo creati dalla pipeline, che devono portare autore e ai (predefinito: volume,gruppo)")
    a = ap.parse_args(argv)
    if not a.inventario and not a.con:
        print("serve --inventario o --con", file=sys.stderr)
        return 2
    tipi = tuple(t for t in a.tipi_di_agente.split(",") if t)
    totale = 0
    if a.inventario:
        coppie = []
        if a.glb.is_dir():
            coppie = [(g, a.inventario / f"{g.stem}.csv") for g in sorted(a.glb.glob("*.glb"))]
        else:
            coppie = [(a.glb, a.inventario / f"{a.glb.stem}.csv" if a.inventario.is_dir() else a.inventario)]
        if not coppie:
            print(f"nessun GLB in {a.glb}", file=sys.stderr)
            return 2
        for g, i in coppie:
            diff = controlla_file(g, i, tipi)
            for d in diff:
                print(d)
            totale += len(diff)
            print(f"{g.stem}: {'coincide con l’inventario' if not diff else f'{len(diff)} differenze'}")
    if a.con:
        r = confronta_glb(a.glb.read_bytes(), a.con.read_bytes())
        print(f"GLB: {descrivi_confronto(r)}")
        print(json.dumps(r, ensure_ascii=False))
        totale += 0 if r["contenuto_uguale"] else 1
        if a.con_inventario and a.inventario:
            uguali = hashlib.sha256(a.inventario.read_bytes()).hexdigest() == hashlib.sha256(a.con_inventario.read_bytes()).hexdigest()
            print(f"inventario: {'identico byte per byte (stesso SHA-256)' if uguali else 'DIVERSO'}")
            totale += 0 if uguali else 1
    return 1 if totale else 0


if __name__ == "__main__":
    sys.exit(main())
