"""Commenti delle issue: bozze firmate e controllo della documentazione.

Tre tipi di commento (avvio, avanzamento, chiusura), ognuno con la firma `**ruolo** · tipo · modello`.
Le funzioni di questo modulo sono pure: i dati di git e di GitHub arrivano già letti.
"""

import json
import re

import github

TIPI = ("avvio", "avanzamento", "chiusura")
TIPI_FIRMATI = TIPI + ("revisione",)
SEGNAPOSTO = "[da completare]"
MAX_FILE_ELENCATI = 30

# Il campo del tipo ammette più parole e una specificazione tra parentesi: «avvio e avanzamento»,
# «chiusura (parte di Villasor)».
RE_FIRMA = re.compile(r"^\*\*([^*\n]+)\*\*\s*·\s*([^·\n]+?)\s*(?:·\s*(.+?))?\s*$", re.IGNORECASE)
RE_PAROLA = re.compile(r"[a-zàèéìòù]+", re.IGNORECASE)
RE_PARENTESI = re.compile(r"\([^)]*\)")
RE_TEMPO = re.compile(r"\*\*Tempo[^*\n]*\*\*:?[ \t]*([^\n]+)", re.IGNORECASE)
# Titolo Markdown che comincia con «Tempo» (parola intera): resto del titolo e testo fino al titolo successivo.
RE_TEMPO_TITOLO = re.compile(r"^#{1,6}[ \t]+Tempo\b([^\n]*)\n?((?:(?!#{1,6}[ \t])[^\n]*(?:\n|\Z))*)",
                             re.IGNORECASE | re.MULTILINE)
RE_IMMAGINE = re.compile(r"!\[[^\]\n]*\]\([^)\n]+\)")
RE_TABELLA = re.compile(r"^\|.+\|\s*\n\|[\s:|-]+\|\s*$", re.MULTILINE)
RE_FATTO_QUANDO = re.compile(r"\*\*Fatto quando\.?\*\*:?\s*(.+?)(?:\n\s*\n|\n\*\*|\Z)", re.DOTALL | re.IGNORECASE)


# --- firma e contenuto dei commenti -------------------------------------------------------------------------


def _firma_riga(corpo):
    """(ruolo, tipi, modello) dalla prima riga non vuota; tipi = i tipi noti nominati, nell'ordine."""
    for riga in corpo.splitlines():
        if not riga.strip():
            continue
        trovata = RE_FIRMA.match(riga.strip())
        if not trovata:
            return None
        parole = RE_PAROLA.findall(RE_PARENTESI.sub(" ", trovata.group(2)).lower())
        tipi = tuple(dict.fromkeys(p for p in parole if p in TIPI_FIRMATI))
        if not tipi:
            return None
        return trovata.group(1).strip(), tipi, (trovata.group(3) or "").strip() or None
    return None


def leggi_firma(corpo):
    """(ruolo, tipo, modello) dalla prima riga non vuota del commento; None se non è firmato.

    Con una firma combinata («avvio e avanzamento») `tipo` è il primo nominato: tutti stanno in `tipi_firma`."""
    firma = _firma_riga(corpo)
    return (firma[0], firma[1][0], firma[2]) if firma else None


def tipi_firma(corpo):
    """I tipi nominati dalla firma, nell'ordine: «avvio e avanzamento» dà ("avvio", "avanzamento"),
    «chiusura (parte di X)» dà ("chiusura",). Vuota se il commento non è firmato o il tipo è sconosciuto."""
    firma = _firma_riga(corpo)
    return firma[1] if firma else ()


