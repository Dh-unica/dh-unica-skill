#!/usr/bin/env python3
"""Controlla i testi visibili di file HTML, JS e Markdown con le regole di una configurazione JSON.

    python3 controllo_testi.py [--radice DIR] [--config FILE] [--json] [--solo ID] [--avvisi-come-errori] [FILE ...]

Il codice non contiene parole di nessun progetto: lessico, gergo e glossario stanno nella configurazione
(`controllo-testi.json` nella radice, di norma). Uscita: `file:riga: gravità regola: messaggio (fonte)`,
oppure JSON con `--json`. Codice d'uscita 1 se c'è almeno un rilievo di gravità «errore»; con
`--avvisi-come-errori` anche gli avvisi lo fanno fallire. Solo libreria standard.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

GRAVITA = ("avviso", "errore")
TIPI = {".html": "html", ".htm": "html", ".js": "js", ".mjs": "js", ".md": "md", ".markdown": "md"}
FLAGS = {"i": re.I, "m": re.M, "s": re.S}
ATTRIBUTI_VISIBILI = ("alt", "title", "aria-label", "data-titolo", "data-lettura", "placeholder")
CONFIGURAZIONE = "controllo-testi.json"


@dataclass(frozen=True)
class Rilievo:
    file: str
    riga: int
    regola: str
    gravita: str
    messaggio: str
    fonte: str
    estratto: str


@dataclass(frozen=True)
class Regola:
    id: str
    gruppo: str
    modello: re.Pattern
    messaggio: str
    gravita: str = "avviso"
    fonte: str = ""
    citazioni: bool = False       # cerca anche dentro «…», “…” e codice
    vicino: re.Pattern | None = None
    senza: re.Pattern | None = None
    tranne: re.Pattern | None = None   # eccezione: se sta entro `distanza` caratteri, la regola non scatta
    distanza: int = 40
    tipi: frozenset = frozenset()  # vuoto = tutti

    @staticmethod
    def da_dizionario(d: dict) -> "Regola":
        for chiave in ("id", "modello", "messaggio"):
            if not d.get(chiave):
                raise ValueError(f"regola senza «{chiave}»: {d}")
        gravita = d.get("gravita", "avviso")
        if gravita not in GRAVITA:
            raise ValueError(f"regola {d['id']}: gravità «{gravita}» sconosciuta (valgono {', '.join(GRAVITA)})")
        flags = _flags(d.get("flags", ""))
        try:
            return Regola(
                id=d["id"], gruppo=d.get("gruppo", "lessico"), modello=re.compile(d["modello"], flags),
                messaggio=d["messaggio"], gravita=gravita, fonte=d.get("fonte", ""),
                citazioni=bool(d.get("citazioni", False)),
                vicino=re.compile(d["vicino"], flags) if d.get("vicino") else None,
                senza=re.compile(d["senza"], flags) if d.get("senza") else None,
                tranne=re.compile(d["tranne"], flags) if d.get("tranne") else None,
                distanza=int(d.get("distanza", 40)), tipi=frozenset(d.get("tipi", [])),
            )
        except re.error as errore:
            raise ValueError(f"regola {d['id']}: espressione non valida ({errore})") from errore


@dataclass(frozen=True)
class VoceGlossario:
    termine: re.Pattern
    spiegazione: re.Pattern
    messaggio: str
    nome: str
    gravita: str = "avviso"
    fonte: str = ""
    gruppo: str = "glossario"
    distanza: int = 150     # la spiegazione deve stare entro questi caratteri da un'occorrenza del termine

    @staticmethod
    def da_dizionario(d: dict) -> "VoceGlossario":
        if not d.get("termine") or not d.get("spiegazione"):
            raise ValueError(f"voce di glossario incompleta: {d}")
        try:
            termine = re.compile(d["termine"], re.I if d.get("maiuscole_libere") else 0)
            spiegazione = re.compile(d["spiegazione"], re.I)
        except re.error as errore:
            raise ValueError(f"voce di glossario «{d['termine']}»: espressione non valida ({errore})") from errore
        nome = d.get("nome") or re.sub(r"\\b|[\\()?:|]", "", d["termine"]).strip() or d["termine"]
        return VoceGlossario(termine, spiegazione, d.get("messaggio", f"«{nome}» va spiegato al pubblico"),
                             nome, d.get("gravita", "avviso"), d.get("fonte", ""), d.get("gruppo", "glossario"),
                             int(d.get("distanza", 150)))


def _flags(sigle: str) -> int:
    totale = 0
    for s in sigle:
        if s not in FLAGS:
            raise ValueError(f"flag «{s}» sconosciuto (valgono {', '.join(FLAGS)})")
        totale |= FLAGS[s]
    return totale


# --- testo visibile ----------------------------------------------------------------------------

def _vuoto(testo: str) -> str:
    """Spazi al posto di ogni carattere, tranne gli a capo: tiene il conto delle righe."""
    return re.sub(r"[^\n]", " ", testo)


def _html(testo: str) -> str:
    def blocco(m):
        return _vuoto(m.group(0))

    testo = re.sub(r"<!--.*?-->", blocco, testo, flags=re.S)
    testo = re.sub(r"<(script|style)\b.*?</\1\s*>", blocco, testo, flags=re.S | re.I)

    def tag(m):
        valori = re.findall(r'\b(?:%s)\s*=\s*"([^"]*)"' % "|".join(ATTRIBUTI_VISIBILI), m.group(0))
        valori += re.findall(r"\b(?:%s)\s*=\s*'([^']*)'" % "|".join(ATTRIBUTI_VISIBILI), m.group(0))
        return " " + " · ".join(v.replace("\n", " ") for v in valori) + " " + "\n" * m.group(0).count("\n")

    return html.unescape(re.sub(r"<[^>]*>", tag, testo))


RE_JS = re.compile(r"//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`", re.S)
RE_PAROLE = re.compile(r"[^\W\d_]{2,}\s+[^\W\d_]{2,}")


def _js(testo: str) -> str:
    """Le stringhe che sembrano testo (almeno due parole); commenti e identificatori restano fuori."""
    uscita: list[str] = []
    fine = 0
    for m in RE_JS.finditer(testo):
        pezzo = m.group(0)
        uscita.append("\n" * testo[fine:m.start()].count("\n"))
        fine = m.end()
        if pezzo[0] in "'\"`" and RE_PAROLE.search(pezzo):
            contenuto = pezzo[1:-1].replace("\\n", " ").replace("\\'", "'").replace('\\"', '"')
            if re.search(r"<[A-Za-z/]", contenuto):   # una stringa che contiene HTML: conta solo il testo che si vede
                contenuto = _html(contenuto)
            uscita.append(contenuto + "  ")
        else:
            uscita.append("\n" * pezzo.count("\n"))
    uscita.append("\n" * testo[fine:].count("\n"))
    return "".join(uscita)


def _md(testo: str) -> str:
    testo = re.sub(r"\A---\n.*?\n---\n", lambda m: _vuoto(m.group(0)), testo, flags=re.S)
    testo = re.sub(r"^(```|~~~).*?^\1[^\n]*$", lambda m: _vuoto(m.group(0)), testo, flags=re.S | re.M)
    testo = re.sub(r"<!--.*?-->", lambda m: _vuoto(m.group(0)), testo, flags=re.S)
    return re.sub(r"\]\([^)\n]*\)", "]", testo)


def testo_visibile(testo: str, tipo: str) -> str:
    """Il testo che un lettore vede, con lo stesso numero di righe dell'originale."""
    if tipo == "html":
        return _html(testo)
    if tipo == "js":
        return _js(testo)
    if tipo == "md":
        return _md(testo)
    raise ValueError(f"tipo di file sconosciuto: {tipo}")


