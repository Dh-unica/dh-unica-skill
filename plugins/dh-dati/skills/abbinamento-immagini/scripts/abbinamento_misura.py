"""Misura dell'abbinamento sui casi noti: si nasconde l'etichetta di una foto alla volta e si guarda se
le regole la ritrovano (leave-one-out). Funzioni pure.

Un «caso noto» è una foto di cui si conosce già il documento (per esempio perché la ricerca d'origine
l'ha messa in una cartella col nome del fascicolo). Una stessa foto può comparire in due fascicoli
(copie con lo stesso nome e la stessa ora di scatto): la risposta giusta è allora uno dei due.
"""
from __future__ import annotations

import hashlib

from abbinamento_regole import proponi_foto


def _identita(f: dict) -> tuple:
    return (f["nome"], f["t"])


def _nascosta(rel: str, quota: float) -> bool:
    """Scelta stabile (non casuale) delle foto da nascondere: la cifra di controllo del percorso."""
    return int(hashlib.sha1(rel.encode()).hexdigest(), 16) % 1000 < quota * 1000


def misura(foto: list[dict], etichette: dict[str, str], simili: dict[str, list[tuple[str, float]]],
           registro: list[dict], cartelle_documento: list[str], pausa_s: float, soglia_doppione: float,
           soglia_punteggio: float = 0.0, quota_nascosta: float | None = None) -> dict:
    """`etichette`: rel → id del documento noto. Due modi:
      - `quota_nascosta=None` (leave-one-out): una foto alla volta, tutte le altre restano note;
      - `quota_nascosta=0.5`: metà delle foto (scelte in modo stabile) si nascondono insieme e si
        propongono usando solo le altre, come quando una parte del fondo è già abbinata e il resto no.
    In ogni caso l'etichetta della foto e quelle delle sue copie non si usano.
    Restituisce i conteggi e l'elenco degli errori."""
    veri: dict[tuple, set[str]] = {}
    for f in foto:
        if f["rel"] in etichette:
            veri.setdefault(_identita(f), set()).add(etichette[f["rel"]])
    nascoste = None
    if quota_nascosta is not None:
        nascoste = {f["rel"] for f in foto if f["rel"] in etichette and _nascosta(f["rel"], quota_nascosta)}
        identita_nascoste = {_identita(f) for f in foto if f["rel"] in nascoste}
        noti_comuni = {g["rel"]: etichette[g["rel"]] for g in foto
                       if g["rel"] in etichette and _identita(g) not in identita_nascoste}
        tempi_comuni = sorted((g["t"], etichette[g["rel"]]) for g in foto
                              if g["rel"] in noti_comuni and g["t"] is not None)
    esiti = []
    for f in foto:
        if f["rel"] not in etichette or (nascoste is not None and f["rel"] not in nascoste):
            continue
        if nascoste is None:
            identita = _identita(f)
            noti = {g["rel"]: etichette[g["rel"]] for g in foto
                    if g["rel"] in etichette and _identita(g) != identita}
            noti_tempo = sorted((g["t"], etichette[g["rel"]]) for g in foto
                                if g["rel"] in noti and g["t"] is not None)
        else:
            noti, noti_tempo = noti_comuni, tempi_comuni
        p = proponi_foto(f, noti_tempo, noti, simili.get(f["rel"], []), registro, cartelle_documento,
                         pausa_s, soglia_doppione, usa_cartella=False)
        if p is not None and p["punteggio"] < soglia_punteggio:
            p = None
        esiti.append({"rel": f["rel"], "veri": sorted(veri[_identita(f)]), "proposta": p})
    con = [e for e in esiti if e["proposta"]]
    giuste = [e for e in con if e["proposta"]["documento"] in e["veri"]]
    per_regola: dict[str, list[int]] = {}
    for e in con:
        r = e["proposta"]["regola"]
        per_regola.setdefault(r, [0, 0])
        per_regola[r][0] += 1
        per_regola[r][1] += e["proposta"]["documento"] in e["veri"]
    return {
        "casi": len(esiti), "con_proposta": len(con), "giuste": len(giuste),
        "su_tutti": len(giuste) / len(esiti) if esiti else 0.0,
        "sulle_proposte": len(giuste) / len(con) if con else 0.0,
        "per_regola": {k: {"proposte": v[0], "giuste": v[1]} for k, v in sorted(per_regola.items())},
        "errori": [e for e in con if e["proposta"]["documento"] not in e["veri"]],
        "senza_proposta": [e["rel"] for e in esiti if not e["proposta"]],
    }