def tempo_dichiarato(corpo):
    """Il tempo dichiarato, o None se manca o è un segnaposto.

    Forme riconosciute: «**Tempo:** circa 2 ore» e un titolo Markdown «## Tempo…» seguito dal testo (la prima
    riga sotto il titolo) o con il valore nel titolo stesso («## Tempo: 45 min»)."""
    candidati = [v.strip() for v in RE_TEMPO.findall(corpo)]
    for resto, testo in RE_TEMPO_TITOLO.findall(corpo):
        dopo_i_due_punti = resto.split(":", 1)[1] if ":" in resto else ""
        righe = [r.strip() for r in testo.splitlines() if r.strip()]
        candidati.append(dopo_i_due_punti.strip() or (righe[0] if righe else ""))
    for valore in candidati:
        if re.search(r"todo|da completare|\[|…|\.\.\.", valore, re.IGNORECASE):
            continue
        if re.search(r"\d|nessun|zero|trascurabil", valore, re.IGNORECASE):
            return valore
    return None


def ha_prova(corpo):
    """Il commento mostra un risultato: un'immagine, un blocco di codice o una tabella (l'estratto)."""
    return bool(RE_IMMAGINE.search(corpo) or "```" in corpo or RE_TABELLA.search(corpo))


def fatto_quando(corpo_issue):
    """Il «Fatto quando» dal testo dell'issue (una riga), o None."""
    trovato = RE_FATTO_QUANDO.search(corpo_issue or "")
    return " ".join(trovato.group(1).split()) if trovato else None


# --- controllo della documentazione -------------------------------------------------------------------------


def valuta_issue(issue, nome_in_corso="In Progress", esenti=()):
    """Esito del controllo per un'issue ({numero, stato, motivo, progetto, etichette, commenti, troncato}).

    Ritorna None se l'issue non va controllata (aperta e non in corso, chiusa «non pianificata»,
    etichetta esente). Altrimenti {numero, esito: {controllo: True|False|None}, mancanze: [...]}:
    None = non richiesto per lo stato dell'issue. Le issue in corso devono avere l'avvio; quelle chiuse
    anche chiusura, tempo e almeno un'immagine o un estratto.
    """
    chiusa = issue["stato"] == "CLOSED"
    if not chiusa and issue.get("progetto") != nome_in_corso:
        return None
    if chiusa and issue.get("motivo") in ("NOT_PLANNED", "DUPLICATE"):
        return None
    if set(issue.get("etichette", [])) & set(esenti):
        return None
    firmati = [(tipi_firma(c), c) for c in issue["commenti"]]
    firmati = [(t, c) for t, c in firmati if t]
    avvio = any("avvio" in t for t, _ in firmati)
    chiusure = [c for t, c in firmati if "chiusura" in t]
    esito = {"avvio": avvio, "chiusura": None, "tempo": None, "prova": None}
    if chiusa:
        esito["chiusura"] = bool(chiusure)
        esito["tempo"] = any(tempo_dichiarato(c) for c in chiusure)
        esito["prova"] = any(ha_prova(c) for _, c in firmati)
    mancanze = [nome for nome, ok in esito.items() if ok is False]
    return {"numero": issue["numero"], "titolo": issue.get("titolo", ""), "chiusa": chiusa, "esito": esito,
            "mancanze": mancanze, "troncato": bool(issue.get("troncato"))}


def tabella_esiti(valutazioni):
    """Le righe di testo per il rapporto: una per issue, con ✔ ✘ e – (non richiesto)."""
    simbolo = {True: "ok", False: "MANCA", None: "-"}
    righe = [f"{'issue':<7}{'stato':<9}{'avvio':<7}{'chiusura':<10}{'tempo':<7}{'immagine/estratto':<19}titolo"]
    for v in valutazioni:
        e = v["esito"]
        righe.append(f"#{v['numero']:<6}{'chiusa' if v['chiusa'] else 'in corso':<9}{simbolo[e['avvio']]:<7}"
                     f"{simbolo[e['chiusura']]:<10}{simbolo[e['tempo']]:<7}{simbolo[e['prova']]:<19}"
                     f"{v['titolo'][:60]}")
    return righe


# --- lettura da GitHub: poche chiamate ----------------------------------------------------------------------

