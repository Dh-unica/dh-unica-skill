"""Sostituzioni dopo la trascrizione: correggono i nomi propri che Whisper scrive male anche con il glossario.

Coppie `sbagliato → giusto` scelte dal progetto, applicate a parole intere (maiuscole e minuscole contano) ai
segmenti già riconosciuti. Ogni sostituzione si conta e si dichiara (intestazione del Markdown, NOTE del WebVTT,
rapporto del capitolo): il testo resta «generato in automatico, non verificato».
"""
from __future__ import annotations

import re


def coppie_da_argomenti(voci: list[str]) -> dict[str, str]:
    """Da `["sbagliato=giusto", ...]` (riga di comando) alla mappa delle coppie."""
    coppie: dict[str, str] = {}
    for voce in voci or []:
        sbagliato, uguale, giusto = voce.partition("=")
        if not uguale or not sbagliato.strip():
            raise ValueError(f"sostituzione non valida «{voce}»: la forma è sbagliato=giusto")
        coppie[sbagliato.strip()] = giusto.strip()
    return coppie


def applica(segmenti: list[tuple], coppie: dict[str, str]) -> tuple[list[tuple], dict[str, int]]:
    """(segmenti nuovi, occorrenze sostituite per coppia). I segmenti sono (inizio, fine, testo); l'ingresso
    non cambia. Le coppie si applicano in un solo passaggio: una parola già sostituita non si sostituisce di nuovo."""
    if not coppie:
        return list(segmenti), {}
    chiavi = sorted(coppie, key=len, reverse=True)  # la frase più lunga vince sulla parola che contiene
    modello = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k) for k in chiavi) + r")(?!\w)")
    conteggi: dict[str, int] = {}

    def cambia(m: re.Match) -> str:
        conteggi[m.group(0)] = conteggi.get(m.group(0), 0) + 1
        return coppie[m.group(0)]

    nuovi = [(a, b, modello.sub(cambia, testo)) for a, b, testo in segmenti]
    return nuovi, conteggi


def descrivi(conteggi: dict[str, int], coppie: dict[str, str]) -> str:
    """«Vilasor → Villasor (3); …»: tutte le coppie configurate, anche quelle con zero occorrenze."""
    return "; ".join(f"{k} → {v} ({conteggi.get(k, 0)})" for k, v in coppie.items())
