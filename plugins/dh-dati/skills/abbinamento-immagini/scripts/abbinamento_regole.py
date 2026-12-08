"""Regole di abbinamento tra foto e documenti (funzioni pure, senza immagini né disco).

Una foto ha: `rel` (percorso relativo alla radice, con `/`), `cartella`, `nome`, `t` (secondi dell'ora
di scatto letta dai metadati, o None). Un documento ha `id`, `titolo`, `segnatura`, `parole`.

Le regole propongono, non decidono: ogni proposta è un candidato `(documento, punteggio, regola, motivo)`
con punteggio da 0 a 1, e `combina` sceglie il migliore. Nessuna regola legge il testo della foto.

Regole, dalla più alla meno sicura:
  registro    le parole di un documento del registro compaiono nel percorso della foto
  cartella    la foto sta in una cartella che la ricerca ha intitolato a un fascicolo
  doppione    un'altra foto, già abbinata, ha un'impronta quasi uguale
  sequenza    le foto scattate subito prima e subito dopo (stessa ora di scatto) sono dello stesso documento
"""
from __future__ import annotations

import bisect
import hashlib
import re
import unicodedata

ORDINE_REGOLE = {"registro": 0, "cartella": 1, "doppione": 2, "sequenza": 3}


def normalizza(testo: str) -> str:
    """Minuscolo, senza accenti, solo lettere e cifre separate da uno spazio."""
    s = unicodedata.normalize("NFKD", testo or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))


def slug(testo: str, massimo: int = 60) -> str:
    return normalizza(testo).replace(" ", "-")[:massimo].strip("-")


def numero_nel_nome(nome: str) -> int | None:
    """Ultimo gruppo di cifre del nome senza estensione («DSCN0863.JPG» → 863, «Mummie.jpg» → None)."""
    base = nome.rsplit(".", 1)[0]
    m = re.search(r"(\d+)\D*$", base)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- documenti da cartella e da registro

def documento_da_cartella(rel: str, cartelle_documento: list[str]) -> dict | None:
    """Se la foto sta sotto una delle cartelle i cui figli sono fascicoli, restituisce il documento
    che ha per titolo il nome del figlio; l'id è stabile (nome ridotto più una sigla del nome intero)."""
    for base in cartelle_documento:
        base = base.strip("/")
        if rel.startswith(base + "/"):
            resto = rel[len(base) + 1:].split("/")
            if len(resto) >= 2:  # c'è una cartella figlio, non solo il file
                nome = resto[0]
                sigla = hashlib.sha1(nome.encode()).hexdigest()[:6]
                return {"id": f"fascicolo-{slug(nome, 48)}-{sigla}", "titolo": nome, "segnatura": ""}
    return None


def regola_registro(rel: str, documenti: list[dict]) -> tuple[dict, float, str] | None:
    """Un documento del registro è proposto se tutte le parole di uno dei suoi gruppi `parole`
    compaiono nel percorso (a parole intere); vince il gruppo con più parole."""
    testo = " " + normalizza(rel) + " "
    migliore = None
    for d in documenti:
        for gruppo in d.get("parole", []):
            parole = [normalizza(p) for p in gruppo]
            if parole and all(f" {p} " in testo for p in parole):
                if migliore is None or len(parole) > migliore[0]:
                    migliore = (len(parole), d, parole)
    if migliore is None:
        return None
    _, d, parole = migliore
    return d, 0.95, "nel percorso: " + ", ".join(f"«{p}»" for p in parole)


# ---------------------------------------------------------------- gruppi di riprese

def gruppi_per_pausa(foto: list[dict], pausa_s: float) -> dict[str, str]:
    """Raggruppa le foto scattate di seguito nella stessa cartella: un nuovo gruppo comincia quando
    la cartella cambia o tra due scatti passano più di `pausa_s` secondi (o l'ora manca).
    Restituisce rel → id del gruppo (cartella ridotta e numero d'ordine)."""
    ordinate = sorted(foto, key=lambda f: (f["cartella"], f["t"] if f["t"] is not None else -1, f["nome"]))
    out: dict[str, str] = {}
    n = 0
    prec = None
    for f in ordinate:
        nuovo = (prec is None or f["cartella"] != prec["cartella"] or f["t"] is None or prec["t"] is None
                 or f["t"] - prec["t"] > pausa_s)
        if nuovo:
            n += 1
        out[f["rel"]] = f"{slug(f['cartella'].rsplit('/', 1)[-1], 30) or 'radice'}-{n:03d}"
        prec = f
    return out


def famiglie_doppioni(simili: dict[str, list[tuple[str, float]]], soglia: float) -> dict[str, str]:
    """Raggruppa le copie: due foto con somiglianza ≥ `soglia` stanno nella stessa famiglia (anche per
    catena). Restituisce rel → id della famiglia (il percorso più piccolo del gruppo); le foto senza
    copie non compaiono. Serve a decidere una volta sola per tutte le copie."""
    padre: dict[str, str] = {}

    def trova(x: str) -> str:
        while padre.setdefault(x, x) != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for rel, vicini in simili.items():
        for altro, sim in vicini:
            if sim >= soglia and altro != rel:
                a, b = trova(rel), trova(altro)
                if a != b:
                    padre[max(a, b)] = min(a, b)
    famiglie: dict[str, list[str]] = {}
    for rel in list(padre):
        famiglie.setdefault(trova(rel), []).append(rel)
    return {rel: radice for radice, membri in famiglie.items() if len(membri) > 1 for rel in membri}


