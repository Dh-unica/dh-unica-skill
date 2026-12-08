#!/usr/bin/env python3
"""Un comando per capitolo video: trascrizione, sottotitoli, confronto col copione, scene e foglio di controllo.

    capitolo.py --config capitoli.json 04          # un capitolo
    capitolo.py --config capitoli.json --tutti     # tutti, riprendendo da dove si era fermato
    capitolo.py --config capitoli.json 04 --elenco # che cosa farebbe e perché, senza eseguire
    capitolo.py --config capitoli.json 04 --unisci firme-04.csv   # applica le firme del foglio di controllo

Passi: conversione, trascrizione, confronto, scene, sola_voce, foglio (poi il rapporto, sempre).
Un passo si salta se le sue uscite esistono, sono più recenti degli ingressi e i parametri non sono
cambiati (`--forza`, con `--passi` per scegliere quali, per rifarlo). Tutto quello che esce è generato in
automatico e non verificato: le scene restano `verificato=no` finché una persona non firma.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))

import configurazione  # noqa: E402
import copione as cop  # noqa: E402
import foglio  # noqa: E402
import rapporto  # noqa: E402
import stato  # noqa: E402

PASSI = ["conversione", "trascrizione", "confronto", "scene", "sola_voce", "foglio"]


class ErrorePasso(RuntimeError):
    pass


def cartelle(cfg: dict, cap: dict) -> dict[str, Path]:
    out = cfg["uscita"] / cap["id"]
    return {
        "out": out, "mp4": out / f"{cap['id']}.mp4", "md": out / "trascrizione.md", "vtt": out / "sottotitoli.vtt",
        "confronto": out / "confronto-copione.md", "confronto_json": out / "confronto-copione.json",
        "scene": out / "scene.csv", "lavoro": out / "riconosci", "indice": cfg["uscita"] / "_indice",
        "voce": out / f"{cap['id']}-voce.mp4", "foglio": out / "foglio-controllo.html", "candidati": out / "candidati",
        "stato": out / "stato.json", "rapporto_json": out / "rapporto.json", "rapporto_md": out / "rapporto.md",
        "firmate": out / "scene-firmate.csv",
    }


def punti_verifica(durata_s: float) -> str:
    """Tre punti (20, 50, 80%) su cui misurare lo scarto del parlato nella versione con la sola voce."""
    return ",".join(f"{durata_s * f:.1f}" for f in (0.2, 0.5, 0.8))


def durata(video: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        raise ErrorePasso(f"ffprobe non legge {video}: {r.stderr.strip()[-200:]}")
    return float(r.stdout.strip().splitlines()[-1])


def lancia(cmd: list[str], uv: bool = False, ok: tuple[int, ...] = (0,)) -> tuple[int, str]:
    """Esegue un comando: stderr passa a video (i passi lunghi dicono come vanno), stdout si cattura."""
    if uv:
        if not shutil.which("uv"):
            raise ErrorePasso("manca `uv` (serve a Whisper e al riconoscimento: https://docs.astral.sh/uv/)")
        cmd = ["uv", "run", "--script", *cmd]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    if r.returncode not in ok:
        script = next((Path(x).name for x in cmd if x.endswith(".py")), cmd[0])
        raise ErrorePasso(f"{script} è uscito con codice {r.returncode}")
    return r.returncode, r.stdout


# ---------------------------------------------------------------- i passi

def p_conversione(cfg, cap, p) -> str:
    _, out = lancia([sys.executable, str(QUI / "converti_video.py"), str(cap["video"]), str(p["mp4"]),
                     "--crf", str(cfg["crf"]), "--preset", cfg["preset"], "--soglia", str(cfg["soglie"]["interlacciato"])])
    r = json.loads(out.strip().splitlines()[-1])
    return f"idet {r['interlacciati_idet']:.0%}, deinterlaccio: {r['deinterlaccio']}"


def p_trascrizione(cfg, cap, p) -> str:
    cmd = [str(QUI / "trascrivi.py"), str(cap["video"]), "--id", cap["id"], "--titolo", cap["titolo"], "--md", str(p["md"]),
           "--vtt", str(p["vtt"]), "--lingua", cfg["lingua"], "--modello", cfg["modello"]]
    if cap["glossario"]:
        cmd += ["--glossario", ", ".join(cap["glossario"])]
    for sbagliato, giusto in cap["sostituzioni"].items():
        cmd += ["--sostituisci", f"{sbagliato}={giusto}"]
    if cap["sha256"]:
        cmd += ["--sha256", cap["sha256"]]
    _, out = lancia(cmd, uv=True)
    if p["vtt"].exists() is False:
        return "nessun parlato riconosciuto"
    riga = next((r for r in out.splitlines() if r.startswith("Modello")), "")
    nota = riga.split(" su ")[-1].strip() or "Whisper"
    sost = next((r.split(":", 1)[1].strip() for r in out.splitlines() if r.startswith("Sostituzioni:")), "")
    return f"{nota} · sostituzioni dopo la trascrizione: {sost}" if sost else nota


def p_confronto(cfg, cap, p) -> str:
    c = cap["copione"]
    esito = cop.confronta_file(c["file"], c["da"], c["a"], p["vtt"])
    p["confronto"].write_text(cop.confronto_md(cap["id"], cap["titolo"], esito, c["file"].name), encoding="utf-8")
    p["confronto_json"].write_text(json.dumps(esito, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"{esito['uguale']} uguali, {esito['diversa']} diverse, {esito['mancante']} mancanti"


def p_scene(cfg, cap, p) -> str:
    s = cfg["soglie"]
    cmd = [str(QUI / "riconosci.py"), str(cap["video"]), "--media", str(cfg["media"]), "--lavoro", str(p["lavoro"]),
           "--cache", str(p["indice"]), "--uscita", str(p["scene"]), "--soglia-scena", str(s["scena"]),
           "--salto-hash", str(s["salto_hash"]), "--scena-minima", str(s["scena_minima"]), "--soglia-hash", str(s["hash"]),
           "--soglia-orb", str(s["orb"]), "--passo", str(s["passo"])]
    if p["vtt"].exists():
        cmd += ["--vtt", str(p["vtt"])]
    if cfg["mappa_fonti"]:
        cmd += ["--mappa-fonti", str(cfg["mappa_fonti"])]
    if cap["immagini"]:
        cmd += ["--immagini", *map(str, cap["immagini"])]
    if cap["video_candidati"]:
        cmd += ["--video-candidati", *map(str, cap["video_candidati"])]
    cmd += ["--escludi", cap["video"].name, p["mp4"].name, *cap["escludi"]]
    lancia(cmd, uv=True)
    righe = foglio.leggi_csv(p["scene"].read_text(encoding="utf-8"))
    return f"{len(righe)} scene, {sum(1 for r in righe if r['file_trovato'])} con candidato"


def p_sola_voce(cfg, cap, p) -> str:
    v = cap["voce_sola"]
    rc, out = lancia([str(QUI / "solo_voce.py"), "--video", str(p["mp4"]), "--voce", str(v["voce"]), "--uscita", str(p["voce"]),
                     "--tratti", v["tratti"], "--verifica", "--punti", v.get("punti") or punti_verifica(durata(p["mp4"]))],
                    uv=True, ok=(0, 1))
    scarto = next((r for r in out.splitlines() if r.startswith("scarto massimo")), "scarto non misurato")
    return scarto + (" · OLTRE LA SOGLIA, da controllare" if rc == 1 else "")


def miniatura(origine: Path, tempo: float | None, dest: Path) -> bool:
    cmd = ["ffmpeg", "-v", "error", "-y"] + (["-ss", f"{tempo:.2f}"] if tempo else []) + \
          ["-i", str(origine), "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4", str(dest)]
    return subprocess.run(cmd).returncode == 0 and dest.exists()


def p_foglio(cfg, cap, p) -> str:
    scene = foglio.leggi_csv(p["scene"].read_text(encoding="utf-8"))
    p["candidati"].mkdir(parents=True, exist_ok=True)
    miniature, candidati = {}, {}
    for s in scene:
        n = int(s["scena"])
        chiave = p["lavoro"] / "chiave" / f"scena{n:02d}_1.jpg"
        if chiave.exists():
            miniature[n] = chiave.relative_to(p["out"]).as_posix()
        origine, tempo = foglio.parse_candidato(s["file_trovato"])
        if origine:
            sorgente = Path(origine) if Path(origine).is_absolute() else cfg["media"] / origine
            dest = p["candidati"] / f"scena{n:02d}.jpg"
            if sorgente.exists() and miniatura(sorgente, tempo, dest):
                candidati[n] = dest.relative_to(p["out"]).as_posix()
    p["foglio"].write_text(foglio.genera(cap["id"], cap["titolo"], scene, date.today().isoformat(), miniature, candidati),
                           encoding="utf-8")
    return f"{len(candidati)} candidati illustrati su {len(scene)} scene"


def piano(cfg: dict, cap: dict) -> list[dict]:
    """I passi del capitolo con ingressi, uscite, parametri e funzione; `attivo` dice se servono."""
    p = cartelle(cfg, cap)
    s = cfg["soglie"]
    return [
        {"nome": "conversione", "attivo": True, "ingressi": [cap["video"]], "uscite": [p["mp4"]], "f": p_conversione,
         "parametri": {"crf": cfg["crf"], "preset": cfg["preset"], "soglia": s["interlacciato"]}},
        {"nome": "trascrizione", "attivo": True, "ingressi": [cap["video"]], "uscite": [p["md"]], "f": p_trascrizione,
         "parametri": {"glossario": cap["glossario"], "lingua": cfg["lingua"], "modello": cfg["modello"],
                       # solo se ci sono: senza, lo stato dei capitoli già fatti resta valido
                       **({"sostituzioni": cap["sostituzioni"]} if cap["sostituzioni"] else {})}},
        {"nome": "confronto", "attivo": bool(cap["copione"]), "ingressi": [cap["copione"]["file"], p["vtt"]] if cap["copione"] else [],
         "uscite": [p["confronto"], p["confronto_json"]], "f": p_confronto,
         "parametri": {"copione": {k: str(v) for k, v in (cap["copione"] or {}).items()}}},
        {"nome": "scene", "attivo": True, "ingressi": [cap["video"], p["vtt"]], "uscite": [p["scene"]], "f": p_scene,
         "parametri": {"soglie": s, "immagini": [str(x) for x in cap["immagini"]], "video": [str(x) for x in cap["video_candidati"]],
                       "escludi": cap["escludi"], "mappa": str(cfg["mappa_fonti"])}},
        {"nome": "sola_voce", "attivo": bool(cap["voce_sola"]), "ingressi": [p["mp4"], cap["voce_sola"]["voce"]] if cap["voce_sola"] else [],
         "uscite": [p["voce"]], "f": p_sola_voce, "parametri": {"voce_sola": {k: str(v) for k, v in (cap["voce_sola"] or {}).items()}}},
        {"nome": "foglio", "attivo": True, "ingressi": [p["scene"]], "uscite": [p["foglio"]], "f": p_foglio, "parametri": {}},
    ]


def esegui_capitolo(cfg: dict, cap: dict, solo: set[str], forza: set[str], elenco: bool) -> dict:
    p = cartelle(cfg, cap)
    p["out"].mkdir(parents=True, exist_ok=True)
    registro = stato.leggi(p["stato"])
    passi: dict[str, dict] = {}
    errore = None
    if not cap["video"].exists():
        raise ErrorePasso(f"manca il video {cap['video']}")
    print(f"== {cap['id']} · {cap['titolo']}", flush=True)
    for pa in piano(cfg, cap):
        nome = pa["nome"]
        if nome not in solo:
            continue
        if not pa["attivo"]:
            passi[nome] = {"esito": "assente", "secondi": 0.0, "nota": "non richiesto dalla configurazione"}
            continue
        if errore:
            passi[nome] = {"esito": "saltato", "secondi": 0.0, "nota": f"fermato da un errore prima ({errore})"}
            continue
        if nome == "confronto" and not p["vtt"].exists() and not (elenco and passi.get("trascrizione", {}).get("esito") == "da fare"):
            passi[nome] = {"esito": "assente", "secondi": 0.0, "nota": "nessun parlato da confrontare"}
            continue
        motivo = "forzato" if nome in forza else stato.motivo_rifare(
            nome, [i for i in pa["ingressi"] if i], pa["uscite"], pa["parametri"], registro)
        if motivo is None:
            prima = registro.get(nome, {}).get("secondi", 0)
            passi[nome] = {"esito": "fatto", "secondi": prima, "nota": "esecuzione precedente"}
            print(f"  {nome}: già fatto", flush=True)
            continue
        if elenco:
            passi[nome] = {"esito": "da fare", "secondi": 0.0, "nota": motivo}
            print(f"  {nome}: da fare ({motivo})", flush=True)
            continue
        print(f"  {nome}: avvio ({motivo})", flush=True)
        t0 = time.monotonic()
        try:
            nota = pa["f"](cfg, cap, p)
        except (ErrorePasso, subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
            errore = f"{nome}: {e}"
            passi[nome] = {"esito": "errore", "secondi": round(time.monotonic() - t0, 1), "nota": str(e)}
            print(f"  {nome}: ERRORE {e}", file=sys.stderr, flush=True)
            continue
        sec = time.monotonic() - t0
        registro = stato.registra(registro, nome, pa["parametri"], sec)
        stato.scrivi(p["stato"], registro)
        passi[nome] = {"esito": "fatto", "secondi": round(sec, 1), "nota": nota}
        print(f"  {nome}: fatto in {sec:.0f} s ({nota})", flush=True)
    return {"passi": passi, "errore": errore}


def scrivi_rapporto(cfg: dict, cap: dict, passi: dict) -> dict:
    p = cartelle(cfg, cap)
    scene = foglio.leggi_csv(p["scene"].read_text(encoding="utf-8")) if p["scene"].exists() else None
    firmate = foglio.leggi_csv(p["firmate"].read_text(encoding="utf-8")) if p["firmate"].exists() else None
    esito = json.loads(p["confronto_json"].read_text(encoding="utf-8")) if p["confronto_json"].exists() else None
    precedente = json.loads(p["rapporto_json"].read_text(encoding="utf-8")) if p["rapporto_json"].exists() else {"passi": {}}
    uniti = {**precedente.get("passi", {}), **{k: v for k, v in passi.items() if v["esito"] != "da fare"}}  # i passi non toccati restano com'erano
    r = rapporto.costruisci(cap["id"], cap["titolo"], durata(cap["video"]), uniti, firmate or scene, esito)
    p["rapporto_json"].write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p["rapporto_md"].write_text(rapporto.rapporto_md(r), encoding="utf-8")
    return r


def unisci(cfg: dict, cap: dict, file_firme: Path) -> None:
    p = cartelle(cfg, cap)
    scene = foglio.leggi_csv(p["scene"].read_text(encoding="utf-8"))
    firme = foglio.leggi_csv(Path(file_firme).read_text(encoding="utf-8"))
    uniti = foglio.unisci_firme(scene, firme)
    p["firmate"].write_text(foglio.scrivi_csv(uniti, list(scene[0])), encoding="utf-8")
    firmate = sum(1 for s in uniti if s["verificato"].lower() != "no")
    print(f"scritto {p['firmate']}: {firmate} scene firmate su {len(uniti)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id", nargs="?", help="identificativo del capitolo in configurazione")
    ap.add_argument("--config", type=Path, default=Path("trascrizione-video.json"), help="configurazione JSON del progetto")
    ap.add_argument("--media", type=Path, help="cartella dei media (video, immagini, voci): sostituisce quella della configurazione")
    ap.add_argument("--uscita", type=Path, help="cartella di uscita: sostituisce quella della configurazione")
    ap.add_argument("--tutti", action="store_true", help="tutti i capitoli, riprendendo da dove si era fermato")
    ap.add_argument("--passi", help=f"solo questi passi, separati da virgola ({', '.join(PASSI)})")
    ap.add_argument("--forza", action="store_true", help="rifà i passi scelti (con --passi) o tutti, anche se aggiornati")
    ap.add_argument("--elenco", action="store_true", help="dice che cosa farebbe e perché, senza eseguire")
    ap.add_argument("--unisci", type=Path, metavar="FIRME.csv", help="applica il CSV esportato dal foglio di controllo")
    a = ap.parse_args()
    try:
        cfg = configurazione.leggi(a.config, a.media, a.uscita)
        capitoli = cfg["capitoli"] if a.tutti else [configurazione.capitolo(cfg, a.id or "")] if a.id else None
    except (configurazione.ErroreConfigurazione, OSError) as e:
        print(f"configurazione: {e}", file=sys.stderr)
        return 2
    if not capitoli:
        ap.error("indica un capitolo o --tutti")
    solo = set(a.passi.split(",")) if a.passi else set(PASSI)
    if solo - set(PASSI):
        ap.error(f"passi sconosciuti: {sorted(solo - set(PASSI))}")
    forza = solo if a.forza else set()
    if a.unisci:
        try:
            unisci(cfg, capitoli[0], a.unisci)
        except (ValueError, OSError, KeyError) as e:
            print(f"firme non unite: {e}", file=sys.stderr)
            return 2
        scrivi_rapporto(cfg, capitoli[0], {})
        return 0
    rapporti, falliti = [], []
    for cap in capitoli:
        try:
            esito = esegui_capitolo(cfg, cap, solo, forza, a.elenco)
        except ErrorePasso as e:
            print(f"{cap['id']}: {e}", file=sys.stderr)
            falliti.append(cap["id"])
            continue
        if a.elenco:
            continue
        rapporti.append(scrivi_rapporto(cfg, cap, esito["passi"]))
        if esito["errore"]:
            falliti.append(cap["id"])
    if a.tutti and rapporti:
        (cfg["uscita"] / "riepilogo.md").write_text(rapporto.riepilogo_md(rapporti), encoding="utf-8")
    if falliti:
        print(f"capitoli con errori: {', '.join(falliti)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
