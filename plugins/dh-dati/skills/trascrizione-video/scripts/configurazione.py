"""Lettura e validazione della configurazione dei capitoli video (JSON con righe `//` di commento)."""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

PREDEFINITI = {
    "uscita": "lavoro-video",
    "lingua": "it",
    "modello": "large-v3",
    "crf": 19,
    "preset": "medium",
    "soglie": {
        "interlacciato": 0.15,   # quota di fotogrammi interlacciati oltre la quale si deinterlaccia
        "scena": 0.1,
        "salto_hash": 95,
        "scena_minima": 1.5,
        "hash": 0.88,
        "orb": 30,
        "passo": 1.0,
    },
    "immagini": [],
    "video_candidati": [],
    "escludi": [],        # nomi o schemi (fnmatch) di file mai proposti come candidati, per tutti i capitoli
    "sostituzioni": {},   # coppie «sbagliato»: «giusto» applicate dopo Whisper (nomi propri)
}
CAMPI_CAPITOLO = {"id", "video", "titolo", "copione", "glossario", "voce_sola", "immagini",
                  "video_candidati", "escludi", "sha256", "sostituzioni"}
SOGLIE_NOTE = set(PREDEFINITI["soglie"])


class ErroreConfigurazione(ValueError):
    """La configurazione è incompleta o ha valori che non si possono usare."""


def togli_commenti(testo: str) -> str:
    """Toglie le righe che cominciano con `//`: il resto deve essere JSON valido."""
    return "\n".join(r for r in testo.splitlines() if not re.match(r"\s*//", r))


def escluso(file: str, schemi: list[str]) -> bool:
    """Vero se il nome del file (senza cartelle) è uguale a uno degli `schemi` o corrisponde a uno
    (fnmatch, maiuscole e minuscole contano: `corredo-*.mp4`). Un nome senza caratteri speciali vale
    come uguaglianza esatta."""
    nome = Path(file).name
    return any(nome == s or fnmatch.fnmatchcase(nome, s) for s in schemi)


def _unisci(base: dict, sopra: dict) -> dict:
    out = dict(base)
    for k, v in sopra.items():
        out[k] = _unisci(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def _percorso(radice: Path, valore: str) -> Path:
    p = Path(valore).expanduser()
    return p if p.is_absolute() else (radice / p).resolve()


def _sostituzioni(valore, dove: str) -> dict[str, str]:
    if not isinstance(valore, dict) or not all(isinstance(k, str) and k.strip() and isinstance(v, str)
                                                for k, v in valore.items()):
        raise ErroreConfigurazione(f"{dove}: «sostituzioni» vuole coppie «sbagliato»: «giusto» (testi, senza chiavi vuote)")
    return dict(valore)


def _capitolo(c: dict, globale: dict, radice: Path, media: Path) -> dict:
    sconosciuti = set(c) - CAMPI_CAPITOLO
    if sconosciuti:
        raise ErroreConfigurazione(f"capitolo {c.get('id', '?')}: campi sconosciuti {sorted(sconosciuti)}")
    for obbligatorio in ("id", "video"):
        if not c.get(obbligatorio):
            raise ErroreConfigurazione(f"capitolo senza «{obbligatorio}»: {c}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", c["id"]):
        raise ErroreConfigurazione(f"id non valido (lettere, cifre, punto, trattino): {c['id']!r}")
    copione = c.get("copione")
    if copione:
        if not copione.get("file") or not copione.get("da"):
            raise ErroreConfigurazione(f"capitolo {c['id']}: il copione vuole «file» e «da»")
        copione = {"file": _percorso(radice, copione["file"]), "da": copione["da"], "a": copione.get("a")}
    voce = c.get("voce_sola")
    if voce:
        if not voce.get("voce") or not voce.get("tratti"):
            raise ErroreConfigurazione(f"capitolo {c['id']}: voce_sola vuole «voce» e «tratti»")
        voce = {**voce, "voce": _percorso(media, voce["voce"])}
    return {
        "id": c["id"],
        "titolo": c.get("titolo") or c["id"],
        "video": _percorso(media, c["video"]),
        "sha256": c.get("sha256"),
        "copione": copione,
        "glossario": list(c.get("glossario") or []),
        "voce_sola": voce,
        "immagini": [_percorso(media, p) for p in c.get("immagini", globale["immagini"])],
        "video_candidati": [_percorso(media, p) for p in c.get("video_candidati", globale["video_candidati"])],
        "escludi": [*globale["escludi"], *(c.get("escludi") or [])],
        "sostituzioni": {**globale["sostituzioni"], **_sostituzioni(c.get("sostituzioni", {}), f"capitolo {c['id']}")},
    }


def leggi(percorso: Path, media: Path | None = None, uscita: Path | None = None) -> dict:
    """Configurazione completa: valori comuni con i predefiniti, percorsi assoluti, capitoli validati.

    Due radici: `radice` (la cartella del file di configurazione, o la sua chiave «radice»), per copioni,
    mappa delle fonti e uscite; `media` (chiave «media», di default la radice), per video, immagini e voci,
    che di solito stanno fuori dal repository. `media` e `uscita` si possono sostituire da riga di comando."""
    percorso = Path(percorso)
    try:
        dati = json.loads(togli_commenti(percorso.read_text(encoding="utf-8")))
    except json.JSONDecodeError as e:
        raise ErroreConfigurazione(f"{percorso}: JSON non valido ({e})") from e
    if not isinstance(dati.get("capitoli"), list) or not dati["capitoli"]:
        raise ErroreConfigurazione(f"{percorso}: manca l'elenco «capitoli»")
    ignote = set(dati.get("soglie", {})) - SOGLIE_NOTE
    if ignote:
        raise ErroreConfigurazione(f"soglie sconosciute: {sorted(ignote)}")
    _sostituzioni(dati.get("sostituzioni", {}), "configurazione")
    comune = _unisci(PREDEFINITI, {k: v for k, v in dati.items() if k != "capitoli"})
    radice = _percorso(percorso.parent, comune.get("radice", "."))
    media_dir = Path(media).expanduser().resolve() if media else _percorso(radice, comune.get("media", "."))
    capitoli = [_capitolo(c, comune, radice, media_dir) for c in dati["capitoli"]]
    ripetuti = {c["id"] for c in capitoli if [x["id"] for x in capitoli].count(c["id"]) > 1}
    if ripetuti:
        raise ErroreConfigurazione(f"id ripetuti: {sorted(ripetuti)}")
    return {
        "radice": radice,
        "media": media_dir,
        "uscita": Path(uscita).expanduser().resolve() if uscita else _percorso(radice, comune["uscita"]),
        "lingua": comune["lingua"],
        "modello": comune["modello"],
        "crf": int(comune["crf"]),
        "preset": comune["preset"],
        "soglie": comune["soglie"],
        "mappa_fonti": _percorso(radice, comune["mappa_fonti"]) if comune.get("mappa_fonti") else None,
        "capitoli": capitoli,
    }


def capitolo(cfg: dict, id_: str) -> dict:
    for c in cfg["capitoli"]:
        if c["id"] == id_:
            return c
    raise ErroreConfigurazione(f"capitolo «{id_}» non in configurazione (ci sono: "
                               f"{', '.join(c['id'] for c in cfg['capitoli'])})")