# ---------------------------------------------------------------- sequenza

def regola_sequenza(t: float | None, noti: list[tuple[float, str]], pausa_s: float) -> tuple[str, float, str] | None:
    """`noti`: (ora di scatto, id documento) delle foto già abbinate, ordinate per ora. Guarda la foto
    abbinata appena prima e quella appena dopo, purché entro `pausa_s` secondi:
      - le due sono dello stesso documento → 0,85;
      - ce n'è una sola → 0,65;
      - sono di documenti diversi → la più vicina nel tempo, 0,45 (il confine tra due fascicoli)."""
    if t is None or not noti:
        return None
    tempi = [x[0] for x in noti]
    i = bisect.bisect_left(tempi, t)
    prima = noti[i - 1] if i > 0 else None
    dopo = noti[i] if i < len(noti) else None
    if prima and t - prima[0] > pausa_s:
        prima = None
    if dopo and dopo[0] - t > pausa_s:
        dopo = None
    if prima and dopo:
        if prima[1] == dopo[1]:
            return prima[1], 0.85, f"scattata tra due foto di questo documento ({t - prima[0]:.0f} s prima, {dopo[0] - t:.0f} s dopo)"
        vicina = prima if t - prima[0] <= dopo[0] - t else dopo
        return vicina[1], 0.45, "confine tra due documenti: la più vicina nel tempo"
    if prima:
        return prima[1], 0.65, f"scattata {t - prima[0]:.0f} s dopo una foto di questo documento"
    if dopo:
        return dopo[1], 0.65, f"scattata {dopo[0] - t:.0f} s prima di una foto di questo documento"
    return None


def regola_doppione(simili: list[tuple[str, float]], doc_di: dict[str, str], soglia: float) -> tuple[str, float, str] | None:
    """`simili`: (rel di un'altra foto, somiglianza 0..1) in ordine decrescente; `doc_di`: rel → id
    documento delle foto già abbinate. La prima con somiglianza ≥ `soglia` e un documento vince."""
    for rel, sim in simili:
        if sim < soglia:
            break
        if rel in doc_di:
            return doc_di[rel], round(min(sim, 0.97), 2), f"quasi identica a {rel.rsplit('/', 1)[-1]} (somiglianza {sim:.2f})"
    return None


# ---------------------------------------------------------------- scelta

def combina(candidati: list[tuple[str, float, str, str]]) -> dict | None:
    """Sceglie il candidato col punteggio più alto (a parità, la regola più sicura). Se altre regole
    propongono lo stesso documento il punteggio sale di 0,03 per regola, fino a 0,99, e i motivi si
    uniscono. `candidati`: (id documento, punteggio, regola, motivo)."""
    if not candidati:
        return None
    ordinati = sorted(candidati, key=lambda c: (-c[1], ORDINE_REGOLE.get(c[2], 9)))
    doc, punti, regola, motivo = ordinati[0]
    altri = [c for c in ordinati[1:] if c[0] == doc]
    contrari = [c for c in ordinati[1:] if c[0] != doc]
    if altri:
        punti = min(0.99, punti + 0.03 * len(altri))
        motivo = "; ".join([motivo] + [f"{c[2]}: {c[3]}" for c in altri])
        regola = "+".join([regola] + [c[2] for c in altri])
    if contrari:
        motivo += " | in disaccordo: " + "; ".join(f"{c[2]} propone {c[0]}" for c in contrari)
    return {"documento": doc, "punteggio": round(punti, 2), "regola": regola, "motivo": motivo}


def proponi_foto(foto: dict, noti_tempo: list[tuple[float, str]], doc_di: dict[str, str],
                 simili: list[tuple[str, float]], registro: list[dict], cartelle_documento: list[str],
                 pausa_s: float, soglia_doppione: float, usa_cartella: bool = True) -> dict | None:
    """Tutti i candidati per una foto, combinati. `usa_cartella=False` serve alla misura: si toglie
    l'etichetta che la cartella dà alla foto stessa."""
    c: list[tuple[str, float, str, str]] = []
    r = regola_registro(foto["rel"], registro)
    if r:
        c.append((r[0]["id"], r[1], "registro", r[2]))
    if usa_cartella:
        d = documento_da_cartella(foto["rel"], cartelle_documento)
        if d:
            c.append((d["id"], 0.90, "cartella", f"nella cartella «{d['titolo']}»"))
    dop = regola_doppione(simili, doc_di, soglia_doppione)
    if dop:
        c.append((dop[0], dop[1], "doppione", dop[2]))
    seq = regola_sequenza(foto["t"], noti_tempo, pausa_s)
    if seq:
        c.append((seq[0], seq[1], "sequenza", seq[2]))
    return combina(c)
