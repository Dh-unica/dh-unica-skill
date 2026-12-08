#!/usr/bin/env python3
"""Controlla nel browser le pagine di un sito statico prima di pubblicarlo.

    python3 controllo_anteprima.py [--radice DIR] [--config FILE] [--anteprima DIR] [--pagina NOME ...]
                                   [--solo CONTROLLO ...] [--json] [--avvisi-come-errori]
    python3 controllo_anteprima.py --schermate CARTELLA [--movimento-ridotto] [--pagina NOME ...]
    python3 controllo_anteprima.py --confronta CARTELLA_PRIMA CARTELLA_DOPO

Il codice non contiene parole di nessun progetto: l'elenco delle pagine, le soglie e le regole stanno nella
configurazione (`controllo-anteprima.json`). Il browser si pilota con `playwright-cli run-code`, lanciato da
una cartella temporanea fuori dal progetto; la cartella dell'anteprima si serve con un server locale che
questo script avvia e ferma. Le funzioni sopra `# --- browser` sono pure e hanno i loro test.
Uscita: `pagina: gravità controllo: messaggio [dettaglio]`, o JSON con `--json`. Codice d'uscita 1 se c'è un
errore (con `--avvisi-come-errori` anche un avviso; con `--confronta` anche una differenza), 2 se la
configurazione o il browser non vanno. Solo libreria standard; servono `playwright-cli` e, per il rapporto
dei video, `ffprobe`.
"""
from __future__ import annotations

import argparse
import difflib
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

AQUI = Path(__file__).resolve().parent
SKILL = AQUI.parent
SONDA = AQUI / "sonda.js"
AXE = SKILL / "assets" / "axe" / "axe.min.js"
CONFIGURAZIONE = "controllo-anteprima.json"

CONTROLLI = ("console", "http", "icona", "scorrimento", "collegamenti", "testo-piccolo", "contrasto",
             "senza-webgl", "video", "misure")
GRAVITA = ("avviso", "errore")
GRAVITA_DEFAULT = {
    "console": "errore", "http": "errore", "icona": "errore", "scorrimento": "errore", "collegamenti": "errore",
    "testo-piccolo": "avviso", "contrasto": "avviso", "senza-webgl": "errore", "video": "errore", "misure": "avviso",
}
# controlli che hanno bisogno di una parte della sonda in più (il resto gira sempre)
PARTI = {"collegamenti", "testo-piccolo", "contrasto", "scorrimento", "senza-webgl"}
DEFAULT = {
    "viewport": {"desktop": [1440, 900], "mobile": [390, 844]},
    "attesa_ms": 1500, "testo_min_px": 18, "axe_regole": ["color-contrast"],
    "ignora": {"console": [], "url": []}, "misure": None,
    "confronto": {"ignora_collegamenti": r"#nota-\d+$"},
    "tolleranza_rapporto": 0.01,
}


class ErroreBrowser(RuntimeError):
    """Il browser ha restituito un errore o un'uscita che non si legge."""


@dataclass(frozen=True)
class Pagina:
    nome: str
    url: str                       # relativo alla radice dell'anteprima: «index.html» o «storie/x/»
    azioni: tuple = ()             # clic o tasti da fare prima dei controlli
    stati: tuple = ()              # viste in più per le schermate: {nome, azioni}
    pagina_intera: bool = True


@dataclass(frozen=True)
class Rilievo:
    pagina: str
    controllo: str
    gravita: str
    messaggio: str
    dettaglio: str = ""


# --- parti pure -----------------------------------------------------------------------------------------------

def _nome_da_url(url: str) -> str:
    s = re.sub(r"(^|/)index\.html?$|\.html?$", "", url).strip("/")
    return re.sub(r"[^\w.-]+", "-", s) or "home"


