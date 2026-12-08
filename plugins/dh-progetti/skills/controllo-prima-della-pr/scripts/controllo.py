#!/usr/bin/env python3
"""Lancia i controlli del progetto prima di aprire una pull request (sola lettura).

I controlli stanno in `.dh/progetto.json`, nell'elenco `controlli`: ognuno ha `nome`, `comando` (eseguito
dalla radice del repository) e, facoltativi, `percorsi` (modelli dei file che il controllo riguarda) e
`timeout` in secondi. Prima dei controlli del progetto girano quelli incorporati: branch non indietro
rispetto alla base, modifiche non committate e, se la configurazione ha un file del piano, il piano
allineato alle issue.

  controllo.py [--rapido] [--fetch] [--solo NOME ...] [--elenco] [--righe N]

  --rapido   solo i controlli i cui percorsi toccano i file cambiati rispetto alla base (commit, modifiche
             e file nuovi); i controlli senza percorsi girano sempre. Il piano gira solo se il suo file è
             cambiato, perché interroga GitHub.
  --fetch    prima del controllo `branch` lancia `git fetch` (30 s al massimo; senza rete il controllo
             prosegue con un avviso). Senza `--fetch` il controllo non usa la rete e avvisa se l'ultimo
             fetch risale a più di un giorno fa.
  --solo     solo i controlli con quel nome (anche quelli incorporati: branch, modifiche, piano).
  --elenco   mostra i controlli e non ne lancia nessuno.
  --righe    righe finali dell'uscita mostrate per ogni controllo fallito (default 15).

Esce con 1 se almeno un controllo fallisce. Non modifica file e non scrive su GitHub. Solo libreria standard.
"""

import argparse
import re
import subprocess
import sys
import time
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import config_progetto as configurazione  # noqa: E402

Esito = namedtuple("Esito", "nome ok codice secondi uscita avviso", defaults=("",))

INCORPORATI = ("branch", "modifiche", "piano")
TIMEOUT_PREDEFINITO = 600
SOGLIA_FETCH = 24 * 3600   # oltre un giorno dall'ultimo fetch il controllo `branch` avvisa
TIMEOUT_FETCH = 30
SCRIPT_ATTIVITA = (Path(__file__).resolve().parents[2] / "documentazione-attivita" / "scripts" / "attivita.py")


# --- parti pure -------------------------------------------------------------------------------------------


def _modello_in_regex(modello):
    """Modello di percorso -> regex: `*` dentro una cartella, `**` attraverso le cartelle, il resto letterale."""
    if not any(simbolo in modello for simbolo in "*?"):
        base = modello.rstrip("/")
        return re.compile(re.escape(base) + r"(/.*)?$")
    regex = ""
    i = 0
    while i < len(modello):
        if modello.startswith("**/", i):
            regex += r"(?:.*/)?"
            i += 3
        elif modello.startswith("**", i):
            regex += ".*"
            i += 2
        elif modello[i] == "*":
            regex += "[^/]*"
            i += 1
        elif modello[i] == "?":
            regex += "[^/]"
            i += 1
        else:
            regex += re.escape(modello[i])
            i += 1
    return re.compile(regex + "$")


def corrisponde(percorso, modello):
    """Vero se il percorso (relativo alla radice) rientra nel modello."""
    return bool(_modello_in_regex(modello).match(percorso))


def scegli(controlli, cambiati, rapido, solo=None):
    """(da eseguire, saltati). Senza `rapido` tutti; con `rapido` quelli senza percorsi o toccati dai file cambiati."""
    if solo:
        nomi = {controllo["nome"] for controllo in controlli}
        mancanti = [nome for nome in solo if nome not in nomi]
        if mancanti:
            raise ValueError("controllo sconosciuto: " + ", ".join(mancanti))
        controlli = [controllo for controllo in controlli if controllo["nome"] in solo]
    if not rapido:
        return list(controlli), []
    eseguire, saltati = [], []
    for controllo in controlli:
        percorsi = controllo.get("percorsi") or []
        toccato = not percorsi or any(corrisponde(f, m) for f in cambiati for m in percorsi)
        (eseguire if toccato else saltati).append(controllo)
    return eseguire, saltati