RE_CITAZIONI = re.compile(r"«[^»]*»|“[^”]*”|\"[^\"\n]*\"|`[^`]*`", re.S)


def maschera_citazioni(testo: str) -> str:
    """Spazi al posto delle parole tra caporali, virgolette e codice; stessa lunghezza, stessi a capo."""
    return RE_CITAZIONI.sub(lambda m: _vuoto(m.group(0)), testo)


# --- controllo -----------------------------------------------------------------------------------

def _riga(testo: str, posizione: int) -> int:
    return testo.count("\n", 0, posizione) + 1


def _finestra(testo: str, m: re.Match, distanza: int) -> str:
    return testo[max(0, m.start() - distanza): m.end() + distanza]


def controlla_testo(testo: str, tipo: str, regole: list[Regola], glossario: list[VoceGlossario],
                    nome_file: str) -> list[Rilievo]:
    visibile = testo_visibile(testo, tipo)
    mascherato = maschera_citazioni(visibile)
    trovati: list[Rilievo] = []
    for r in regole:
        if r.tipi and tipo not in r.tipi:
            continue
        base = visibile if r.citazioni else mascherato
        viste: set[int] = set()
        for m in r.modello.finditer(base):
            riga = _riga(base, m.start())
            if riga in viste:
                continue
            finestra = _finestra(visibile if r.citazioni else base, m, r.distanza)
            if r.vicino and not r.vicino.search(finestra.replace(m.group(0), " ", 1)):
                continue
            if r.senza and r.senza.search(finestra):
                continue
            if r.tranne and r.tranne.search(finestra):
                continue
            viste.add(riga)
            trovati.append(Rilievo(nome_file, riga, r.id, r.gravita, r.messaggio, r.fonte, m.group(0)))
    for g in glossario:
        occorrenze = list(g.termine.finditer(visibile))
        if occorrenze and not any(g.spiegazione.search(_finestra(visibile, m, g.distanza)) for m in occorrenze):
            m = occorrenze[0]
            trovati.append(Rilievo(nome_file, _riga(visibile, m.start()), f"glossario:{g.nome}", g.gravita,
                                   g.messaggio, g.fonte, m.group(0)))
    return sorted(trovati, key=lambda x: (x.riga, x.regola))


