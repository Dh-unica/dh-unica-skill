#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "pillow",
#     "numpy",
#     "imagehash",
#     "opencv-python-headless",
# ]
# ///
"""Propone a quale documento appartiene ogni foto, e fa confermare le proposte da una persona.

Sottocomandi (tutti con --config <file.json>; i percorsi delle foto partono da --media):
  proponi   scrive proposte.csv: per ogni foto documento, segnatura, punteggio, regola e motivo, con
            verificato=no; le foto senza proposta hanno il documento vuoto.
  misura    misura le regole sui casi noti (si nasconde l'etichetta di una foto alla volta) e scrive
            misura.md con i numeri e gli errori.
  pagina    scrive conferma.html (la foto accanto alla proposta, da firmare) e le miniature.
  unisci    applica le conferme (firme-<id>.csv) a proposte.csv e scrive proposte-firmate.csv; si ferma
            con un errore, senza scrivere, se una conferma non è valida.

Le proposte vengono da cartella, nome del file, ora di scatto e impronte delle immagini (doppioni): il
testo delle foto non si legge e le immagini non si ritoccano né si ingrandiscono. I file d'origine non si
modificano. È idempotente: rilanciato sugli stessi ingressi riscrive gli stessi file.
"""
from __future__ import annotations

import argparse
import fnmatch
import sys
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "scripts"))  # modulo condiviso del plugin

import abbinamento_config as conf  # noqa: E402
import abbinamento_firme as firme  # noqa: E402
import abbinamento_misura as misura_mod  # noqa: E402
import abbinamento_pagina as pagina_mod  # noqa: E402
import abbinamento_regole as reg  # noqa: E402

COLONNE = ["foto", "gruppo", "famiglia", "documento", "segnatura", "punteggio", "regola", "motivo", "verificato", "note"]


# ---------------------------------------------------------------- lettura delle foto

def ora_di_scatto(percorso: Path) -> float | None:
    """Ora di scatto dai metadati EXIF (secondi, senza fuso: contano solo le differenze), o None."""
    from PIL import Image
    try:
        with Image.open(percorso) as im:
            ex = im.getexif()
            valore = ex.get_ifd(0x8769).get(36867) or ex.get(306)
        if not valore:
            return None
        d = datetime.strptime(str(valore).strip()[:19], "%Y:%m:%d %H:%M:%S")
        return d.replace(tzinfo=timezone.utc).timestamp()
    except Exception:
        return None


def elenca_foto(cfg: dict) -> list[dict]:
    media: Path = cfg["_media"]
    estensioni = {e.lower() for e in cfg["estensioni"]}
    minimo = cfg["soglie"]["minimo_byte"]
    foto = []
    for c in cfg["foto"]:
        base = (media / c).resolve()
        if not base.is_dir():
            raise SystemExit(f"cartella delle foto non trovata: {base} (usa --media)")
        for p in sorted(base.rglob("*")):
            if not (p.is_file() and p.suffix.lower() in estensioni and p.stat().st_size >= minimo):
                continue
            rel = p.relative_to(media).as_posix()
            if any(fnmatch.fnmatch(rel, g) for g in cfg["escludi"]):
                continue
            foto.append({"rel": rel, "cartella": p.parent.relative_to(media).as_posix(), "nome": p.name,
                         "t": ora_di_scatto(p), "percorso": p})
    return sorted(foto, key=lambda f: f["rel"])


def simili_per_foto(cfg: dict, foto: list[dict], lavoro: Path, top: int = 5) -> dict[str, list[tuple[str, float]]]:
    """Per ogni foto le `top` altre più somiglianti per impronta (dHash e pHash), dalla cache condivisa."""
    import numpy as np
    from indice_immagini import costruisci_indice, distanze
    lavoro.mkdir(parents=True, exist_ok=True)
    cartelle = [(cfg["_media"] / c).resolve() for c in cfg["foto"]]
    indice = costruisci_indice(cartelle, [], 1.0, cfg["soglie"]["minimo_byte"], lavoro)
    per_rel = {}
    for e in indice:
        try:
            per_rel[Path(e["chiave"]).resolve().relative_to(cfg["_media"]).as_posix()] = e
        except ValueError:
            pass
    voci = [(f["rel"], per_rel[f["rel"]]) for f in foto if f["rel"] in per_rel]
    rels = [r for r, _ in voci]
    out: dict[str, list[tuple[str, float]]] = {}
    for rel, e in voci:
        s = distanze(e["dhash"], e["phash"], [v for _, v in voci])
        ordine = [i for i in np.argsort(-s) if rels[i] != rel][:top]
        out[rel] = [(rels[i], float(s[i])) for i in ordine]
    return out


# ---------------------------------------------------------------- proposte

def registro(cfg: dict) -> list[dict]:
    return cfg["documenti"]