def elenco_pagine(radice: Path, voci: list) -> list[Pagina]:
    """Le pagine da controllare: ogni voce è un percorso (con glob) o un oggetto `{percorso, nome, ...}`.
    Una cartella vale per il suo `index.html`; una voce che non trova niente è un errore, non un silenzio."""
    trovate: dict[str, Pagina] = {}
    for voce in voci:
        d = {"percorso": voce} if isinstance(voce, str) else dict(voce)
        modello = re.sub(r"/+", "/", d["percorso"]).lstrip("/")
        candidati = sorted(radice.glob(modello.rstrip("/") or "."), key=lambda p: p.as_posix())
        solo_cartelle = modello.endswith("/")
        nuove = []
        for c in candidati:
            if solo_cartelle and not c.is_dir():
                continue
            if c.is_dir():
                if not (c / "index.html").is_file():
                    continue
                rel = c.relative_to(radice).as_posix()
                url = (rel + "/") if rel != "." else "index.html"
            elif c.is_file() and c.suffix in (".html", ".htm"):
                url = c.relative_to(radice).as_posix()
            else:
                continue
            nuove.append(url)
        if not nuove:
            raise ValueError(f"la pagina «{d['percorso']}» non c'è nella cartella {radice}")
        for url in nuove:
            if url in trovate:
                continue
            nome = d.get("nome") if len(nuove) == 1 and d.get("nome") else _nome_da_url(url)
            trovate[url] = Pagina(nome=nome, url=url, azioni=tuple(d.get("azioni", ())),
                                  stati=tuple(d.get("stati", ())), pagina_intera=bool(d.get("pagina_intera", True)))
    return list(trovate.values())


def filtra(pagine: list[Pagina], nomi: list[str] | None) -> list[Pagina]:
    if not nomi:
        return pagine
    ci_sono = {p.nome for p in pagine}
    for n in nomi:
        if n not in ci_sono:
            raise ValueError(f"nessuna pagina si chiama «{n}» (ci sono: {', '.join(sorted(ci_sono))})")
    return [p for p in pagine if p.nome in nomi]


def valida_configurazione(cfg: dict) -> dict:
    """Controlla la configurazione e la completa con i valori di default (non modifica l'originale)."""
    if not isinstance(cfg.get("anteprima"), str) or not cfg["anteprima"]:
        raise ValueError("configurazione: manca «anteprima», la cartella da servire (relativa alla radice del progetto)")
    if not isinstance(cfg.get("pagine"), list):
        raise ValueError("configurazione: «pagine» deve essere un elenco di percorsi o di oggetti")
    gravita = dict(GRAVITA_DEFAULT)
    for chiave, valore in (cfg.get("gravita") or {}).items():
        if chiave not in GRAVITA_DEFAULT:
            raise ValueError(f"configurazione: il controllo «{chiave}» non esiste (valgono {', '.join(CONTROLLI)})")
        if valore not in GRAVITA:
            raise ValueError(f"configurazione: gravità «{valore}» sconosciuta per «{chiave}» (valgono {', '.join(GRAVITA)})")
        gravita[chiave] = valore
    completa = {**DEFAULT, **{k: v for k, v in cfg.items() if k != "gravita"}, "gravita": gravita}
    completa["viewport"] = {**DEFAULT["viewport"], **(cfg.get("viewport") or {})}
    completa["ignora"] = {**DEFAULT["ignora"], **(cfg.get("ignora") or {})}
    completa["confronto"] = {**DEFAULT["confronto"], **(cfg.get("confronto") or {})}
    if completa["misure"]:
        for chiave in ("modello", "messaggio"):
            if not completa["misure"].get(chiave):
                raise ValueError(f"configurazione: «misure» senza «{chiave}»")
        try:
            re.compile(completa["misure"]["modello"])
        except re.error as e:
            raise ValueError(f"configurazione: «misure.modello» non è un'espressione valida ({e})") from e
    return completa


def leggi_risultato(uscita: str) -> dict:
    """Il JSON che `playwright-cli run-code` stampa dopo «### Result»; un «### Error» diventa un'eccezione."""
    errore = re.search(r"### Error\n(.*?)(?=\n### |\Z)", uscita, re.S)
    if errore:
        raise ErroreBrowser(errore.group(1).strip())
    m = re.search(r"### Result\n(.*?)(?=\n### |\Z)", uscita, re.S)
    if not m:
        raise ErroreBrowser("il browser non ha restituito un risultato: " + uscita.strip()[:300])
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise ErroreBrowser(f"risultato del browser non leggibile ({e}): {m.group(1)[:200]}") from e


