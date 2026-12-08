"""Unione delle conferme firmate nel CSV delle proposte.

Difetto di `foglio.py --unisci` (dh-unica-skill#11): una riga con esito non ammesso o senza firma veniva
scartata in silenzio, e il CSV sembrava più verificato o meno verificato di quanto fosse. Qui ogni
riga di conferma deve essere valida, altrimenti l'unione si ferma con un errore che le elenca tutte e
non scrive niente. Le proposte senza riga di conferma restano `verificato=no`.
"""
from __future__ import annotations

import csv
import io

ESITI = {
    "conferma": "la proposta è giusta",
    "corretto": "la proposta è sbagliata, indico il documento giusto",
    "nessuno": "nessun documento da abbinare a questa foto",
}
COLONNE_FIRME = ["foto", "esito", "documento", "firmato_da", "data", "note"]


class ErroreFirme(ValueError):
    """Le conferme non si possono unire: il messaggio elenca tutte le righe sbagliate."""


def leggi_csv(testo: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(testo.lstrip("﻿"))))


def scrivi_csv(righe: list[dict], colonne: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=colonne, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(righe)
    return buf.getvalue()


def controlla_firme(proposte: list[dict], firme: list[dict], documenti_ammessi: set[str]) -> list[str]:
    """Elenco dei problemi (vuoto se le conferme sono tutte valide)."""
    problemi: list[str] = []
    foto = {p["foto"] for p in proposte}
    viste: dict[str, int] = {}
    for n, f in enumerate(firme, start=2):  # riga 1 = intestazione
        dove = f"riga {n} ({(f.get('foto') or '?')})"
        mancanti = [c for c in COLONNE_FIRME[:1] + ["esito", "firmato_da", "data"] if not (f.get(c) or "").strip()]
        if mancanti:
            problemi.append(f"{dove}: campi vuoti {mancanti}")
            continue
        esito = f["esito"].strip()
        if esito not in ESITI:
            problemi.append(f"{dove}: esito «{esito}» non ammesso (ammessi: {', '.join(ESITI)})")
        if f["foto"] not in foto:
            problemi.append(f"{dove}: la foto non è nel CSV delle proposte")
        if f["foto"] in viste:
            problemi.append(f"{dove}: la foto compare già alla riga {viste[f['foto']]}")
        viste[f["foto"]] = n
        if esito == "corretto":
            doc = (f.get("documento") or "").strip()
            if not doc:
                problemi.append(f"{dove}: esito «corretto» senza il documento giusto")
            elif doc not in documenti_ammessi:
                problemi.append(f"{dove}: documento «{doc}» sconosciuto (non è nel registro né tra i fascicoli)")
    return problemi


def unisci(proposte: list[dict], firme: list[dict], documenti: dict[str, dict]) -> list[dict]:
    """Proposte con le conferme applicate (le liste di partenza non cambiano). `documenti`: id → documento
    (con `segnatura`). Una proposta con conferma diventa `verificato=persona: Nome, data`; l'abbinamento
    automatico resta annotato in `note`."""
    problemi = controlla_firme(proposte, firme, set(documenti))
    if problemi:
        raise ErroreFirme("conferme non valide, nessuna unione fatta:\n  " + "\n  ".join(problemi))
    per_foto = {f["foto"]: f for f in firme}
    out = []
    for p in proposte:
        f = per_foto.get(p["foto"])
        if f is None:
            out.append({**p, "verificato": p.get("verificato") or "no"})
            continue
        automatico = f"[automatico: {p.get('documento') or 'nessuna proposta'}, {p.get('regola') or '-'}, {p.get('punteggio') or '-'}]"
        nota = " ".join(x for x in [(f.get("note") or "").strip(), automatico] if x)
        nuovo = {**p, "verificato": f"persona: {f['firmato_da'].strip()}, {f['data'].strip()}", "note": nota}
        if f["esito"] == "corretto":
            doc = f["documento"].strip()
            nuovo.update(documento=doc, segnatura=documenti[doc].get("segnatura", ""), regola="manuale", punteggio="")
        elif f["esito"] == "nessuno":
            nuovo.update(documento="", segnatura="", regola="manuale", punteggio="")
        out.append(nuovo)
    return out
