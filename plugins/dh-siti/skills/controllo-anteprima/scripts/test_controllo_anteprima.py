"""Test delle parti pure di controllo_anteprima.py: elenco delle pagine, lettura dell'uscita del browser,
rilievi dai dati della sonda, misure senza «circa», rapporto d'aspetto, confronto prima/dopo. Senza browser."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import controllo_anteprima as ca  # noqa: E402


def crea(radice: Path, *percorsi: str):
    for p in percorsi:
        f = radice / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("<html></html>")


class TestElencoPagine(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.r = Path(self.t.name)
        crea(self.r, "index.html", "edificio/index.html", "storie/carceri/index.html", "documenti/b/index.html",
             "documenti/a/index.html", "documenti/senza-pagina/x.txt", "dati/x.json")

    def tearDown(self):
        self.t.cleanup()

    def test_glob_su_cartelle_prende_solo_quelle_con_pagina_e_ordina(self):
        pagine = ca.elenco_pagine(self.r, ["documenti/*/"])
        self.assertEqual([p.url for p in pagine], ["documenti/a/", "documenti/b/"])

    def test_glob_con_barra_finale_non_prende_i_file_html_della_cartella(self):
        crea(self.r, "video/index.html", "video/x/index.html")
        self.assertEqual([p.url for p in ca.elenco_pagine(self.r, ["video/*/"])], ["video/x/"])
        self.assertEqual([p.url for p in ca.elenco_pagine(self.r, ["video/"])], ["video/"])

    def test_nome_di_default_dal_percorso_e_nome_dato(self):
        pagine = ca.elenco_pagine(self.r, [{"percorso": "index.html", "nome": "ingresso"}, "storie/carceri/", "edificio/"])
        self.assertEqual([p.nome for p in pagine], ["ingresso", "storie-carceri", "edificio"])
        self.assertEqual(pagine[0].url, "index.html")

    def test_pagina_che_non_c_e_e_errore_che_dice_quale(self):
        with self.assertRaises(ValueError) as e:
            ca.elenco_pagine(self.r, ["video/xyz/"])
        self.assertIn("video/xyz/", str(e.exception))

    def test_nessun_doppione_se_due_voci_prendono_la_stessa_pagina(self):
        pagine = ca.elenco_pagine(self.r, ["edificio/", "edificio/*/"[:-2] + "/"])
        self.assertEqual(len(pagine), 1)

    def test_filtro_per_nome(self):
        pagine = ca.elenco_pagine(self.r, ["edificio/", "storie/carceri/"])
        self.assertEqual([p.nome for p in ca.filtra(pagine, ["edificio"])], ["edificio"])
        with self.assertRaises(ValueError):
            ca.filtra(pagine, ["nonesiste"])


class TestUscitaBrowser(unittest.TestCase):
    def test_legge_il_json_dopo_result(self):
        uscita = '### Result\n{"a":[1,2],"b":"x"}\n### Ran Playwright code\n```js\nawait 1\n```\n### Page\n- Page URL: x'
        self.assertEqual(ca.leggi_risultato(uscita), {"a": [1, 2], "b": "x"})

    def test_errore_del_browser_diventa_eccezione_con_il_messaggio(self):
        with self.assertRaises(ca.ErroreBrowser) as e:
            ca.leggi_risultato("### Error\nError: page.goto: net::ERR_CONNECTION_REFUSED\n### Ran Playwright code")
        self.assertIn("ERR_CONNECTION_REFUSED", str(e.exception))

    def test_uscita_senza_risultato(self):
        with self.assertRaises(ca.ErroreBrowser):
            ca.leggi_risultato("nulla di utile")


class TestMisure(unittest.TestCase):
    REGOLA = {"modello": r"\d+,\d+\s*(?:[×x]\s*\d+,\d+\s*)*(?:m|cm|mm)\b", "senza": r"circa|~", "distanza": 40,
              "messaggio": "misura con decimali senza «circa»"}

    def test_misura_senza_circa_scatta(self):
        r = ca.trova_misure("Il piano misura 28,05 × 31,08 m nel modello.", self.REGOLA)
        self.assertEqual(len(r), 1)
        self.assertIn("28,05 × 31,08 m", r[0])

    def test_con_circa_vicino_non_scatta(self):
        self.assertEqual(ca.trova_misure("circa 28,05 × 31,08 m", self.REGOLA), [])
        self.assertEqual(ca.trova_misure("28,05 × 31,08 m, misure circa del modello", self.REGOLA), [])

    def test_circa_lontano_non_conta(self):
        testo = "circa " + "x" * 80 + " 4,20 m"
        self.assertEqual(len(ca.trova_misure(testo, self.REGOLA)), 1)

    def test_misura_intera_non_scatta(self):
        self.assertEqual(ca.trova_misure("alto 4 m e largo 30 m", self.REGOLA), [])


class TestRapporto(unittest.TestCase):
    def test_dar_da_ffprobe_con_sar(self):
        # 720x576 con pixel non quadrati 64:45 è 16:9, come il video 04
        self.assertAlmostEqual(ca.rapporto_video({"width": 720, "height": 576, "sample_aspect_ratio": "64:45"}), 16 / 9, places=3)

    def test_dar_senza_sar_o_con_sar_non_valido(self):
        self.assertAlmostEqual(ca.rapporto_video({"width": 1920, "height": 1080}), 16 / 9, places=3)
        self.assertAlmostEqual(ca.rapporto_video({"width": 100, "height": 50, "sample_aspect_ratio": "0:1"}), 2.0)
        self.assertAlmostEqual(ca.rapporto_video({"width": 100, "height": 50, "sample_aspect_ratio": "N/A"}), 2.0)

    def test_rapporto_css(self):
        self.assertAlmostEqual(ca.rapporto_css("16 / 9"), 16 / 9)
        self.assertAlmostEqual(ca.rapporto_css("720 / 576"), 1.25)
        self.assertAlmostEqual(ca.rapporto_css("1.5"), 1.5)
        self.assertAlmostEqual(ca.rapporto_css("auto 4 / 3"), 4 / 3)
        self.assertIsNone(ca.rapporto_css("auto"))
        self.assertIsNone(ca.rapporto_css(""))


def base(**campi):
    d = {"console": [], "eccezioni": [], "http": [], "falliti": [], "icona": {"dichiarata": True, "url": "data:,", "stato": 200},
         "collegamenti": [], "testo": "ciao", "testo_piccolo": [], "axe": [], "video": []}
    d.update(campi)
    return d


def sonda(**campi):
    return {"desktop": base(**campi.pop("desktop", {})),
            "mobile": {"scorrimento": {"larghezza": 390, "scorrevole": 390, "elementi": []}, "testo_piccolo": []},
            "senza_webgl": {"eccezioni": [], "console": []}, **campi}


def controlli(rilievi):
    return {r.controllo for r in rilievi}


class TestRilievi(unittest.TestCase):
    PAGINA = ca.Pagina("edificio", "edificio/")

    def valuta(self, dati, config=None, ratio=None):
        return ca.rilievi_da_sonda(self.PAGINA, dati, config or {}, rapporti_video=ratio or {})

    def test_pagina_pulita_nessun_rilievo(self):
        self.assertEqual(self.valuta(sonda()), [])

    def test_console_errori_e_http_e_icona(self):
        d = sonda(desktop={"console": [{"testo": "boom", "url": "http://x/a.js"}],
                           "http": [{"stato": 404, "url": "http://x/dati/x.json"}],
                           "icona": {"dichiarata": False, "url": "http://x/favicon.ico", "stato": 404}})
        c = controlli(self.valuta(d))
        self.assertEqual(c, {"console", "http", "icona"})

    def test_errore_console_che_ripete_una_risposta_http_non_si_conta_due_volte(self):
        d = sonda(desktop={"console": [{"testo": "Failed to load resource: 404", "url": "http://x/dati/x.json"}],
                           "http": [{"stato": 404, "url": "http://x/dati/x.json"}]})
        self.assertEqual(controlli(self.valuta(d)), {"http"})

    def test_ignora_console_e_url_da_configurazione(self):
        d = sonda(desktop={"console": [{"testo": "rumore noto", "url": ""}], "http": [{"stato": 404, "url": "http://x/ok.map"}]})
        r = self.valuta(d, {"ignora": {"console": ["rumore"], "url": ["\\.map$"]}})
        self.assertEqual(r, [])

    def test_scorrimento_orizzontale(self):
        d = sonda()
        d["mobile"]["scorrimento"] = {"larghezza": 390, "scorrevole": 612, "elementi": ["div.tabella (destra 612)"]}
        r = self.valuta(d)
        self.assertEqual(controlli(r), {"scorrimento"})
        self.assertIn("612", r[0].messaggio)
        self.assertIn("div.tabella", r[0].dettaglio)

    def test_collegamento_relativo_rotto_e_rapporto_del_video(self):
        d = sonda(desktop={"collegamenti": [{"testo": "nota", "href": "dati/fonti/x.json", "url": "http://x/edificio/dati/fonti/x.json", "stato": 404}],
                           "video": [{"src": "http://x/media/video/a.mp4", "aspect": "720 / 576", "w": 720, "h": 576}]})
        r = self.valuta(d, ratio={"http://x/media/video/a.mp4": 16 / 9})
        self.assertEqual(controlli(r), {"collegamenti", "video"})
        self.assertTrue(all(x.gravita == "errore" for x in r))

    def test_video_con_css_uguale_al_file_non_scatta_e_auto_non_scatta(self):
        d = sonda(desktop={"video": [{"src": "u", "aspect": "16 / 9", "w": 0, "h": 0}, {"src": "v", "aspect": "auto", "w": 0, "h": 0}]})
        self.assertEqual(self.valuta(d, ratio={"u": 16 / 9, "v": 16 / 9}), [])

    def test_testo_piccolo_e_contrasto_sono_avvisi_e_la_gravita_si_cambia(self):
        d = sonda(desktop={"testo_piccolo": [{"selettore": "span.nota", "px": 12, "n": 7, "esempio": "fonte"}],
                           "axe": [{"id": "color-contrast", "aiuto": "contrasto", "nodi": [{"target": "p.a", "sommario": "2.1:1"}]}]})
        r = self.valuta(d)
        self.assertEqual(controlli(r), {"testo-piccolo", "contrasto"})
        self.assertTrue(all(x.gravita == "avviso" for x in r))
        r2 = self.valuta(d, {"gravita": {"contrasto": "errore"}})
        self.assertEqual({x.controllo: x.gravita for x in r2}["contrasto"], "errore")

    def test_senza_webgl_conta_solo_le_eccezioni_non_gestite(self):
        d = sonda()
        d["senza_webgl"] = {"eccezioni": ["TypeError: x is null"], "console": ["THREE.WebGLRenderer: Error creating WebGL context"]}
        r = self.valuta(d)
        self.assertEqual(controlli(r), {"senza-webgl"})
        self.assertEqual(len(r), 1)

    def test_misura_nel_testo_della_pagina(self):
        d = sonda(desktop={"testo": "Il piano misura 28,05 × 31,08 m."})
        r = self.valuta(d, {"misure": TestMisure.REGOLA})
        self.assertEqual(controlli(r), {"misure"})
        self.assertIn("28,05", r[0].dettaglio)

    def test_solo_limita_i_controlli(self):
        d = sonda(desktop={"console": [{"testo": "boom", "url": ""}], "testo": "28,05 m"})
        r = self.valuta(d, {"misure": TestMisure.REGOLA, "solo": ["misure"]})
        self.assertEqual(controlli(r), {"misure"})

    def test_uscita_1_se_c_e_un_errore_0_con_soli_avvisi(self):
        a = ca.Rilievo("p", "testo-piccolo", "avviso", "m", "")
        e = ca.Rilievo("p", "console", "errore", "m", "")
        self.assertEqual(ca.codice_uscita([a]), 0)
        self.assertEqual(ca.codice_uscita([a, e]), 1)
        self.assertEqual(ca.codice_uscita([a], avvisi_come_errori=True), 1)


class TestConfronto(unittest.TestCase):
    def estratto(self, testo, link=()):
        return {"testo": testo, "collegamenti": [{"testo": t, "href": h} for t, h in link]}

    def test_uguali_nessuna_differenza(self):
        e = self.estratto("uno\ndue", [("a", "storie/x/#atto-1")])
        self.assertEqual(ca.confronta_estratti(e, e), {"testo": [], "collegamenti": []})

    def test_spazi_e_righe_vuote_non_contano(self):
        a = self.estratto("uno  due\n\n\ntre ")
        b = self.estratto("uno due\ntre")
        self.assertEqual(ca.confronta_estratti(a, b)["testo"], [])

    def test_riga_cambiata_si_vede_con_prima_e_dopo(self):
        d = ca.confronta_estratti(self.estratto("uno\ndue\ntre"), self.estratto("uno\nDUE\ntre"))["testo"]
        self.assertIn("- due", d)
        self.assertIn("+ DUE", d)

    def test_richiami_interni_alle_note_si_ignorano(self):
        a = self.estratto("t", [("1", "#nota-1"), ("x", "documenti/a/")])
        b = self.estratto("t", [("2", "#nota-12"), ("x", "documenti/a/")])
        self.assertEqual(ca.confronta_estratti(a, b)["collegamenti"], [])

    def test_collegamento_perso_e_aggiunto(self):
        a = self.estratto("t", [("a", "documenti/a/"), ("b", "documenti/b/")])
        b = self.estratto("t", [("a", "documenti/a/"), ("c", "documenti/c/")])
        d = ca.confronta_estratti(a, b)["collegamenti"]
        self.assertEqual(sorted(d), ["+ c → documenti/c/", "- b → documenti/b/"])

    def test_collegamenti_uguali_in_ordine_diverso_sono_uguali(self):
        a = self.estratto("t", [("a", "x/"), ("b", "y/")])
        b = self.estratto("t", [("b", "y/"), ("a", "x/")])
        self.assertEqual(ca.confronta_estratti(a, b)["collegamenti"], [])

    def test_la_porta_e_l_origine_non_contano(self):
        self.assertEqual(ca.relativo("http://127.0.0.1:5001/documenti/a/?x=1#p", "http://127.0.0.1:5001/"), "documenti/a/?x=1#p")
        self.assertEqual(ca.relativo("https://esterno.it/a", "http://127.0.0.1:5001/"), "https://esterno.it/a")


class TestConfigurazione(unittest.TestCase):
    def test_config_non_valida_dice_che_cosa_manca(self):
        with self.assertRaises(ValueError) as e:
            ca.valida_configurazione({"pagine": []})
        self.assertIn("anteprima", str(e.exception))
        with self.assertRaises(ValueError):
            ca.valida_configurazione({"anteprima": "x", "pagine": [], "gravita": {"console": "grave"}})

    def test_config_valida_riempie_i_default(self):
        c = ca.valida_configurazione({"anteprima": "x", "pagine": ["index.html"]})
        self.assertEqual(c["testo_min_px"], 18)
        self.assertEqual(c["viewport"]["mobile"], [390, 844])
        self.assertEqual(c["gravita"]["console"], "errore")
        self.assertEqual(c["gravita"]["testo-piccolo"], "avviso")


class TestFormato(unittest.TestCase):
    def test_riga_di_testo(self):
        r = ca.Rilievo("edificio", "http", "errore", "risposta 404", "http://x/a")
        self.assertEqual(ca.formatta(r), "edificio: errore http: risposta 404 [http://x/a]")

    def test_json(self):
        r = ca.Rilievo("p", "console", "avviso", "m", "d")
        self.assertEqual(json.loads(ca.in_json([r]))[0]["controllo"], "console")


if __name__ == "__main__":
    unittest.main()
