"""Test delle parti pure di `commenti`: firme, controllo della documentazione, bozze, lettura da gh simulato."""

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import commenti as c  # noqa: E402
import github  # noqa: E402

AVVIO = "**coordinatore** · avvio · Claude Opus 5.5\n\n**Branch:** `docs/84-metodo`"
CHIUSURA = ("**coordinatore** · chiusura · Claude Opus 5.5\n\n**Fatto quando** (dall'issue): ok\n\n"
            "**Tempo:** circa 1 h 20 min\n\n![Vista](https://github.com/o/r/blob/abc/x.png?raw=true)")


def issue(stato="CLOSED", commenti=(), progetto="Done", motivo="COMPLETED", etichette=(), numero=1):
    return {"numero": numero, "titolo": "T", "stato": stato, "motivo": motivo, "progetto": progetto,
            "etichette": list(etichette), "commenti": list(commenti)}


class Firma(unittest.TestCase):
    def test_firma_completa(self):
        self.assertEqual(c.leggi_firma(AVVIO), ("coordinatore", "avvio", "Claude Opus 5.5"))

    def test_firma_senza_modello(self):
        self.assertEqual(c.leggi_firma("**storico** · avanzamento\n\ntesto"), ("storico", "avanzamento", None))

    def test_firma_dopo_righe_vuote(self):
        self.assertEqual(c.leggi_firma("\n\n**critico** · revisione · Opus\n")[1], "revisione")

    def test_non_firmato(self):
        self.assertIsNone(c.leggi_firma("Bel lavoro!"))
        self.assertIsNone(c.leggi_firma("**Branch:** `x` · avvio"))
        self.assertIsNone(c.leggi_firma("**x** · inventato · y"))
        self.assertIsNone(c.leggi_firma(""))

    def test_firma_combinata(self):
        corpo = "**coordinatore** · avvio e avanzamento · Claude Opus 5.5\n\ntesto"
        self.assertEqual(c.tipi_firma(corpo), ("avvio", "avanzamento"))
        self.assertEqual(c.leggi_firma(corpo), ("coordinatore", "avvio", "Claude Opus 5.5"))

    def test_firma_con_specificazione_tra_parentesi(self):
        corpo = "**sviluppatore** · chiusura (parte di Villasor) · Claude Sonnet 5.5\n"
        self.assertEqual(c.tipi_firma(corpo), ("chiusura",))
        self.assertEqual(c.leggi_firma(corpo)[2], "Claude Sonnet 5.5")

    def test_tipo_sconosciuto_resta_fuori(self):
        self.assertEqual(c.tipi_firma("**x** · revisione · y"), ("revisione",))
        self.assertEqual(c.tipi_firma("**x** · revisione e commento · y"), ("revisione",))
        self.assertEqual(c.tipi_firma("**x** · inventato · y"), ())
        self.assertEqual(c.tipi_firma("Bel lavoro!"), ())


class Tempo(unittest.TestCase):
    def test_tempo_dichiarato(self):
        self.assertEqual(c.tempo_dichiarato("- **Tempo:** circa 2 ore."), "circa 2 ore.")
        self.assertEqual(c.tempo_dichiarato("**Tempo**: 15 min"), "15 min")

    def test_nessun_tempo_vale_come_dichiarazione(self):
        self.assertTrue(c.tempo_dichiarato("**Tempo:** nessuno, oltre al lavoro del montatore"))

    def test_segnaposto_non_vale(self):
        self.assertIsNone(c.tempo_dichiarato(f"**Tempo:** {c.SEGNAPOSTO} (commit dal 2026-12-01)"))
        self.assertIsNone(c.tempo_dichiarato("**Tempo:** TODO"))

    def test_manca(self):
        self.assertIsNone(c.tempo_dichiarato("Il tempo è passato."))

    def test_tempo_sotto_un_titolo(self):
        corpo = "## Risultato\nfatto\n\n## Tempo e uso dell'AI\nCirca 2 ore di lavoro. Il modello ha scritto la bozza.\n\n## Altro\nx"
        self.assertEqual(c.tempo_dichiarato(corpo), "Circa 2 ore di lavoro. Il modello ha scritto la bozza.")

    def test_tempo_nel_titolo_stesso(self):
        self.assertEqual(c.tempo_dichiarato("### Tempo: 45 min\n\naltro"), "45 min")

    def test_titolo_senza_testo_o_segnaposto_non_vale(self):
        self.assertIsNone(c.tempo_dichiarato("## Tempo\n\n## Altro\ncirca 3 ore"))
        self.assertIsNone(c.tempo_dichiarato(f"## Tempo\n{c.SEGNAPOSTO}"))

    def test_titolo_che_non_riguarda_il_tempo(self):
        self.assertIsNone(c.tempo_dichiarato("## Temporizzazione\n3 ore"))
        self.assertIsNone(c.tempo_dichiarato("## Risultato\nTempo: 3 ore, ma non è un titolo"))


