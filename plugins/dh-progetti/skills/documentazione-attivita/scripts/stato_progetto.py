"""Stato delle issue nel progetto GitHub: cambi, registro e annullamento.

Due chiamate per issue (una query sulla sola issue, una mutation per campo cambiato). Gli id del progetto,
dei campi e delle opzioni stanno in cache fuori dal repository. Le parti pure (confronto, registro) non
chiamano gh e si provano con i test.
"""

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import github

QUERY_ELEMENTO = """
query($owner: String!, $name: String!, $numero: Int!, $campoStato: String!, $campoFase: String!) {
  repository(owner: $owner, name: $name) {
    issue(number: $numero) {
      id
      projectItems(first: 20) {
        nodes {
          id
          project { number owner { ... on Organization { login } ... on User { login } } }
          stato: fieldValueByName(name: $campoStato) { ... on ProjectV2ItemFieldSingleSelectValue { name } }
          fase: fieldValueByName(name: $campoFase) { ... on ProjectV2ItemFieldSingleSelectValue { name } }
        }
      }
    }
  }
}"""

MUTATION_AGGIUNGI = """
mutation($progetto: ID!, $contenuto: ID!) {
  addProjectV2ItemById(input: {projectId: $progetto, contentId: $contenuto}) { item { id } }
}"""

MUTATION_CAMPO = """
mutation($progetto: ID!, $elemento: ID!, $campo: ID!, $opzione: String!) {
  updateProjectV2ItemFieldValue(input: {projectId: $progetto, itemId: $elemento, fieldId: $campo,
                                        value: {singleSelectOptionId: $opzione}}) { projectV2Item { id } }
}"""

MUTATION_PULISCI = """
mutation($progetto: ID!, $elemento: ID!, $campo: ID!) {
  clearProjectV2ItemFieldValue(input: {projectId: $progetto, itemId: $elemento, fieldId: $campo}) {
    projectV2Item { id } }
}"""

MUTATION_ELIMINA = """
mutation($progetto: ID!, $elemento: ID!) {
  deleteProjectV2Item(input: {projectId: $progetto, itemId: $elemento}) { deletedItemId }
}"""


# --- cartelle di cache e registro (fuori dal repository) ---------------------------------------------------


def cartella_dati():
    """${CLAUDE_PLUGIN_DATA} se c'è, altrimenti ~/.cache/dh-progetti."""
    dati = os.environ.get("CLAUDE_PLUGIN_DATA")
    if dati:
        return Path(dati)
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "dh-progetti"


def percorso_cache(cfg, cartella=None):
    p = cfg["progetto"]
    return (cartella or cartella_dati()) / f"campi-{p['owner']}-{p['numero']}.json"


def percorso_registro(cfg, cartella=None):
    p = cfg["progetto"]
    return (cartella or cartella_dati()) / f"registro-{p['owner']}-{p['numero']}.jsonl"


# --- campi del progetto -------------------------------------------------------------------------------------


def campi_da_field_list(id_progetto, field_list):
    """{progetto, campi: {nome: {id, opzioni: {nome: id}}}} dalla risposta di `gh project field-list`."""
    campi = {c["name"]: {"id": c["id"], "opzioni": {o["name"]: o["id"] for o in c["options"]}}
             for c in field_list["fields"] if "options" in c}
    return {"progetto": id_progetto, "campi": campi}


def leggi_campi(cfg):
    p = cfg["progetto"]
    base = ["--owner", p["owner"], "--format", "json"]
    progetto = json.loads(github.esegui(["gh", "project", "view", str(p["numero"]), *base]))
    field_list = json.loads(github.esegui(["gh", "project", "field-list", str(p["numero"]), *base]))
    return campi_da_field_list(progetto["id"], field_list)


def campi_in_cache(percorso, leggi, rinfresca=False):
    """I campi dalla cache; se manca o se si chiede di rinfrescarla, da GitHub."""
    if percorso.exists() and not rinfresca:
        return json.loads(percorso.read_text(encoding="utf-8"))
    campi = leggi()
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(campi, ensure_ascii=False, indent=1), encoding="utf-8")
    return campi


def opzione(campi, campo, valore):
    """(id del campo, id dell'opzione), o None se il campo o l'opzione non ci sono."""
    dati = campi["campi"].get(campo)
    if dati is None or valore not in dati["opzioni"]:
        return None
    return dati["id"], dati["opzioni"][valore]


# --- lettura della voce dell'issue nel progetto --------------------------------------------------------------


