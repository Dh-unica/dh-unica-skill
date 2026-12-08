"""Test delle parti pure della skill trascrizione-video (dh-dati)."""
import importlib
import json
import os
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins/dh-dati/skills/trascrizione-video/scripts"
sys.path.insert(0, str(SCRIPTS))
configurazione = importlib.import_module("configurazione")
copione = importlib.import_module("copione")
foglio = importlib.import_module("foglio")
rapporto = importlib.import_module("rapporto")
stato = importlib.import_module("stato")
converti_video = importlib.import_module("converti_video")
misura_candidati = importlib.import_module("misura_candidati")
sostituzioni_parlato = importlib.import_module("sostituzioni_parlato")
trascrivi = importlib.import_module("trascrivi")


# ---------------------------------------------------------------- configurazione

def scrivi_cfg(tmp_path, dati, commenti=""):
    p = tmp_path / "cfg.json"
    p.write_text(commenti + json.dumps(dati))
    return p


def test_configurazione_minima_con_predefiniti(tmp_path):
    p = scrivi_cfg(tmp_path, {"capitoli": [{"id": "c1", "video": "v/c1.mpg"}]})
    cfg = configurazione.leggi(p)
    c = cfg["capitoli"][0]
    assert c["video"] == (tmp_path / "v/c1.mpg").resolve()
    assert cfg["soglie"]["interlacciato"] == 0.15 and cfg["modello"] == "large-v3"
    assert c["copione"] is None and c["glossario"] == [] and c["voce_sola"] is None


def test_configurazione_commenti_e_soglie_parziali(tmp_path):
    p = scrivi_cfg(tmp_path, {"soglie": {"orb": 40}, "capitoli": [{"id": "c1", "video": "a.mp4"}]},
                   commenti="// un commento\n   // anche indentato\n")
    cfg = configurazione.leggi(p)
    assert cfg["soglie"]["orb"] == 40 and cfg["soglie"]["hash"] == 0.88


def test_configurazione_copione_e_voce(tmp_path):
    c = {"id": "c1", "video": "a.mp4", "copione": {"file": "cop.md", "da": "^4\\."},
         "voce_sola": {"voce": "v.wav", "tratti": "0:1.0"}, "glossario": ["Alagon"]}
    cfg = configurazione.leggi(scrivi_cfg(tmp_path, {"capitoli": [c]}))
    cap = cfg["capitoli"][0]
    assert cap["copione"]["file"] == (tmp_path / "cop.md").resolve() and cap["copione"]["a"] is None
    assert cap["voce_sola"]["voce"].name == "v.wav"


def test_media_separata_dalla_radice(tmp_path):
    (tmp_path / "repo").mkdir()
    dati = {"media": "../media", "uscita": "u", "mappa_fonti": "m.csv", "capitoli": [
        {"id": "c1", "video": "v/c1.mpg", "immagini": ["img"], "copione": {"file": "cop.md", "da": "^1"}}]}
    p = tmp_path / "repo" / "cfg.json"
    p.write_text(json.dumps(dati))
    cfg = configurazione.leggi(p)
    c = cfg["capitoli"][0]
    assert c["video"] == (tmp_path / "media/v/c1.mpg").resolve() and c["immagini"] == [(tmp_path / "media/img").resolve()]
    assert c["copione"]["file"] == (tmp_path / "repo/cop.md").resolve()  # il copione sta nel repository
    assert cfg["uscita"] == (tmp_path / "repo/u").resolve() and cfg["mappa_fonti"] == (tmp_path / "repo/m.csv").resolve()
    altro = configurazione.leggi(p, media=tmp_path / "altrove", uscita=tmp_path / "fuori")
    assert altro["capitoli"][0]["video"] == (tmp_path / "altrove/v/c1.mpg").resolve() and altro["uscita"] == (tmp_path / "fuori").resolve()