class Prova(unittest.TestCase):
    def test_immagine(self):
        self.assertTrue(c.ha_prova("Ecco ![alt](https://x/y.png)"))

    def test_estratto_codice_e_tabella(self):
        self.assertTrue(c.ha_prova("```\nuscita\n```"))
        self.assertTrue(c.ha_prova("| a | b |\n|---|---|\n| 1 | 2 |"))

    def test_solo_testo(self):
        self.assertFalse(c.ha_prova("Fatto tutto, vedi il file. Un link [qui](https://x)."))


class FattoQuando(unittest.TestCase):
    def test_estrae_una_riga(self):
        corpo = "**Obiettivo.** x\n\n**Fatto quando.** Sulle issue del pilota\nritrova i casi.\n\n**Lo usano:** tutte"
        self.assertEqual(c.fatto_quando(corpo), "Sulle issue del pilota ritrova i casi.")

    def test_assente(self):
        self.assertIsNone(c.fatto_quando("niente"))
        self.assertIsNone(c.fatto_quando(None))


class ValutaIssue(unittest.TestCase):
    def test_firme_combinate_contano_per_ogni_tipo_nominato(self):
        combinato = "**coordinatore** · avvio e avanzamento · Claude Opus 5.5\n\ntesto"
        chiusura = "**dev** · chiusura (parte di Villasor) · Sonnet\n\n**Tempo:** 20 min\n\n```\nok\n```"
        v = c.valuta_issue(issue(commenti=[combinato, chiusura]))
        self.assertEqual(v["mancanze"], [])
        self.assertTrue(v["esito"]["avvio"] and v["esito"]["chiusura"])

    def test_revisione_non_conta_come_avvio(self):
        v = c.valuta_issue(issue(stato="OPEN", progetto="In Progress",
                                 commenti=["**critico** · revisione · Opus\n\ntesto"]))
        self.assertIn("avvio", v["mancanze"])

    def test_issue_documentata(self):
        v = c.valuta_issue(issue(commenti=[AVVIO, CHIUSURA]))
        self.assertEqual(v["mancanze"], [])
        self.assertEqual(v["esito"], {"avvio": True, "chiusura": True, "tempo": True, "prova": True})

    def test_senza_chiusura(self):
        v = c.valuta_issue(issue(commenti=[AVVIO]))
        self.assertEqual(v["mancanze"], ["chiusura", "tempo", "prova"])

    def test_chiusura_senza_tempo_ne_immagine(self):
        v = c.valuta_issue(issue(commenti=[AVVIO, "**storico** · chiusura · Opus\n\nFatto."]))
        self.assertEqual(v["mancanze"], ["tempo", "prova"])

    def test_la_prova_puo_stare_in_un_avanzamento(self):
        avanzamento = "**storico** · avanzamento · Opus\n\n```\nuscita\n```"
        chiusura = "**storico** · chiusura · Opus\n\n**Tempo:** 30 minuti"
        v = c.valuta_issue(issue(commenti=[AVVIO, avanzamento, chiusura]))
        self.assertEqual(v["mancanze"], [])

    def test_commenti_non_firmati_non_contano(self):
        v = c.valuta_issue(issue(commenti=["Chiusa, tempo: 1 ora ![x](y)"]))
        self.assertEqual(v["mancanze"], ["avvio", "chiusura", "tempo", "prova"])

    def test_in_corso_richiede_solo_l_avvio(self):
        v = c.valuta_issue(issue(stato="OPEN", progetto="In Progress", commenti=[]))
        self.assertEqual(v["mancanze"], ["avvio"])
        self.assertIsNone(v["esito"]["chiusura"])
        v = c.valuta_issue(issue(stato="OPEN", progetto="In Progress", commenti=[AVVIO]))
        self.assertEqual(v["mancanze"], [])

    def test_issue_da_non_controllare(self):
        self.assertIsNone(c.valuta_issue(issue(stato="OPEN", progetto="Todo")))
        self.assertIsNone(c.valuta_issue(issue(motivo="NOT_PLANNED")))
        self.assertIsNone(c.valuta_issue(issue(etichette=["processo"]), esenti=["processo"]))

    def test_tabella(self):
        righe = c.tabella_esiti([c.valuta_issue(issue(numero=84, commenti=[AVVIO])),
                                 c.valuta_issue(issue(numero=7, stato="OPEN", progetto="In Progress",
                                                      commenti=[AVVIO]))])
        self.assertEqual(len(righe), 3)
        self.assertIn("MANCA", righe[1])
        self.assertNotIn("MANCA", righe[2])


def nodo(numero, stato="CLOSED", progetto="Done", commenti=(), altri=False):
    return {"number": numero, "title": f"Issue {numero}", "state": stato, "stateReason": "COMPLETED",
            "body": "", "labels": {"nodes": [{"name": "fonti"}]},
            "projectItems": {"nodes": [{"project": {"number": 4, "owner": {"login": "Dh-unica"}},
                                        "fieldValueByName": {"name": progetto}}]},
            "comments": {"pageInfo": {"hasNextPage": altri}, "nodes": [{"body": b} for b in commenti]}}


