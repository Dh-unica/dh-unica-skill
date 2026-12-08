"""Test di controllo.py: parti pure e, per i controlli incorporati, un repository git temporaneo."""

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import controllo as c  # noqa: E402


class TestPercorsi(unittest.TestCase):
    def test_script_del_piano_esiste(self):
        self.assertTrue(c.SCRIPT_ATTIVITA.is_file(), c.SCRIPT_ATTIVITA)


class TestCorrisponde(unittest.TestCase):
    def test_asterisco_non_attraversa_le_cartelle(self):
        self.assertTrue(c.corrisponde("tools/wiki/lint.py", "tools/wiki/*.py"))
        self.assertFalse(c.corrisponde("tools/wiki/sub/lint.py", "tools/wiki/*.py"))

    def test_doppio_asterisco_attraversa(self):
        self.assertTrue(c.corrisponde("tools/wiki/sub/lint.py", "tools/wiki/**"))
        self.assertTrue(c.corrisponde("wiki/a/b/c.md", "wiki/**/*.md"))
        self.assertTrue(c.corrisponde("wiki/c.md", "wiki/**/*.md"))

    def test_cartella_senza_glob_vale_come_prefisso(self):
        self.assertTrue(c.corrisponde("tools/3d/a.py", "tools/3d"))
        self.assertTrue(c.corrisponde("tools/3d/a.py", "tools/3d/"))
        self.assertFalse(c.corrisponde("tools/3dx/a.py", "tools/3d"))

    def test_file_esatto(self):
        self.assertTrue(c.corrisponde("PLAN.md", "PLAN.md"))
        self.assertFalse(c.corrisponde("docs/PLAN.md", "PLAN.md"))

    def test_caratteri_speciali_letterali(self):
        self.assertTrue(c.corrisponde("a+b.py", "a+b.py"))
        self.assertFalse(c.corrisponde("aab.py", "a+b.py"))


class TestScelta(unittest.TestCase):
    CONTROLLI = [
        {"nome": "wiki", "comando": "x", "percorsi": ["wiki/**"]},
        {"nome": "video", "comando": "y", "percorsi": ["tools/video/**"]},
        {"nome": "sempre", "comando": "z"},
    ]

    def test_senza_rapido_tutti(self):
        scelti, saltati = c.scegli(self.CONTROLLI, [], rapido=False)
        self.assertEqual([x["nome"] for x in scelti], ["wiki", "video", "sempre"])
        self.assertEqual(saltati, [])

    def test_rapido_filtra_per_percorsi(self):
        scelti, saltati = c.scegli(self.CONTROLLI, ["wiki/a.md"], rapido=True)
        self.assertEqual([x["nome"] for x in scelti], ["wiki", "sempre"])
        self.assertEqual([x["nome"] for x in saltati], ["video"])

    def test_rapido_senza_modifiche_salta_quelli_con_percorsi(self):
        scelti, _ = c.scegli(self.CONTROLLI, [], rapido=True)
        self.assertEqual([x["nome"] for x in scelti], ["sempre"])

    def test_solo_per_nome(self):
        scelti, _ = c.scegli(self.CONTROLLI, [], rapido=False, solo=["video"])
        self.assertEqual([x["nome"] for x in scelti], ["video"])

    def test_solo_nome_sconosciuto(self):
        with self.assertRaises(ValueError):
            c.scegli(self.CONTROLLI, [], rapido=False, solo=["nessuno"])


class TestEsegui(unittest.TestCase):
    def test_esito_ok(self):
        with tempfile.TemporaryDirectory() as radice:
            r = c.esegui({"nome": "a", "comando": "echo ciao"}, Path(radice))
        self.assertTrue(r.ok)
        self.assertIn("ciao", r.uscita)
        self.assertGreaterEqual(r.secondi, 0)

    def test_esito_fallito_con_codice(self):
        with tempfile.TemporaryDirectory() as radice:
            r = c.esegui({"nome": "a", "comando": "echo male >&2; exit 3"}, Path(radice))
        self.assertFalse(r.ok)
        self.assertEqual(r.codice, 3)
        self.assertIn("male", r.uscita)

    def test_lavora_nella_radice(self):
        with tempfile.TemporaryDirectory() as radice:
            r = c.esegui({"nome": "a", "comando": "pwd"}, Path(radice))
            self.assertEqual(Path(r.uscita.strip()).resolve(), Path(radice).resolve())

    def test_tempo_scaduto(self):
        with tempfile.TemporaryDirectory() as radice:
            r = c.esegui({"nome": "a", "comando": "sleep 5", "timeout": 1}, Path(radice))
        self.assertFalse(r.ok)
        self.assertIn("tempo", r.uscita.lower())


class TestRapporto(unittest.TestCase):
    def test_coda_dell_uscita_dei_falliti(self):
        r = c.Esito("a", False, 1, 0.5, "\n".join(f"riga {i}" for i in range(100)))
        testo = c.rapporto([r], [], 0.5, righe_uscita=5)
        self.assertIn("riga 99", testo)
        self.assertNotIn("riga 10\n", testo)
        self.assertIn("FALLITO", testo)

    def test_avviso_mostrato_anche_se_ok(self):
        ok = c.Esito("branch", True, 0, 0.1, "", "L'ultimo fetch risale a 3 giorni fa")
        self.assertIn("avviso", c.rapporto([ok], [], 0.1))
        self.assertIn("3 giorni fa", c.rapporto([ok], [], 0.1))

    def test_riepilogo(self):
        ok = c.Esito("a", True, 0, 1.2, "")
        testo = c.rapporto([ok], [{"nome": "b"}], 1.2)
        self.assertIn("1 ok", testo)
        self.assertIn("1 saltati", testo)
        self.assertIn("0 falliti", testo)