@pytest.mark.parametrize("capitolo,frase", [
    ({"video": "a.mp4"}, "senza «id»"),
    ({"id": "x"}, "senza «video»"),
    ({"id": "a b", "video": "a.mp4"}, "id non valido"),
    ({"id": "x", "video": "a", "copione": {"file": "c.md"}}, "copione vuole"),
    ({"id": "x", "video": "a", "voce_sola": {"voce": "v.wav"}}, "voce_sola vuole"),
    ({"id": "x", "video": "a", "boh": 1}, "campi sconosciuti"),
])
def test_configurazione_errori(tmp_path, capitolo, frase):
    with pytest.raises(configurazione.ErroreConfigurazione, match=frase):
        configurazione.leggi(scrivi_cfg(tmp_path, {"capitoli": [capitolo]}))


def test_configurazione_id_ripetuti_e_capitolo_mancante(tmp_path):
    cap = {"id": "x", "video": "a.mp4"}
    with pytest.raises(configurazione.ErroreConfigurazione, match="ripetuti"):
        configurazione.leggi(scrivi_cfg(tmp_path, {"capitoli": [cap, cap]}))
    cfg = configurazione.leggi(scrivi_cfg(tmp_path, {"capitoli": [cap]}))
    assert configurazione.capitolo(cfg, "x")["id"] == "x"
    with pytest.raises(configurazione.ErroreConfigurazione, match="non in configurazione"):
        configurazione.capitolo(cfg, "y")


def test_configurazione_soglia_sconosciuta_e_json_rotto(tmp_path):
    with pytest.raises(configurazione.ErroreConfigurazione, match="soglie sconosciute"):
        configurazione.leggi(scrivi_cfg(tmp_path, {"soglie": {"x": 1}, "capitoli": [{"id": "a", "video": "b"}]}))
    p = tmp_path / "rotto.json"
    p.write_text("{ non json")
    with pytest.raises(configurazione.ErroreConfigurazione, match="JSON non valido"):
        configurazione.leggi(p)


# ---------------------------------------------------------------- copione

COPIONE = """5. Titolo del capitolo
<!-- p. 2 -->
Il carcere si trovava sul lato nord, in una stanza di
quattro metri per quattro. Era buia e umida.

Le detenute usavano una bombala (un secchio). Furono abolite nel 1853.
6. Altro capitolo
Testo che non conta.
"""


def vtt(*righe):
    out = ["WEBVTT", ""]
    for i, (a, t) in enumerate(righe, 1):
        out += [str(i), f"00:{int(a) // 60:02d}:{a % 60:06.3f} --> 00:{int(a + 3) // 60:02d}:{(a + 3) % 60:06.3f}", t, ""]
    return "\n".join(out)


def test_parole_normalizza_numeri_apostrofo_punteggiatura():
    assert copione.parole("Quattro metri, dell'ufficiale: 4!") == ["4", "metri", "dell", "ufficiale", "4"]


def test_estrai_capitolo_esclude_titolo_commenti_e_capitolo_dopo():
    t = copione.estrai_capitolo(COPIONE, r"^5\.", r"^6\.")
    assert t.startswith("Il carcere") and "Altro" not in t and "p. 2" not in t and "Titolo" not in t
    assert "Testo che non conta" in copione.estrai_capitolo(COPIONE, r"^6\.")
    with pytest.raises(ValueError):
        copione.estrai_capitolo(COPIONE, r"^9\.")


def test_frasi_uniscono_i_righi_a_capo():
    f = copione.frasi(copione.estrai_capitolo(COPIONE, r"^5\.", r"^6\."))
    assert f[0].endswith("quattro metri per quattro.") and len(f) == 4
    assert f[3] == "Furono abolite nel 1853."


def test_leggi_vtt():
    c = copione.leggi_vtt(vtt((7.38, "prima riga"), (65.0, "seconda")))
    assert c == [(7.38, 10.38, "prima riga"), (65.0, 68.0, "seconda")]


def esito(parlato):
    fr = copione.frasi(copione.estrai_capitolo(COPIONE, r"^5\.", r"^6\."))
    return copione.confronta(fr, copione.leggi_vtt(vtt(*parlato)))


def test_confronto_tutto_uguale_con_numeri_a_cifre():
    e = esito([(7, "il carcere si trovava sul lato nord in una stanza di 4 metri per 4"),
               (15, "era buia e umida"),
               (20, "le detenute usavano una bombala un secchio"),
               (30, "furono abolite nel 1853")])
    assert (e["uguale"], e["diversa"], e["mancante"], e["in_piu_n"]) == (4, 0, 0, 0)
    assert e["concordanza"] == 1.0


