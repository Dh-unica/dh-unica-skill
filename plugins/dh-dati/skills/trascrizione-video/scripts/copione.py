"""Confronto tra il parlato trascritto di un video e il suo copione.

Non corregge né l'uno né l'altro: elenca, per ogni frase del copione, se il parlato la ripete uguale,
la cambia o la omette, e quali frasi il parlato aggiunge, con i minuti. Solo libreria standard.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

NUMERI = {"zero": "0", "due": "2", "tre": "3", "quattro": "4", "cinque": "5",
          "sette": "7", "otto": "8", "nove": "9", "dieci": "10", "undici": "11",
          "dodici": "12", "tredici": "13", "quattordici": "14", "quindici": "15", "sedici": "16",
          "diciassette": "17", "diciotto": "18", "diciannove": "19", "venti": "20"}


def mmss(s: float) -> str:
    s = int(max(s, 0))
    return f"{s // 60:02d}:{s % 60:02d}"


def parole(testo: str) -> list[str]:
    """Parole minuscole senza punteggiatura (l'apostrofo separa); i numeri a lettere (fino a venti, tranne «uno», «una» e «sei», che sono anche articolo e verbo) diventano cifre."""
    grezze = re.findall(r"[^\W_]+", testo.replace("’", "'").replace("'", " ").lower())
    return [NUMERI.get(p, p) for p in grezze]


# ---------------------------------------------------------------- ingressi

def leggi_vtt(testo: str) -> list[tuple[float, float, str]]:
    """Righe di sottotitoli (inizio, fine, testo) da un WebVTT."""
    cues, righe, i = [], testo.splitlines(), 0
    pat = re.compile(r"(\d+):(\d+):([\d.]+)\s+-->\s+(\d+):(\d+):([\d.]+)")
    while i < len(righe):
        m = pat.match(righe[i])
        i += 1
        if not m:
            continue
        a = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
        b = int(m[4]) * 3600 + int(m[5]) * 60 + float(m[6])
        corpo = []
        while i < len(righe) and righe[i].strip():
            corpo.append(righe[i].strip())
            i += 1
        cues.append((a, b, " ".join(corpo)))
    return cues


def estrai_capitolo(testo: str, da: str, a: str | None = None) -> str:
    """Testo del capitolo: dalla riga che corrisponde a `da` (esclusa: è il titolo) fino alla riga che
    corrisponde ad `a` (esclusa) o alla fine. Toglie i commenti HTML, come i segnapagina."""
    testo = re.sub(r"<!--.*?-->", "", testo, flags=re.S)
    righe = testo.splitlines()
    inizio = next((i for i, r in enumerate(righe) if re.search(da, r)), None)
    if inizio is None:
        raise ValueError(f"nel copione non c'è nessuna riga che corrisponde a «{da}»")
    fine = len(righe)
    if a:
        fine = next((i for i in range(inizio + 1, len(righe)) if re.search(a, righe[i])), len(righe))
    return "\n".join(righe[inizio + 1:fine]).strip()


def frasi(testo: str) -> list[str]:
    """Frasi del copione: i righi a capo dentro un paragrafo si uniscono, poi si divide dopo . ! ?"""
    out = []
    for par in re.split(r"\n\s*\n", testo):
        par = " ".join(par.split())
        if par:
            out += [f.strip() for f in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ«“\"(])", par) if f.strip()]
    return out


# ---------------------------------------------------------------- confronto