def etichette_note(foto: list[dict], cfg: dict) -> dict[str, str]:
    """Foto il cui documento si ricava già da registro o cartella: rel → id documento."""
    et = {}
    for f in foto:
        r = reg.regola_registro(f["rel"], registro(cfg))
        d = reg.documento_da_cartella(f["rel"], cfg["cartelle_documento"])
        if r:
            et[f["rel"]] = r[0]["id"]
        elif d:
            et[f["rel"]] = d["id"]
    return et


def documenti_noti(foto: list[dict], cfg: dict) -> dict[str, dict]:
    """Registro più i fascicoli ricavati dalle cartelle: id → documento."""
    docs = {d["id"]: {"id": d["id"], "titolo": d.get("titolo", ""), "segnatura": d.get("segnatura", "")}
            for d in cfg["documenti"]}
    for f in foto:
        d = reg.documento_da_cartella(f["rel"], cfg["cartelle_documento"])
        if d:
            docs.setdefault(d["id"], d)
    return docs


def costruisci_proposte(foto: list[dict], simili: dict, cfg: dict) -> list[dict]:
    et = etichette_note(foto, cfg)
    noti_tempo = sorted((f["t"], et[f["rel"]]) for f in foto if f["rel"] in et and f["t"] is not None)
    gruppi = reg.gruppi_per_pausa(foto, cfg["soglie"]["pausa_s"])
    docs = documenti_noti(foto, cfg)
    famiglie = reg.famiglie_doppioni(simili, cfg["soglie"]["doppione"])
    righe = []
    for f in foto:
        p = reg.proponi_foto(f, noti_tempo if f["rel"] not in et else [], et if f["rel"] not in et else {},
                             simili.get(f["rel"], []) if f["rel"] not in et else [], registro(cfg),
                             cfg["cartelle_documento"], cfg["soglie"]["pausa_s"], cfg["soglie"]["doppione"])
        if p and p["punteggio"] < cfg["soglie"]["punteggio_minimo"]:
            p = None
        riga = {"foto": f["rel"], "gruppo": gruppi[f["rel"]], "famiglia": famiglie.get(f["rel"], ""), "documento": "", "segnatura": "", "punteggio": "",
                "regola": "", "motivo": "nessuna regola ha una proposta", "verificato": "no", "note": ""}
        if p:
            riga.update(documento=p["documento"], segnatura=docs.get(p["documento"], {}).get("segnatura", ""),
                        punteggio=f"{p['punteggio']:.2f}", regola=p["regola"], motivo=p["motivo"])
        righe.append(riga)
    return righe


# ---------------------------------------------------------------- sottocomandi

def _carica(args) -> tuple[dict, list[dict], dict]:
    cfg = conf.leggi(args.config, args.media)
    foto = elenca_foto(cfg)
    print(f"{len(foto)} foto in {', '.join(cfg['foto'])}", file=sys.stderr)
    simili = simili_per_foto(cfg, foto, cfg["_uscita"] / "indice")
    return cfg, foto, simili


def cmd_proponi(args) -> None:
    cfg, foto, simili = _carica(args)
    righe = costruisci_proposte(foto, simili, cfg)
    cfg["_uscita"].mkdir(parents=True, exist_ok=True)
    (cfg["_uscita"] / "proposte.csv").write_text(firme.scrivi_csv(righe, COLONNE), encoding="utf-8")
    con = sum(1 for r in righe if r["documento"])
    regole: dict[str, int] = {}
    for r in righe:
        regole[r["regola"] or "nessuna"] = regole.get(r["regola"] or "nessuna", 0) + 1
    fam = {r["famiglia"] for r in righe if r["famiglia"]}
    print(f"proposte.csv: {len(righe)} foto, {con} con documento proposto, {len(righe) - con} senza; "
          f"{sum(1 for r in righe if r['famiglia'])} foto in {len(fam)} famiglie di copie")
    for k, v in sorted(regole.items()):
        print(f"  {k}: {v}")


SCENARI = [("una alla volta (leave-one-out)", None), ("metà nascosta", 0.5), ("80% nascosto", 0.8)]


