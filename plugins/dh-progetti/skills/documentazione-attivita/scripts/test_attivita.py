"""Test delle parti pure di `piano` e `stato` (nessuna chiamata a gh).

Si lanciano da questa cartella con: python3 -m unittest discover -s . oppure con pytest.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import github  # noqa: E402
import piano as a  # noqa: E402
import stato_progetto as s  # noqa: E402

# PLAN.md volutamente sbagliato: ogni compito porta un errore diverso.
PIANO_SBAGLIATO = """# Prova

## Area uno {#uno}
tech: scheda di prova
files: [x/**]
- [ ] Chiusa ma aperta nel piano (#1) {#i1}
- [x] Aperta ma data per chiusa (#2) {#i2}
- [ ] In corso nel progetto (#3) {#i3}
- [~] In corso senza by (#4) {#i4}
- [~] In corso con by (#5) {#i5}
  by: agente
- [!] Bloccata, aperta (#6) {#i6}
  tech: aspetta #5
- [ ] Id sbagliato (#7) {#i9}
- [ ] Prima copia (#8) {#i8}

## Area due {#due}
- [ ] Seconda copia (#8) {#i8}
- [ ] Senza numero {#iXX}
- [ ] Issue inesistente (#99) {#i99}
- [x] Giusta (#10) {#i10}
  by: agente
- [ ] Ancora aperta, nessun avanzamento (#11) {#i11}

## decisions
- 2026-12-04 · una decisione (#78)
"""

ISSUE = {
    1: {"stato": "CLOSED", "progetto": "Done"},
    2: {"stato": "OPEN", "progetto": "Todo"},
    3: {"stato": "OPEN", "progetto": "In Progress"},
    4: {"stato": "OPEN", "progetto": "In Progress"},
    5: {"stato": "OPEN", "progetto": "In Progress"},
    6: {"stato": "OPEN", "progetto": "Todo"},
    7: {"stato": "OPEN", "progetto": "Todo"},
    8: {"stato": "OPEN", "progetto": "Todo"},
    10: {"stato": "CLOSED", "progetto": "Done"},
    11: {"stato": "OPEN", "progetto": None},
    12: {"stato": "OPEN", "progetto": "Todo"},
}


class LeggiPiano(unittest.TestCase):
    def test_legge_solo_i_compiti(self):
        compiti = a.leggi_piano(PIANO_SBAGLIATO)
        self.assertEqual(len(compiti), 13)
        # la riga di decisions con (#78) non è un compito
        self.assertNotIn(78, [c.numero for c in compiti])

    def test_campi_del_compito(self):
        c = {x.numero: x for x in a.leggi_piano(PIANO_SBAGLIATO)}
        self.assertEqual((c[5].segno, c[5].id, c[5].scheda, c[5].ha_by), ("~", "i5", "uno", True))
        self.assertFalse(c[4].ha_by)
        self.assertEqual(c[7].id, "i9")
        self.assertEqual(c[7].scheda, "uno")

    def test_compito_senza_numero(self):
        senza = [c for c in a.leggi_piano(PIANO_SBAGLIATO) if c.numero is None]
        self.assertEqual(len(senza), 1)
        self.assertEqual(senza[0].id, "iXX")

    def test_by_non_passa_al_compito_dopo(self):
        c = {x.numero: x for x in a.leggi_piano(PIANO_SBAGLIATO)}
        self.assertFalse(c[6].ha_by)
        self.assertFalse(c[7].ha_by)


class SegnoAtteso(unittest.TestCase):
    def test_tabella(self):
        self.assertEqual(a.segno_atteso(" ", "CLOSED", "Done"), "x")
        self.assertEqual(a.segno_atteso("~", "OPEN", "In Progress"), "~")
        self.assertEqual(a.segno_atteso("x", "OPEN", "In Progress"), "~")
        self.assertEqual(a.segno_atteso("x", "OPEN", "Todo"), " ")
        self.assertEqual(a.segno_atteso("~", "OPEN", None), " ")
        self.assertEqual(a.segno_atteso("!", "OPEN", "Todo"), "!")
        self.assertEqual(a.segno_atteso("!", "OPEN", "In Progress"), "!")
        self.assertEqual(a.segno_atteso("!", "CLOSED", "Done"), "x")


class Confronta(unittest.TestCase):
    def setUp(self):
        self.diff = a.confronta(a.leggi_piano(PIANO_SBAGLIATO), ISSUE)

    def test_tutte_le_differenze(self):
        attese = [
            ("by", 4),
            ("doppione", 8),
            ("id", 7),
            ("id", None),
            ("mancante", 12),
            ("sconosciuta", 99),
            ("stato", 1),
            ("stato", 2),
            ("stato", 3),
        ]
        self.assertEqual(sorted((d.tipo, d.numero or 0) for d in self.diff),
                         sorted((t, n or 0) for t, n in attese))

    def test_stati_con_segno_atteso(self):
        atteso = {d.numero: d.segno_atteso for d in self.diff if d.tipo == "stato"}
        self.assertEqual(atteso, {1: "x", 2: " ", 3: "~"})

    def test_niente_su_piano_giusto(self):
        piano = """## A {#a}
- [x] Uno (#1) {#i1}
  by: agente
- [~] Due (#3) {#i3}
  by: agente
- [!] Tre (#6) {#i6}
- [ ] Quattro (#7) {#i7}
"""
        issue = {n: ISSUE[n] for n in (1, 3, 6, 7)}
        self.assertEqual(a.confronta(a.leggi_piano(piano), issue), [])

    def test_i_messaggi_citano_numero_e_riga(self):
        d = next(x for x in self.diff if x.tipo == "stato" and x.numero == 1)
        self.assertIn("#1", d.messaggio)
        self.assertGreater(d.riga, 0)


class Correggi(unittest.TestCase):
    def test_cambia_solo_i_segni(self):
        diff = a.confronta(a.leggi_piano(PIANO_SBAGLIATO), ISSUE)
        nuovo = a.correggi_piano(PIANO_SBAGLIATO, diff)
        vecchie, nuove = PIANO_SBAGLIATO.splitlines(), nuovo.splitlines()
        self.assertEqual(len(vecchie), len(nuove))
        cambiate = [(v, n) for v, n in zip(vecchie, nuove) if v != n]
        self.assertEqual(len(cambiate), 3)
        for v, n in cambiate:
            self.assertEqual(v[:3] + v[4:], n[:3] + n[4:])
        self.assertIn("- [x] Chiusa ma aperta nel piano (#1) {#i1}", nuovo)
        self.assertIn("- [ ] Aperta ma data per chiusa (#2) {#i2}", nuovo)
        self.assertIn("- [~] In corso nel progetto (#3) {#i3}", nuovo)

    def test_idempotente(self):
        diff = a.confronta(a.leggi_piano(PIANO_SBAGLIATO), ISSUE)
        una = a.correggi_piano(PIANO_SBAGLIATO, diff)
        due = a.correggi_piano(una, a.confronta(a.leggi_piano(una), ISSUE))
        self.assertEqual(una, due)
        residui = {d.tipo for d in a.confronta(a.leggi_piano(una), ISSUE)}
        self.assertNotIn("stato", residui)

    def test_non_aggiunge_le_issue_mancanti(self):
        diff = a.confronta(a.leggi_piano(PIANO_SBAGLIATO), ISSUE)
        self.assertNotIn("#12", a.correggi_piano(PIANO_SBAGLIATO, diff))

    def test_mantiene_la_fine_riga_finale(self):
        self.assertTrue(a.correggi_piano(PIANO_SBAGLIATO, []).endswith("\n"))


def nodo_issue(numero, stato, *voci):
    """Un nodo di `repository.issues` come lo restituisce la query di `piano`."""
    return {"number": numero, "state": stato, "projectItems": {"nodes": [
        {"project": {"number": progetto}, "fieldValueByName": {"name": valore} if valore else None}
        for progetto, valore in voci
    ]}}


class Risposte(unittest.TestCase):
    """Le risposte di GitHub lette senza chiamare gh (#201)."""

    def test_stati_da_nodi(self):
        nodi = [
            nodo_issue(1, "CLOSED"),                              # fuori dal progetto
            nodo_issue(2, "OPEN", (4, "In Progress")),
            nodo_issue(3, "OPEN", (9, "Done"), (4, "Todo")),      # anche in un altro progetto
            nodo_issue(5, "OPEN", (4, None)),                     # nel progetto senza Status
        ]
        self.assertEqual(a.stati_da_nodi(nodi, "Dh-unica", 4), {
            1: {"stato": "CLOSED", "progetto": None},
            2: {"stato": "OPEN", "progetto": "In Progress"},
            3: {"stato": "OPEN", "progetto": "Todo"},
            5: {"stato": "OPEN", "progetto": None},
        })

    def test_nodi_da_righe_jsonl(self):
        righe = '{"number": 1, "state": "OPEN", "projectItems": {"nodes": []}}\n\n' \
                '{"number": 2, "state": "CLOSED", "projectItems": {"nodes": []}}\n'
        self.assertEqual([n["number"] for n in a.nodi_da_righe(righe)], [1, 2])

    def test_voce_nel_progetto(self):
        risposta = {"data": {"repository": {"issue": {"id": "I_1", "projectItems": {"nodes": [
            nodo_voce("PVTI_altro", 9, "Dh-unica", "Done", "x"),
            nodo_voce("PVTI_altro_owner", 4, "Altri", "Done", "x"),
            nodo_voce("PVTI_giusto", 4, "Dh-unica", "In Progress", "1 Fonti"),
        ]}}}}}
        self.assertEqual(s.voce_da_risposta(risposta, "dh-unica", 4),
                         {"issue": "I_1", "voce": "PVTI_giusto", "stato": "In Progress", "fase": "1 Fonti"})

    def test_voce_fuori_dal_progetto(self):
        risposta = {"data": {"repository": {"issue": {"id": "I_2", "projectItems": {"nodes": []}}}}}
        self.assertEqual(s.voce_da_risposta(risposta, "Dh-unica", 4),
                         {"issue": "I_2", "voce": None, "stato": None, "fase": None})

    def test_voce_senza_valori(self):
        risposta = {"data": {"repository": {"issue": {"id": "I_3", "projectItems": {"nodes": [
            {"id": "V", "project": {"number": 4}, "stato": None, "fase": None}]}}}}}
        self.assertEqual(s.voce_da_risposta(risposta, "Dh-unica", 4)["stato"], None)

    def test_issue_inesistente(self):
        risposta = {"data": {"repository": {"issue": None}}}
        with self.assertRaises(SystemExit):
            s.voce_da_risposta(risposta, "Dh-unica", 4)


def nodo_voce(id_, progetto, owner, stato, fase):
    return {"id": id_, "project": {"number": progetto, "owner": {"login": owner}},
            "stato": {"name": stato}, "fase": {"name": fase}}


CAMPI = {"progetto": "PVT_1", "campi": {
    "Status": {"id": "F_s", "opzioni": {"Todo": "o1", "In Progress": "o2", "Done": "o3"}},
    "Fase": {"id": "F_f", "opzioni": {"0 Avvio": "f0"}},
}}


class Campi(unittest.TestCase):
    def test_campi_da_field_list(self):
        field_list = {"fields": [
            {"id": "F_s", "name": "Status", "options": [{"id": "o1", "name": "Todo"}, {"id": "o2", "name": "In Progress"},
                                                         {"id": "o3", "name": "Done"}]},
            {"id": "F_f", "name": "Fase", "options": [{"id": "f0", "name": "0 Avvio"}]},
            {"id": "F_t", "name": "Title"},
        ]}
        self.assertEqual(s.campi_da_field_list("PVT_1", field_list), CAMPI)

    def test_opzione(self):
        self.assertEqual(s.opzione(CAMPI, "Status", "Done"), ("F_s", "o3"))
        self.assertIsNone(s.opzione(CAMPI, "Status", "Bloccato"))
        self.assertIsNone(s.opzione(CAMPI, "Priorità", "Alta"))

    def test_cache_usata_e_rinfrescata(self):
        import tempfile
        from pathlib import Path
        chiamate = []

        def leggi():
            chiamate.append(1)
            return CAMPI

        with tempfile.TemporaryDirectory() as cartella:
            percorso = Path(cartella) / "sotto" / "progetto.json"
            self.assertEqual(s.campi_in_cache(percorso, leggi), CAMPI)
            self.assertEqual(s.campi_in_cache(percorso, leggi), CAMPI)
            self.assertEqual(len(chiamate), 1, "la seconda volta legge la cache")
            s.campi_in_cache(percorso, leggi, rinfresca=True)
            self.assertEqual(len(chiamate), 2)


class Limite(unittest.TestCase):
    def test_spiega_il_limite(self):
        messaggio = github.spiega_errore("GraphQL: API rate limit exceeded for user ID 1.")
        self.assertIn("limite", messaggio)
        self.assertIn("riprova", messaggio)

    def test_altri_errori_invariati(self):
        self.assertEqual(github.spiega_errore("not found"), "not found")



CFG = {
    "progetto": {"owner": "Dh-unica", "numero": 4},
    "campi": {"stato": "Status", "fase": "Fase"},
    "stati": {"todo": "Todo", "in-corso": "In Progress", "fatto": "Done"},
    "fasi": {"0": "0 Avvio", "1": "1 Fonti"},
}


class PianificaCambi(unittest.TestCase):
    def voce(self, stato, fase=None):
        return {"issue": "I", "voce": "V", "stato": stato, "fase": fase}

    def test_nessun_cambio_se_gia_nello_stato(self):
        self.assertEqual(s.pianifica_cambi(CFG, self.voce("In Progress"), "in-corso"), [])

    def test_cambio_di_stato(self):
        self.assertEqual(s.pianifica_cambi(CFG, self.voce("Todo"), "in-corso"),
                         [{"campo": "Status", "precedente": "Todo", "nuovo": "In Progress"}])

    def test_fase_solo_se_diversa(self):
        cambi = s.pianifica_cambi(CFG, self.voce("Todo", "1 Fonti"), "in-corso", "1")
        self.assertEqual([c["campo"] for c in cambi], ["Status"])
        cambi = s.pianifica_cambi(CFG, self.voce("Todo", "0 Avvio"), "todo", "1")
        self.assertEqual(cambi, [{"campo": "Fase", "precedente": "0 Avvio", "nuovo": "1 Fonti"}])

    def test_issue_fuori_dal_progetto_ha_valori_vuoti(self):
        cambi = s.pianifica_cambi(CFG, self.voce(None), "todo", "0")
        self.assertEqual([(c["precedente"], c["nuovo"]) for c in cambi], [(None, "Todo"), (None, "0 Avvio")])

    def test_fase_inesistente(self):
        with self.assertRaises(SystemExit):
            s.pianifica_cambi(CFG, self.voce("Todo"), "todo", "9")

    def test_descrizione(self):
        cambi = [{"campo": "Status", "precedente": None, "nuovo": "Todo"}]
        self.assertEqual(s.descrivi_cambi(7, cambi, True),
                         ["#7: da aggiungere al progetto", "#7: Status: (vuoto) -> Todo"])


class Registro(unittest.TestCase):
    def cambio(self, id_, issue=1):
        return {"tipo": "cambio", "id": id_, "issue": issue, "elemento": "V", "aggiunta": False,
                "cambi": [{"campo": "Status", "precedente": "Todo", "nuovo": "Done"},
                          {"campo": "Fase", "precedente": None, "nuovo": "1 Fonti"}]}

    def test_ultimo_attivo(self):
        righe = [self.cambio("a"), self.cambio("b")]
        self.assertEqual(s.ultimo_attivo(righe)["id"], "b")
        righe.append({"tipo": "annulla", "di": "b"})
        self.assertEqual(s.ultimo_attivo(righe)["id"], "a")
        righe.append({"tipo": "annulla", "di": "a"})
        self.assertIsNone(s.ultimo_attivo(righe))

    def test_registro_vuoto(self):
        self.assertIsNone(s.ultimo_attivo([]))

    def test_cambi_inversi_in_ordine_inverso(self):
        inversi = s.cambi_inversi(self.cambio("a"))
        self.assertEqual([c["campo"] for c in inversi], ["Fase", "Status"])
        self.assertEqual((inversi[0]["precedente"], inversi[0]["nuovo"]), ("1 Fonti", None))
        self.assertEqual((inversi[1]["precedente"], inversi[1]["nuovo"]), ("Done", "Todo"))

    def test_scrittura_e_lettura(self):
        import tempfile
        with tempfile.TemporaryDirectory() as cartella:
            percorso = Path(cartella) / "sotto" / "registro.jsonl"
            self.assertEqual(s.leggi_registro(percorso), [])
            voce = s.voce_registro("o/r", 5, "V", [{"campo": "Status", "precedente": "Todo", "nuovo": "Done"}], False)
            s.scrivi_riga(percorso, voce)
            s.scrivi_riga(percorso, {"tipo": "annulla", "di": voce["id"]})
            righe = s.leggi_registro(percorso)
            self.assertEqual(len(righe), 2)
            self.assertIsNone(s.ultimo_attivo(righe))

    def test_percorsi_fuori_dal_repository(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": "/dati/plugin"}):
            self.assertEqual(s.percorso_registro(CFG), Path("/dati/plugin/registro-Dh-unica-4.jsonl"))
            self.assertEqual(s.percorso_cache(CFG), Path("/dati/plugin/campi-Dh-unica-4.json"))


class ConGhSimulato(unittest.TestCase):
    """leggi_voce e imposta_campo con le risposte di gh simulate."""

    def test_leggi_voce_chiama_una_volta_e_passa_i_nomi_dei_campi(self):
        from unittest import mock
        risposta = {"data": {"repository": {"issue": {"id": "I", "projectItems": {"nodes": [
            nodo_voce("V", 4, "Dh-unica", "Todo", "0 Avvio")]}}}}}
        with mock.patch.object(github, "graphql", return_value=risposta) as g:
            voce = s.leggi_voce(CFG, "Dh-unica/repo", 12)
        self.assertEqual(g.call_count, 1)
        self.assertEqual(g.call_args.kwargs["campoStato"], "Status")
        self.assertEqual(g.call_args.kwargs["numero"], 12)
        self.assertEqual(voce["stato"], "Todo")

    def test_imposta_campo_con_valore_usa_la_mutation_di_scrittura(self):
        from unittest import mock
        with mock.patch.object(github, "graphql") as g:
            s.imposta_campo(CFG, CAMPI, "V", "Status", "Done")
        self.assertIn("updateProjectV2ItemFieldValue", g.call_args.args[0])
        self.assertEqual(g.call_args.kwargs["opzione"], "o3")

    def test_imposta_campo_none_svuota_il_campo(self):
        from unittest import mock
        with mock.patch.object(github, "graphql") as g:
            s.imposta_campo(CFG, CAMPI, "V", "Fase", None)
        self.assertIn("clearProjectV2ItemFieldValue", g.call_args.args[0])
        self.assertEqual(g.call_args.kwargs["campo"], "F_f")


if __name__ == "__main__":
    unittest.main()