def trova_misure(testo: str, regola: dict) -> list[str]:
    """Le misure con i decimali che non hanno «circa» (o simili) entro `distanza` caratteri."""
    flags = re.I if "i" in regola.get("flags", "i") else 0
    modello = re.compile(regola["modello"], flags)
    senza = re.compile(regola["senza"], flags) if regola.get("senza") else None
    tranne = re.compile(regola["tranne"], flags) if regola.get("tranne") else None
    d = int(regola.get("distanza", 40))
    trovate = []
    for m in modello.finditer(testo):
        finestra = testo[max(0, m.start() - d): m.end() + d]
        if senza and senza.search(finestra):
            continue
        if tranne and tranne.search(finestra):
            continue
        trovate.append(re.sub(r"\s+", " ", testo[max(0, m.start() - 40): m.end() + 40]).strip())
    return trovate


def rapporto_video(flusso: dict) -> float:
    """Il rapporto d'aspetto con cui il video si mostra (larghezza × SAR / altezza), come lo dà ffprobe."""
    sar = 1.0
    m = re.fullmatch(r"(\d+)[:/](\d+)", str(flusso.get("sample_aspect_ratio", "")))
    if m and int(m.group(1)) and int(m.group(2)):
        sar = int(m.group(1)) / int(m.group(2))
    return flusso["width"] * sar / flusso["height"]