def test_confronto_diversa_mancante_e_in_piu():
    e = esito([(7, "il carcere si trovava sul lato nord in una stanza di 4 metri per 4"),
               (20, "le detenute usavano una bombala una sorta di secchio"),
               (30, "furono abolite nel 1853"),
               (40, "fine delle trasmissioni")])
    stati = {r["n"]: r["stato"] for r in e["righe"]}
    assert stati == {1: "uguale", 2: "mancante", 3: "diversa", 4: "uguale"}
    diversa = e["righe"][2]
    assert diversa["differenze"][0]["copione"] == "un" and diversa["differenze"][0]["parlato"] == "una sorta di"
    assert diversa["minuto"] == "00:20"
    assert e["in_piu"] == [{"parlato": "fine delle trasmissioni", "minuto": "00:40"}]
    assert 0 < e["concordanza"] < 1


def test_confronto_sostituzione_di_una_parola():
    e = esito([(7, "il carcere si trovava sul lato nord in una stanza di quattro metri per quattro"),
               (15, "era buia e umida"),
               (20, "le detenute usavano una bombala un secchio"),
               (30, "furono abolite nel 1854")])
    ultima = e["righe"][3]
    assert ultima["stato"] == "diversa"
    assert ultima["differenze"][0]["copione"] == "1853" and ultima["differenze"][0]["parlato"] == "1854"
    assert ultima["differenze"][0]["minuto"] == "00:30"


def test_confronto_senza_parlato_tutto_mancante():
    e = copione.confronta(["Una frase."], [])
    assert e["mancante"] == 1 and e["concordanza"] == 0.0


def test_confronto_md_elenca_le_differenze():
    e = esito([(7, "il carcere si trovava sul lato nord in una stanza di 4 metri per 4"),
               (30, "furono abolite nel 1854")])
    md = copione.confronto_md("c1", "Carceri", e, "copione.md")
    assert "non verificato" in md and "1853" in md and "1854" in md and "mancanti" in md
    assert copione.confronto_md("c1", "T", copione.confronta(["Una."], copione.leggi_vtt(vtt((1, "una")))), "c").count("Nessuna differenza") == 1


# ---------------------------------------------------------------- rapporto

def test_rapporto_somma_solo_i_passi_fatti():
    passi = {"conversione": {"esito": "saltato", "secondi": 0.0},
             "trascrizione": {"esito": "fatto", "secondi": 12.0},
             "scene": {"esito": "fatto", "secondi": 108.0}}
    scene = [{"file_trovato": "a.jpg", "verificato": "no"}, {"file_trovato": "", "verificato": "no"},
             {"file_trovato": "b", "verificato": "persona: X, 2026-12-08"}]
    r = rapporto.costruisci("c1", "Carceri", 60.0, passi, scene, None)
    assert r["tempo_macchina_s"] == 120.0 and r["tempo_macchina_per_minuto_s"] == 120.0
    assert r["scene"] == {"totale": 3, "con_candidato": 2, "verificate": 1}
    assert "copione" not in r and r["stato"] == rapporto.NOTA


def test_rapporto_markdown_con_scarti_dal_copione():
    e = copione.confronta(["Una frase."], copione.leggi_vtt(vtt((1, "una frase"))))
    r = rapporto.costruisci("c1", "Carceri", 96.17, {"trascrizione": {"esito": "fatto", "secondi": 11.0, "nota": "GPU"}},
                            [], e)
    md = rapporto.rapporto_md(r)
    assert "1:36" in md and "Trascrizione (Whisper) | fatto (GPU) | 11.0" in md and "Scarti dal copione" in md
    assert "non è verificato" in md


def test_rapporto_durata_zero_non_divide():
    assert rapporto.costruisci("c", "t", 0, {}, None, None)["tempo_macchina_per_minuto_s"] is None


# ---------------------------------------------------------------- foglio

