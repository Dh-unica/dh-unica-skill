#!/usr/bin/env python3
"""Rapporto unico dei componenti di terzi trovati nei modelli SketchUp (3D Warehouse e simili).

Legge l'albero JSON che l'esportazione da SketchUp scrive accanto al COLLADA (`<nome>_albero.json`: definizioni con
istanze e descrizione, gruppi e componenti annidati) e, se c'è, il `rapporto.json` della conversione (che cosa ha
tolto la pipeline e dove stava). Per ogni modello elenca i componenti sospetti, perché lo sono, quante istanze
ci sono, dove stanno e la licenza **se è nota**. La licenza non la decide questo script: la riporta da un
elenco compilato da una persona (`licenze`), altrimenti scrive «non nota».

Segnali (tutti sospetti, nessuno è una prova):
  - nome che comincia con uno dei prefissi dell'elenco del progetto (`nomi`);
  - nome in una scrittura non latina (gruppi creati con l'interfaccia di SketchUp in cinese o giapponese);
  - descrizione presente (i componenti scaricati ne portano spesso una, quelli disegnati a mano di rado).
Le definizioni con zero istanze si contano a parte: restano nel file ma non nella geometria.

Uso (dopo una serie di conversioni, vedi serie_modelli.py):
  python3 -I terzi_modelli.py --manifesto tools/3d/serie.json --md rapporto-terzi.md --json rapporto-terzi.json
  python3 -I terzi_modelli.py --albero fase4=out/fase4_albero.json [--rapporto fase4=lavoro/fase-4/rapporto.json]
Solo libreria standard.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

NON_LATINO = re.compile(r"[^\x00-ɏ]")
NON_NOTA = "non nota"


def leggi_json(percorso) -> dict:
    return json.loads(Path(percorso).read_text(encoding="utf-8"))


def motivi_di(definizione: dict, criteri: dict) -> list[str]:
    """Perché una definizione è sospetta; lista vuota se non lo è."""
    nome = definizione.get("nome", "")
    motivi = []
    for p in criteri.get("nomi", []):
        if nome.lower().startswith(p.lower()):
            motivi.append(f"nome nell'elenco dei sospetti del progetto («{p}…»)")
            break
    if criteri.get("scrittura_non_latina", True) and NON_LATINO.search(nome):
        motivi.append("nome in scrittura non latina (lingua dell'interfaccia di chi l'ha creato)")
    if criteri.get("descrizione_presente", True) and (definizione.get("descrizione") or "").strip():
        motivi.append(f"descrizione presente: «{definizione['descrizione'].strip()[:60]}»")
    return motivi


def posizioni(albero: dict, nome: str, massimo: int = 3) -> tuple[int, list[str]]:
    """Quante istanze di componente con quel nome stanno nell'albero e fino a `massimo` percorsi (definizioni
    dei genitori, dalla radice). I gruppi non hanno nome d'istanza: per loro restano solo le istanze."""
    trovati: list[str] = []

    def visita(nodi, percorso):
        for n in nodi:
            etichetta = n.get("definizione") or n.get("nome") or f"{n.get('tipo', 'nodo')}"
            if n.get("definizione") == nome:
                trovati.append(" > ".join(percorso + [etichetta]))
            visita(n.get("figli", []), percorso + [etichetta])

    visita(albero.get("gruppi_e_componenti", []), [])
    return len(trovati), trovati[:massimo]


def analizza_albero(albero: dict, criteri: dict, licenze: dict | None = None) -> dict:
    """Sospetti di un modello. `licenze`: definizione -> {licenza, fonte} compilato da una persona."""
    licenze = licenze or {}
    definizioni = albero.get("definizioni", [])
    sospetti = []
    for d in definizioni:
        motivi = motivi_di(d, criteri)
        if not motivi:
            continue
        n, esempi = posizioni(albero, d["nome"])
        lic = licenze.get(d["nome"], {})
        sospetti.append({"definizione": d["nome"], "istanze": d.get("istanze", 0), "descrizione": d.get("descrizione", ""),
                         "motivi": motivi, "licenza": lic.get("licenza", NON_NOTA), "fonte_licenza": lic.get("fonte", ""),
                         "istanze_nell_albero": n, "percorsi": esempi})
    sospetti.sort(key=lambda s: (-s["istanze"], s["definizione"]))
    return {"definizioni_totali": len(definizioni),
            "definizioni_non_usate": sum(1 for d in definizioni if d.get("istanze", 0) == 0),
            "sospetti": sospetti}