def cmd_misura(args) -> None:
    cfg, foto, simili = _carica(args)
    et = etichette_note(foto, cfg)
    sg = cfg["soglie"]
    risultati = [(nome, q, misura_mod.misura(foto, et, simili, registro(cfg), cfg["cartelle_documento"], sg["pausa_s"],
                                             sg["doppione"], sg["punteggio_minimo"], q)) for nome, q in SCENARI]
    righe = [f"# Misura dell'abbinamento sui casi noti ({date.today().isoformat()})", "",
             "Generato in automatico da `abbina_immagini.py misura`. Casi noti: le foto la cui etichetta viene da `registro` o "
             f"`cartella` ({len(et)} su {len(foto)}). Si nascondono le etichette di alcune foto e delle loro copie (stesso nome e "
             "stessa ora di scatto) e si guarda se `doppione` e `sequenza` le ritrovano. Soglie: "
             f"pausa {sg['pausa_s']} s, doppione {sg['doppione']}, punteggio minimo {sg['punteggio_minimo']}; "
             "non tarate su questi casi.", "",
             "| scenario | casi | con proposta | giuste | giuste su tutti i casi | giuste sulle proposte |",
             "|---|---:|---:|---:|---:|---:|"]
    for nome, _, m in risultati:
        righe.append(f"| {nome} | {m['casi']} | {m['con_proposta']} | {m['giuste']} | {m['su_tutti']:.1%} | {m['sulle_proposte']:.1%} |")
    for nome, _, m in risultati:
        righe += ["", f"## {nome}", "", "| regola | proposte | giuste |", "|---|---:|---:|"]
        righe += [f"| {k} | {v['proposte']} | {v['giuste']} |" for k, v in m["per_regola"].items()]
        righe += ["", f"Errori ({len(m['errori'])}):", ""]
        righe += [f"- `{e['rel']}`: noto {e['veri']}, proposto {e['proposta']['documento']} "
                  f"({e['proposta']['regola']}, {e['proposta']['punteggio']})" for e in m["errori"]]
        righe += ["", f"Senza proposta ({len(m['senza_proposta'])}):", ""] + [f"- `{r}`" for r in m["senza_proposta"]]
    cfg["_uscita"].mkdir(parents=True, exist_ok=True)
    (cfg["_uscita"] / "misura.md").write_text("\n".join(righe) + "\n", encoding="utf-8")
    print("\n".join(righe[7:11]))


def cmd_pagina(args) -> None:
    from PIL import Image
    cfg = conf.leggi(args.config, args.media)
    prop = firme.leggi_csv((cfg["_uscita"] / "proposte.csv").read_text(encoding="utf-8"))
    foto = elenca_foto(cfg)
    docs = documenti_noti(foto, cfg)
    mini = cfg["_uscita"] / "miniature"
    mini.mkdir(parents=True, exist_ok=True)
    miniature = {}
    for p in prop:
        dst = mini / (reg.slug(p["foto"], 120) + ".jpg")
        if not dst.exists():
            with Image.open(cfg["_media"] / p["foto"]) as im:
                im.draft("RGB", (1000, 1000))
                im = im.convert("RGB")
                im.thumbnail((640, 640))  # solo riduzione: niente ingrandimenti
                im.save(dst, quality=72)
        miniature[p["foto"]] = f"miniature/{dst.name}"
    id_ = args.id or "abbinamento"
    html = pagina_mod.genera(id_, cfg.get("titolo", id_), prop, list(docs.values()), miniature,
                             args.data or date.today().isoformat())
    (cfg["_uscita"] / "conferma.html").write_text(html, encoding="utf-8")
    print(f"conferma.html: {len(prop)} foto, miniature in {mini}")


def cmd_unisci(args) -> None:
    cfg = conf.leggi(args.config, args.media)
    foto = elenca_foto(cfg)
    prop = firme.leggi_csv((cfg["_uscita"] / "proposte.csv").read_text(encoding="utf-8"))
    conferme = firme.leggi_csv(args.firme.read_text(encoding="utf-8"))
    try:
        out = firme.unisci(prop, conferme, documenti_noti(foto, cfg))
    except firme.ErroreFirme as e:
        raise SystemExit(f"errore: {e}")
    (cfg["_uscita"] / "proposte-firmate.csv").write_text(firme.scrivi_csv(out, COLONNE), encoding="utf-8")
    n = sum(1 for r in out if r["verificato"].startswith("persona:"))
    print(f"proposte-firmate.csv: {n} foto verificate da una persona su {len(out)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", choices=["proponi", "misura", "pagina", "unisci"])
    ap.add_argument("--config", type=Path, required=True, help="configurazione JSON del progetto")
    ap.add_argument("--media", type=Path, help="cartella da cui partono i percorsi delle foto (di default la radice)")
    ap.add_argument("--id", help="(pagina) identificativo della pagina, usato nel nome del CSV delle firme")
    ap.add_argument("--data", help="(pagina) data proposta nella firma, AAAA-MM-GG (di default oggi)")
    ap.add_argument("--firme", type=Path, help="(unisci) CSV esportato dalla pagina")
    args = ap.parse_args()
    if args.comando == "unisci" and not args.firme:
        ap.error("unisci richiede --firme")
    try:
        {"proponi": cmd_proponi, "misura": cmd_misura, "pagina": cmd_pagina, "unisci": cmd_unisci}[args.comando](args)
    except conf.ErroreConfigurazione as e:
        raise SystemExit(f"configurazione non valida: {e}")


if __name__ == "__main__":
    main()