CAMPI_ISSUE = """
number title state stateReason body
labels(first: 20) { nodes { name } }
projectItems(first: 10) {
  nodes {
    project { number owner { ... on Organization { login } ... on User { login } } }
    fieldValueByName(name: $campoStato) { ... on ProjectV2ItemFieldSingleSelectValue { name } }
  }
}
comments(first: 100) { pageInfo { hasNextPage } nodes { body } }
"""


def query_per_numeri(numeri):
    """Una sola query con un alias per ogni issue richiesta."""
    voci = "\n".join(f"  i{n}: issue(number: {n}) {{ {CAMPI_ISSUE} }}" for n in numeri)
    return ("query($owner: String!, $name: String!, $campoStato: String!) {\n"
            f"repository(owner: $owner, name: $name) {{\n{voci}\n}} }}")


QUERY_TUTTE = ("query($owner: String!, $name: String!, $campoStato: String!, $endCursor: String) {\n"
               "repository(owner: $owner, name: $name) {\n"
               "issues(first: 25, after: $endCursor, orderBy: {field: CREATED_AT, direction: ASC}) {\n"
               "pageInfo { hasNextPage endCursor }\nnodes { " + CAMPI_ISSUE + " } } } }")


def issue_da_nodo(nodo, owner, numero_progetto):
    """Il dizionario che `valuta_issue` si aspetta, da un nodo issue della risposta GraphQL."""
    progetto = None
    for voce in nodo["projectItems"]["nodes"]:
        proprietario = (voce["project"].get("owner") or {}).get("login")
        if voce["project"]["number"] == numero_progetto and (
                not proprietario or proprietario.lower() == owner.lower()):
            progetto = (voce["fieldValueByName"] or {}).get("name")
            break
    return {"numero": nodo["number"], "titolo": nodo["title"], "stato": nodo["state"],
            "motivo": nodo.get("stateReason"), "progetto": progetto,
            "etichette": [e["name"] for e in nodo["labels"]["nodes"]],
            "commenti": [c["body"] for c in nodo["comments"]["nodes"]],
            "troncato": nodo["comments"]["pageInfo"]["hasNextPage"]}


def leggi_issue(repo, cfg, numeri=None):
    """Le issue da controllare, in una chiamata se si danno i numeri, altrimenti con una query paginata
    (25 issue e fino a 100 commenti ciascuna per chiamata)."""
    owner, nome = repo.split("/", 1)
    comuni = ["-f", f"owner={owner}", "-f", f"name={nome}", "-f", f"campoStato={cfg['campi']['stato']}"]
    if numeri:
        risposta = json.loads(github.esegui(
            ["gh", "api", "graphql", "-f", f"query={query_per_numeri(numeri)}", *comuni]))
        nodi = [n for n in risposta["data"]["repository"].values() if n]
    else:
        uscita = github.esegui(["gh", "api", "graphql", "--paginate", "-f", f"query={QUERY_TUTTE}", *comuni,
                                "--jq", ".data.repository.issues.nodes[]"])
        nodi = [json.loads(r) for r in uscita.splitlines() if r.strip()]
    p = cfg["progetto"]
    return [issue_da_nodo(n, p["owner"], p["numero"]) for n in nodi]


# --- bozze dei commenti -------------------------------------------------------------------------------------


def firma(ruolo, tipo, modello):
    return f"**{ruolo or SEGNAPOSTO}** · {tipo} · {modello or SEGNAPOSTO}"