def cosa_toglie_la_pipeline(rapporto: dict | None) -> dict:
    """Dal `rapporto.json` di una conversione: nodi di terzi trovati nel COLLADA e oggetti tolti con i centri."""
    if not rapporto:
        return {"eseguita": False}
    t = rapporto.get("terzi", {})
    tolti = t.get("oggetti_tolti", [])
    return {"eseguita": True, "prefissi": t.get("prefissi_cercati", []), "nodi_nel_dae": t.get("nodi_nel_dae", {}),
            "oggetti_tolti": len(tolti), "triangoli_tolti": sum(o.get("triangoli", 0) for o in tolti),
            "centri_m": [o.get("centro_m") for o in tolti[:5]]}


def avvisi_di_rimozione(sospetti: list[dict], pipeline: dict) -> list[str]:
    """Avvisi quando i prefissi di `terzi` corrispondono a definizioni in uso ma la pipeline non ha tolto nulla:
    succede se il COLLADA è esportato senza istanze condivise (i nodi non hanno più il nome) e i componenti restano nel GLB."""
    if not pipeline.get("eseguita") or pipeline.get("oggetti_tolti", 0) > 0 or not pipeline.get("prefissi"):
        return []
    attesi = sorted({s["definizione"] for s in sospetti if s["istanze"] > 0
                     and any(s["definizione"].lower().startswith(p.lower()) for p in pipeline["prefissi"])})
    if not attesi:
        return []
    return [f"i prefissi di `terzi` corrispondono a definizioni in uso ({', '.join(attesi)}) ma la pipeline non ha tolto "
            "nulla: nel COLLADA i nodi non hanno nome (esportazione senza istanze?), quindi questi componenti RESTANO nel GLB"]


def rapporto_unico(modelli: list[dict], criteri: dict, licenze: dict | None = None) -> dict:
    """`modelli`: lista di {id, tipo, albero (dict o None), rapporto (dict o None)}. Ritorna per modello i sospetti e,
    in `componenti`, l'unione per nome di definizione con i modelli in cui compare."""
    per_modello, componenti = [], {}
    for m in modelli:
        if m.get("albero") is None:
            per_modello.append({"id": m["id"], "tipo": m.get("tipo", ""), "albero": False,
                                "pipeline": cosa_toglie_la_pipeline(m.get("rapporto"))})
            continue
        a = analizza_albero(m["albero"], criteri, licenze)
        a.update({"id": m["id"], "tipo": m.get("tipo", ""), "albero": True,
                  "pipeline": cosa_toglie_la_pipeline(m.get("rapporto"))})
        a["avvisi"] = avvisi_di_rimozione(a["sospetti"], a["pipeline"])
        per_modello.append(a)
        for s in a["sospetti"]:
            c = componenti.setdefault(s["definizione"], {"definizione": s["definizione"], "motivi": [], "licenza": s["licenza"],
                                                        "fonte_licenza": s["fonte_licenza"], "modelli": {}})
            for mo in s["motivi"]:
                if mo not in c["motivi"]:
                    c["motivi"].append(mo)
            c["modelli"][m["id"]] = s["istanze"]
    elenco = sorted(componenti.values(), key=lambda c: (-sum(c["modelli"].values()), c["definizione"]))
    return {"stato": "generato in automatico, non verificato da una persona; le licenze non sono decise",
            "criteri": criteri, "modelli": per_modello, "componenti": elenco}


def _tabella(righe: list[list[str]], intestazione: list[str]) -> list[str]:
    out = ["| " + " | ".join(intestazione) + " |", "|" + "---|" * len(intestazione)]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in righe]
    return out