def confronta(frasi_copione: list[str], cues: list[tuple[float, float, str]]) -> dict:
    """Esito per frase del copione: `uguale`, `diversa` (con le differenze) o `mancante`; più le frasi
    `in_piu` del parlato che il copione non ha. I minuti sono quelli del parlato."""
    a, mappa = [], []  # parole del copione e frase di appartenenza
    for k, f in enumerate(frasi_copione):
        for p in parole(f):
            a.append(p)
            mappa.append(k)
    b, tempi = [], []  # parole del parlato e inizio della riga di sottotitolo
    for ini, _, t in cues:
        for p in parole(t):
            b.append(p)
            tempi.append(ini)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    diffs: dict[int, list[dict]] = {k: [] for k in range(len(frasi_copione))}
    minuto: dict[int, float] = {}
    in_piu = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                minuto.setdefault(mappa[i], tempi[j])
            continue
        t = tempi[j1] if j1 < len(tempi) else (tempi[-1] if tempi else 0.0)
        copione_f, parlato_f = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if tag == "insert":
            interno = 0 < i1 < len(a) and mappa[i1 - 1] == mappa[i1]
            if interno:
                diffs[mappa[i1]].append({"copione": "", "parlato": parlato_f, "minuto": mmss(t)})
            else:
                in_piu.append({"parlato": parlato_f, "minuto": mmss(t)})
            continue
        for k in sorted({mappa[i] for i in range(i1, i2)}):
            parte = " ".join(a[i] for i in range(i1, i2) if mappa[i] == k)
            diffs[k].append({"copione": parte, "parlato": parlato_f if tag == "replace" else "", "minuto": mmss(t)})
    righe = []
    for k, f in enumerate(frasi_copione):
        n = len(parole(f))
        persi = sum(len(d["copione"].split()) for d in diffs[k] if not d["parlato"])
        if not n:
            continue
        if not diffs[k]:
            stato = "uguale"
        elif persi >= n:
            stato = "mancante"
        else:
            stato = "diversa"
        righe.append({"n": k + 1, "stato": stato, "frase": f,
                      "minuto": mmss(minuto[k]) if k in minuto else (diffs[k][0]["minuto"] if diffs[k] else ""),
                      "differenze": diffs[k]})
    conteggi = {s: sum(1 for r in righe if r["stato"] == s) for s in ("uguale", "diversa", "mancante")}
    uguali = sum(i2 - i1 for tag, i1, i2, _, _ in sm.get_opcodes() if tag == "equal")
    return {"righe": righe, "in_piu": in_piu, "frasi": len(righe), **conteggi, "in_piu_n": len(in_piu),
            "parole_copione": len(a), "parole_parlato": len(b), "parole_uguali": uguali,
            "concordanza": round(uguali / max(len(a), 1), 4)}


def confronto_md(id_: str, titolo: str, esito: dict, copione_file: str) -> str:
    """Pagina Markdown del confronto: generata in automatico, da controllare ascoltando."""
    r = esito
    out = ["---", f"id: confronto-{id_}-copione", f"confronto: parlato di «{titolo}» contro il copione",
           f"copione: \"{copione_file}\"", "prodotto_da: \"programma (confronto automatico delle parole)\"",
           "verifica: nessuna", "stato: generato in automatico, non verificato", "---", "",
           f"# {titolo}: parlato contro copione", "",
           f"Il copione ha {r['parole_copione']} parole, il parlato {r['parole_parlato']}; "
           f"{r['parole_uguali']} coincidono ({r['concordanza']:.1%}). Frasi del copione: {r['frasi']}, "
           f"**{r['uguale']} uguali, {r['diversa']} diverse, {r['mancante']} mancanti**; "
           f"{r['in_piu_n']} frasi o parti nel parlato che il copione non ha. Il confronto non tiene conto di "
           "maiuscole e punteggiatura e scrive in cifre i numeri a lettere fino a venti (esclusi «uno», «una» e «sei», che sono anche articolo e verbo). Non corregge nulla: "
           "ogni differenza è da riascoltare.", ""]
    diverse = [x for x in r["righe"] if x["stato"] != "uguale"]
    if diverse:
        out += ["| Minuto | Esito | Copione | Parlato |", "|---|---|---|---|"]
        for x in diverse:
            for d in x["differenze"]:
                out.append(f"| `[{d['minuto']}]` | {x['stato']} | {d['copione'] or '(niente)'} | {d['parlato'] or '(niente)'} |")
        out.append("")
    if r["in_piu"]:
        out += ["Nel parlato e non nel copione:", ""] + [f"- `[{x['minuto']}]` {x['parlato']}" for x in r["in_piu"]] + [""]
    if not diverse and not r["in_piu"]:
        out += ["Nessuna differenza.", ""]
    return "\n".join(out)


def confronta_file(copione: Path, da: str, a: str | None, vtt: Path) -> dict:
    testo = estrai_capitolo(Path(copione).read_text(encoding="utf-8"), da, a)
    return confronta(frasi(testo), leggi_vtt(Path(vtt).read_text(encoding="utf-8")))