def git(radice, *argomenti):
    subprocess.run(["git", *argomenti], cwd=radice, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin"})


class TestGit(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.radice = Path(self.dir.name) / "repo"
        origine = Path(self.dir.name) / "origine.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origine)], check=True)
        self.radice.mkdir()
        git(self.radice, "init", "-q", "-b", "main")
        git(self.radice, "remote", "add", "origin", str(origine))
        (self.radice / "a.txt").write_text("a")
        git(self.radice, "add", ".")
        git(self.radice, "commit", "-q", "-m", "uno")
        git(self.radice, "push", "-q", "origin", "main")
        git(self.radice, "fetch", "-q")

    def tearDown(self):
        self.dir.cleanup()

    def test_pulito_e_aggiornato(self):
        self.assertTrue(c.controllo_modifiche(self.radice).ok)
        self.assertTrue(c.controllo_branch(self.radice, "origin/main").ok)

    def test_modifiche_non_committate(self):
        (self.radice / "a.txt").write_text("b")
        r = c.controllo_modifiche(self.radice)
        self.assertFalse(r.ok)
        self.assertIn("a.txt", r.uscita)

    def test_file_non_tracciato_conta(self):
        (self.radice / "nuovo.txt").write_text("x")
        self.assertFalse(c.controllo_modifiche(self.radice).ok)

    def test_branch_indietro(self):
        git(self.radice, "switch", "-q", "-c", "lavoro")
        git(self.radice, "switch", "-q", "main")
        (self.radice / "b.txt").write_text("b")
        git(self.radice, "add", ".")
        git(self.radice, "commit", "-q", "-m", "due")
        git(self.radice, "push", "-q", "origin", "main")
        git(self.radice, "fetch", "-q")
        git(self.radice, "switch", "-q", "lavoro")
        r = c.controllo_branch(self.radice, "origin/main")
        self.assertFalse(r.ok)
        self.assertIn("1 commit", r.uscita)

    def test_base_inesistente(self):
        r = c.controllo_branch(self.radice, "origin/non-esiste")
        self.assertFalse(r.ok)

    def test_eta_fetch_recente_senza_avviso(self):
        self.assertLess(c.eta_ultimo_fetch(self.radice), 60)
        self.assertEqual(c.controllo_branch(self.radice, "origin/main").avviso, "")

    def test_avviso_se_il_fetch_e_vecchio(self):
        vecchio = time.time() - 3 * 86400
        fetch_head = self.radice / ".git" / "FETCH_HEAD"
        os.utime(fetch_head, (vecchio, vecchio))
        r = c.controllo_branch(self.radice, "origin/main")
        self.assertTrue(r.ok)
        self.assertIn("3 giorni", r.avviso)

    def test_avviso_se_il_fetch_non_e_mai_stato_fatto(self):
        (self.radice / ".git" / "FETCH_HEAD").unlink()
        self.assertIsNone(c.eta_ultimo_fetch(self.radice))
        self.assertIn("nessun `git fetch`", c.controllo_branch(self.radice, "origin/main").avviso)

    def test_fetch_aggiorna_la_base(self):
        altro = Path(self.dir.name) / "altro"
        subprocess.run(["git", "clone", "-q", str(Path(self.dir.name) / "origine.git"), str(altro)], check=True)
        (altro / "z.txt").write_text("z")
        git(altro, "add", ".")
        git(altro, "commit", "-q", "-m", "remoto")
        git(altro, "push", "-q", "origin", "main")
        git(self.radice, "reset", "-q", "--hard", "HEAD")
        git(self.radice, "switch", "-q", "-c", "lavoro")
        self.assertTrue(c.controllo_branch(self.radice, "origin/main").ok)       # base vecchia: non lo vede
        r = c.controllo_branch(self.radice, "origin/main", fetch=True)
        self.assertFalse(r.ok)
        self.assertIn("1 commit", r.uscita)

    def test_fetch_senza_rete_non_blocca(self):
        git(self.radice, "remote", "set-url", "origin", str(Path(self.dir.name) / "non-esiste.git"))
        r = c.controllo_branch(self.radice, "origin/main", fetch=True)
        self.assertTrue(r.ok)
        self.assertIn("fetch non riuscito", r.avviso)

    def test_file_cambiati_rispetto_alla_base(self):
        git(self.radice, "switch", "-q", "-c", "lavoro")
        (self.radice / "c.txt").write_text("c")
        git(self.radice, "add", ".")
        git(self.radice, "commit", "-q", "-m", "tre")
        (self.radice / "a.txt").write_text("modificato")
        (self.radice / "d.txt").write_text("non tracciato")
        self.assertEqual(c.file_cambiati(self.radice, "origin/main"), ["a.txt", "c.txt", "d.txt"])


if __name__ == "__main__":
    unittest.main()
