#!/usr/bin/env python3
"""Strumenti per documentare le attività nelle issue di un progetto GitHub.

Legge i valori del progetto (owner e numero, campi, stati, fasi, cartella delle immagini, file del piano)
da `.dh/progetto.json` nella radice del repository. Solo libreria standard, più gh, git e (per le
immagini) ffmpeg.

Sottocomandi:

  init --owner OWNER --progetto N [--campo-fase NOME] [--forza]
      Crea .dh/progetto.json leggendo campi e opzioni del progetto GitHub. Non sovrascrive senza --forza.

  stato <issue> <todo|in-corso|fatto> [--fase N] [--dry-run] [--rinfresca]
      Mette l'issue nello stato indicato nel progetto (e, se serve, la aggiunge e imposta la fase).
      Una query sulla sola issue e una mutation per campo cambiato. Con --dry-run mostra i cambi senza
      scriverli. Ogni cambio reale finisce nel registro (valore precedente e nuovo), fuori dal repository.

  annulla [--dry-run]
      Riporta l'ultimo cambio registrato al valore precedente (e toglie dal progetto l'issue che quel
      cambio aveva aggiunto).

  immagine <issue> <file> [--nome NOME] [--jpg]
      Copia uno screenshot o un render nella cartella delle immagini dell'issue, larga al massimo la
      larghezza configurata. Stampa il percorso, da committare sul branch.

  link <file> [--alt TESTO]
      Stampa il Markdown dell'immagine con l'indirizzo del commit che l'ha aggiunta (il commit deve essere
      su GitHub). Funziona nel repository privato e resta valido dopo il merge.

  commento <issue> <avvio|avanzamento|chiusura> [--ruolo R] [--modello M]
      Stampa la bozza del commento con firma, branch, file toccati e commit rispetto alla base, e le
      sezioni da completare. Non pubblica nulla.

  documentazione [--issue N ...]
      Per le issue chiuse o in corso controlla commenti firmati di avvio e di chiusura, tempo dichiarato
      e almeno un'immagine o un estratto. Esce con 1 se manca qualcosa.

  piano [--correggi]
      Confronta il file del piano con le issue e con lo stato nel progetto. Esce con 1 se trova
      differenze; --correggi allinea i soli segni di stato.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import commenti  # noqa: E402
import config_progetto as configurazione  # noqa: E402
import github  # noqa: E402
import piano  # noqa: E402
import stato_progetto as stato  # noqa: E402


def carica_configurazione(richiedi_progetto=True):
    radice = github.radice_repo()
    try:
        return radice, configurazione.carica(radice, richiedi_progetto)
    except configurazione.ErroreConfigurazione as errore:
        sys.exit(str(errore))


# --- init ------------------------------------------------------------------------------------------------


def cmd_init(args):
    radice = github.radice_repo()
    destinazione = radice / configurazione.NOME_FILE
    if destinazione.exists() and not args.forza:
        sys.exit(f"{configurazione.NOME_FILE} esiste già: usa --forza per sovrascriverlo")
    owner = args.owner or github.nome_repo().split("/", 1)[0]
    field_list = json.loads(github.esegui(
        ["gh", "project", "field-list", str(args.progetto), "--owner", owner, "--format", "json"]))
    cfg = configurazione.da_campi(owner, args.progetto, field_list, args.campo_fase,
                                  con_piano=(radice / "PLAN.md").exists())
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Creato {configurazione.NOME_FILE}: controlla stati, fasi e piano, poi aggiungi i controlli.")


# --- stato e annulla -------------------------------------------------------------------------------------


def cmd_stato(args):
    _, cfg = carica_configurazione()
    repo = github.nome_repo()
    campi = stato.campi_in_cache(stato.percorso_cache(cfg), lambda: stato.leggi_campi(cfg), args.rinfresca)
    voce = stato.leggi_voce(cfg, repo, args.issue)
    aggiunta = voce["voce"] is None
    cambi = stato.pianifica_cambi(cfg, voce, args.stato, args.fase)
    if not cambi:
        print(f"#{args.issue}: già in {cfg['stati'][args.stato]}, nessun cambio")
        return
    for riga in stato.descrivi_cambi(args.issue, cambi, aggiunta):
        print(riga)
    if args.dry_run:
        print("Prova a vuoto: nessuna modifica scritta.")
        return
    id_voce = voce["voce"]
    if aggiunta:
        aggiunto = github.graphql(stato.MUTATION_AGGIUNGI, progetto=campi["progetto"], contenuto=voce["issue"])
        id_voce = aggiunto["data"]["addProjectV2ItemById"]["item"]["id"]
    fatti = []
    try:
        for cambio in cambi:
            campi = stato.imposta_campo(cfg, campi, id_voce, cambio["campo"], cambio["nuovo"])
            fatti.append(cambio)
    finally:
        if fatti or aggiunta:
            stato.scrivi_riga(stato.percorso_registro(cfg),
                              stato.voce_registro(repo, args.issue, id_voce, fatti, aggiunta))
    print("Fatto. `attivita.py annulla` riporta l'issue com'era.")


def cmd_annulla(args):
    _, cfg = carica_configurazione()
    percorso = stato.percorso_registro(cfg)
    ultimo = stato.ultimo_attivo(stato.leggi_registro(percorso))
    if ultimo is None:
        sys.exit("Nessun cambio da annullare nel registro " + str(percorso))
    inversi = stato.cambi_inversi(ultimo)
    for riga in stato.descrivi_cambi(ultimo["issue"], inversi, False):
        print(riga)
    if ultimo["aggiunta"]:
        print(f"#{ultimo['issue']}: da togliere dal progetto (l'aveva aggiunta quel cambio)")
    if args.dry_run:
        print("Prova a vuoto: nessuna modifica scritta.")
        return
    campi = stato.campi_in_cache(stato.percorso_cache(cfg), lambda: stato.leggi_campi(cfg))
    for cambio in inversi:
        campi = stato.imposta_campo(cfg, campi, ultimo["elemento"], cambio["campo"], cambio["nuovo"])
    if ultimo["aggiunta"]:
        github.graphql(stato.MUTATION_ELIMINA, progetto=campi["progetto"], elemento=ultimo["elemento"])
    stato.scrivi_riga(percorso, {"tipo": "annulla", "di": ultimo["id"]})
    print(f"Annullato il cambio {ultimo['id']} su #{ultimo['issue']}.")


# --- immagine e link -------------------------------------------------------------------------------------


def nome_file_sicuro(testo):
    """minuscole, cifre e trattini: niente spazi né accenti nei nomi delle immagini."""
    testo = testo.lower()
    for vocali, sostituto in (("àáâä", "a"), ("èéêë", "e"), ("ìíîï", "i"), ("òóôö", "o"), ("ùúûü", "u")):
        testo = re.sub(f"[{vocali}]", sostituto, testo)
    return re.sub(r"[^a-z0-9]+", "-", testo).strip("-") or "immagine"


def cmd_immagine(args):
    radice, cfg = carica_configurazione(richiedi_progetto=False)
    if shutil.which("ffmpeg") is None:
        sys.exit("Serve ffmpeg per ridimensionare le immagini")
    sorgente = Path(args.file).expanduser().resolve()
    if not sorgente.is_file():
        sys.exit(f"File non trovato: {sorgente}")
    cartella = radice / configurazione.cartella_immagini(cfg, args.issue)
    cartella.mkdir(parents=True, exist_ok=True)
    destinazione = cartella / (nome_file_sicuro(args.nome or sorgente.stem) + (".jpg" if args.jpg else ".png"))
    filtro = f"scale='min({cfg['immagini']['larghezza_max']},iw)':-2"
    comando = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(sorgente), "-vf", filtro, "-frames:v", "1"]
    comando += ["-q:v", "4"] if args.jpg else ["-compression_level", "9"]
    github.esegui(comando + [str(destinazione)])
    print(destinazione.relative_to(radice))
    peso = destinazione.stat().st_size // 1024
    if peso > 800:
        print(f"Attenzione: {peso} KB. Per foto e render usa --jpg.", file=sys.stderr)


def cmd_link(args):
    radice = github.radice_repo()
    percorso = Path(args.file).expanduser().resolve().relative_to(radice).as_posix()
    commit = github.esegui(["git", "log", "-1", "--format=%H", "--", percorso], cwd=radice)
    if not commit:
        sys.exit(f"{percorso} non è committato: prima git add e git commit")
    if not github.esegui(["git", "branch", "-r", "--contains", commit], cwd=radice):
        sys.exit(f"Il commit {commit[:8]} non è ancora su GitHub: prima git push")
    alt = args.alt or Path(percorso).stem.replace("-", " ")
    print(f"![{alt}](https://github.com/{github.nome_repo()}/blob/{commit}/{percorso}?raw=true)")


# --- commento --------------------------------------------------------------------------------------------


def righe_git(*argomenti):
    uscita = github.esegui(["git", *argomenti])
    return [r for r in uscita.splitlines() if r.strip()]


def contesto_commento(cfg, repo, numero, tipo, ruolo, modello):
    base = cfg["base"]
    file = []
    for riga in righe_git("diff", "--name-status", f"{base}...HEAD"):
        parti = riga.split("\t")
        file.append((parti[0], parti[-1]))
    commit = [tuple(r.split("\t", 1)) for r in righe_git("log", "--reverse", "--format=%h%x09%s", f"{base}..HEAD")]
    date = righe_git("log", "--format=%as", f"{base}..HEAD")
    issue = json.loads(github.esegui(["gh", "api", f"repos/{repo}/issues/{numero}"]))
    return {"ruolo": ruolo, "modello": modello, "issue": numero, "titolo": issue.get("title", ""),
            "fatto_quando": commenti.fatto_quando(issue.get("body")), "base": base,
            "branch": github.esegui(["git", "rev-parse", "--abbrev-ref", "HEAD"]),
            "sha": github.esegui(["git", "rev-parse", "HEAD"]), "repo": repo, "file": file, "commit": commit,
            "primo_commit": date[-1] if date else None, "ultimo_commit": date[0] if date else None,
            "cartella_immagini": configurazione.cartella_immagini(cfg, numero)}


def cmd_commento(args):
    _, cfg = carica_configurazione(richiedi_progetto=False)
    ctx = contesto_commento(cfg, github.nome_repo(), args.issue, args.tipo, args.ruolo, args.modello)
    print(commenti.bozza_commento(args.tipo, ctx), end="")
    print("Bozza non pubblicata: completa le sezioni [da completare]; i link ai file valgono dopo `git push`.",
          file=sys.stderr)


# --- documentazione e piano ------------------------------------------------------------------------------


def cmd_documentazione(args):
    _, cfg = carica_configurazione()
    issue = commenti.leggi_issue(github.nome_repo(), cfg, args.issue or None)
    valutazioni = [v for v in (commenti.valuta_issue(i, cfg["stati"]["in-corso"],
                                                     cfg["documentazione"]["esenti_etichette"])
                               for i in issue) if v]
    if not valutazioni:
        print("Nessuna issue da controllare (chiuse o in corso).")
        return
    print("\n".join(commenti.tabella_esiti(valutazioni)))
    incomplete = [v for v in valutazioni if v["mancanze"]]
    for v in valutazioni:
        if v["troncato"]:
            print(f"Attenzione: #{v['numero']} ha più di 100 commenti, letti solo i primi.", file=sys.stderr)
    print(f"\n{len(valutazioni)} issue controllate, {len(incomplete)} con documentazione incompleta.")
    if incomplete:
        for v in incomplete:
            print(f"  #{v['numero']}: manca {', '.join(v['mancanze'])}")
        sys.exit(1)


def cmd_piano(args):
    radice, cfg = carica_configurazione()
    if not cfg["piano"]:
        sys.exit("Nella configurazione non c'è il file del piano («piano»)")
    percorso = radice / cfg["piano"]
    testo = percorso.read_text(encoding="utf-8")
    issue = piano.leggi_da_github(github.nome_repo(), cfg)
    differenze = piano.confronta(piano.leggi_piano(testo), issue, cfg["stati"]["in-corso"])
    if args.correggi:
        da_correggere = [d for d in differenze if d.tipo == "stato"]
        if da_correggere:
            percorso.write_text(piano.correggi_piano(testo, differenze), encoding="utf-8")
            for d in da_correggere:
                print(f"corretto: {d.messaggio}")
        differenze = [d for d in differenze if d.tipo != "stato"]
    for d in differenze:
        print(f"{d.tipo}: {d.messaggio}")
    if differenze:
        print(f"{len(differenze)} differenze tra {cfg['piano']} e le issue", file=sys.stderr)
        sys.exit(1)
    print(f"{cfg['piano']} allineato alle issue")


# --- riga di comando -------------------------------------------------------------------------------------


def costruisci_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sotto = parser.add_subparsers(dest="comando", required=True)

    p = sotto.add_parser("init", help="crea .dh/progetto.json dai campi del progetto GitHub")
    p.add_argument("--owner", help="proprietario del progetto (default: quello del repository)")
    p.add_argument("--progetto", type=int, required=True, help="numero del progetto")
    p.add_argument("--campo-fase", help="nome del campo delle fasi")
    p.add_argument("--forza", action="store_true", help="sovrascrive la configurazione esistente")
    p.set_defaults(funzione=cmd_init)

    p = sotto.add_parser("stato", help="stato dell'issue nel progetto")
    p.add_argument("issue", type=int)
    p.add_argument("stato", choices=sorted(configurazione.CHIAVI_STATI))
    p.add_argument("--fase", help="chiave della fase (vedi `fasi` nella configurazione)")
    p.add_argument("--dry-run", action="store_true", help="mostra i cambi senza scriverli")
    p.add_argument("--rinfresca", action="store_true", help="rilegge da GitHub id di campi e opzioni")
    p.set_defaults(funzione=cmd_stato)

    p = sotto.add_parser("annulla", help="annulla l'ultimo cambio di stato registrato")
    p.add_argument("--dry-run", action="store_true", help="mostra che cosa annullerebbe")
    p.set_defaults(funzione=cmd_annulla)

    p = sotto.add_parser("immagine", help="prepara uno screenshot nella cartella delle immagini dell'issue")
    p.add_argument("issue", type=int)
    p.add_argument("file")
    p.add_argument("--nome", help="nome del file, senza estensione (default: quello d'origine)")
    p.add_argument("--jpg", action="store_true", help="salva in JPG (foto e render)")
    p.set_defaults(funzione=cmd_immagine)

    p = sotto.add_parser("link", help="Markdown dell'immagine con l'indirizzo del commit")
    p.add_argument("file")
    p.add_argument("--alt", help="testo alternativo (default: dal nome del file)")
    p.set_defaults(funzione=cmd_link)

    p = sotto.add_parser("commento", help="bozza di un commento di avvio, avanzamento o chiusura")
    p.add_argument("issue", type=int)
    p.add_argument("tipo", choices=commenti.TIPI)
    p.add_argument("--ruolo", help="ruolo di chi firma (default: da completare)")
    p.add_argument("--modello", help="modello o persona (default: da completare)")
    p.set_defaults(funzione=cmd_commento)

    p = sotto.add_parser("documentazione", help="controlla che le issue chiuse o in corso siano documentate")
    p.add_argument("--issue", type=int, nargs="+", help="solo queste issue (una sola chiamata)")
    p.set_defaults(funzione=cmd_documentazione)

    p = sotto.add_parser("piano", help="confronta il file del piano con le issue e il progetto")
    p.add_argument("--correggi", action="store_true", help="allinea i soli segni di stato")
    p.set_defaults(funzione=cmd_piano)
    return parser


def main():
    args = costruisci_parser().parse_args()
    args.funzione(args)


if __name__ == "__main__":
    main()
