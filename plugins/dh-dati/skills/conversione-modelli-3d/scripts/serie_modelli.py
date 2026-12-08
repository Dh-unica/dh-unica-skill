#!/usr/bin/env python3
"""Lancia la conversione di più modelli 3D in serie, un Blender alla volta, e raccoglie i rapporti.

Legge un manifesto JSON (modello in `assets/serie-modelli.json`) con l'elenco dei modelli, ognuno con la sua
modalità: `con-stanze` (la pipeline del progetto, con volumi e livelli) o `senza-stanze` (lo script
`converti_modello.py` di questa skill: un modello intero, senza volumi). Per ogni modello lancia
`blender -b --python <script> -- --config … --dae … --uscita …`, misura tempo e memoria, legge il
`rapporto.json` che lo script scrive e, se il manifesto indica un `riferimento`, confronta GLB e inventario
con quelli già consegnati (confronto_glb.py). Alla fine scrive in `cartella_lavoro`:
  serie-rapporto.json e serie-rapporto.md   tempi, triangoli prima e dopo, esiti, confronti
  rapporto-terzi.json e rapporto-terzi.md   i componenti di terzi di tutti i modelli (terzi_modelli.py)

Uso:
  python3 -I serie_modelli.py --manifesto tools/3d/serie.json --elenco
  python3 -I serie_modelli.py --manifesto tools/3d/serie.json --tutte [--dry-run]
  python3 -I serie_modelli.py --manifesto tools/3d/serie.json --solo fase-4,villaggio-1
  python3 -I serie_modelli.py --manifesto tools/3d/serie.json --solo-rapporti      # niente Blender, rifà i rapporti

`--radice` è la radice del progetto (config e script); `--radice-lavoro` quella dei media e delle uscite, se sta
altrove (un worktree non contiene la cartella di lavoro fuori da Git). Un solo Blender alla volta, senza GPU.
Esito: 0 se tutti i modelli scelti sono convertiti e i confronti coincidono, 1 altrimenti, 2 per errore d'uso.
Solo libreria standard (Blender ha il suo Python).
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import confronto_glb  # noqa: E402
import modelli3d_comune as comune  # noqa: E402
import terzi_modelli  # noqa: E402

MODALITA = ("con-stanze", "senza-stanze")
SKILL = AQUI.parent


def leggi_manifesto(percorso) -> dict:
    return json.loads(Path(percorso).read_text(encoding="utf-8"))


def percorso(radice, p) -> Path | None:
    """Percorso assoluto di `p` (relativo alla radice); `{skill}` è la cartella di questa skill. None se vuoto."""
    if not p:
        return None
    q = Path(str(p).replace("{skill}", str(SKILL)))
    return q if q.is_absolute() else Path(radice) / q


def controlla_manifesto(man: dict) -> list[str]:
    """Problemi del manifesto, tutti insieme. Lista vuota se va bene."""
    p = []
    for chiave in ("cartella_lavoro", "script", "modelli"):
        if chiave not in man:
            p.append(f"manca `{chiave}`")
    for m in MODALITA:
        if m not in man.get("script", {}):
            p.append(f"script.{m}: manca lo script per la modalità")
    visti = set()
    for m in man.get("modelli", []):
        i = m.get("id", "")
        if not comune.RE_ID.match(i):
            p.append(f"modello «{i}»: id non valido (minuscolo con trattini)")
        if i in visti:
            p.append(f"modello «{i}»: id doppio")
        visti.add(i)
        if m.get("modalita") not in MODALITA:
            p.append(f"modello «{i}»: modalita deve essere una tra {', '.join(MODALITA)}")
        for k in ("config", "sorgente"):
            if not m.get(k):
                p.append(f"modello «{i}»: manca `{k}`")
        if m.get("riferimento") and not (m["riferimento"].get("glb") and m["riferimento"].get("inventario")):
            p.append(f"modello «{i}»: `riferimento` vuole `glb` e `inventario`")
    return p


def seleziona(man: dict, tutte: bool, solo: list[str]) -> list[dict]:
    """I modelli da lanciare, nell'ordine del manifesto. Un id sconosciuto è un errore."""
    modelli = man["modelli"]
    if solo:
        noti = {m["id"] for m in modelli}
        ignoti = [s for s in solo if s not in noti]
        if ignoti:
            raise comune.ModelloErrore(f"modelli sconosciuti: {', '.join(ignoti)}; nel manifesto: {', '.join(sorted(noti))}")
        return [m for m in modelli if m["id"] in solo]
    if tutte:
        return list(modelli)
    raise comune.ModelloErrore("indica --tutte o --solo id[,id]")