def voce_da_risposta(risposta, owner, numero_progetto):
    """{issue, voce, stato, fase} dalla risposta di QUERY_ELEMENTO: `voce` è None se l'issue è fuori dal
    progetto; `stato` e `fase` sono i nomi delle opzioni (None se non impostate)."""
    issue = risposta["data"]["repository"]["issue"]
    if issue is None:
        sys.exit("Issue inesistente nel repository")
    for nodo in issue["projectItems"]["nodes"]:
        proprietario = (nodo["project"].get("owner") or {}).get("login")
        if nodo["project"]["number"] != numero_progetto:
            continue
        if proprietario and proprietario.lower() != owner.lower():
            continue
        return {"issue": issue["id"], "voce": nodo["id"],
                "stato": (nodo["stato"] or {}).get("name"), "fase": (nodo["fase"] or {}).get("name")}
    return {"issue": issue["id"], "voce": None, "stato": None, "fase": None}


def leggi_voce(cfg, repo, numero):
    owner, nome = repo.split("/", 1)
    risposta = github.graphql(QUERY_ELEMENTO, owner=owner, name=nome, numero=numero,
                              campoStato=cfg["campi"]["stato"], campoFase=cfg["campi"]["fase"] or "Fase")
    return voce_da_risposta(risposta, cfg["progetto"]["owner"], cfg["progetto"]["numero"])


# --- cambi ---------------------------------------------------------------------------------------------------


def pianifica_cambi(cfg, voce, stato, fase=None):
    """I campi da cambiare per portare l'issue in `stato` (chiave: todo, in-corso, fatto) e, se indicata,
    `fase` (chiave delle fasi). Solo quelli che differiscono da quanto c'è già."""
    desiderati = [(cfg["campi"]["stato"], voce["stato"], cfg["stati"][stato])]
    if fase is not None:
        if not cfg["campi"]["fase"]:
            sys.exit("Nel progetto non è configurato il campo delle fasi (campi.fase)")
        if fase not in cfg["fasi"]:
            sys.exit(f"Fase «{fase}» non prevista: scegli tra {', '.join(sorted(cfg['fasi']))}")
        desiderati.append((cfg["campi"]["fase"], voce["fase"], cfg["fasi"][fase]))
    return [{"campo": campo, "precedente": prima, "nuovo": dopo}
            for campo, prima, dopo in desiderati if prima != dopo]


def descrivi_cambi(numero, cambi, aggiunta):
    righe = []
    if aggiunta:
        righe.append(f"#{numero}: da aggiungere al progetto")
    for c in cambi:
        righe.append(f"#{numero}: {c['campo']}: {c['precedente'] or '(vuoto)'} -> {c['nuovo']}")
    return righe


def imposta_campo(cfg, campi, id_elemento, campo, valore):
    """Imposta (o, con valore None, svuota) un campo a scelta singola della voce."""
    if valore is None:
        scheda = campi["campi"].get(campo)
        if scheda is None:
            sys.exit(f"Campo «{campo}» assente dal progetto")
        github.graphql(MUTATION_PULISCI, progetto=campi["progetto"], elemento=id_elemento, campo=scheda["id"])
        return campi
    trovata = opzione(campi, campo, valore)
    if trovata is None:
        campi = campi_in_cache(percorso_cache(cfg), lambda: leggi_campi(cfg), rinfresca=True)
        trovata = opzione(campi, campo, valore)
    if trovata is None:
        sys.exit(f"Valore «{valore}» non previsto nel campo {campo}")
    id_campo, id_opzione = trovata
    github.graphql(MUTATION_CAMPO, progetto=campi["progetto"], elemento=id_elemento, campo=id_campo,
                   opzione=id_opzione)
    return campi


# --- registro dei cambi --------------------------------------------------------------------------------------


def voce_registro(repo, numero, elemento, cambi, aggiunta, adesso=None):
    """Una riga del registro: ciò che serve a riportare l'issue com'era."""
    return {"tipo": "cambio", "id": uuid.uuid4().hex[:8],
            "quando": (adesso or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
            "repo": repo, "issue": numero, "elemento": elemento, "aggiunta": aggiunta, "cambi": cambi}


def leggi_registro(percorso):
    if not percorso.exists():
        return []
    return [json.loads(r) for r in percorso.read_text(encoding="utf-8").splitlines() if r.strip()]


def scrivi_riga(percorso, riga):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    with percorso.open("a", encoding="utf-8") as f:
        f.write(json.dumps(riga, ensure_ascii=False) + "\n")


def ultimo_attivo(righe):
    """L'ultimo cambio registrato non ancora annullato, o None."""
    annullati = {r["di"] for r in righe if r["tipo"] == "annulla"}
    for riga in reversed(righe):
        if riga["tipo"] == "cambio" and riga["id"] not in annullati:
            return riga
    return None


def cambi_inversi(voce):
    """I cambi che riportano i campi al valore precedente (in ordine inverso), da una riga del registro."""
    return [{"campo": c["campo"], "precedente": c["nuovo"], "nuovo": c["precedente"]}
            for c in reversed(voce["cambi"])]