SCENE = [
    {"scena": "1", "inizio": "00:00.00", "fine": "00:07.00", "fotogramma": "chiave/scena01_1.jpg", "file_trovato": "",
     "tipo": "", "somiglianza": "0.847", "metodo": "nessuno", "segnatura": "", "parlato": "", "verificato": "no", "note": "nessun abbinamento"},
    {"scena": "2", "inizio": "00:07.00", "fine": "00:27.92", "fotogramma": "chiave/scena02_1.jpg",
     "file_trovato": "render/loop.mp4@00:05.00", "tipo": "frame video", "somiglianza": "0.978", "metodo": "dhash+phash",
     "segnatura": "", "parlato": "la <casa> forte", "verificato": "no", "note": "ORB 29"},
]


def test_parse_candidato():
    assert foglio.parse_candidato("a/b c.mp4@01:05.50") == ("a/b c.mp4", 65.5)
    assert foglio.parse_candidato("foto.jpg") == ("foto.jpg", None)
    assert foglio.parse_candidato("") == ("", None)


def test_foglio_html_contiene_scene_punteggio_e_firma():
    h = foglio.genera("c1", "Carceri <1>", SCENE, "2026-12-08", {1: "riconosci/chiave/scena01_1.jpg", 2: "riconosci/chiave/scena02_1.jpg"},
                      {2: "candidati/scena02.jpg"})
    assert "Scena 1" in h and "Scena 2" in h and "punteggio 0.978" in h
    assert "candidati/scena02.jpg" in h and "nessuna immagine" in h
    assert "Carceri &lt;1&gt;" in h and "la &lt;casa&gt; forte" in h and "<casa>" not in h
    assert 'id="firmato_da"' in h and "non sono verificati" in h and "firme-c1.csv" in h
    assert 'const ID="c1"' in h


def test_unisci_senza_firma_resta_no():
    out = foglio.unisci_firme(SCENE, [])
    assert [s["verificato"] for s in out] == ["no", "no"]
    senza_nome = [{"scena": "2", "esito": "conferma", "firmato_da": "", "data": "2026-12-08"}]
    assert foglio.unisci_firme(SCENE, senza_nome)[1]["verificato"] == "no"
    senza_esito = [{"scena": "2", "esito": "", "firmato_da": "A B", "data": "2026-12-08"}]
    assert foglio.unisci_firme(SCENE, senza_esito)[1]["verificato"] == "no"


def test_unisci_conferma_corretto_nessuno():
    firme = [{"scena": "1", "esito": "nessuno", "firmato_da": "A B", "data": "2026-12-08", "note": "titolo su nero"},
             {"scena": "2", "esito": "corretto", "file_corretto": "render/altro.mp4@00:10.00", "firmato_da": "A B",
              "data": "2026-12-08", "note": ""}]
    out = foglio.unisci_firme(SCENE, firme)
    assert out[0]["verificato"] == "persona: A B, 2026-12-08" and out[0]["file_trovato"] == ""
    assert "titolo su nero" in out[0]["note"]
    assert out[1]["file_trovato"] == "render/altro.mp4@00:10.00" and out[1]["metodo"] == "manuale"
    assert "render/loop.mp4@00:05.00" in out[1]["note"]  # il candidato automatico resta nella nota
    assert SCENE[1]["verificato"] == "no"  # l'ingresso non cambia
    conferma = foglio.unisci_firme(SCENE, [{"scena": "2", "esito": "conferma", "firmato_da": "C", "data": "d"}])[1]
    assert conferma["file_trovato"] == "render/loop.mp4@00:05.00" and conferma["verificato"] == "persona: C, d"


def test_unisci_corretto_senza_file_errore():
    with pytest.raises(ValueError, match="scena 2"):
        foglio.unisci_firme(SCENE, [{"scena": "2", "esito": "corretto", "firmato_da": "A", "data": "d"}])


def test_unisci_esito_non_ammesso_ferma_con_l_elenco_degli_esiti():
    firme = [{"scena": "1", "esito": "conferma", "firmato_da": "A", "data": "d"},
             {"scena": "2", "esito": "confermato", "firmato_da": "A", "data": "d"}]
    with pytest.raises(ValueError) as e:
        foglio.unisci_firme(SCENE, firme)
    msg = str(e.value)
    assert "scena 2" in msg and "confermato" in msg
    assert all(esito in msg for esito in foglio.ESITI)  # conferma, corretto, nessuno


