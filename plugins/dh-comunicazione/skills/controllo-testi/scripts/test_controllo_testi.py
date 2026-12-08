"""Test di controllo_testi.py: estrazione del testo visibile, una prova per ogni tipo di regola, uscita e CLI."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import controllo_testi as ct  # noqa: E402


def regola(**campi):
    base = {"id": "r", "gruppo": "lessico", "modello": "x", "messaggio": "m"}
    base.update(campi)
    return ct.Regola.da_dizionario(base)


def rilievi(testo, tipo="md", regole=(), glossario=()):
    return ct.controlla_testo(testo, tipo, list(regole), list(glossario), "f." + tipo)


class TestTestoVisibile(unittest.TestCase):
    def test_html_toglie_tag_script_stile_e_commenti_ma_non_le_righe(self):
        html = "<p>uno</p>\n<script>var memoria = 1;</script>\n<!-- commento\nsu due righe -->\n<p>due</p>"
        visibile = ct.testo_visibile(html, "html")
        self.assertNotIn("memoria", visibile)
        self.assertNotIn("commento", visibile)
        self.assertEqual(visibile.count("\n"), html.count("\n"))
        self.assertEqual(visibile.split("\n")[4].strip(), "due")

    def test_html_tiene_alt_title_e_aria_label(self):
        visibile = ct.testo_visibile('<img src="a.png" alt="Pianta del 1851" title="Fonte">', "html")
        self.assertIn("Pianta del 1851", visibile)
        self.assertIn("Fonte", visibile)
        self.assertNotIn("a.png", visibile)

    def test_html_decodifica_le_entita(self):
        self.assertIn("più", ct.testo_visibile("<p>pi&ugrave; &amp; meno</p>", "html"))

    def test_js_tiene_le_stringhe_di_testo_e_salta_commenti_e_identificatori(self):
        js = "// una memoria\nconst a = 'ok';\nconst t = \"Misure del modello, non del rilievo\";\n/* digitale */\n"
        visibile = ct.testo_visibile(js, "js")
        self.assertIn("Misure del modello", visibile)
        self.assertNotIn("una memoria", visibile)
        self.assertNotIn("digitale", visibile)
        self.assertNotIn("ok", visibile)
        self.assertEqual(visibile.split("\n")[2].strip().startswith("Misure"), True)

    def test_js_stringa_con_html_tiene_solo_il_testo_visibile(self):
        js = "x.innerHTML = `<button data-fonte=\"raw/a.csv\">Leggi la riga del catalogo</button>`;"
        visibile = ct.testo_visibile(js, "js")
        self.assertIn("Leggi la riga del catalogo", visibile)
        self.assertNotIn("raw/a.csv", visibile)

    def test_js_stringa_multiriga(self):
        js = "const t = `prima riga\nseconda riga`;\nfoo();"
        visibile = ct.testo_visibile(js, "js")
        self.assertEqual(visibile.split("\n")[1].strip(), "seconda riga")

    def test_md_toglie_codice_recintato_commenti_e_destinazioni_dei_link(self):
        md = "testo\n```\nmemoria\n```\n[vedi](docs/x.md)\n<!-- nota -->\n"
        visibile = ct.testo_visibile(md, "md")
        self.assertNotIn("memoria", visibile)
        self.assertNotIn("docs/x.md", visibile)
        self.assertNotIn("nota", visibile)
        self.assertIn("vedi", visibile)
        self.assertEqual(visibile.count("\n"), md.count("\n"))

    def test_md_toglie_il_frontespizio_yaml(self):
        visibile = ct.testo_visibile("---\ntitolo: memoria\n---\ncorpo\n", "md")
        self.assertNotIn("memoria", visibile)
        self.assertIn("corpo", visibile)


class TestMascheraCitazioni(unittest.TestCase):
    def test_vuota_caporali_virgolette_e_codice_tenendo_gli_a_capo(self):
        testo = "dice «memoria\nlunga» e “digitale” e `soffice` e \"ipotesi\" fine"
        m = ct.maschera_citazioni(testo)
        self.assertEqual(len(m), len(testo))
        self.assertEqual(m.count("\n"), 1)
        for parola in ("memoria", "digitale", "soffice", "ipotesi"):
            self.assertNotIn(parola, m)
        self.assertIn("fine", m)


class TestRegolaLessico(unittest.TestCase):
    def test_trova_con_riga_e_regola(self):
        r = rilievi("uno\ndue memoria tre", regole=[regola(id="memoria", modello=r"\bmemoria\b", flags="i")])
        self.assertEqual([(x.riga, x.regola) for x in r], [(2, "memoria")])

    def test_ignora_le_citazioni_salvo_richiesta(self):
        reg = regola(modello=r"\bmemoria\b")
        self.assertEqual(rilievi("la «memoria» è citata", regole=[reg]), [])
        reg2 = regola(modello=r"\bmemoria\b", citazioni=True)
        self.assertEqual(len(rilievi("la «memoria» è citata", regole=[reg2])), 1)

    def test_gravita_predefinita_avviso_e_errore_se_dichiarata(self):
        self.assertEqual(rilievi("x", regole=[regola()])[0].gravita, "avviso")
        self.assertEqual(rilievi("x", regole=[regola(gravita="errore")])[0].gravita, "errore")

    def test_filtro_per_tipo_di_file(self):
        reg = regola(tipi=["html"])
        self.assertEqual(rilievi("x", tipo="md", regole=[reg]), [])
        self.assertEqual(len(rilievi("<p>x</p>", tipo="html", regole=[reg])), 1)

    def test_modello_non_valido_e_gravita_sconosciuta_sono_rifiutati(self):
        with self.assertRaises(ValueError):
            regola(modello="(")
        with self.assertRaises(ValueError):
            regola(gravita="grave")

    def test_una_riga_con_due_occorrenze_dà_un_rilievo_solo(self):
        r = rilievi("x e x e x", regole=[regola()])
        self.assertEqual(len(r), 1)


class TestRegolaVicinanza(unittest.TestCase):
    def test_vicino_richiede_la_seconda_parola_entro_la_distanza(self):
        reg = regola(modello=r"d'archivio", vicino=r"fotograf", distanza=40)
        self.assertEqual(len(rilievi("fotografie d'archivio del 2010", regole=[reg])), 1)
        self.assertEqual(rilievi("documenti d'archivio del 1769", regole=[reg]), [])

    def test_vicino_oltre_la_distanza_non_conta(self):
        reg = regola(modello=r"d'archivio", vicino=r"fotograf", distanza=10)
        self.assertEqual(rilievi("fotografie storiche e molte altre cose d'archivio", regole=[reg]), [])

    def test_senza_segnala_solo_se_manca_la_parola_vicina(self):
        reg = regola(modello=r"\d+,\d+ m", senza=r"circa", distanza=30)
        self.assertEqual(len(rilievi("28,05 m di larghezza", regole=[reg])), 1)
        self.assertEqual(rilievi("circa 28,05 m di larghezza", regole=[reg]), [])

    def test_tranne_esclude_il_caso_con_la_parola_vicina(self):
        reg = regola(modello=r"\bdigital[ei]\b", flags="i", tranne=r"umanistica digitale", distanza=20)
        self.assertEqual(rilievi("il centro di umanistica digitale", regole=[reg]), [])
        self.assertEqual(len(rilievi("la memoria digitale", regole=[reg])), 1)

    def test_controlla_riferito_a_file_o_modelli(self):
        reg = regola(modello=r"controllat\w+", vicino=r"\b(?:file|modell\w+)\b", distanza=30)
        self.assertEqual(len(rilievi("il modello è controllato", regole=[reg])), 1)
        self.assertEqual(rilievi("la fonte è controllata dagli autori", regole=[reg]), [])


class TestGergo(unittest.TestCase):
    def test_gergo_si_applica_anche_dentro_le_citazioni_e_al_testo_visibile_di_html(self):
        reg = regola(id="issue", gruppo="gergo", modello=r"#\d+", citazioni=True)
        html = '<p>Vedi «#123» e <code>raw/x</code></p><script>var a = "#9";</script>'
        r = rilievi(html, tipo="html", regole=[reg])
        self.assertEqual([x.estratto for x in r], ["#123"])

    def test_percorsi_e_estensioni(self):
        reg = regola(id="percorso", gruppo="gergo", modello=r"\braw/|\.md\b", citazioni=True)
        self.assertEqual(len(rilievi("Fonti: raw/video/04.md", regole=[reg])), 1)


class TestGlossario(unittest.TestCase):
    VOCE = {"termine": r"\bglTF\b", "spiegazione": r"formato (?:di file )?3D", "messaggio": "da spiegare"}

    def test_termine_senza_spiegazione_nel_file(self):
        g = ct.VoceGlossario.da_dizionario(self.VOCE)
        r = rilievi("Il modello è in glTF.\nAltra riga glTF.", glossario=[g])
        self.assertEqual([(x.riga, x.regola) for x in r], [(1, "glossario:glTF")])

    def test_termine_spiegato_nel_file_non_si_segnala(self):
        g = ct.VoceGlossario.da_dizionario(self.VOCE)
        self.assertEqual(rilievi("glTF, un formato 3D per il web", glossario=[g]), [])

    def test_spiegazione_lontana_dal_termine_non_conta(self):
        g = ct.VoceGlossario.da_dizionario(dict(self.VOCE, distanza=30))
        testo = "Il modello è in glTF." + " Altre cose." * 10 + " Un formato 3D per il web."
        self.assertEqual(len(rilievi(testo, glossario=[g])), 1)

    def test_basta_una_occorrenza_spiegata(self):
        g = ct.VoceGlossario.da_dizionario(dict(self.VOCE, distanza=30))
        testo = "Il modello è in glTF." + " Altre cose." * 10 + " Il glTF è un formato 3D."
        self.assertEqual(rilievi(testo, glossario=[g]), [])

    def test_termine_assente(self):
        g = ct.VoceGlossario.da_dizionario(self.VOCE)
        self.assertEqual(rilievi("niente", glossario=[g]), [])


class TestConfigurazioneEFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.radice = Path(self.tmp.name)
        (self.radice / "site").mkdir()
        (self.radice / "docs" / "revisioni").mkdir(parents=True)
        (self.radice / "site" / "a.html").write_text("<p>una memoria</p>\n<p>digitale</p>", encoding="utf-8")
        (self.radice / "docs" / "b.md").write_text("pulito\n", encoding="utf-8")
        (self.radice / "docs" / "revisioni" / "c.md").write_text("memoria\n", encoding="utf-8")
        self.config = {
            "insiemi": [{"nome": "sito", "file": ["site/**/*.html", "docs/*.md", "docs/revisioni/*.md"],
                         "escludi": ["docs/revisioni/**"], "gruppi": ["lessico"]}],
            "regole": [
                {"id": "memoria", "gruppo": "lessico", "modello": r"\bmemoria\b", "flags": "i", "messaggio": "L2",
                 "gravita": "errore", "fonte": "regola L2"},
                {"id": "digitale", "gruppo": "lessico", "modello": r"\bdigitale\b", "messaggio": "L3"},
                {"id": "altro", "gruppo": "gergo", "modello": r"pulito", "messaggio": "x"},
            ],
        }

    def test_file_da_controllare_applica_glob_ed_esclusioni(self):
        elenco = ct.file_da_controllare(self.radice, self.config["insiemi"][0])
        self.assertEqual(sorted(p.name for p in elenco), ["a.html", "b.md"])

    def test_controlla_progetto_usa_solo_i_gruppi_dell_insieme(self):
        r = ct.controlla_progetto(self.radice, self.config)
        self.assertEqual(sorted((x.file, x.riga, x.regola) for x in r),
                         [("site/a.html", 1, "memoria"), ("site/a.html", 2, "digitale")])

    def test_codice_di_uscita(self):
        r = ct.controlla_progetto(self.radice, self.config)
        self.assertEqual(ct.codice_uscita(r), 1)
        self.assertEqual(ct.codice_uscita([x for x in r if x.gravita == "avviso"]), 0)
        self.assertEqual(ct.codice_uscita([x for x in r if x.gravita == "avviso"], avvisi_come_errori=True), 1)

    def test_configurazione_senza_regole_o_con_gruppo_inesistente_e_rifiutata(self):
        with self.assertRaises(ValueError):
            ct.valida_configurazione({"insiemi": []})
        cattiva = json.loads(json.dumps(self.config))
        cattiva["insiemi"][0]["gruppi"] = ["inesistente"]
        with self.assertRaises(ValueError):
            ct.valida_configurazione(cattiva)

    def test_formati_di_uscita(self):
        r = ct.controlla_progetto(self.radice, self.config)
        riga = ct.formatta(r[0])
        self.assertTrue(riga.startswith("site/a.html:1: errore memoria: L2"))
        self.assertIn("regola L2", riga)
        dati = json.loads(ct.a_json(r))
        self.assertEqual(dati[0]["file"], "site/a.html")
        self.assertEqual({"file", "riga", "regola", "gravita", "messaggio", "fonte", "estratto"}, set(dati[0]))

    def test_cli_json_e_codice_di_uscita(self):
        (self.radice / "controllo-testi.json").write_text(json.dumps(self.config), encoding="utf-8")
        codice = ct.main(["--radice", str(self.radice), "--json"])
        self.assertEqual(codice, 1)
        codice = ct.main(["--radice", str(self.radice), "--solo", "digitale"])
        self.assertEqual(codice, 0)

    def test_cli_controlla_un_file_dato(self):
        (self.radice / "controllo-testi.json").write_text(json.dumps(self.config), encoding="utf-8")
        codice = ct.main(["--radice", str(self.radice), str(self.radice / "docs" / "revisioni" / "c.md")])
        self.assertEqual(codice, 1)


if __name__ == "__main__":
    unittest.main()
