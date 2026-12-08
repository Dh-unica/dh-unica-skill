"""Prova d'integrazione con il browser vero: un sito minimo con difetti noti, che il controllo deve trovare.
Si salta se mancano `playwright-cli` o `ffmpeg`/`ffprobe`."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import controllo_anteprima as ca  # noqa: E402

PAGINA_DIFETTOSA = """<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>prova</title>
<style>body{font-size:12px} .pallido{color:#bbb;background:#fff;font-size:20px}
.largo{width:900px;height:10px;background:#ccc} video{width:100%;aspect-ratio:5/4}</style></head><body>
<p class="pallido">Testo pallido</p><p>Piccolo e con la misura 28,05 × 31,08 m del piano.</p>
<div class="largo"></div><img src="manca.png" alt="">
<a href="dati/mancante.json">rotto</a> <a href="ok.html">buono</a> <a href="#nota-1">1</a>
<video src="v.mp4" muted></video>
<script>console.error('errore di prova');
const c = document.createElement('canvas'); const g = c.getContext('webgl'); g.getParameter(1);</script>
</body></html>"""

PAGINA_PULITA = """<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ok</title>
<link rel="icon" href="data:,"><style>body{font-size:20px;color:#000;background:#fff}</style></head>
<body><p>Tutto a posto, circa 4,20 m.</p><a href="ok.html">stessa</a></body></html>"""


def disponibile():
    return all(shutil.which(x) for x in ("playwright-cli", "ffmpeg", "ffprobe"))


@unittest.skipUnless(disponibile(), "servono playwright-cli, ffmpeg e ffprobe")
class TestIntegrazione(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        r = Path(cls.t.name) / "sito"
        r.mkdir()
        (r / "difetti.html").write_text(PAGINA_DIFETTOSA)
        (r / "ok.html").write_text(PAGINA_PULITA)
        # video 16:9 (SAR 1:1): il CSS della pagina dice 5:4
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x180:d=1", "-pix_fmt", "yuv420p",
                        str(r / "v.mp4")], check=True)
        cls.radice = r
        cfg = ca.valida_configurazione({"anteprima": "sito", "pagine": ["difetti.html", "ok.html"], "attesa_ms": 300,
                                        "misure": {"modello": r"\d+,\d+\s*(?:[×x]\s*\d+,\d+\s*)*(?:m|cm|mm)\b", "senza": "circa",
                                                   "distanza": 40, "messaggio": "misura senza circa"}})
        cls.rilievi, _ = ca.controlla(cfg, r, ca.elenco_pagine(r, cfg["pagine"]), None, avanzamento=lambda *_: None)

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def trovati(self, pagina):
        return {r.controllo for r in self.rilievi if r.pagina == pagina}

    def test_la_pagina_con_difetti_li_mostra_tutti(self):
        atteso = {"console", "http", "icona", "scorrimento", "collegamenti", "testo-piccolo", "contrasto", "senza-webgl", "video", "misure"}
        self.assertEqual(atteso - self.trovati("difetti"), set())

    def test_la_pagina_pulita_non_ha_rilievi(self):
        self.assertEqual([ca.formatta(r) for r in self.rilievi if r.pagina == "ok"], [])

    def test_i_richiami_interni_e_i_collegamenti_buoni_non_sono_segnalati(self):
        rotti = [r.dettaglio for r in self.rilievi if r.controllo == "collegamenti"]
        self.assertEqual(len(rotti), 1)
        self.assertIn("mancante.json", rotti[0])

    def test_schermate_e_confronto(self):
        cfg = ca.valida_configurazione({"anteprima": "sito", "pagine": ["ok.html"], "attesa_ms": 300})
        pagine = ca.elenco_pagine(self.radice, cfg["pagine"])
        with tempfile.TemporaryDirectory() as uscita:
            file, _ = ca.schermate(cfg, self.radice, pagine, Path(uscita), True, avanzamento=lambda *_: None)
            nomi = sorted(Path(f).name for f in file)
            self.assertEqual(nomi, ["ok-desktop-ridotto.png", "ok-desktop.png", "ok-mobile-ridotto.png", "ok-mobile.png"])
            self.assertTrue(all(Path(f).stat().st_size > 500 for f in file))
        with tempfile.TemporaryDirectory() as altra:
            copia = Path(altra) / "sito"
            shutil.copytree(self.radice, copia)
            diff, tot = ca.confronta_cartelle(cfg, self.radice, copia, None)
            self.assertEqual(diff, {})
            (copia / "ok.html").write_text(PAGINA_PULITA.replace("a posto", "a posto davvero").replace('stessa</a>', 'stessa</a><a href="x.html">nuova</a>'))
            diff, _ = ca.confronta_cartelle(cfg, self.radice, copia, None)
            self.assertIn("+ Tutto a posto davvero, circa 4,20 m.", diff["ok.html"]["testo"])
            self.assertEqual(diff["ok.html"]["collegamenti"], ["+ nuova → x.html"])


if __name__ == "__main__":
    unittest.main()