def test_unisci_esito_maiuscolo_o_con_spazi_e_ammesso():
    out = foglio.unisci_firme(SCENE, [{"scena": "2", "esito": " Conferma ", "firmato_da": "A", "data": "d"}])
    assert out[1]["verificato"] == "persona: A, d"


def test_csv_andata_e_ritorno():
    testo = foglio.scrivi_csv(SCENE, list(SCENE[0]))
    assert foglio.leggi_csv(testo) == SCENE


# ---------------------------------------------------------------- stato

def test_impronta_non_dipende_dall_ordine():
    assert stato.impronta({"a": 1, "b": 2}) == stato.impronta({"b": 2, "a": 1})
    assert stato.impronta({"a": 1}) != stato.impronta({"a": 2})


def prepara(tmp_path):
    ing, usc = tmp_path / "in.mp4", tmp_path / "out.vtt"
    ing.write_text("x")
    usc.write_text("y")
    now = time.time()
    os.utime(ing, (now - 100, now - 100))
    os.utime(usc, (now - 50, now - 50))
    return ing, usc


def test_stato_fatto_quando_tutto_e_aggiornato(tmp_path):
    ing, usc = prepara(tmp_path)
    reg = stato.registra({}, "trascrizione", {"g": "x"}, 5.0)
    assert stato.motivo_rifare("trascrizione", [ing], [usc], {"g": "x"}, reg) is None


def test_stato_motivi_per_rifare(tmp_path):
    ing, usc = prepara(tmp_path)
    reg = stato.registra({}, "t", {"g": "x"}, 5.0)
    assert "mai eseguito" in stato.motivo_rifare("t", [ing], [usc], {}, {})
    assert "parametri cambiati" in stato.motivo_rifare("t", [ing], [usc], {"g": "y"}, reg)
    assert "manca" in stato.motivo_rifare("t", [ing], [tmp_path / "no.vtt"], {"g": "x"}, reg)
    now = time.time()
    os.utime(ing, (now, now))
    assert "più recente" in stato.motivo_rifare("t", [ing], [usc], {"g": "x"}, reg)


def test_stato_registra_non_modifica_l_originale_e_si_rilegge(tmp_path):
    reg = {"a": {"impronta": "1"}}
    nuovo = stato.registra(reg, "b", {"p": 1}, 3.14159)
    assert "b" not in reg and nuovo["b"]["secondi"] == 3.1
    stato.scrivi(tmp_path / "stato.json", nuovo)
    assert stato.leggi(tmp_path / "stato.json") == nuovo
    assert stato.leggi(tmp_path / "manca.json") == {}


# ---------------------------------------------------------------- conversione

IDET = """[Parsed_idet_0 @ 0x1] Repeated Fields: Neither:  1500 Top:     0 Bottom:     0
[Parsed_idet_0 @ 0x1] Single frame detection: TFF:   10 BFF:    5 Progressive:   200 Undetermined:   0
[Parsed_idet_0 @ 0x1] Multi frame detection: TFF:   300 BFF:   100 Progressive:  1100 Undetermined:     0
"""


def test_quota_interlacciata_dall_idet():
    assert converti_video.quota_da_idet(IDET) == pytest.approx(400 / 1500)
    assert converti_video.quota_da_idet("niente") == 0.0


def test_filtri_deinterlaccio_solo_sopra_soglia():
    assert converti_video.filtri(0.10, 0.15, "bwdif") == "format=yuv420p"
    assert converti_video.filtri(0.50, 0.15, "bwdif").startswith("bwdif=")
    assert converti_video.filtri(0.50, 0.15, "yadif").startswith("yadif=")


# ---------------------------------------------------------------- riepilogo e orchestrazione

capitolo_cli = importlib.import_module("capitolo")


def test_riepilogo_tabella_dei_capitoli():
    e = copione.confronta(["Una frase."], copione.leggi_vtt(vtt((1, "una frase"))))
    r1 = rapporto.costruisci("c1", "Uno", 60.0, {"scene": {"esito": "fatto", "secondi": 30.0}}, [{"file_trovato": "a", "verificato": "no"}], e)
    r2 = rapporto.costruisci("c2", "Due", 0, {}, None, None)
    md = rapporto.riepilogo_md([r1, r2])
    assert "| `c1` | 1:00 | 1 (1 / 0) | 1 / 0 / 0 | 30.0 |" in md and "| `c2` | 0:00 | – | – | – |" in md


