"""Rapporto per video: durate, tempo di ogni passo, numero di scene, scarti dal copione."""
from __future__ import annotations

from datetime import datetime, timezone

NOTA = "generato in automatico, non verificato"
ORDINE = ["conversione", "trascrizione", "confronto", "scene", "sola_voce", "foglio"]
ETICHETTE = {"conversione": "Conversione H.264", "trascrizione": "Trascrizione (Whisper)",
             "confronto": "Confronto con il copione", "scene": "Candidati delle scene",
             "sola_voce": "Versione con la sola voce", "foglio": "Foglio di controllo"}


def costruisci(id_: str, titolo: str, durata_s: float, passi: dict, scene: list[dict] | None,
               confronto: dict | None) -> dict:
    """`passi`: nome -> {"esito": fatto|saltato|assente|errore, "secondi": float, ...}; i secondi sono
    quelli dell'ultima esecuzione del passo."""
    macchina = sum(p.get("secondi", 0.0) for p in passi.values() if p.get("esito") == "fatto")
    r = {"id": id_, "titolo": titolo, "durata_s": round(durata_s, 2), "passi": passi,
         "tempo_macchina_s": round(macchina, 1),
         "tempo_macchina_per_minuto_s": round(macchina / (durata_s / 60), 1) if durata_s else None,
         "stato": NOTA, "generato": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if scene is not None:
        r["scene"] = {"totale": len(scene),
                      "con_candidato": sum(1 for s in scene if (s.get("file_trovato") or "").strip()),
                      "verificate": sum(1 for s in scene if (s.get("verificato") or "no").strip().lower() != "no")}
    if confronto is not None:
        r["copione"] = {k: confronto[k] for k in ("frasi", "uguale", "diversa", "mancante", "in_piu_n",
                                                 "parole_copione", "parole_parlato", "parole_uguali", "concordanza")}
    return r


def mmss(s: float) -> str:
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def rapporto_md(r: dict) -> str:
    out = [f"# Rapporto: {r['titolo']}", "", f"- Identificativo: `{r['id']}`", f"- Durata del video: {mmss(r['durata_s'])} ({r['durata_s']:.1f} s)",
           f"- Stato: {r['stato']}", f"- Generato: {r['generato']}", "", "## Passi", "",
           "| Passo | Esito | Secondi |", "|---|---|---|"]
    for nome in ORDINE:
        p = r["passi"].get(nome)
        if p:
            out.append(f"| {ETICHETTE[nome]} | {p['esito']}{' (' + p['nota'] + ')' if p.get('nota') else ''} | {p.get('secondi', 0):.1f} |")
    if r.get("tempo_macchina_per_minuto_s") is not None:
        out += ["", f"Tempo di macchina: {r['tempo_macchina_s']:.0f} s, "
                    f"{r['tempo_macchina_per_minuto_s']:.1f} s per minuto di video (somma dell'ultima esecuzione di ogni passo)."]
    if "scene" in r:
        s = r["scene"]
        out += ["", "## Scene", "", f"{s['totale']} scene, {s['con_candidato']} con un candidato proposto, "
                f"{s['verificate']} verificate da una persona."]
    if "copione" in r:
        c = r["copione"]
        out += ["", "## Scarti dal copione", "",
                f"{c['frasi']} frasi: {c['uguale']} uguali, {c['diversa']} diverse, {c['mancante']} mancanti; "
                f"{c['in_piu_n']} aggiunte nel parlato. Parole: {c['parole_copione']} nel copione, "
                f"{c['parole_parlato']} nel parlato, {c['parole_uguali']} coincidenti ({c['concordanza']:.1%})."]
    out += ["", "Tutto quello che questo rapporto riassume è prodotto da un programma e non è verificato: "
            "trascrizione, confronto e scene vanno controllati da una persona.", ""]
    return "\n".join(out)


def riepilogo_md(rapporti: list[dict]) -> str:
    """Tabella di tutti i capitoli, per vedere a colpo d'occhio che cosa è fatto e che cosa resta."""
    out = ["# Riepilogo dei capitoli", "", "| Capitolo | Durata | Scene (con candidato / verificate) | Copione: uguali / diverse / mancanti | Macchina, s/min |",
           "|---|---|---|---|---|"]
    for r in rapporti:
        s, c = r.get("scene"), r.get("copione")
        out.append(f"| `{r['id']}` | {mmss(r['durata_s'])} | "
                   f"{'%d (%d / %d)' % (s['totale'], s['con_candidato'], s['verificate']) if s else '–'} | "
                   f"{'%d / %d / %d' % (c['uguale'], c['diversa'], c['mancante']) if c else '–'} | "
                   f"{r['tempo_macchina_per_minuto_s'] if r.get('tempo_macchina_per_minuto_s') is not None else '–'} |")
    out += ["", f"{NOTA.capitalize()}: nessuna scena è verificata finché una persona non firma il foglio di controllo.", ""]
    return "\n".join(out)