# --- configurazione e file -----------------------------------------------------------------------

def valida_configurazione(config: dict) -> None:
    if not config.get("insiemi"):
        raise ValueError("la configurazione non ha «insiemi» di file da controllare")
    note = {d.get("gruppo", "lessico") for d in config.get("regole", [])}
    note |= {d.get("gruppo", "glossario") for d in config.get("glossario", [])}
    ids = set()
    for d in config.get("regole", []):
        Regola.da_dizionario(d)
        if d["id"] in ids:
            raise ValueError(f"id di regola ripetuto: {d['id']}")
        ids.add(d["id"])
    for d in config.get("glossario", []):
        VoceGlossario.da_dizionario(d)
    for insieme in config["insiemi"]:
        if not insieme.get("file"):
            raise ValueError(f"l'insieme «{insieme.get('nome', '?')}» non ha «file»")
        for gruppo in insieme.get("gruppi", []):
            if gruppo not in note:
                raise ValueError(f"l'insieme «{insieme.get('nome', '?')}» chiede il gruppo «{gruppo}», che nessuna regola ha")


def _glob_a_regex(modello: str) -> re.Pattern:
    i, uscita = 0, ""
    while i < len(modello):
        if modello.startswith("**/", i):
            uscita += "(?:.*/)?"
            i += 3
        elif modello.startswith("**", i):
            uscita += ".*"
            i += 2
        elif modello[i] == "*":
            uscita += "[^/]*"
            i += 1
        elif modello[i] == "?":
            uscita += "[^/]"
            i += 1
        else:
            uscita += re.escape(modello[i])
            i += 1
    return re.compile(uscita + r"\Z")


def corrisponde(percorso: str, modelli: list[str]) -> bool:
    return any(_glob_a_regex(m).match(percorso) for m in modelli)