def comando_blender(man: dict, m: dict, radice, radice_lavoro, uscita: Path) -> list[str]:
    """La riga di comando di Blender per un modello. I file del sito non si scrivono: tutto in `uscita`."""
    script = percorso(radice, man["script"][m["modalita"]])
    cmd = [man.get("blender", "blender"), "-b", "--python", str(script), "--",
           "--config", str(percorso(radice, m["config"])), "--dae", str(percorso(radice_lavoro, m["sorgente"])),
           "--uscita", str(uscita), "--glb", str(uscita / f"{m['id']}.glb"),
           "--inventario", str(uscita / "inventario.csv")]
    return cmd + [str(percorso(radice, a) if str(a).startswith("{skill}") else a) for a in m.get("argomenti", [])]


def comando_esportazione(man: dict, m: dict, radice, radice_lavoro) -> tuple[list[str], dict]:
    """Comando e variabili d'ambiente per esportare il .skp di un modello in COLLADA (script `esporta` del manifesto,
    con le variabili `esporta_env` del modello). La cartella d'uscita è quella del .dae atteso."""
    src = percorso(radice_lavoro, m["sorgente"])
    cmd = [str(percorso(radice, man["esporta"])), str(percorso(radice_lavoro, m["skp"])), str(src.parent), src.stem]
    return cmd, {**os.environ, **{k: str(v) for k, v in m.get("esporta_env", {}).items()}}


def riga_semplificazione(rapporto: dict | None) -> str:
    """«semplificata» con i triangoli prima e dopo, quando la pipeline ha decimato o tolto oggetti (revisione 87, I4)."""
    if not rapporto:
        return ""
    prima = rapporto.get("triangoli_importati")
    dopo = rapporto.get("triangoli_glb")
    if prima is None or dopo is None:
        return ""
    mig = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731
    if prima == dopo:
        return f"non semplificata: {mig(dopo)} triangoli"
    return f"semplificata: {mig(prima)} triangoli nel modello importato, {mig(dopo)} nel GLB"


