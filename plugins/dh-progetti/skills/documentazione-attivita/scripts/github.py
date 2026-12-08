"""Chiamate a `gh` e a git: l'unico modulo che esegue comandi esterni."""

import json
import re
import subprocess
import sys
from pathlib import Path


def spiega_errore(stderr):
    """Il messaggio di gh, con una spiegazione quando GitHub ferma le richieste."""
    if "rate limit" not in stderr.lower():
        return stderr
    return (f"{stderr}\nGitHub ha fermato le richieste: è il limite dell'API (punti finiti o, più spesso, "
            "troppe richieste ravvicinate). Controlla con `gh api rate_limit --jq .resources.graphql` "
            "e riprova tra qualche minuto.")


def esegui(cmd, **kwargs):
    """Esegue un comando e restituisce lo stdout; esce con un messaggio chiaro se fallisce."""
    risultato = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if risultato.returncode != 0:
        sys.exit(f"Errore in {' '.join(cmd[:4])}:\n{spiega_errore(risultato.stderr.strip())}")
    return risultato.stdout.strip()


def graphql(query, **variabili):
    """Una chiamata a `gh api graphql`; i valori interi passano con -F, gli altri con -f."""
    cmd = ["gh", "api", "graphql", "-f", f"query={query}"]
    for nome, valore in variabili.items():
        cmd += ["-F" if isinstance(valore, int) else "-f", f"{nome}={valore}"]
    return json.loads(esegui(cmd))


def radice_repo():
    return Path(esegui(["git", "rev-parse", "--show-toplevel"]))


def repo_da_url(url):
    """owner/nome dall'indirizzo del remote (https o ssh); None se non è GitHub."""
    trovato = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", url)
    return trovato.group(1) if trovato else None


def nome_repo():
    """owner/nome del repository, ricavato dal remote origin."""
    url = esegui(["git", "remote", "get-url", "origin"])
    repo = repo_da_url(url)
    if not repo:
        sys.exit(f"Remote origin non riconosciuto: {url}")
    return repo