def rapporto_markdown(r: dict) -> str:
    L = ["# Componenti di terzi nei modelli", "", f"*{r['stato']}.*", "",
         "I componenti elencati sono **sospetti** (nome, scrittura o descrizione tipici del 3D Warehouse): nessun segnale "
         "prova da dove vengano. La licenza è quella scritta da una persona nell'elenco del progetto; dove manca, «non nota».", "",
         "## Componenti, per numero di istanze", ""]
    righe = [[c["definizione"], "; ".join(f"{m} ({n})" for m, n in c["modelli"].items()), "; ".join(c["motivi"]),
              c["licenza"] + (f" ({c['fonte_licenza']})" if c["fonte_licenza"] else "")] for c in r["componenti"]]
    L += _tabella(righe, ["Componente", "Modelli (istanze)", "Perché è sospetto", "Licenza"]) if righe else ["Nessun componente sospetto."]
    L += ["", "## Modelli", ""]
    righe = []
    for m in r["modelli"]:
        p = m["pipeline"]
        tolto = ("pipeline non eseguita" if not p["eseguita"] else
                 f"{p['oggetti_tolti']} oggetti, {p['triangoli_tolti']} triangoli" if p["oggetti_tolti"] else "nessun oggetto tolto")
        if m["albero"]:
            righe.append([m["id"], m["tipo"], m["definizioni_totali"], m["definizioni_non_usate"], len(m["sospetti"]), tolto])
        else:
            righe.append([m["id"], m["tipo"], "albero assente", "", "", tolto])
    L += _tabella(righe, ["Modello", "Tipo", "Definizioni", "Non usate", "Sospetti", "Tolto dalla pipeline"])
    avvisi = [(m["id"], a) for m in r["modelli"] for a in m.get("avvisi", [])]
    if avvisi:
        L += ["", "## Avvisi", ""] + [f"- **{i}**: {a}." for i, a in avvisi]
    for m in r["modelli"]:
        if not m["albero"] or not m["sospetti"]:
            continue
        L += ["", f"### {m['id']}", ""]
        righe = [[s["definizione"], s["istanze"], "; ".join(s["motivi"]), " · ".join(s["percorsi"]) or "gruppo: senza nome d'istanza"]
                 for s in m["sospetti"]]
        L += _tabella(righe, ["Definizione", "Istanze", "Perché", "Dove (percorso nell'albero)"])
        p = m["pipeline"]
        if p["eseguita"] and p["centri_m"]:
            L += ["", "Posizione degli oggetti tolti dalla pipeline (centro, metri): " + "; ".join(str(c) for c in p["centri_m"]) + "."]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifesto", type=Path, help="manifesto della serie (serie_modelli.py)")
    ap.add_argument("--radice", type=Path, default=Path.cwd(), help="radice del progetto per i percorsi del manifesto")
    ap.add_argument("--albero", action="append", default=[], metavar="ID=FILE", help="albero JSON di un modello (ripetibile)")
    ap.add_argument("--rapporto", action="append", default=[], metavar="ID=FILE", help="rapporto.json di un modello (ripetibile)")
    ap.add_argument("--nomi", default="", help="prefissi sospetti separati da virgola")
    ap.add_argument("--md", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    criteri = {"nomi": [n for n in a.nomi.split(",") if n]}
    licenze = {}
    modelli = []
    if a.manifesto:
        import serie_modelli as sm
        man = sm.leggi_manifesto(a.manifesto)
        criteri = {**man.get("terzi", {}).get("criteri", {}), **({"nomi": criteri["nomi"]} if criteri["nomi"] else {})}
        licenze = man.get("terzi", {}).get("licenze", {})
        for m in man["modelli"]:
            alb = sm.percorso(a.radice, m.get("albero"))
            rap = sm.percorso(a.radice, man.get("cartella_lavoro", "lavoro")) / m["id"] / "rapporto.json"
            modelli.append({"id": m["id"], "tipo": m.get("tipo", ""),
                            "albero": leggi_json(alb) if alb and alb.is_file() else None,
                            "rapporto": leggi_json(rap) if rap.is_file() else None})
    else:
        rapporti = dict(x.split("=", 1) for x in a.rapporto)
        for x in a.albero:
            i, f = x.split("=", 1)
            modelli.append({"id": i, "tipo": "", "albero": leggi_json(f),
                            "rapporto": leggi_json(rapporti[i]) if i in rapporti else None})
    if not modelli:
        print("nessun modello: indica --manifesto o --albero", file=sys.stderr)
        return 2
    r = rapporto_unico(modelli, criteri, licenze)
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    testo = rapporto_markdown(r)
    if a.md:
        a.md.parent.mkdir(parents=True, exist_ok=True)
        a.md.write_text(testo, encoding="utf-8")
    else:
        print(testo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
