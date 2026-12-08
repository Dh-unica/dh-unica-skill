"""Test delle funzioni pure della skill ingresso-fonti (catalogo e conversione dei testi)."""
import csv
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "dh-dati" / "skills" / "ingresso-fonti" / "scripts"


def _carica(nome):
    spec = importlib.util.spec_from_file_location(nome, SCRIPTS / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nome] = modulo
    spec.loader.exec_module(modulo)
    return modulo


catalogo = _carica("catalogo")
testi = _carica("converti_testi")


# --- catalogo: lettura della selezione ---------------------------------------------------------

def scrivi(p, testo):
    p.write_text(testo, encoding="utf-8")
    return p


def test_selezione_tipi_note_ed_esclusioni(tmp_path):
    sel = scrivi(tmp_path / "s.txt", "# commento\n\n@tipo documento\na/*.doc | nota uno\n!a/x.doc\n@tipo video\nv.mp4\n")
    voci = catalogo.leggi_selezione(sel)
    assert voci == [("a/*.doc", "documento", "nota uno", False, 4),
                    ("a/x.doc", "documento", "", True, 5),
                    ("v.mp4", "video", "", False, 7)]


def test_selezione_senza_tipo_o_con_tipo_sconosciuto(tmp_path):
    with pytest.raises(catalogo.ErroreSelezione, match="manca una riga @tipo"):
        catalogo.leggi_selezione(scrivi(tmp_path / "a.txt", "file.doc\n"))
    with pytest.raises(catalogo.ErroreSelezione, match="tipo sconosciuto"):
        catalogo.leggi_selezione(scrivi(tmp_path / "b.txt", "@tipo cose\n"))
    voci = catalogo.leggi_selezione(scrivi(tmp_path / "c.txt", "@tipo cose\nf\n"), catalogo.TIPI | {"cose"})
    assert voci[0][1] == "cose"


def test_espandi_glob_ed_esclusione(tmp_path):
    for n in ("a.doc", "b.doc", "c.txt"):
        (tmp_path / n).write_text(n)
    voci = [("*.doc", "documento", "n", False, 1), ("b.doc", "documento", "", True, 2),
            ("manca.x", "documento", "", False, 3)]
    avvisi = []
    scelti = catalogo.espandi(tmp_path, voci, avviso=avvisi.append)
    assert scelti == {"a.doc": ("documento", ["n"])}
    assert len(avvisi) == 1 and "manca.x" in avvisi[0]


# --- catalogo: doppioni, impronte, controlla ---------------------------------------------------

def riga(percorso, sha):
    return {"percorso": percorso, "sha256": sha, "note": []}


def test_doppioni_tiene_la_prima_e_la_annota():
    tenute, scartati, gruppi = catalogo.segna_doppioni([riga("z.doc", "1"), riga("a.doc", "1"), riga("m.doc", "2")])
    assert [r["percorso"] for r in tenute] == ["m.doc", "z.doc"]
    assert scartati == ["a.doc"] and gruppi == 1
    assert "a.doc" in tenute[1]["note"]


def test_doppioni_con_tieni_doppioni():
    tenute, scartati, _ = catalogo.segna_doppioni([riga("a", "1"), riga("b", "1")], tieni_doppioni=True)
    assert scartati == [] and len(tenute) == 2 and "doppione" in tenute[0]["note"]


def test_catalogo_idempotente_e_controlla(tmp_path):
    ori = tmp_path / "ori"
    ori.mkdir()
    (ori / "a.txt").write_text("uno")
    sel = scrivi(tmp_path / "s.txt", "@tipo documento\na.txt\n")
    out = tmp_path / "c.csv"
    argv = ["--origine", str(ori), "--selezione", str(sel), "--csv", str(out)]
    assert catalogo.main(argv) == 0
    primo = out.read_text()
    assert catalogo.main(argv) == 0
    assert out.read_text() == primo
    assert catalogo.main(argv[:4] + ["--csv", str(out), "--controlla"]) == 0
    (ori / "a.txt").write_text("due")
    assert catalogo.controlla(ori, out) == ["CAMBIATO a.txt (impronta diversa)"]
    (ori / "a.txt").unlink()
    assert catalogo.controlla(ori, out) == ["MANCA    a.txt"]
    righe = list(csv.DictReader(primo.splitlines()))
    assert righe[0]["tipo"] == "documento"