def rapporto(esiti, saltati, secondi, righe_uscita=15):
    """Testo dell'esito: una riga per controllo, la coda dell'uscita dei falliti, il riepilogo."""
    righe = []
    for esito in esiti:
        etichetta = "ok     " if esito.ok else "FALLITO"
        righe.append(f"{etichetta}  {esito.nome:<28} {esito.secondi:6.1f} s")
    for controllo in saltati:
        righe.append(f"saltato  {controllo['nome']:<28}")
    for esito in esiti:
        if not esito.ok:
            coda = esito.uscita.strip().splitlines()[-righe_uscita:]
            righe += ["", f"--- {esito.nome} (codice {esito.codice}) ---", *coda]
    for esito in esiti:
        if esito.avviso:
            righe += ["", f"avviso ({esito.nome}): {esito.avviso}"]
    falliti = sum(1 for e in esiti if not e.ok)
    righe += ["", f"{len(esiti) - falliti} ok, {falliti} falliti, {len(saltati)} saltati in {secondi:.1f} s"]
    return "\n".join(righe)


# --- esecuzione -------------------------------------------------------------------------------------------


def esegui(controllo, radice):
    """Lancia il comando di un controllo dalla radice; non solleva errori, restituisce l'Esito."""
    inizio = time.monotonic()
    try:
        risultato = subprocess.run(controllo["comando"], shell=True, cwd=radice, capture_output=True, text=True,
                                   timeout=controllo.get("timeout", TIMEOUT_PREDEFINITO))
        codice, uscita = risultato.returncode, risultato.stdout + risultato.stderr
    except subprocess.TimeoutExpired as errore:
        parziale = (errore.stdout or b"")
        parziale = parziale.decode(errors="replace") if isinstance(parziale, bytes) else parziale
        codice, uscita = 124, parziale + f"\nTempo scaduto dopo {controllo.get('timeout', TIMEOUT_PREDEFINITO)} s"
    return Esito(controllo["nome"], codice == 0, codice, time.monotonic() - inizio, uscita)


def _git(radice, *argomenti):
    return subprocess.run(["git", *argomenti], cwd=radice, capture_output=True, text=True)


def controllo_modifiche(radice):
    """Nessuna modifica non committata (compresi i file non tracciati)."""
    inizio = time.monotonic()
    r = _git(radice, "status", "--porcelain")
    ok = r.returncode == 0 and not r.stdout.strip()
    uscita = r.stderr if r.returncode else ("" if ok else "Modifiche non committate:\n" + r.stdout)
    return Esito("modifiche", ok, r.returncode if r.returncode else int(not ok), time.monotonic() - inizio, uscita)


def eta_ultimo_fetch(radice):
    """Secondi dall'ultimo `git fetch` (data di FETCH_HEAD, del worktree o del repository comune); None se mai."""
    date = []
    for opzione in ("--git-path", "--git-common-dir"):
        argomenti = ["rev-parse", opzione, "FETCH_HEAD"] if opzione == "--git-path" else ["rev-parse", opzione]
        r = _git(radice, *argomenti)
        if r.returncode:
            continue
        percorso = Path(r.stdout.strip())
        percorso = percorso if percorso.is_absolute() else Path(radice) / percorso
        percorso = percorso if opzione == "--git-path" else percorso / "FETCH_HEAD"
        if percorso.exists():
            date.append(percorso.stat().st_mtime)
    return max(0.0, time.time() - max(date)) if date else None


