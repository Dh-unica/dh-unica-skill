"""Parti comuni della conversione di modelli 3D che non hanno bisogno di Blender (testabili con pytest).

Solo libreria standard: Blender ha il suo Python, senza PyYAML e senza pacchetti esterni.
Contiene: controllo della configurazione di un modello, lettura del COLLADA (unità, geometrie dei
nodi di terzi), SHA-256 del chunk binario di un GLB, scrittura di `asset.extras` e inventario CSV.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

MAGIA_GLB = 0x46546C67
CHUNK_JSON = 0x4E4F534A
COLONNE_INVENTARIO = ("oggetto", "tipo", "wiki_id", "fase", "certezza", "fonti", "ingombro_m", "triangoli",
                      "provenienza")
CERTEZZE = ("rilevato", "documentato", "dedotto", "ipotetico", "non-valutato")
RE_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
NORD_PREDEFINITO = "non indicato nel modello"


class ModelloErrore(ValueError):
    """Dati non validi. `problemi` elenca tutto quello che non va, non solo il primo."""

    def __init__(self, problemi):
        self.problemi = [problemi] if isinstance(problemi, str) else list(problemi)
        super().__init__("; ".join(self.problemi))


# ---------------------------------------------------------------- configurazione di un modello

def controlla_config_senza_stanze(c: dict) -> list[str]:
    """Problemi di una configurazione «senza stanze» (un modello intero, nessun volume). Lista vuota se va bene.

    Obbligatori: `id` (minuscolo con trattini), `versione` (quale file del modello). Facoltativi: `terzi`
    (prefissi dei nomi dei componenti di terzi da togliere), `area_edificio` (x e y crescenti, con la
    provenienza), `riduzione`, `viste`, `nord`, `wiki_id`.
    """
    p = []
    if not isinstance(c, dict):
        return ["la configurazione non è un oggetto JSON"]
    if not RE_ID.match(str(c.get("id", ""))):
        p.append("manca `id` o non è minuscolo con trattini (es. villaggio-1)")
    if not str(c.get("versione", "")).strip():
        p.append("manca `versione` (il file del modello e la sua data)")
    terzi = c.get("terzi", [])
    if not isinstance(terzi, list) or any(not isinstance(t, str) or not t for t in terzi):
        p.append("`terzi` deve essere un elenco di prefissi di nomi")
    area = c.get("area_edificio")
    if area is not None:
        for asse in ("x", "y"):
            a = area.get(asse) if isinstance(area, dict) else None
            if not (isinstance(a, list) and len(a) == 2 and a[0] < a[1]):
                p.append(f"area_edificio.{asse}: servono due quote crescenti")
        if isinstance(area, dict) and not area.get("provenienza"):
            p.append("area_edificio: manca la provenienza")
    rid = c.get("riduzione", {})
    if rid and not (isinstance(rid.get("facce_massime", 1), int) and rid.get("facce_massime", 1) > 0):
        p.append("riduzione.facce_massime deve essere un intero positivo")
    return p


def leggi_config(percorso) -> dict:
    c = json.loads(Path(percorso).read_text(encoding="utf-8"))
    problemi = controlla_config_senza_stanze(c)
    if problemi:
        raise ModelloErrore(problemi)
    return c


# ---------------------------------------------------------------- COLLADA

def _fine(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def unita_dae(percorso) -> float:
    """Metri per unità del COLLADA (`<unit meter="0.0254">` per SketchUp, in pollici); 1.0 se manca."""
    for _, e in ET.iterparse(str(percorso), events=("start",)):
        if _fine(e.tag) == "unit":
            try:
                return float(e.get("meter", "1.0"))
            except ValueError:
                return 1.0
        if _fine(e.tag) == "library_geometries":
            break
    return 1.0


def e_di_terzi(nome: str, prefissi) -> bool:
    return any(nome.startswith(p) for p in prefissi)


def geometrie_di_terzi(percorso_dae, prefissi) -> dict:
    """Nel COLLADA i nomi degli oggetti si perdono in Blender, ma i nodi nominati restano nel file: ritorna gli id
    delle geometrie dei nodi il cui nome comincia con uno dei prefissi (e dei loro figli) e quanti nodi ci sono."""
    geometrie, nodi = set(), {}
    for e in ET.parse(str(percorso_dae)).getroot().iter():
        if _fine(e.tag) == "node" and e_di_terzi(e.get("name", ""), prefissi):
            nodi[e.get("name")] = nodi.get(e.get("name"), 0) + 1
            for f in e.iter():
                if _fine(f.tag) == "instance_geometry":
                    geometrie.add(f.get("url", "").lstrip("#"))
    return {"geometrie": geometrie, "nodi": nodi}


# ---------------------------------------------------------------- GLB

def spacchetta_glb(dati: bytes) -> tuple[dict, bytes]:
    """(JSON, chunk binario) di un GLB."""
    if len(dati) < 20 or struct.unpack("<I", dati[:4])[0] != MAGIA_GLB:
        raise ModelloErrore("non è un GLB")
    n, tipo = struct.unpack("<II", dati[12:20])
    if tipo != CHUNK_JSON:
        raise ModelloErrore("il primo chunk non è JSON")
    return json.loads(dati[20:20 + n]), dati[20 + n:]


def sha256_binario(percorso) -> str:
    """SHA-256 dei chunk dopo il JSON: non dipende da asset.extras (commit, data), quindi è stabile."""
    d = Path(percorso).read_bytes()
    spacchetta_glb(d)
    n = struct.unpack("<I", d[12:16])[0]
    return hashlib.sha256(d[20 + n:]).hexdigest()


def scrivi_asset_extras(percorso, extras: dict, extras_nodi_di_agente: dict | None = None,
                        tipi_di_agente=("volume", "gruppo")) -> None:
    """Aggiunge `asset.extras` al GLB e, sui nodi creati dalla pipeline (extras.tipo in `tipi_di_agente`),
    i campi di `extras_nodi_di_agente` (es. `autore`, `ai`). Il chunk binario resta com'è."""
    p = Path(percorso)
    dati = p.read_bytes()
    j, resto = spacchetta_glb(dati)
    n = struct.unpack("<I", dati[12:16])[0]
    j.setdefault("asset", {})["extras"] = extras
    for nodo in j.get("nodes", []):
        e = nodo.get("extras")
        if extras_nodi_di_agente and isinstance(e, dict) and e.get("tipo") in tipi_di_agente:
            e.update(extras_nodi_di_agente)
    nuovo = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    nuovo += b" " * ((4 - len(nuovo) % 4) % 4)
    corpo = struct.pack("<II", len(nuovo), CHUNK_JSON) + nuovo + dati[20 + n:]
    p.write_bytes(struct.pack("<III", MAGIA_GLB, 2, 12 + len(corpo)) + corpo)