def test_controlla_senza_selezione(tmp_path):
    ori = tmp_path / "ori"
    ori.mkdir()
    (ori / "a.txt").write_text("uno")
    sel = scrivi(tmp_path / "s.txt", "@tipo documento\na.txt\n")
    out = tmp_path / "c.csv"
    assert catalogo.main(["--origine", str(ori), "--selezione", str(sel), "--csv", str(out)]) == 0
    assert catalogo.main(["--origine", str(ori), "--csv", str(out), "--controlla"]) == 0
    (ori / "a.txt").write_text("due")
    assert catalogo.main(["--origine", str(ori), "--csv", str(out), "--controlla"]) == 1


def test_senza_controlla_la_selezione_resta_obbligatoria(tmp_path):
    with pytest.raises(SystemExit):
        catalogo.main(["--origine", str(tmp_path), "--csv", str(tmp_path / "c.csv")])


# --- converti_testi: manifesto -----------------------------------------------------------------

INTESTAZIONE_CSV = "id,file,titolo,data,segnatura,lingua,forma,istituto,capitolo,note\n"


def manifesto(tmp_path, righe, intestazione=INTESTAZIONE_CSV):
    return scrivi(tmp_path / "m.csv", intestazione + righe)


def test_manifesto_letto(tmp_path):
    m = manifesto(tmp_path, 'd1,a.doc,"Titolo, con virgola",1779,"ASCA, vol. 1",it,trascrizione,ASCA,,\n')
    righe = testi.leggi_manifesto(m)
    assert righe[0]["titolo"] == "Titolo, con virgola" and righe[0]["capitolo"] == ""


def test_manifesto_errori(tmp_path):
    with pytest.raises(testi.ErroreManifesto, match="mancano le colonne istituto"):
        testi.leggi_manifesto(manifesto(tmp_path, "", "id,file,titolo,data,segnatura,lingua,forma,capitolo,note\n"))
    with pytest.raises(testi.ErroreManifesto, match="id doppio"):
        testi.leggi_manifesto(manifesto(tmp_path, "d,a,T,,,,,non indicato,,\nd,b,T,,,,,non indicato,,\n"))
    with pytest.raises(testi.ErroreManifesto, match="istituto"):
        testi.leggi_manifesto(manifesto(tmp_path, "d,a,T,,,,,,,\n"))


def test_config_default_e_json_non_valido(tmp_path):
    assert testi.leggi_config(tmp_path / "manca.json")["verifica"] == "non verificato"
    scrivi(tmp_path / "c.json", '{"verifica": "x"}')
    assert testi.leggi_config(tmp_path / "c.json")["verifica"] == "x"
    scrivi(tmp_path / "rotto.json", "{")
    with pytest.raises(testi.ErroreManifesto):
        testi.leggi_config(tmp_path / "rotto.json")


# --- converti_testi: testo e intestazione ------------------------------------------------------

def test_normalizza_non_corregge():
    assert testi.normalizza("﻿  Prima riga \r\n\r\n\r\n  seconda  \n") == "Prima riga\n\nseconda"
    assert testi.normalizza("un refuso: teh") == "un refuso: teh"


def test_righe_pdf_con_pagine_e_trattino_debole():
    righe = testi.righe_pdf("  uno­\n\ndue\n\f tre\n\f")
    assert righe == ["<!-- p. 1 -->", "uno-", "", "due", "<!-- p. 2 -->", "tre"]
    assert testi.conta_parole(righe) == 3


def test_scalare():
    assert testi.scalare("1779-07-10") == "1779-07-10"
    assert testi.scalare("ASCA, vol. 1") == '"ASCA, vol. 1"'
    assert testi.scalare("«x»") == '"«x»"'


def config():
    return testi.leggi_config(None)


def test_intestazione_default_omette_vuoti_e_usa_default_di_progetto():
    riga = {"id": "d1", "titolo": "T", "data": "1779", "segnatura": "S, 1", "lingua": "it",
            "forma": "regesto", "istituto": "non indicato", "capitolo": "", "note": ""}
    calc = {"fonte_file": "a.doc", "fonte_sha256": "ab" * 32, "parole": 12, "conversione": "soffice"}
    h = testi.costruisci_intestazione(riga, calc, config())
    assert h.startswith("---\nid: d1\ntitolo: T\ndata: 1779\n")
    assert "capitolo" not in h and "note:" not in h
    assert 'segnatura: "S, 1"' in h and "parole: 12" in h
    assert "verifica: non verificato" in h and "prodotto_da: " in h
    assert h.endswith("---\n")