def elenco_file(file, repo, riferimento):
    """Elenco puntato dei file toccati, con link al commit; oltre il massimo, raggruppati per cartella."""
    if not file:
        return ["- (nessun file cambiato rispetto alla base)"]
    sigla = {"A": "nuovo", "M": "modificato", "D": "eliminato", "R": "rinominato"}
    if len(file) <= MAX_FILE_ELENCATI:
        return [f"- [`{p}`](https://github.com/{repo}/blob/{riferimento}/{p}) ({sigla.get(s[:1], s)})"
                for s, p in file]
    gruppi = {}
    for _, percorso in file:
        parti = percorso.split("/")
        chiave = "/".join(parti[:2]) + "/" if len(parti) > 2 else (parti[0] + "/" if len(parti) > 1 else percorso)
        gruppi[chiave] = gruppi.get(chiave, 0) + 1
    return [f"- `{k}`: {n} file" for k, n in sorted(gruppi.items(), key=lambda x: (-x[1], x[0]))]


def elenco_commit(commit):
    return [f"- `{sha}` {oggetto}" for sha, oggetto in commit] or ["- (nessun commit rispetto alla base)"]


def bozza_commento(tipo, ctx):
    """Il testo della bozza di un commento di tipo `tipo`, con le sezioni da completare marcate.

    `ctx`: ruolo, modello, issue, titolo, fatto_quando, branch, repo, sha, base, file [(stato, percorso)],
    commit [(sha, oggetto)], primo_commit, ultimo_commit, cartella_immagini.
    """
    if tipo not in TIPI:
        raise ValueError(f"tipo di commento sconosciuto: {tipo}")
    ct = ctx
    riferimento = ct.get("sha") or ct["branch"]
    righe = [firma(ct.get("ruolo"), tipo, ct.get("modello")), ""]
    righe.append(f"**Branch:** `{ct['branch']}`")
    if tipo == "avvio":
        righe += ["**Fonti e file:** " + SEGNAPOSTO, "", "**Passi previsti**", f"1. {SEGNAPOSTO}", "2. …", ""]
        righe += ["File già toccati rispetto a `" + ct["base"] + "`:"] + elenco_file(ct["file"], ct["repo"], riferimento)
    elif tipo == "avanzamento":
        righe += ["", f"**Fatto:** {SEGNAPOSTO} (che cosa, con quali strumenti e comandi)", "",
                  f"**Risultato:** {SEGNAPOSTO} (numeri, esempi)", "",
                  f"**Problemi e tentativi falliti:** {SEGNAPOSTO}", "",
                  f"**Scelte e motivi:** {SEGNAPOSTO}", "", "**File toccati finora**"]
        righe += elenco_file(ct["file"], ct["repo"], riferimento)
        righe += ["", "**Commit**"] + elenco_commit(ct["commit"])
        righe += ["", f"{SEGNAPOSTO} Screenshot del risultato (cartella `{ct['cartella_immagini']}/`) o, se il "
                  "risultato è solo testuale, un estratto."]
    else:
        quando = ct.get("fatto_quando")
        righe += ["", "**Fatto quando** (dall'issue): " + (quando or SEGNAPOSTO)
                  + f" · esito: {SEGNAPOSTO}", "", "**Prodotti**"]
        righe += elenco_file(ct["file"], ct["repo"], riferimento)
        righe += ["", "**Commit**"] + elenco_commit(ct["commit"])
        righe += ["", f"**Verifica:** {SEGNAPOSTO} (come hai controllato il risultato)", "",
                  f"**Dubbi aperti:** {SEGNAPOSTO} (ognuno con la sua issue, o «nessuno»)", ""]
        intervallo = ""
        if ct.get("primo_commit"):
            intervallo = f" (commit dal {ct['primo_commit']} al {ct['ultimo_commit']}: indicativo)"
        righe += [f"**Tempo:** {SEGNAPOSTO}{intervallo}", "",
                  f"**AI:** {SEGNAPOSTO} (che cosa ha fatto un modello e che cosa è stato controllato a mano)", "",
                  f"**PR:** {SEGNAPOSTO}", "",
                  f"{SEGNAPOSTO} Screenshot (cartella `{ct['cartella_immagini']}/`) o estratto del risultato."]
    return "\n".join(righe) + "\n"