def rapporto_css(valore: str) -> float | None:
    """Il valore calcolato di `aspect-ratio` («16 / 9», «auto 4 / 3», «1.5») come numero; None se è «auto»."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:/\s*(\d+(?:\.\d+)?))?", valore or "")
    if not m:
        return None
    return float(m.group(1)) / float(m.group(2) or 1)


def _ignorati(modelli: list[str], testo: str) -> bool:
    return any(re.search(m, testo) for m in modelli)


def rilievi_da_sonda(pagina: Pagina, dati: dict, config: dict, rapporti_video: dict | None = None) -> list[Rilievo]:
    """Dai dati grezzi della sonda ai rilievi. `config.solo` limita i controlli, `config.gravita` li ripesa."""
    rapporti_video = rapporti_video or {}
    gravita = {**GRAVITA_DEFAULT, **(config.get("gravita") or {})}
    solo = set(config.get("solo") or CONTROLLI)
    ignora = config.get("ignora") or {}
    ign_console, ign_url = ignora.get("console", []), ignora.get("url", [])
    tolleranza = config.get("tolleranza_rapporto", DEFAULT["tolleranza_rapporto"])
    minimo = config.get("testo_min_px", DEFAULT["testo_min_px"])
    out: list[Rilievo] = []

    def aggiungi(controllo: str, messaggio: str, dettaglio: str = ""):
        if controllo in solo:
            out.append(Rilievo(pagina.nome, controllo, gravita[controllo], messaggio, dettaglio))

    d = dati.get("desktop", {})
    url_http = {h["url"] for h in d.get("http", [])}
    for c in d.get("console", []):
        if c["url"] in url_http or _ignorati(ign_console, c["testo"]):
            continue
        aggiungi("console", f"errore nella console: {c['testo'][:200]}", c["url"])
    for e in d.get("eccezioni", []):
        if not _ignorati(ign_console, e):
            aggiungi("console", f"eccezione non gestita: {e[:200]}")
    for h in d.get("http", []):
        if not _ignorati(ign_url, h["url"]):
            aggiungi("http", f"risposta {h['stato']}", h["url"])
    for f in d.get("falliti", []):
        if not _ignorati(ign_url, f["url"]):
            aggiungi("http", f"richiesta fallita ({f['errore']})", f["url"])
    icona = d.get("icona")
    if icona and (icona["stato"] >= 400 or icona["stato"] == 0) and not _ignorati(ign_url, icona["url"]):
        come = "dichiarata nella pagina" if icona["dichiarata"] else "non dichiarata: il browser la chiede alla radice"
        aggiungi("icona", f"icona ({come}) con risposta {icona['stato']}", icona["url"])
    for c in d.get("collegamenti", []):
        if (c["stato"] >= 400 or c["stato"] == 0) and not _ignorati(ign_url, c["url"]):
            aggiungi("collegamenti", f"il collegamento relativo «{c['testo']}» ({c['href']}) risponde {c['stato']}: "
                                     f"aperto in una scheda nuova non funziona", c["url"])
    for v in d.get("video", []):
        css, file = rapporto_css(v.get("aspect", "")), rapporti_video.get(v["src"])
        if css and file and abs(css / file - 1) > tolleranza:
            aggiungi("video", f"il CSS dà al video il rapporto {css:.2f}, il file ha {file:.2f}: bande nere o immagine tagliata",
                     f"{v['src']} · aspect-ratio: {v['aspect']}")
    for vista, piccoli in (("desktop", d.get("testo_piccolo", [])), ("mobile", (dati.get("mobile") or {}).get("testo_piccolo", []))):
        if piccoli:
            righe = "\n".join(f"{g['selettore']}  {g['px']:g} px  ×{g['n']}  «{g['esempio']}»" for g in piccoli[:10])
            aggiungi("testo-piccolo", f"{sum(g['n'] for g in piccoli)} testi sotto i {minimo} px in {len(piccoli)} gruppi ({vista})", righe)
    for a in d.get("axe") or []:
        righe = "\n".join(f"{n['target']}: {n['sommario']}" for n in a["nodi"])
        aggiungi("contrasto", f"{a['aiuto']} ({a['id']}): {a.get('totale', len(a['nodi']))} elementi", righe)
    s = (dati.get("mobile") or {}).get("scorrimento")
    if s and s["scorrevole"] > s["larghezza"] + 1:
        aggiungi("scorrimento", f"scorrimento orizzontale: la pagina è larga {s['scorrevole']} px in {s['larghezza']} px",
                 "; ".join(s.get("elementi", [])))
    w = dati.get("senza_webgl") or {}
    if w.get("eccezioni"):
        aggiungi("senza-webgl", f"senza WebGL la pagina lancia {len(w['eccezioni'])} eccezioni non gestite", "; ".join(w["eccezioni"][:5]))
    if config.get("misure"):
        for estratto in trova_misure(d.get("testo", ""), config["misure"]):
            aggiungi("misure", config["misure"]["messaggio"], estratto)
    return out


def codice_uscita(rilievi: list[Rilievo], avvisi_come_errori: bool = False) -> int:
    return 1 if any(r.gravita == "errore" or avvisi_come_errori for r in rilievi) else 0


def formatta(r: Rilievo) -> str:
    testa = f"{r.pagina}: {r.gravita} {r.controllo}: {r.messaggio}"
    if not r.dettaglio:
        return testa
    if "\n" in r.dettaglio:
        return testa + "\n" + "\n".join("    " + riga for riga in r.dettaglio.splitlines())
    return f"{testa} [{r.dettaglio}]"


def in_json(rilievi: list[Rilievo]) -> str:
    return json.dumps([asdict(r) for r in rilievi], ensure_ascii=False, indent=1)


def relativo(url: str, origine: str) -> str:
    """L'indirizzo senza l'origine del server locale (la porta cambia a ogni prova); gli esterni restano interi."""
    return url[len(origine):] if url.startswith(origine) else url


def _righe(testo: str) -> list[str]:
    return [r for r in (re.sub(r"\s+", " ", riga).strip() for riga in (testo or "").splitlines()) if r]


def confronta_estratti(prima: dict, dopo: dict, ignora_collegamenti: str = DEFAULT["confronto"]["ignora_collegamenti"]) -> dict:
    """Che cosa cambia tra due estratti `{testo, collegamenti:[{testo, href}]}`: righe di testo e collegamenti.
    I richiami interni (per esempio `#nota-3`) non contano; l'ordine dei collegamenti nemmeno."""
    a, b = _righe(prima["testo"]), _righe(dopo["testo"])
    testo = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            testo += [f"- {r}" for r in a[i1:i2]] + [f"+ {r}" for r in b[j1:j2]]
    ign = re.compile(ignora_collegamenti)

    def insieme(estratto):
        return Counter((re.sub(r"\s+", " ", c["testo"]).strip(), c["href"]) for c in estratto["collegamenti"] if not ign.search(c["href"]))

    ia, ib = insieme(prima), insieme(dopo)
    collegamenti = [f"- {t} → {h}" for (t, h) in (ia - ib).elements()] + [f"+ {t} → {h}" for (t, h) in (ib - ia).elements()]
    return {"testo": testo, "collegamenti": sorted(collegamenti)}