def _avviso_fetch(radice):
    """Avviso se l'ultimo fetch è più vecchio di SOGLIA_FETCH (o non c'è mai stato); stringa vuota se recente."""
    eta = eta_ultimo_fetch(radice)
    if eta is None:
        return "non risulta nessun `git fetch` in questo repository: il confronto usa dati che possono essere vecchi (`--fetch` li aggiorna)"
    if eta <= SOGLIA_FETCH:
        return ""
    giorni, ore = int(eta // 86400), int(eta // 3600)
    quanto = f"{giorni} giorni" if giorni >= 2 else f"{ore} ore"
    return f"l'ultimo `git fetch` risale a {quanto} fa: la base può essere vecchia (`--fetch` la aggiorna)"


def controllo_branch(radice, base, fetch=False):
    """Il branch contiene tutti i commit della base (non è indietro).

    Con `fetch` aggiorna prima i riferimenti remoti (se la rete manca, il controllo prosegue con un avviso).
    Senza, segnala con un avviso (che non fa fallire) se l'ultimo fetch è vecchio."""
    inizio = time.monotonic()
    avviso = ""
    if fetch:
        f = subprocess.run(["git", "fetch", "-q"], cwd=radice, capture_output=True, text=True,
                           timeout=TIMEOUT_FETCH) if _ha_remoto(radice) else None
        if f is None or f.returncode:
            avviso = "fetch non riuscito (rete assente o nessun remoto): confronto con l'ultima base nota"
    else:
        avviso = _avviso_fetch(radice)
    r = _git(radice, "rev-list", "--count", f"HEAD..{base}")
    if r.returncode != 0:
        return Esito("branch", False, r.returncode, time.monotonic() - inizio,
                     f"Base {base} non trovata: lancia `git fetch` o correggi «base» nella configurazione.\n"
                     + r.stderr, avviso)
    indietro = int(r.stdout.strip())
    uscita = "" if indietro == 0 else (f"Il branch è indietro di {indietro} commit rispetto a {base}: "
                                       f"aggiornalo con `git merge {base}` o `git rebase {base}`.")
    return Esito("branch", indietro == 0, int(indietro > 0), time.monotonic() - inizio, uscita, avviso)


def _ha_remoto(radice):
    return bool(_git(radice, "remote").stdout.strip())


def controllo_piano(radice, cfg):
    """Il file del piano è allineato alle issue (usa `attivita.py piano`, che interroga GitHub)."""
    comando = f'python3 "{SCRIPT_ATTIVITA}" piano'
    return esegui({"nome": "piano", "comando": comando}, radice)


def file_cambiati(radice, base):
    """File cambiati rispetto alla base: commit del branch, modifiche e file non tracciati (ordinati)."""
    nomi = set()
    confronto = _git(radice, "diff", "--name-only", f"{base}...HEAD")
    if confronto.returncode == 0:
        nomi.update(confronto.stdout.split())
    stato = _git(radice, "status", "--porcelain", "-uall")
    for riga in stato.stdout.splitlines():
        percorso = riga[3:].split(" -> ")[-1].strip().strip('"')
        if percorso:
            nomi.add(percorso)
    return sorted(nomi)


# --- riga di comando --------------------------------------------------------------------------------------


def _radice():
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("Non sono in un repository git.")
    return Path(r.stdout.strip())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rapido", action="store_true")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--solo", action="append", default=[], metavar="NOME")
    parser.add_argument("--elenco", action="store_true")
    parser.add_argument("--righe", type=int, default=15)
    args = parser.parse_args(argv)

    radice = _radice()
    try:
        cfg = configurazione.carica(radice, richiedi_progetto=False)
    except configurazione.ErroreConfigurazione as errore:
        sys.exit(str(errore))

    cambiati = file_cambiati(radice, cfg["base"]) if args.rapido else []
    incorporati = [{"nome": "branch", "incorporato": True}, {"nome": "modifiche", "incorporato": True}]
    if cfg["piano"]:
        incorporati.append({"nome": "piano", "incorporato": True, "percorsi": [cfg["piano"]]})
    try:
        eseguire, saltati = scegli(incorporati + cfg["controlli"], cambiati, args.rapido, args.solo)
    except ValueError as errore:
        sys.exit(str(errore))

    if args.elenco:
        for controllo in eseguire + saltati:
            origine = "incorporato" if controllo.get("incorporato") else controllo["comando"]
            print(f"{controllo['nome']:<28} {origine}")
        return 0

    inizio = time.monotonic()
    esiti = []
    for controllo in eseguire:
        if controllo.get("incorporato"):
            esito = {"branch": lambda: controllo_branch(radice, cfg["base"], args.fetch),
                     "modifiche": lambda: controllo_modifiche(radice),
                     "piano": lambda: controllo_piano(radice, cfg)}[controllo["nome"]]()
        else:
            esito = esegui(controllo, radice)
        esiti.append(esito)
        print(f"{'ok     ' if esito.ok else 'FALLITO'}  {esito.nome}", file=sys.stderr, flush=True)
    print(rapporto(esiti, saltati, time.monotonic() - inizio, args.righe))
    return 0 if all(e.ok for e in esiti) else 1


if __name__ == "__main__":
    sys.exit(main())