def prendi_il_blocco(lavoro: Path):
    """Un solo giro alla volta per cartella di lavoro: un secondo Blender in parallelo riempie la memoria e
    sovrascrive le uscite. Ritorna il file aperto (il blocco dura finché resta aperto) o None se è già preso."""
    lavoro.mkdir(parents=True, exist_ok=True)
    f = (lavoro / ".serie.lock").open("w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    f.write(str(os.getpid()))
    f.flush()
    return f


def esegui_blender(cmd: list[str], log: Path) -> tuple[int, float, float]:
    """(codice di uscita, secondi, memoria massima in MB) di un figlio, misurati con wait4."""
    t = time.time()
    with log.open("w", encoding="utf-8") as h:
        proc = subprocess.Popen(cmd, stdout=h, stderr=subprocess.STDOUT)
        _, stato, ru = os.wait4(proc.pid, 0)
    proc.returncode = os.waitstatus_to_exitcode(stato)
    return proc.returncode, round(time.time() - t, 1), round(ru.ru_maxrss / 1024, 0)


def confronta_riferimento(m: dict, uscita: Path, radice_lavoro) -> dict:
    """Confronto del GLB e dell'inventario appena prodotti con quelli di riferimento (consegnati)."""
    rif = m["riferimento"]
    glb_n, glb_r = uscita / f"{m['id']}.glb", percorso(radice_lavoro, rif["glb"])
    inv_n, inv_r = uscita / "inventario.csv", percorso(radice_lavoro, rif["inventario"])
    esito = {"glb_riferimento": str(glb_r), "inventario_riferimento": str(inv_r)}
    if not glb_r.is_file() or not inv_r.is_file():
        return {**esito, "esito": "riferimento assente"}
    c = confronto_glb.confronta_glb(glb_n.read_bytes(), glb_r.read_bytes())
    uguale_inv = hashlib.sha256(inv_n.read_bytes()).hexdigest() == hashlib.sha256(inv_r.read_bytes()).hexdigest()
    diff = confronto_glb.controlla_file(glb_n, inv_n)
    return {**esito, "glb": confronto_glb.descrivi_confronto(c), "glb_contenuto_uguale": c["contenuto_uguale"],
            "glb_identico_byte": c["identici_byte"], "sha256_binario": c["sha256_binario"],
            "inventario_identico": uguale_inv, "sha256_inventario": hashlib.sha256(inv_n.read_bytes()).hexdigest(),
            "glb_contro_inventario": [str(d) for d in diff],
            "esito": "uguale" if c["contenuto_uguale"] and uguale_inv and not diff else "diverso"}


def riepilogo_markdown(serie: dict) -> str:
    L = ["# Serie di conversioni", "", f"*Generato in automatico il {serie['data']}; macchina senza GPU, un Blender alla volta.*", "",
         "| Modello | Modalità | Esito | Tempo (s) | RAM (MB) | Triangoli GLB | Dimensione GLB | Semplificazione |", "|---|---|---|---|---|---|---|---|"]
    for r in serie["modelli"]:
        rap = r.get("rapporto") or {}
        glb = rap.get("glb", {})
        L.append(f"| {r['id']} | {r['modalita']} | {r['esito']} | {r.get('secondi', '')} | {r.get('ram_mb', '')} | "
                 f"{rap.get('triangoli_glb', '')} | {glb.get('byte', '')} | {riga_semplificazione(rap)} |")
    for r in serie["modelli"]:
        c = r.get("confronto")
        if c:
            L += ["", f"## Confronto di {r['id']} con il riferimento", "", f"- Esito: **{c['esito']}**"]
            if "glb" in c:
                L += [f"- GLB: {c['glb']}", f"- Inventario: {'identico (stesso SHA-256 ' + c['sha256_inventario'][:12] + '…)' if c['inventario_identico'] else 'DIVERSO'}",
                      f"- GLB contro inventario: {'coincidono' if not c['glb_contro_inventario'] else '; '.join(c['glb_contro_inventario'])}"]
    return "\n".join(L) + "\n"


def carica_modelli_terzi(man, radice_lavoro, lavoro: Path) -> list[dict]:
    out = []
    for m in man["modelli"]:
        alb = percorso(radice_lavoro, m.get("albero"))
        rap = lavoro / m["id"] / "rapporto.json"
        out.append({"id": m["id"], "tipo": m.get("tipo", ""),
                    "albero": terzi_modelli.leggi_json(alb) if alb and alb.is_file() else None,
                    "rapporto": terzi_modelli.leggi_json(rap) if rap.is_file() else None})
    return out


def scrivi_rapporto_terzi(man, radice_lavoro, lavoro: Path) -> dict:
    t = man.get("terzi", {})
    r = terzi_modelli.rapporto_unico(carica_modelli_terzi(man, radice_lavoro, lavoro), t.get("criteri", {}), t.get("licenze", {}))
    (lavoro / "rapporto-terzi.json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (lavoro / "rapporto-terzi.md").write_text(terzi_modelli.rapporto_markdown(r), encoding="utf-8")
    return r


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifesto", type=Path, required=True)
    ap.add_argument("--radice", type=Path, default=Path.cwd(), help="radice del progetto (config e script)")
    ap.add_argument("--radice-lavoro", type=Path, help="radice di media e uscite, se diversa (predefinita: --radice)")
    ap.add_argument("--tutte", action="store_true", help="tutti i modelli del manifesto")
    ap.add_argument("--solo", default="", help="id separati da virgola")
    ap.add_argument("--elenco", action="store_true", help="elenca i modelli e controlla il manifesto")
    ap.add_argument("--dry-run", action="store_true", help="mostra i comandi senza lanciare Blender")
    ap.add_argument("--solo-rapporti", action="store_true", help="niente Blender: rifà il rapporto dei terzi dai file esistenti")
    ap.add_argument("--esporta", action="store_true", help="se manca il .dae e c'è `skp`, lo esporta con lo script `esporta` del manifesto")
    a = ap.parse_args(argv)
    radice, rl = a.radice, a.radice_lavoro or a.radice
    man = leggi_manifesto(a.manifesto)
    problemi = controlla_manifesto(man)
    if problemi:
        print("Manifesto non valido:\n- " + "\n- ".join(problemi), file=sys.stderr)
        return 2
    lavoro = percorso(rl, man["cartella_lavoro"])
    if a.elenco:
        for m in man["modelli"]:
            src = percorso(rl, m["sorgente"])
            print(f"{m['id']:<14} {m.get('tipo', ''):<10} {m['modalita']:<13} sorgente {'presente' if src.is_file() else 'ASSENTE'}: {src}")
        return 0
    if a.solo_rapporti:
        lavoro.mkdir(parents=True, exist_ok=True)
        r = scrivi_rapporto_terzi(man, rl, lavoro)
        print(f"rapporto dei terzi: {len(r['componenti'])} componenti sospetti in {len(r['modelli'])} modelli → {lavoro / 'rapporto-terzi.md'}")
        return 0
    try:
        scelti = seleziona(man, a.tutte, [s for s in a.solo.split(",") if s])
    except comune.ModelloErrore as e:
        print(e, file=sys.stderr)
        return 2
    blocco = None if a.dry_run else prendi_il_blocco(lavoro)
    if not a.dry_run and blocco is None:
        print(f"un'altra serie è in corso su {lavoro} (blocco in {lavoro / '.serie.lock'}): un Blender alla volta", file=sys.stderr)
        return 2
    serie = {"data": time.strftime("%Y-%m-%d %H:%M"), "modelli": []}
    sbagliati = 0
    for m in scelti:
        uscita = lavoro / m["id"]
        cmd = comando_blender(man, m, radice, rl, uscita)
        if a.dry_run:
            print(" ".join(cmd))
            continue
        uscita.mkdir(parents=True, exist_ok=True)
        src = percorso(rl, m["sorgente"])
        if not src.is_file() and a.esporta and m.get("skp") and man.get("esporta"):
            cmd_e, env_e = comando_esportazione(man, m, radice, rl)
            subprocess.run(cmd_e, env=env_e, check=False)
        voce = {"id": m["id"], "modalita": m["modalita"], "comando": " ".join(cmd)}
        if not src.is_file():
            voce.update(esito="sorgente assente")
            sbagliati += 1
        else:
            codice, sec, ram = esegui_blender(cmd, uscita / "blender.log")
            rap_f = uscita / "rapporto.json"
            voce.update(secondi=sec, ram_mb=ram, codice=codice)
            if codice != 0 or not rap_f.is_file():
                voce["esito"] = f"errore (codice {codice}, vedi {uscita / 'blender.log'})"
                sbagliati += 1
            else:
                voce["esito"] = "convertito"
                voce["rapporto"] = json.loads(rap_f.read_text(encoding="utf-8"))
                if m.get("riferimento"):
                    voce["confronto"] = confronta_riferimento(m, uscita, rl)
                    if voce["confronto"]["esito"] != "uguale":
                        sbagliati += 1
        print(f"{m['id']}: {voce['esito']}" + (f" in {voce['secondi']} s, {voce['ram_mb']:.0f} MB" if "secondi" in voce else ""))
        serie["modelli"].append(voce)
    if a.dry_run:
        return 0
    lavoro.mkdir(parents=True, exist_ok=True)
    (lavoro / "serie-rapporto.json").write_text(json.dumps(serie, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (lavoro / "serie-rapporto.md").write_text(riepilogo_markdown(serie), encoding="utf-8")
    r = scrivi_rapporto_terzi(man, rl, lavoro)
    print(f"rapporti in {lavoro}: serie-rapporto.md, rapporto-terzi.md ({len(r['componenti'])} componenti sospetti)")
    return 1 if sbagliati else 0


if __name__ == "__main__":
    sys.exit(main())