CFG = {"progetto": {"owner": "Dh-unica", "numero": 4}, "campi": {"stato": "Status", "fase": "Fase"}}


class LetturaDaGitHub(unittest.TestCase):
    def test_issue_da_nodo(self):
        i = c.issue_da_nodo(nodo(5, commenti=[AVVIO], altri=True), "dh-unica", 4)
        self.assertEqual((i["numero"], i["progetto"], i["etichette"], i["troncato"]), (5, "Done", ["fonti"], True))
        self.assertEqual(i["commenti"], [AVVIO])

    def test_una_sola_chiamata_con_i_numeri(self):
        risposta = {"data": {"repository": {"i84": nodo(84), "i87": nodo(87), "i999": None}}}
        with mock.patch.object(github, "esegui", return_value=json.dumps(risposta)) as e:
            issue_lette = c.leggi_issue("Dh-unica/r", CFG, [84, 87, 999])
        self.assertEqual(e.call_count, 1)
        self.assertEqual([i["numero"] for i in issue_lette], [84, 87])
        query = next(a for a in e.call_args.args[0] if a.startswith("query="))
        self.assertIn("i84: issue(number: 84)", query)
        self.assertIn("i999: issue(number: 999)", query)

    def test_tutte_le_issue_con_la_paginazione_di_gh(self):
        uscita = "\n".join(json.dumps(nodo(n)) for n in (1, 2, 3))
        with mock.patch.object(github, "esegui", return_value=uscita) as e:
            issue_lette = c.leggi_issue("Dh-unica/r", CFG)
        self.assertEqual(e.call_count, 1)
        self.assertIn("--paginate", e.call_args.args[0])
        self.assertEqual(len(issue_lette), 3)


CTX = {"ruolo": "sviluppatore", "modello": "Claude Sonnet 5.5", "issue": 215, "titolo": "T", "base": "origin/main",
       "fatto_quando": "Produce la bozza di chiusura", "branch": "feat/215", "sha": "abc123", "repo": "o/r",
       "file": [("A", "tools/x.py"), ("M", "README.md")], "commit": [("abc1234", "feat: x")],
       "primo_commit": "2026-12-08", "ultimo_commit": "2026-12-09", "cartella_immagini": "docs/attivita/215"}


class Bozze(unittest.TestCase):
    def test_ogni_tipo_ha_la_firma_e_il_branch(self):
        for tipo in c.TIPI:
            testo = c.bozza_commento(tipo, CTX)
            self.assertTrue(testo.startswith(f"**sviluppatore** · {tipo} · Claude Sonnet 5.5\n"), tipo)
            self.assertIn("`feat/215`", testo)
            self.assertIn(c.SEGNAPOSTO, testo)

    def test_la_firma_della_bozza_si_rilegge(self):
        for tipo in c.TIPI:
            ruolo, letto, modello = c.leggi_firma(c.bozza_commento(tipo, CTX))
            self.assertEqual((ruolo, letto, modello), ("sviluppatore", tipo, "Claude Sonnet 5.5"))

    def test_chiusura_porta_fatto_quando_file_commit_e_sezioni(self):
        testo = c.bozza_commento("chiusura", CTX)
        for atteso in ("Produce la bozza di chiusura", "[`tools/x.py`](https://github.com/o/r/blob/abc123/tools/x.py)",
                       "`abc1234` feat: x", "**Tempo:**", "**AI:**", "**Verifica:**", "**Dubbi aperti:**",
                       "docs/attivita/215/", "dal 2026-12-08 al 2026-12-09"):
            self.assertIn(atteso, testo)

    def test_la_bozza_di_chiusura_non_passa_il_controllo(self):
        """Un segnaposto non vale come tempo dichiarato né come prova."""
        v = c.valuta_issue(issue(commenti=[AVVIO, c.bozza_commento("chiusura", CTX)]))
        self.assertEqual(v["mancanze"], ["tempo", "prova"])

    def test_firma_senza_ruolo_ne_modello_usa_il_segnaposto(self):
        testo = c.bozza_commento("avvio", {**CTX, "ruolo": None, "modello": None})
        self.assertTrue(testo.startswith(f"**{c.SEGNAPOSTO}** · avvio · {c.SEGNAPOSTO}"))

    def test_molti_file_si_raggruppano(self):
        file = [("A", f"docs/sezione/f{i}.md") for i in range(40)] + [("M", "tools/a/b/c.py")]
        righe = c.elenco_file(file, "o/r", "abc")
        self.assertLessEqual(len(righe), 3)
        self.assertIn("- `docs/sezione/`: 40 file", righe)

    def test_nessun_file(self):
        self.assertIn("nessun file", c.elenco_file([], "o/r", "abc")[0])

    def test_tipo_sconosciuto(self):
        with self.assertRaises(ValueError):
            c.bozza_commento("revisione", CTX)


if __name__ == "__main__":
    unittest.main()
