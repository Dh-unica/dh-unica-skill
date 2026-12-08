"""Test di config_progetto.py (solo funzioni pure e file temporanei)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config_progetto as configurazione  # noqa: E402

CAMPI = {"fields": [
    {"name": "Title", "type": "ProjectV2Field"},
    {"name": "Status", "options": [{"name": "Todo"}, {"name": "In Progress"}, {"name": "Done"}]},
    {"name": "Fase", "options": [{"name": "0 Avvio"}, {"name": "1 Fonti"}, {"name": "2 Modello"}]},
]}


class TestUnisci(unittest.TestCase):
    def test_fonde_i_dizionari_senza_toccare_la_base(self):
        base = {"a": {"x": 1, "y": 2}, "b": 3}
        risultato = configurazione.unisci(base, {"a": {"y": 9}, "c": 4})
        self.assertEqual(risultato, {"a": {"x": 1, "y": 9}, "b": 3, "c": 4})
        self.assertEqual(base, {"a": {"x": 1, "y": 2}, "b": 3})

    def test_le_liste_si_sostituiscono(self):
        self.assertEqual(configurazione.unisci({"l": [1, 2]}, {"l": [3]}), {"l": [3]})


class TestValida(unittest.TestCase):
    def cfg(self, **modifiche):
        return configurazione.unisci(configurazione.PREDEFINITI,
                                     {"progetto": {"owner": "o", "numero": 4}, **modifiche})

    def test_configurazione_buona(self):
        self.assertEqual(configurazione.valida(self.cfg()), [])

    def test_progetto_mancante(self):
        problemi = configurazione.valida(configurazione.unisci(configurazione.PREDEFINITI, {}))
        self.assertEqual(len(problemi), 2)

    def test_progetto_non_richiesto(self):
        self.assertEqual(configurazione.valida(configurazione.PREDEFINITI, richiedi_progetto=False), [])

    def test_cartella_senza_segnaposto(self):
        problemi = configurazione.valida(self.cfg(immagini={"cartella": "docs"}))
        self.assertTrue(any("{issue}" in p for p in problemi))

    def test_larghezza_non_valida(self):
        self.assertTrue(configurazione.valida(self.cfg(immagini={"larghezza_max": 0})))

    def test_controllo_senza_comando(self):
        problemi = configurazione.valida(self.cfg(controlli=[{"nome": "a"}]))
        self.assertTrue(any("controlli[1]" in p for p in problemi))

    def test_percorsi_non_elenco(self):
        problemi = configurazione.valida(self.cfg(controlli=[{"nome": "a", "comando": "x", "percorsi": "p"}]))
        self.assertTrue(any("percorsi" in p for p in problemi))


class TestCarica(unittest.TestCase):
    def scrivi(self, radice, contenuto):
        percorso = Path(radice) / configurazione.NOME_FILE
        percorso.parent.mkdir(parents=True)
        percorso.write_text(contenuto, encoding="utf-8")

    def test_file_mancante_dice_come_crearlo(self):
        with tempfile.TemporaryDirectory() as radice:
            with self.assertRaisesRegex(configurazione.ErroreConfigurazione, "init"):
                configurazione.carica(radice)

    def test_json_rotto(self):
        with tempfile.TemporaryDirectory() as radice:
            self.scrivi(radice, "{")
            with self.assertRaisesRegex(configurazione.ErroreConfigurazione, "JSON"):
                configurazione.carica(radice)

    def test_applica_i_predefiniti(self):
        with tempfile.TemporaryDirectory() as radice:
            self.scrivi(radice, json.dumps({"progetto": {"owner": "o", "numero": 4}}))
            cfg = configurazione.carica(radice)
            self.assertEqual(cfg["campi"]["stato"], "Status")
            self.assertEqual(cfg["base"], "origin/main")

    def test_configurazione_non_valida(self):
        with tempfile.TemporaryDirectory() as radice:
            self.scrivi(radice, json.dumps({}))
            with self.assertRaisesRegex(configurazione.ErroreConfigurazione, "non valido"):
                configurazione.carica(radice)

    def test_cartella_immagini(self):
        cfg = configurazione.unisci(configurazione.PREDEFINITI, {})
        self.assertEqual(configurazione.cartella_immagini(cfg, 215), "docs/attivita/215")


class TestDaCampi(unittest.TestCase):
    def test_ricava_stati_e_fasi(self):
        cfg = configurazione.da_campi("Dh-unica", 4, CAMPI)
        self.assertEqual(cfg["progetto"], {"owner": "Dh-unica", "numero": 4})
        self.assertEqual(cfg["campi"], {"stato": "Status", "fase": "Fase"})
        self.assertEqual(cfg["stati"], {"todo": "Todo", "in-corso": "In Progress", "fatto": "Done"})
        self.assertEqual(cfg["fasi"], {"0": "0 Avvio", "1": "1 Fonti", "2": "2 Modello"})
        self.assertEqual(cfg["piano"], "")

    def test_senza_campo_fase(self):
        solo_stato = {"fields": [CAMPI["fields"][1]]}
        cfg = configurazione.da_campi("o", 1, solo_stato)
        self.assertEqual(cfg["campi"]["fase"], "")
        self.assertEqual(cfg["fasi"], {})

    def test_fasi_senza_cifra_usano_la_posizione(self):
        campi = {"fields": [CAMPI["fields"][1], {"name": "Fase", "options": [{"name": "Avvio"}, {"name": "Fine"}]}]}
        self.assertEqual(configurazione.da_campi("o", 1, campi)["fasi"], {"0": "Avvio", "1": "Fine"})

    def test_stati_in_italiano(self):
        campi = {"fields": [{"name": "Stato", "options": [{"name": "Da fare"}, {"name": "In corso"},
                                                         {"name": "Completato"}]}]}
        cfg = configurazione.da_campi("o", 1, campi)
        self.assertEqual(cfg["campi"]["stato"], "Stato")
        self.assertEqual(cfg["stati"], {"todo": "Da fare", "in-corso": "In corso", "fatto": "Completato"})

    def test_con_piano(self):
        self.assertEqual(configurazione.da_campi("o", 1, CAMPI, con_piano=True)["piano"], "PLAN.md")

    def test_campo_fase_esplicito(self):
        campi = {"fields": CAMPI["fields"] + [{"name": "Area", "options": [{"name": "A"}]}]}
        cfg = configurazione.da_campi("o", 1, campi, campo_fase="Area")
        self.assertEqual(cfg["campi"]["fase"], "Area")


if __name__ == "__main__":
    unittest.main()
