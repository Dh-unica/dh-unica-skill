"""Configurazione del progetto per le skill del plugin dh-progetti.

Sta nel repository del progetto, in `.dh/progetto.json`, ed è condivisa dalle due skill
(`documentazione-attivita` e `controllo-prima-della-pr`). Il codice del plugin non contiene valori di un
progetto: owner e numero del progetto GitHub, nomi dei campi, stati, fasi, cartella delle immagini, file
del piano e controlli stanno qui.

Solo libreria standard.
"""

import copy
import json
import re
from pathlib import Path

NOME_FILE = Path(".dh") / "progetto.json"

PREDEFINITI = {
    "progetto": {"owner": "", "numero": 0},
    "campi": {"stato": "Status", "fase": "Fase"},
    "stati": {"todo": "Todo", "in-corso": "In Progress", "fatto": "Done"},
    "fasi": {},
    "immagini": {"cartella": "docs/attivita/{issue}", "larghezza_max": 1600},
    "piano": "",
    "base": "origin/main",
    "documentazione": {"esenti_etichette": []},
    "controlli": [],
}

CHIAVI_STATI = ("todo", "in-corso", "fatto")


class ErroreConfigurazione(Exception):
    """Configurazione assente o non valida: il messaggio dice che cosa fare."""


def unisci(base, sopra):
    """Copia di `base` con i valori di `sopra` sopra; i dizionari si fondono, il resto si sostituisce."""
    risultato = copy.deepcopy(base)
    for chiave, valore in sopra.items():
        if isinstance(valore, dict) and isinstance(risultato.get(chiave), dict):
            risultato[chiave] = unisci(risultato[chiave], valore)
        else:
            risultato[chiave] = copy.deepcopy(valore)
    return risultato


def valida(cfg, richiedi_progetto=True):
    """Elenco dei problemi della configurazione (vuoto se va bene)."""
    problemi = []
    progetto = cfg.get("progetto", {})
    if richiedi_progetto:
        if not progetto.get("owner"):
            problemi.append("progetto.owner mancante (proprietario del progetto GitHub)")
        if not isinstance(progetto.get("numero"), int) or progetto.get("numero", 0) <= 0:
            problemi.append("progetto.numero mancante o non intero (numero del progetto GitHub)")
    for chiave in CHIAVI_STATI:
        if not cfg["stati"].get(chiave):
            problemi.append(f"stati.{chiave} mancante")
    if "{issue}" not in cfg["immagini"].get("cartella", ""):
        problemi.append("immagini.cartella deve contenere {issue}")
    larghezza = cfg["immagini"].get("larghezza_max")
    if not isinstance(larghezza, int) or larghezza <= 0:
        problemi.append("immagini.larghezza_max deve essere un intero positivo")
    for posizione, controllo in enumerate(cfg.get("controlli", []), start=1):
        if not isinstance(controllo, dict) or not controllo.get("nome") or not controllo.get("comando"):
            problemi.append(f"controlli[{posizione}] senza «nome» o «comando»")
        elif not isinstance(controllo.get("percorsi", []), list):
            problemi.append(f"controlli[{posizione}].percorsi deve essere un elenco")
    return problemi


def carica(radice, richiedi_progetto=True):
    """La configurazione di `radice` con i valori predefiniti; ErroreConfigurazione se manca o è sbagliata."""
    percorso = Path(radice) / NOME_FILE
    if not percorso.is_file():
        raise ErroreConfigurazione(
            f"Manca {NOME_FILE} in {radice}. Creala con `attivita.py init --owner <proprietario> "
            "--progetto <numero>` oppure copia assets/progetto.esempio.json della skill documentazione-attivita.")
    try:
        letta = json.loads(percorso.read_text(encoding="utf-8"))
    except json.JSONDecodeError as errore:
        raise ErroreConfigurazione(f"{NOME_FILE} non è un JSON valido: {errore}") from errore
    cfg = unisci(PREDEFINITI, letta)
    problemi = valida(cfg, richiedi_progetto)
    if problemi:
        raise ErroreConfigurazione(f"{NOME_FILE} non valido:\n- " + "\n- ".join(problemi))
    return cfg


def cartella_immagini(cfg, issue):
    """Cartella (relativa alla radice) delle immagini di un'issue."""
    return cfg["immagini"]["cartella"].format(issue=issue)


# --- init: configurazione ricavata dai campi del progetto ---------------------------------------------------


def _scegli_stati(opzioni):
    """{todo, in-corso, fatto} -> nome dell'opzione, per somiglianza dei nomi; mancanti restano fuori."""
    modelli = {"todo": r"^(to ?do|da fare|backlog)$", "in-corso": r"in progress|in corso",
               "fatto": r"^(done|fatto|completat[oa])$"}
    trovati = {}
    for chiave, modello in modelli.items():
        for nome in opzioni:
            if re.search(modello, nome, re.IGNORECASE):
                trovati[chiave] = nome
                break
    return trovati


def _chiave_fase(nome, indice):
    """«2 Modello» -> «2»; senza cifra iniziale, la posizione."""
    iniziale = re.match(r"^(\d+)\b", nome)
    return iniziale.group(1) if iniziale else str(indice)


def da_campi(owner, numero, field_list, campo_fase=None, con_piano=False):
    """Configurazione di partenza dalla risposta di `gh project field-list --format json`.

    Il campo di stato è quello chiamato «Status» (o il primo a scelta singola con le opzioni di stato);
    il campo delle fasi è `campo_fase` o, in mancanza, un altro campo a scelta singola.
    """
    scelta_singola = {c["name"]: [o["name"] for o in c["options"]] for c in field_list["fields"]
                      if "options" in c}
    campo_stato = "Status" if "Status" in scelta_singola else next(
        (n for n, opz in scelta_singola.items() if len(_scegli_stati(opz)) >= 2), "Status")
    cfg = copy.deepcopy(PREDEFINITI)
    cfg["progetto"] = {"owner": owner, "numero": numero}
    cfg["campi"]["stato"] = campo_stato
    cfg["stati"].update(_scegli_stati(scelta_singola.get(campo_stato, [])))
    fase = campo_fase or next((n for n in scelta_singola if n != campo_stato), None)
    if fase and fase in scelta_singola:
        cfg["campi"]["fase"] = fase
        cfg["fasi"] = {_chiave_fase(nome, i): nome for i, nome in enumerate(scelta_singola[fase])}
    else:
        cfg["campi"]["fase"] = ""
    cfg["piano"] = "PLAN.md" if con_piano else ""
    return cfg
