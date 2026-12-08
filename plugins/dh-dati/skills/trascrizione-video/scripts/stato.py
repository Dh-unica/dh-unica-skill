"""Regole del «già fatto»: un passo si salta se le uscite esistono, sono più recenti degli ingressi e
sono state prodotte con gli stessi parametri. Il registro è `stato.json` nella cartella del capitolo."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def impronta(parametri: dict) -> str:
    """Impronta stabile dei parametri di un passo (l'ordine delle chiavi non conta)."""
    return hashlib.sha256(json.dumps(parametri, sort_keys=True, default=str).encode()).hexdigest()[:16]


def leggi(percorso: Path) -> dict:
    try:
        return json.loads(Path(percorso).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def scrivi(percorso: Path, registro: dict) -> None:
    Path(percorso).write_text(json.dumps(registro, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def motivo_rifare(passo: str, ingressi: list[Path], uscite: list[Path], parametri: dict, registro: dict) -> str | None:
    """None se il passo è già fatto e aggiornato; altrimenti il motivo per cui va rifatto."""
    mancanti = [u for u in uscite if not Path(u).exists()]
    if mancanti:
        return f"manca {Path(mancanti[0]).name}"
    voce = registro.get(passo)
    if not voce:
        return "mai eseguito"
    if voce.get("impronta") != impronta(parametri):
        return "parametri cambiati"
    piu_vecchia = min(Path(u).stat().st_mtime for u in uscite)
    for i in ingressi:
        if Path(i).exists() and Path(i).stat().st_mtime > piu_vecchia:
            return f"{Path(i).name} è più recente delle uscite"
    return None


def registra(registro: dict, passo: str, parametri: dict, secondi: float) -> dict:
    """Nuovo registro (l'originale non cambia) con il passo appena eseguito."""
    return {**registro, passo: {"impronta": impronta(parametri), "secondi": round(secondi, 1),
                                "fine": datetime.now(timezone.utc).isoformat(timespec="seconds")}}