def test_intestazione_campi_configurati_e_valori_di_riga():
    c = dict(config(), campi=["id", "data_incerta", "trascrizione", "verifica"])
    h = testi.costruisci_intestazione({"id": "d", "data_incerta": "true", "trascrizione": "mancante",
                                      "verifica": "persona: A B, 2026-01-01"}, {}, c)
    assert h == '---\nid: d\ndata_incerta: true\ntrascrizione: mancante\nverifica: "persona: A B, 2026-01-01"\n---\n'


def test_intestazione_letta_di_nuovo():
    riga = {"id": "d1", "titolo": "T, x", "istituto": "non indicato"}
    h = testi.costruisci_intestazione(riga, {"fonte_file": "a", "fonte_sha256": "00", "parole": 3, "conversione": "c"}, config())
    assert testi.leggi_intestazione(h + "\ncorpo\n")["titolo"] == "T, x"
    assert testi.leggi_intestazione("niente") == {}


def test_senza_data_conversione():
    assert testi.senza_data_conversione("a\nconversione: x 2026\nb") == "a\nconversione: -\nb"


# --- converti_testi: regole di --verifica ------------------------------------------------------

def prepara(tmp_path, scrivi_md=True, sha=None):
    ori, usc = tmp_path / "ori", tmp_path / "usc"
    ori.mkdir()
    usc.mkdir()
    (ori / "a.txt").write_text("testo")
    riga = {"id": "d1", "file": "a.txt", "titolo": "T", "istituto": "non indicato"}
    if scrivi_md:
        calc = {"fonte_file": "a.txt", "fonte_sha256": sha or testi.sha256(ori / "a.txt"), "parole": 1, "conversione": "c"}
        (usc / "d1.md").write_text(testi.costruisci_intestazione(riga, calc, config()) + "\ntesto\n", encoding="utf-8")
    return riga, ori, usc


def test_verifica_ok(tmp_path):
    riga, ori, usc = prepara(tmp_path)
    assert testi.problemi_riga(riga, ori, usc, config()) == []


def test_verifica_file_prodotto_mancante(tmp_path):
    riga, ori, usc = prepara(tmp_path, scrivi_md=False)
    assert "file Markdown mancante" in testi.problemi_riga(riga, ori, usc, config())[0]


def test_verifica_origine_mancante_o_cambiata(tmp_path):
    riga, ori, usc = prepara(tmp_path)
    (ori / "a.txt").write_text("altro testo")
    assert "origine cambiata" in testi.problemi_riga(riga, ori, usc, config())[0]
    (ori / "a.txt").unlink()
    assert "file d'origine mancante" in testi.problemi_riga(riga, ori, usc, config())[0]


def test_verifica_intestazione_incompleta(tmp_path):
    riga, ori, usc = prepara(tmp_path)
    md = (usc / "d1.md").read_text().replace("verifica: non verificato\n", "")
    (usc / "d1.md").write_text(md)
    assert any("senza «verifica»" in p for p in testi.problemi_riga(riga, ori, usc, config()))


# --- converti_testi: da riga di comando, su file .txt -------------------------------------------

def test_main_converte_verifica_ed_e_idempotente(tmp_path, capsys):
    (tmp_path / "ori").mkdir()
    (tmp_path / "ori" / "a.txt").write_text("﻿Prima  \n\n\nseconda\n", encoding="utf-8")
    manifesto(tmp_path, "d1,a.txt,Titolo,1800,Seg 1,it,trascrizione,non indicato,,\n")
    scrivi(tmp_path / "ingresso-fonti.json", '{"manifesto": "m.csv", "origine": "ori", "uscita": "usc"}')
    base = ["--radice", str(tmp_path)]
    assert testi.main(base) == 0
    md = (tmp_path / "usc" / "d1.md").read_text(encoding="utf-8")
    assert md.endswith("\nPrima\n\nseconda\n") and "parole: 2" in md and "verifica: non verificato" in md
    capsys.readouterr()
    assert testi.main(base) == 0
    assert "invariato" in capsys.readouterr().out
    assert testi.main(base + ["--verifica"]) == 0
    assert testi.main(base + ["--solo", "nessuno"]) == 2
    assert testi.main(base + ["--elenco"]) == 0