# --- browser e server locale ---------------------------------------------------------------------------------

def avvia_server(cartella: Path) -> tuple[http.server.ThreadingHTTPServer, str]:
    class Silenzioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    class Server(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address):   # il browser chiude le richieste dei video: non è un errore
            pass

    server = Server(("127.0.0.1", 0), functools.partial(Silenzioso, directory=str(cartella)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/"


class Browser:
    """Una sessione di `playwright-cli`, lanciata da una cartella temporanea fuori dal progetto."""

    def __init__(self):
        if not shutil.which("playwright-cli"):
            raise ErroreBrowser("manca `playwright-cli` (npm install -g @playwright/cli)")
        self.cartella = tempfile.mkdtemp(prefix="playwright-controllo-anteprima-")
        self.sessione = f"anteprima{os.getpid()}"
        self._cli("open", "about:blank")

    def _cli(self, *args, timeout=240):
        r = subprocess.run(["playwright-cli", f"-s={self.sessione}", *args], cwd=self.cartella, capture_output=True,
                           text=True, timeout=timeout)
        return r.stdout + r.stderr

    def esegui(self, parametri: dict) -> dict:
        codice = SONDA.read_text().replace("/*PARAMETRI*/ null", json.dumps(parametri, ensure_ascii=False))
        return leggi_risultato(self._cli("run-code", codice))

    def chiudi(self):
        try:
            self._cli("close", timeout=30)
        finally:
            shutil.rmtree(self.cartella, ignore_errors=True)


def rapporti_dei_video(dati: dict, origine: str, cartella: Path, cache: dict) -> dict:
    """Rapporto d'aspetto di ogni file video della pagina, letto con ffprobe (None se non si legge)."""
    out = {}
    for v in (dati.get("desktop") or {}).get("video", []):
        src = v["src"]
        if src in cache:
            out[src] = cache[src]
            continue
        file = cartella / unquote(urlparse(relativo(src, origine)).path).lstrip("/")
        valore = None
        if file.is_file() and shutil.which("ffprobe"):
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height,sample_aspect_ratio", "-of", "json", str(file)],
                               capture_output=True, text=True)
            try:
                valore = rapporto_video(json.loads(r.stdout)["streams"][0])
            except (ValueError, KeyError, IndexError):
                valore = None
        cache[src] = out[src] = valore
    return {k: v for k, v in out.items() if v}


def parametri_base(cfg: dict, origine: str, pagina: Pagina) -> dict:
    vp = cfg["viewport"]
    return {"url": origine + pagina.url, "attesa": cfg["attesa_ms"], "testoMinPx": cfg["testo_min_px"],
            "desktop": {"w": vp["desktop"][0], "h": vp["desktop"][1]},
            "mobile": {"w": vp["mobile"][0], "h": vp["mobile"][1], "mobile": True},
            "azioni": list(pagina.azioni), "axe": None, "axeRegole": cfg["axe_regole"]}


def controlla(cfg: dict, cartella: Path, pagine: list[Pagina], solo: list[str] | None, avanzamento=print) -> tuple[list[Rilievo], dict]:
    attivi = set(solo or CONTROLLI)
    parti = sorted(attivi & PARTI)
    cfg = {**cfg, "solo": sorted(attivi)}
    server, origine = avvia_server(cartella)
    browser = Browser()
    tutti, tempi, cache = [], {}, {}
    try:
        for p in pagine:
            t0 = time.time()
            par = {**parametri_base(cfg, origine, p), "modo": "controllo", "parti": parti,
                   "axe": str(AXE) if "contrasto" in attivi and AXE.is_file() else None}
            dati = browser.esegui(par)
            rilievi = rilievi_da_sonda(p, dati, cfg, rapporti_dei_video(dati, origine, cartella, cache))
            rilievi = [Rilievo(r.pagina, r.controllo, r.gravita, r.messaggio, r.dettaglio.replace(origine, "/")) for r in rilievi]
            for e in dati.get("azioni_errore", []):
                rilievi.append(Rilievo(p.nome, "console", "avviso", f"un'azione della configurazione non è riuscita: {e}"))
            tempi[p.nome] = time.time() - t0
            avanzamento(f"  {p.nome}: {len(rilievi)} rilievi in {tempi[p.nome]:.1f} s")
            tutti += rilievi
    finally:
        browser.chiudi()
        server.shutdown()
    return tutti, tempi


def schermate(cfg: dict, cartella: Path, pagine: list[Pagina], uscita: Path, ridotto: bool, avanzamento=print) -> tuple[list[str], float]:
    uscita.mkdir(parents=True, exist_ok=True)
    server, origine = avvia_server(cartella)
    browser = Browser()
    file, t0 = [], time.time()
    try:
        for p in pagine:
            par = {**parametri_base(cfg, origine, p), "modo": "schermate", "cartella": str(uscita.resolve()), "nome": p.nome,
                   "paginaIntera": p.pagina_intera, "stati": list(p.stati), "ridotto": ridotto}
            r = browser.esegui(par)
            file += r["file"]
            avanzamento(f"  {p.nome}: {len(r['file'])} schermate")
            for e in r.get("azioni_errore", []):
                avanzamento(f"    azione non riuscita: {e}")
    finally:
        browser.chiudi()
        server.shutdown()
    return file, time.time() - t0


def estrai(cfg: dict, cartella: Path, pagine: list[Pagina]) -> dict:
    """Testo e collegamenti di ogni pagina, come li vede il browser (indirizzi senza origine)."""
    server, origine = avvia_server(cartella)
    browser = Browser()
    out = {}
    try:
        for p in pagine:
            r = browser.esegui({**parametri_base(cfg, origine, p), "modo": "estrazione"})
            out[p.url] = {"testo": r["testo"], "collegamenti": [
                {"testo": c["testo"], "href": relativo(c["url"], origine)} for c in r["collegamenti"]]}
    finally:
        browser.chiudi()
        server.shutdown()
    return out


def confronta_cartelle(cfg: dict, prima: Path, dopo: Path, nomi: list[str] | None) -> tuple[dict, dict]:
    pp = elenco_pagine_tollerante(prima, cfg["pagine"])
    pd = elenco_pagine_tollerante(dopo, cfg["pagine"])
    if nomi:
        pp = [p for p in pp if p.nome in nomi]
        pd = [p for p in pd if p.nome in nomi]
    a, b = estrai(cfg, prima, pp), estrai(cfg, dopo, pd)
    differenze = {}
    for url in sorted(set(a) | set(b)):
        if url not in a:
            differenze[url] = {"pagina": "nuova", "testo": [], "collegamenti": []}
        elif url not in b:
            differenze[url] = {"pagina": "tolta", "testo": [], "collegamenti": []}
        else:
            d = confronta_estratti(a[url], b[url], cfg["confronto"]["ignora_collegamenti"])
            if d["testo"] or d["collegamenti"]:
                differenze[url] = {"pagina": "cambiata", **d}
    return differenze, {"pagine_prima": len(a), "pagine_dopo": len(b),
                        "caratteri_dopo": sum(len(x["testo"]) for x in b.values()),
                        "collegamenti_dopo": sum(len(x["collegamenti"]) for x in b.values())}


def elenco_pagine_tollerante(radice: Path, voci: list) -> list[Pagina]:
    """Come `elenco_pagine`, ma una voce senza pagine in questa cartella si salta (può esserci solo nell'altra)."""
    out: dict[str, Pagina] = {}
    for v in voci:
        try:
            for p in elenco_pagine(radice, [v]):
                out.setdefault(p.url, p)
        except ValueError:
            continue
    return list(out.values())


def carica_configurazione(percorso: Path) -> dict:
    try:
        return valida_configurazione(json.loads(percorso.read_text()))
    except FileNotFoundError:
        raise ValueError(f"manca la configurazione {percorso}: si crea da assets/controllo-anteprima.esempio.json") from None
    except json.JSONDecodeError as e:
        raise ValueError(f"{percorso}: JSON non valido ({e})") from e


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Controlla nel browser le pagine di un sito statico.")
    ap.add_argument("--radice", type=Path, default=Path.cwd(), help="radice del progetto (default: cartella corrente)")
    ap.add_argument("--config", type=Path, help=f"configurazione (default: <radice>/{CONFIGURAZIONE})")
    ap.add_argument("--anteprima", type=Path, help="cartella da servire, al posto di quella della configurazione")
    ap.add_argument("--pagina", action="append", help="solo questa pagina (per nome), ripetibile")
    ap.add_argument("--solo", action="append", choices=CONTROLLI, help="solo questo controllo, ripetibile")
    ap.add_argument("--json", action="store_true", help="rilievi in JSON")
    ap.add_argument("--avvisi-come-errori", action="store_true")
    ap.add_argument("--schermate", type=Path, metavar="CARTELLA", help="desktop e mobile di ogni pagina in questa cartella")
    ap.add_argument("--movimento-ridotto", action="store_true", help="con --schermate, anche con prefers-reduced-motion")
    ap.add_argument("--confronta", nargs=2, type=Path, metavar=("PRIMA", "DOPO"), help="confronta testo e collegamenti di due cartelle")
    a = ap.parse_args(argv)
    radice = a.radice.resolve()
    try:
        cfg = carica_configurazione(a.config or radice / CONFIGURAZIONE)
        if a.confronta:
            prima, dopo = (c.resolve() for c in a.confronta)
            for c in (prima, dopo):
                if not c.is_dir():
                    raise ValueError(f"la cartella {c} non c'è")
            differenze, totali = confronta_cartelle(cfg, prima, dopo, a.pagina)
            if a.json:
                print(json.dumps({"differenze": differenze, "totali": totali}, ensure_ascii=False, indent=1))
            else:
                for url, d in differenze.items():
                    print(f"{url}: pagina {d['pagina']}")
                    for riga in d["testo"] + d["collegamenti"]:
                        print("    " + riga)
                print(f"{totali['pagine_dopo']} pagine ({totali['pagine_prima']} prima), {totali['caratteri_dopo']} caratteri e "
                      f"{totali['collegamenti_dopo']} collegamenti dopo: "
                      + (f"{len(differenze)} pagine con differenze" if differenze else "nessuna differenza"))
            return 1 if differenze else 0
        cartella = (a.anteprima or (radice / cfg["anteprima"])).resolve()
        if not cartella.is_dir():
            raise ValueError(f"la cartella dell'anteprima {cartella} non c'è: preparala come dice la documentazione del progetto")
        pagine = filtra(elenco_pagine(cartella, cfg["pagine"]), a.pagina)
        if a.schermate:
            file, secondi = schermate(cfg, cartella, pagine, a.schermate, a.movimento_ridotto)
            print(f"{len(file)} schermate di {len(pagine)} pagine in {a.schermate} ({secondi:.1f} s)")
            return 0
        t0 = time.time()
        rilievi, tempi = controlla(cfg, cartella, pagine, a.solo, avanzamento=(lambda *_: None) if a.json else print)
    except (ValueError, ErroreBrowser, subprocess.TimeoutExpired) as e:
        print(f"errore: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(in_json(rilievi))
    else:
        for r in rilievi:
            print(formatta(r))
        n_err = sum(r.gravita == "errore" for r in rilievi)
        print(f"{len(pagine)} pagine controllate in {time.time() - t0:.1f} s: {n_err} errori, {len(rilievi) - n_err} avvisi")
    return codice_uscita(rilievi, a.avvisi_come_errori)


if __name__ == "__main__":
    sys.exit(main())