def test_punti_di_verifica_a_20_50_80_per_cento():
    assert capitolo_cli.punti_verifica(100.0) == "20.0,50.0,80.0"


def test_piano_attiva_confronto_e_sola_voce_solo_se_in_configurazione(tmp_path):
    (tmp_path / "v.mp4").write_text("x")
    dati = {"uscita": "u", "capitoli": [
        {"id": "a", "video": "v.mp4"},
        {"id": "b", "video": "v.mp4", "copione": {"file": "c.md", "da": "^1"}, "voce_sola": {"voce": "v.wav", "tratti": "0:1"}}]}
    cfg = configurazione.leggi(scrivi_cfg(tmp_path, dati))
    attivi = lambda c: {p["nome"] for p in capitolo_cli.piano(cfg, c) if p["attivo"]}
    assert attivi(cfg["capitoli"][0]) == {"conversione", "trascrizione", "scene", "foglio"}
    assert attivi(cfg["capitoli"][1]) == set(capitolo_cli.PASSI)


def test_elenco_dice_che_cosa_farebbe_senza_eseguire(tmp_path, monkeypatch):
    (tmp_path / "v.mp4").write_text("x")
    cfg = configurazione.leggi(scrivi_cfg(tmp_path, {"uscita": "u", "capitoli": [{"id": "a", "video": "v.mp4"}]}))
    monkeypatch.setattr(capitolo_cli, "lancia", lambda *a, **k: pytest.fail("non deve eseguire"))
    r = capitolo_cli.esegui_capitolo(cfg, cfg["capitoli"][0], set(capitolo_cli.PASSI), set(), True)
    assert r["passi"]["conversione"] == {"esito": "da fare", "secondi": 0.0, "nota": "manca a.mp4"}
    assert r["passi"]["confronto"]["esito"] == "assente" and r["errore"] is None


def test_passo_gia_fatto_si_salta_e_il_riavvio_riprende(tmp_path, monkeypatch):
    """Simula un'esecuzione fermata dopo la conversione: al riavvio la conversione si salta."""
    (tmp_path / "v.mp4").write_text("x")
    cfg = configurazione.leggi(scrivi_cfg(tmp_path, {"uscita": "u", "capitoli": [{"id": "a", "video": "v.mp4"}]}))
    cap = cfg["capitoli"][0]
    chiamate = []

    def finto(nome, ok=True):
        def f(cfg, cap, p):
            chiamate.append(nome)
            if not ok:
                raise capitolo_cli.ErrorePasso("GPU occupata")
            for u in next(x for x in capitolo_cli.piano(cfg, cap) if x["nome"] == nome)["uscite"]:
                u.parent.mkdir(parents=True, exist_ok=True)
                u.write_text("ok")
            return "finto"
        return f

    def sostituisci(trascrizione_ok):
        orig = capitolo_cli.piano

        def piano(cfg, cap):
            out = orig(cfg, cap)
            for x in out:
                x["f"] = finto(x["nome"], ok=not (x["nome"] == "trascrizione" and not trascrizione_ok))
            return out
        monkeypatch.setattr(capitolo_cli, "piano", piano)

    sostituisci(trascrizione_ok=False)
    r = capitolo_cli.esegui_capitolo(cfg, cap, {"conversione", "trascrizione", "scene"}, set(), False)
    assert r["passi"]["conversione"]["esito"] == "fatto" and r["passi"]["trascrizione"]["esito"] == "errore"
    assert r["passi"]["scene"]["esito"] == "saltato" and "GPU occupata" in r["errore"]
    chiamate.clear()
    sostituisci(trascrizione_ok=True)
    r = capitolo_cli.esegui_capitolo(cfg, cap, {"conversione", "trascrizione"}, set(), False)
    assert chiamate == ["trascrizione"]  # la conversione non si rifà
    assert r["passi"]["conversione"]["nota"] == "esecuzione precedente"
    chiamate.clear()
    capitolo_cli.esegui_capitolo(cfg, cap, {"conversione"}, {"conversione"}, False)
    assert chiamate == ["conversione"]  # --forza la rifà


