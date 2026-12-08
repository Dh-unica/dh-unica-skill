"""Controllo del file del piano (per esempio PLAN.md) contro le issue e lo stato nel progetto.

Il piano è una vista delle issue: un compito per issue, con il segno di stato che segue l'issue.
Formato riconosciuto: schede `## Titolo {#id}` e compiti `- [ ] Titolo (#n) {#in}`, con la riga rientrata
`by:` per i compiti in corso. Le parti pure non chiamano gh.
"""

import json
import re
from collections import namedtuple

import github

Compito = namedtuple("Compito", "riga segno titolo numero id scheda ha_by")
Differenza = namedtuple("Differenza", "tipo numero riga messaggio segno_atteso")

RE_SCHEDA = re.compile(r"^## .*\{#([\w-]+)\}\s*$")
RE_COMPITO = re.compile(r"^- \[(.)\] (.*?)\s*\{#([\w-]+)\}\s*$")
RE_NUMERO = re.compile(r"\(#(\d+)\)\s*$")

QUERY_STATI = """
query($owner: String!, $name: String!, $campoStato: String!, $endCursor: String) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, after: $endCursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number state
        projectItems(first: 10) {
          nodes {
            project { number owner { ... on Organization { login } ... on User { login } } }
            fieldValueByName(name: $campoStato) { ... on ProjectV2ItemFieldSingleSelectValue { name } }
          }
        }
      }
    }
  }
}"""


def leggi_piano(testo):
    """I compiti del piano (righe `- [s] Titolo (#n) {#id}`), con la scheda e la riga `by:`."""
    compiti = []
    scheda = None
    righe = testo.splitlines()
    for indice, riga in enumerate(righe):
        trovata = RE_SCHEDA.match(riga)
        if trovata:
            scheda = trovata.group(1)
            continue
        compito = RE_COMPITO.match(riga)
        if not compito:
            continue
        segno, titolo, id_ = compito.groups()
        numero = RE_NUMERO.search(titolo)
        ha_by = False
        for seguente in righe[indice + 1:]:
            if not seguente.startswith("  "):
                break
            if seguente.strip().startswith("by:"):
                ha_by = True
        compiti.append(Compito(indice + 1, segno, titolo, int(numero.group(1)) if numero else None,
                               id_, scheda, ha_by))
    return compiti


def segno_atteso(segno, stato, progetto, nome_in_corso="In Progress"):
    """Il segno che il compito dovrebbe avere: l'issue vale più del piano."""
    if stato == "CLOSED":
        return "x"
    if segno == "!":
        return "!"
    return "~" if progetto == nome_in_corso else " "


def confronta(compiti, issue, nome_in_corso="In Progress"):
    """Differenze tra i compiti del piano e `issue` ({numero: {stato, progetto}})."""
    differenze = []
    viste_numero, viste_id = {}, {}
    for c in compiti:
        if c.id in viste_id and c.numero not in viste_numero:
            differenze.append(Differenza("doppione", c.numero, c.riga,
                                         f"riga {c.riga}: id {{#{c.id}}} già usato alla riga {viste_id[c.id]}", None))
        viste_id.setdefault(c.id, c.riga)
        if c.numero is None:
            differenze.append(Differenza("id", None, c.riga,
                                         f"riga {c.riga}: manca il numero «(#n)» nel titolo", None))
            continue
        if c.numero in viste_numero:
            differenze.append(Differenza("doppione", c.numero, c.riga,
                                         f"riga {c.riga}: #{c.numero} compare già alla riga {viste_numero[c.numero]}",
                                         None))
        viste_numero.setdefault(c.numero, c.riga)
        if c.id != f"i{c.numero}":
            differenze.append(Differenza("id", c.numero, c.riga,
                                         f"riga {c.riga}: #{c.numero} ha id {{#{c.id}}}, atteso {{#i{c.numero}}}", None))
        if c.numero not in issue:
            differenze.append(Differenza("sconosciuta", c.numero, c.riga,
                                         f"riga {c.riga}: #{c.numero} non è un'issue del repository", None))
            continue
        stato = issue[c.numero]
        atteso = segno_atteso(c.segno, stato["stato"], stato["progetto"], nome_in_corso)
        if c.segno != atteso:
            differenze.append(Differenza("stato", c.numero, c.riga,
                                         f"riga {c.riga}: #{c.numero} è [{c.segno}], l'issue ({stato['stato'].lower()}, "
                                         f"progetto: {stato['progetto'] or 'fuori'}) vuole [{atteso}]", atteso))
        if c.segno == "~" and not c.ha_by:
            differenze.append(Differenza("by", c.numero, c.riga,
                                         f"riga {c.riga}: #{c.numero} è [~] senza la riga «by:»", None))
    for numero in sorted(set(issue) - set(viste_numero)):
        differenze.append(Differenza("mancante", numero, None, f"#{numero} non ha un compito nel piano", None))
    return differenze


def correggi_piano(testo, differenze):
    """Riscrive solo il segno di stato delle righe con differenza di tipo «stato»."""
    righe = testo.splitlines(keepends=True)
    for d in differenze:
        if d.tipo == "stato":
            riga = righe[d.riga - 1]
            righe[d.riga - 1] = riga[:3] + d.segno_atteso + riga[4:]
    return "".join(righe)


def nodi_da_righe(testo):
    """Le issue dall'uscita di `gh api graphql --paginate --jq` (un oggetto JSON per riga)."""
    return [json.loads(riga) for riga in testo.splitlines() if riga.strip()]


def stati_da_nodi(nodi, owner, numero_progetto):
    """{numero: {stato, progetto}}: stato dell'issue e stato nel progetto (None se fuori)."""
    stati = {}
    for nodo in nodi:
        voce = None
        for v in nodo["projectItems"]["nodes"]:
            proprietario = (v["project"].get("owner") or {}).get("login")
            if v["project"]["number"] == numero_progetto and (
                    not proprietario or proprietario.lower() == owner.lower()):
                voce = v
                break
        valore = voce["fieldValueByName"] if voce else None
        stati[nodo["number"]] = {"stato": nodo["state"], "progetto": valore["name"] if valore else None}
    return stati


def leggi_da_github(repo, cfg):
    """Stato e stato-nel-progetto di tutte le issue, con una query paginata: una chiamata ogni 100 issue."""
    owner, nome = repo.split("/", 1)
    uscita = github.esegui(["gh", "api", "graphql", "--paginate", "-f", f"query={QUERY_STATI}",
                            "-f", f"owner={owner}", "-f", f"name={nome}",
                            "-f", f"campoStato={cfg['campi']['stato']}",
                            "--jq", ".data.repository.issues.nodes[]"])
    return stati_da_nodi(nodi_da_righe(uscita), cfg["progetto"]["owner"], cfg["progetto"]["numero"])