def asset_extras(generatore: str, data: str, sorgente, versione: str, nord: str | None = None,
                 semplificata: dict | None = None) -> dict:
    """Metadati di provenienza del GLB. Il nord si dichiara sempre: se il modello non lo indica lo si scrive."""
    sorgente = Path(sorgente)
    e = {"generatore": generatore, "data": data,
         "file_origine": {"nome": sorgente.name, "sha256": hashlib.sha256(sorgente.read_bytes()).hexdigest()},
         "versione": versione, "nord": nord or NORD_PREDEFINITO}
    if semplificata:
        e["semplificata"] = semplificata
    return e


# ---------------------------------------------------------------- inventario

def inventario_csv(righe: list[dict]) -> str:
    """Testo CSV dell'inventario, in ordine stabile (per `oggetto`), con le colonne di COLONNE_INVENTARIO."""
    nomi = [r.get("oggetto") for r in righe]
    doppi = sorted({n for n in nomi if nomi.count(n) > 1})
    if doppi:
        raise ModelloErrore(f"oggetti doppi nell'inventario: {doppi}")
    for r in righe:
        extra = set(r) - set(COLONNE_INVENTARIO)
        if extra:
            raise ModelloErrore(f"colonne sconosciute nell'inventario: {sorted(extra)}")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLONNE_INVENTARIO, lineterminator="\n")
    w.writeheader()
    for r in sorted(righe, key=lambda r: r["oggetto"]):
        w.writerow({k: r.get(k, "") for k in COLONNE_INVENTARIO})
    return buf.getvalue()


def sha256_testo(testo: str) -> str:
    return hashlib.sha256(testo.encode("utf-8")).hexdigest()