# ---------------------------------------------------------------- misura dei candidati

def test_precisione_e_richiamo_ignorano_il_tempo_dopo_la_chiocciola():
    auto = [{"scena": "1", "file_trovato": ""}, {"scena": "2", "file_trovato": "a/x.mp4@00:05.00"},
            {"scena": "3", "file_trovato": "b/y.jpg"}, {"scena": "4", "file_trovato": "c/z.mp4@00:01.00"}]
    ver = [{"scena": "1", "file_trovato": ""}, {"scena": "2", "file_trovato": "a/x.mp4@00:30.00"},
           {"scena": "3", "file_trovato": "b/altro.jpg"}, {"scena": "4", "file_trovato": "c/z.mp4"},
           {"scena": "5", "file_trovato": "d/w.jpg"}]
    m = misura_candidati.misura(auto, ver)
    assert (m["proposti"], m["giusti"], m["con_file_verificato"]) == (3, 2, 4)
    assert m["precisione"] == pytest.approx(0.667, abs=1e-3) and m["richiamo"] == 0.5
    assert m["errate"] == [{"scena": "3", "proposto": "y.jpg", "verificato": "altro.jpg"}]


def test_misura_senza_proposte_non_divide_per_zero():
    m = misura_candidati.misura([{"scena": "1", "file_trovato": ""}], [{"scena": "1", "file_trovato": ""}])
    assert m["precisione"] is None and m["richiamo"] is None


# ---------------------------------------------------------------- sostituzioni dopo Whisper

SEGMENTI = [(0.0, 2.0, "Il palazzo di Vilasor, a Vilasor."), (2.0, 4.0, "Vilasorino non cambia."), (4.0, 5.0, "Altro")]


def test_sostituzioni_parole_intere_e_conteggio():
    nuovi, conteggi = sostituzioni_parlato.applica(SEGMENTI, {"Vilasor": "Villasor"})
    assert nuovi[0][2] == "Il palazzo di Villasor, a Villasor."
    assert nuovi[1][2] == "Vilasorino non cambia."  # solo parole intere
    assert conteggi == {"Vilasor": 2}
    assert nuovi[0][:2] == (0.0, 2.0) and SEGMENTI[0][2].startswith("Il palazzo di Vilasor")  # l'ingresso non cambia


def test_sostituzioni_senza_coppie_o_senza_occorrenze():
    assert sostituzioni_parlato.applica(SEGMENTI, {}) == (list(SEGMENTI), {})
    _, conteggi = sostituzioni_parlato.applica(SEGMENTI, {"Mai": "Presente"})
    assert conteggi == {}


def test_sostituzioni_non_si_concatenano():
    nuovi, _ = sostituzioni_parlato.applica([(0, 1, "a b")], {"a": "b", "b": "c"})
    assert nuovi[0][2] == "b c"


def test_sostituzioni_frasi_con_spazi_e_apostrofi():
    nuovi, c = sostituzioni_parlato.applica([(0, 1, "Casa Castello e l'Arcibescovo")], {"Casa Castello": "Casa Castello (palazzo)"})
    assert nuovi[0][2].startswith("Casa Castello (palazzo) e") and c == {"Casa Castello": 1}


def test_coppie_da_argomenti():
    assert sostituzioni_parlato.coppie_da_argomenti(["Vilasor=Villasor", "a b=c"]) == {"Vilasor": "Villasor", "a b": "c"}
    with pytest.raises(ValueError, match="sbagliato=giusto"):
        sostituzioni_parlato.coppie_da_argomenti(["senza uguale"])
    with pytest.raises(ValueError):
        sostituzioni_parlato.coppie_da_argomenti(["=vuoto"])


def test_descrizione_delle_sostituzioni():
    d = sostituzioni_parlato.descrivi({"Vilasor": 2}, {"Vilasor": "Villasor", "Mai": "x"})
    assert d == "Vilasor → Villasor (2); Mai → x (0)"
    assert sostituzioni_parlato.descrivi({}, {}) == ""


