"""Configurazione di `abbinamento-immagini` (JSON con righe `//` di commento)."""
from __future__ import annotations

import json
import re
from pathlib import Path

PREDEFINITI = {
    "uscita": "lavoro-abbinamento",
    "estensioni": [".jpg", ".jpeg", ".png", ".tif", ".tiff"],
    "escludi": [],
    "cartelle_documento": [],
    "documenti": [],
    "soglie": {"pausa_s": 90, "doppione": 0.95, "minimo_byte": 20000, "punteggio_minimo": 0.0},
}
CAMPI = {"radice", "media", "uscita", "titolo", "foto", "estensioni", "escludi", "cartelle_documento",
         "documenti", "soglie"}
CAMPI_DOCUMENTO = {"id", "titolo", "segnatura", "parole"}


class ErroreConfigurazione(ValueError):
    """La configurazione è incompleta o ha valori che non si possono usare."""


def togli_commenti(testo: str) -> str:
    return "\n".join(r for r in testo.splitlines() if not re.match(r"\s*//", r))


def _percorso(base: Path, valore: str) -> Path:
    p = Path(valore).expanduser()
    return p if p.is_absolute() else (base / p).resolve()


def valida(dati: dict) -> dict:
    """Controlla una configurazione già letta e restituisce una copia con i valori predefiniti."""
    sconosciuti = set(dati) - CAMPI
    if sconosciuti:
        raise ErroreConfigurazione(f"campi sconosciuti: {sorted(sconosciuti)}")
    cfg = {**PREDEFINITI, **dati, "soglie": {**PREDEFINITI["soglie"], **dati.get("soglie", {})}}
    if not cfg.get("foto"):
        raise ErroreConfigurazione("«foto»: serve almeno una cartella di foto")
    sogl = set(dati.get("soglie", {})) - set(PREDEFINITI["soglie"])
    if sogl:
        raise ErroreConfigurazione(f"soglie sconosciute: {sorted(sogl)}")
    ids = set()
    for d in cfg["documenti"]:
        extra = set(d) - CAMPI_DOCUMENTO
        if extra:
            raise ErroreConfigurazione(f"documento {d.get('id', '?')}: campi sconosciuti {sorted(extra)}")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", d.get("id", "")):
            raise ErroreConfigurazione(f"id di documento non valido (minuscole, cifre, trattini): {d.get('id')!r}")
        if d["id"] in ids:
            raise ErroreConfigurazione(f"id di documento doppio: {d['id']}")
        ids.add(d["id"])
        if not all(isinstance(g, list) and g for g in d.get("parole", [])):
            raise ErroreConfigurazione(f"documento {d['id']}: «parole» è una lista di liste di parole")
    if not 0 < cfg["soglie"]["doppione"] <= 1:
        raise ErroreConfigurazione("soglie.doppione deve stare tra 0 (escluso) e 1")
    if cfg["soglie"]["pausa_s"] <= 0:
        raise ErroreConfigurazione("soglie.pausa_s deve essere positivo")
    return cfg


def leggi(file: Path, media: Path | None = None) -> dict:
    """Legge e valida il file; aggiunge `_radice` (cartella della configurazione), `_media` (da cui
    partono i percorsi delle foto) e `_uscita` (percorsi assoluti)."""
    try:
        dati = json.loads(togli_commenti(file.read_text(encoding="utf-8")))
    except json.JSONDecodeError as e:
        raise ErroreConfigurazione(f"{file}: JSON non valido ({e})") from e
    cfg = valida(dati)
    radice = _percorso(file.parent, cfg.get("radice", "."))
    # sempre assoluto: le cartelle delle foto si risolvono con .resolve() e relative_to(media) vuole la stessa forma
    m = Path(media).expanduser().resolve() if media else _percorso(radice, cfg.get("media", "."))
    cfg["_radice"], cfg["_media"] = radice, m
    cfg["_uscita"] = _percorso(radice, cfg["uscita"])
    return cfg