def file_da_controllare(radice: Path, insieme: dict) -> list[Path]:
    trovati: dict[Path, None] = {}
    for modello in insieme["file"]:
        for p in sorted(radice.glob(modello)):
            if p.is_file() and p.suffix in TIPI:
                relativo = p.relative_to(radice).as_posix()
                if not corrisponde(relativo, insieme.get("escludi", [])):
                    trovati[p] = None
    return list(trovati)


def _regole_dell_insieme(config: dict, insieme: dict, solo: set[str] | None):
    gruppi = set(insieme["gruppi"]) if insieme.get("gruppi") else None
    regole = [Regola.da_dizionario(d) for d in config.get("regole", [])]
    voci = [VoceGlossario.da_dizionario(d) for d in config.get("glossario", [])]
    regole = [r for r in regole if (gruppi is None or r.gruppo in gruppi) and (not solo or r.id in solo)]
    voci = [v for v in voci if (gruppi is None or v.gruppo in gruppi) and (not solo or f"glossario:{v.nome}" in solo)]
    return regole, voci


def _controlla_file(radice: Path, p: Path, regole, voci) -> list[Rilievo]:
    relativo = p.relative_to(radice).as_posix() if p.is_relative_to(radice) else str(p)
    testo = p.read_text(encoding="utf-8", errors="replace")
    return controlla_testo(testo, TIPI[p.suffix], regole, voci, relativo)


def controlla_progetto(radice: Path, config: dict, solo: set[str] | None = None,
                       file: list[Path] | None = None) -> list[Rilievo]:
    valida_configurazione(config)
    rilievi: list[Rilievo] = []
    if file:
        for p in file:
            p = p.resolve()
            relativo = p.relative_to(radice).as_posix() if p.is_relative_to(radice) else str(p)
            insieme = next((i for i in config["insiemi"] if corrisponde(relativo, i["file"])), config["insiemi"][0])
            rilievi += _controlla_file(radice, p, *_regole_dell_insieme(config, insieme, solo))
        return rilievi
    visti: set[Path] = set()
    for insieme in config["insiemi"]:
        regole, voci = _regole_dell_insieme(config, insieme, solo)
        for p in file_da_controllare(radice, insieme):
            if p not in visti:
                visti.add(p)
                rilievi += _controlla_file(radice, p, regole, voci)
    return rilievi


def codice_uscita(rilievi: list[Rilievo], avvisi_come_errori: bool = False) -> int:
    return int(any(r.gravita == "errore" or avvisi_come_errori for r in rilievi))


def formatta(r: Rilievo) -> str:
    fonte = f" ({r.fonte})" if r.fonte else ""
    return f"{r.file}:{r.riga}: {r.gravita} {r.regola}: {r.messaggio}{fonte}"


def a_json(rilievi: list[Rilievo]) -> str:
    return json.dumps([asdict(r) for r in rilievi], ensure_ascii=False, indent=2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="*", type=Path, help="file da controllare (di norma quelli degli insiemi)")
    ap.add_argument("--radice", type=Path, default=Path.cwd())
    ap.add_argument("--config", type=Path, help=f"default: {CONFIGURAZIONE} nella radice")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--solo", action="append", default=[], metavar="ID", help="solo questa regola (ripetibile)")
    ap.add_argument("--avvisi-come-errori", action="store_true")
    args = ap.parse_args(argv)
    radice = args.radice.resolve()
    percorso = args.config or radice / CONFIGURAZIONE
    try:
        config = json.loads(percorso.read_text(encoding="utf-8"))
        rilievi = controlla_progetto(radice, config, set(args.solo) or None, args.file or None)
    except (OSError, ValueError) as errore:
        print(f"Errore: {errore}", file=sys.stderr)
        return 2
    if args.json:
        print(a_json(rilievi))
    else:
        for r in rilievi:
            print(formatta(r))
        errori = sum(r.gravita == "errore" for r in rilievi)
        print(f"{len(rilievi)} rilievi ({errori} errori, {len(rilievi) - errori} avvisi)")
    return codice_uscita(rilievi, args.avvisi_come_errori)


if __name__ == "__main__":
    sys.exit(main())