def test_sostituzioni_annotate_nel_vtt_e_nel_markdown(tmp_path):
    nota = "Vilasor → Villasor (2)"
    vtt = tmp_path / "s.vtt"
    trascrivi.scrivi_vtt(vtt, [(0.0, 1.0, "Villasor")], trascrivi.NOTA_NON_VERIFICATO, nota)
    assert f"NOTE sostituzioni dopo la trascrizione: {nota}" in vtt.read_text(encoding="utf-8")
    vtt2 = tmp_path / "s2.vtt"
    trascrivi.scrivi_vtt(vtt2, [(0.0, 1.0, "x")], trascrivi.NOTA_NON_VERIFICATO)
    assert "sostituzioni" not in vtt2.read_text(encoding="utf-8")
    from argparse import Namespace
    a = Namespace(id="c", file="v.mpg", origine_catalogo=None, sha256=None, lingua="it", modello="large-v3",
                  glossario=None, titolo="C", sostituzioni_nota=nota)
    md = tmp_path / "t.md"
    trascrivi.scrivi_md(md, a, [(0.0, 1.0, "Villasor")], 10.0, 5.0, 4.0, "cpu")
    testo = md.read_text(encoding="utf-8")
    assert f'sostituzioni: "{nota}"' in testo and "stato: generato in automatico, non verificato" in testo


def test_configurazione_sostituzioni_comuni_e_per_capitolo(tmp_path):
    p = scrivi_cfg(tmp_path, {"sostituzioni": {"Vilasor": "Villasor"}, "capitoli": [
        {"id": "c1", "video": "a.mp4"},
        {"id": "c2", "video": "b.mp4", "sostituzioni": {"Mauro": "Maurizio", "Vilasor": "Villasor Alto"}}]})
    cfg = configurazione.leggi(p)
    assert cfg["capitoli"][0]["sostituzioni"] == {"Vilasor": "Villasor"}
    assert cfg["capitoli"][1]["sostituzioni"] == {"Vilasor": "Villasor Alto", "Mauro": "Maurizio"}


def test_configurazione_sostituzioni_non_valide(tmp_path):
    for brutte in (["a", "b"], {"a": 3}, {"": "x"}):
        p = scrivi_cfg(tmp_path, {"sostituzioni": brutte, "capitoli": [{"id": "c1", "video": "a.mp4"}]})
        with pytest.raises(configurazione.ErroreConfigurazione, match="sostituzioni"):
            configurazione.leggi(p)


# ---------------------------------------------------------------- escludi globale e schemi di nome

def test_escludi_globale_si_somma_a_quello_del_capitolo(tmp_path):
    p = scrivi_cfg(tmp_path, {"escludi": ["corredo-*.mp4"],
                              "capitoli": [{"id": "c1", "video": "v/c1.mpg", "escludi": ["c1.mpg"]},
                                           {"id": "c2", "video": "v/c2.mpg"}]})
    cfg = configurazione.leggi(p)
    assert cfg["capitoli"][0]["escludi"] == ["corredo-*.mp4", "c1.mpg"]
    assert cfg["capitoli"][1]["escludi"] == ["corredo-*.mp4"]


def test_escludi_globale_assente_vale_lista_vuota(tmp_path):
    p = scrivi_cfg(tmp_path, {"capitoli": [{"id": "c1", "video": "v/c1.mpg"}]})
    assert configurazione.leggi(p)["capitoli"][0]["escludi"] == []


def test_escluso_con_schemi_e_nomi_esatti():
    schemi = ["[0-9][0-9]-*.mp4", "corredo-*.mp4", "04.mp4"]
    assert configurazione.escluso("/x/site/media/video/03-eta-spagnola.mp4", schemi)
    assert configurazione.escluso("corredo-12-abolizione-feudalesimo.mp4", schemi)
    assert configurazione.escluso("04.mp4", schemi)
    assert not configurazione.escluso("avidemux-carcere.mp4", schemi)
    assert not configurazione.escluso("matrici-carcere-2.mp4", schemi)
    assert not configurazione.escluso("104.mp4", schemi)


def test_escluso_nome_senza_caratteri_speciali_resta_uguaglianza():
    assert configurazione.escluso("a.jpg", ["a.jpg"]) and not configurazione.escluso("ba.jpg", ["a.jpg"])
    assert not configurazione.escluso("a.jpg", [])
