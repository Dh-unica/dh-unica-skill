"""Test delle parti pure della skill abbinamento-immagini (dh-dati) e del modulo condiviso delle impronte."""
import importlib
import json
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugins/dh-dati"
SCRIPTS = PLUGIN / "skills/abbinamento-immagini/scripts"
sys.path.insert(0, str(SCRIPTS))
regole = importlib.import_module("abbinamento_regole")
firme = importlib.import_module("abbinamento_firme")
misura_mod = importlib.import_module("abbinamento_misura")
pagina = importlib.import_module("abbinamento_pagina")
config = importlib.import_module("abbinamento_config")

REGISTRO = [
    {"id": "1847-scarcerati", "titolo": "Elenco dei graziati", "segnatura": "R.S.S. II, vol. 787",
     "parole": [["scarcerati"], ["graziati", "villasor"]]},
    {"id": "1851-genio-civile", "titolo": "Genio civile", "segnatura": "ASCA, Prefettura, vol. 385",
     "parole": [["genio", "civile"]]},
]
CARTELLE = ["archivio/fascicoli"]


def foto(rel, t=None):
    cartella, _, nome = rel.rpartition("/")
    return {"rel": rel, "cartella": cartella, "nome": nome, "t": t}


# ---------------------------------------------------------------- nomi

def test_normalizza_toglie_accenti_e_punteggiatura():
    assert regole.normalizza("Città, N°350 — Più!") == "citta n 350 piu"


def test_slug_e_troncato():
    assert regole.slug("Causa dei fratelli Piras Sarais", 12) == "causa-dei-fr"


@pytest.mark.parametrize("nome,atteso", [("DSCN0863.JPG", 863), ("001.JPG", 1), ("Mummie.jpg", None),
                                         ("foto 12 bis.jpg", 12), ("a1b2.png", 2)])
def test_numero_nel_nome(nome, atteso):
    assert regole.numero_nel_nome(nome) == atteso


# ---------------------------------------------------------------- documento da cartella e registro

def test_documento_da_cartella_usa_il_figlio_come_fascicolo():
    d = regole.documento_da_cartella("archivio/fascicoli/Causa Rossi/280.JPG", CARTELLE)
    assert d["titolo"] == "Causa Rossi"
    assert d["id"].startswith("fascicolo-causa-rossi-")


def test_id_del_fascicolo_e_stabile_e_distingue_nomi_simili():
    a = regole.documento_da_cartella("archivio/fascicoli/Causa Rossi/1.JPG", CARTELLE)
    b = regole.documento_da_cartella("archivio/fascicoli/Causa Rossi/2.JPG", CARTELLE)
    c = regole.documento_da_cartella("archivio/fascicoli/Causa Rossi!/1.JPG", CARTELLE)
    assert a["id"] == b["id"] != c["id"]


def test_file_sciolto_nella_cartella_base_non_e_un_fascicolo():
    assert regole.documento_da_cartella("archivio/fascicoli/280.JPG", CARTELLE) is None
    assert regole.documento_da_cartella("altrove/Causa/280.JPG", CARTELLE) is None


def test_registro_trova_parole_intere():
    d, punti, motivo = regole.regola_registro("foto/Scarcerati a Villasor/001.JPG", REGISTRO)
    assert d["id"] == "1847-scarcerati" and punti == 0.95 and "scarcerati" in motivo
    assert regole.regola_registro("foto/scarcerato/001.JPG", REGISTRO) is None  # parola non intera


def test_registro_richiede_tutte_le_parole_del_gruppo():
    assert regole.regola_registro("foto/genio/001.JPG", REGISTRO) is None
    assert regole.regola_registro("foto/Genio Civile 1851/001.JPG", REGISTRO)[0]["id"] == "1851-genio-civile"


def test_registro_vince_il_gruppo_con_piu_parole():
    reg = [{"id": "a", "parole": [["villasor"]]}, {"id": "b", "parole": [["villasor", "carceri"]]}]
    assert regole.regola_registro("x/Villasor carceri/1.jpg", reg)[0]["id"] == "b"


# ---------------------------------------------------------------- gruppi

def test_gruppi_si_dividono_per_pausa_e_per_cartella():
    fs = [foto("a/1.jpg", 0), foto("a/2.jpg", 10), foto("a/3.jpg", 500), foto("b/1.jpg", 505), foto("c/1.jpg", None)]
    g = regole.gruppi_per_pausa(fs, 90)
    assert g["a/1.jpg"] == g["a/2.jpg"] != g["a/3.jpg"]
    assert g["b/1.jpg"] not in (g["a/3.jpg"],)
    assert g["c/1.jpg"] not in (g["b/1.jpg"],)


def test_gruppi_sono_deterministici():
    fs = [foto("a/2.jpg", 10), foto("a/1.jpg", 0)]
    assert regole.gruppi_per_pausa(fs, 90) == regole.gruppi_per_pausa(list(reversed(fs)), 90)


# ---------------------------------------------------------------- sequenza

NOTI = [(100.0, "A"), (110.0, "A"), (300.0, "B")]


def test_sequenza_tra_due_foto_dello_stesso_documento():
    doc, punti, _ = regole.regola_sequenza(105.0, NOTI, 90)
    assert (doc, punti) == ("A", 0.85)


def test_sequenza_con_un_solo_vicino():
    doc, punti, _ = regole.regola_sequenza(115.0, NOTI, 90)
    assert (doc, punti) == ("A", 0.65)


def test_sequenza_al_confine_sceglie_il_piu_vicino_con_punteggio_basso():
    doc, punti, motivo = regole.regola_sequenza(200.0, [(150.0, "A"), (250.0, "B")], 90)
    assert punti == 0.45 and "confine" in motivo and doc == "A"  # a pari distanza resta la precedente


def test_sequenza_oltre_la_pausa_non_propone():
    assert regole.regola_sequenza(1000.0, NOTI, 90) is None


def test_sequenza_senza_ora_o_senza_noti():
    assert regole.regola_sequenza(None, NOTI, 90) is None
    assert regole.regola_sequenza(5.0, [], 90) is None


# ---------------------------------------------------------------- doppione

def test_doppione_prende_il_primo_sopra_soglia_con_documento():
    simili = [("x/a.jpg", 0.99), ("x/b.jpg", 0.97), ("x/c.jpg", 0.5)]
    doc, punti, motivo = regole.regola_doppione(simili, {"x/b.jpg": "B"}, 0.95)
    assert doc == "B" and punti == 0.97 and "b.jpg" in motivo


def test_doppione_sotto_soglia_non_propone():
    assert regole.regola_doppione([("x/a.jpg", 0.9)], {"x/a.jpg": "A"}, 0.95) is None


def test_doppione_il_punteggio_non_supera_097():
    assert regole.regola_doppione([("x/a.jpg", 1.0)], {"x/a.jpg": "A"}, 0.95)[1] == 0.97


# ---------------------------------------------------------------- famiglie di copie

def test_famiglie_raggruppano_le_copie_anche_per_catena():
    simili = {"c.jpg": [("b.jpg", 0.99)], "b.jpg": [("a.jpg", 0.97), ("c.jpg", 0.99)], "a.jpg": [("b.jpg", 0.97)],
              "z.jpg": [("a.jpg", 0.5)]}
    f = regole.famiglie_doppioni(simili, 0.95)
    assert f == {"a.jpg": "a.jpg", "b.jpg": "a.jpg", "c.jpg": "a.jpg"}  # z.jpg è sola: non compare


def test_famiglie_senza_copie_e_sotto_soglia():
    assert regole.famiglie_doppioni({"a.jpg": [("b.jpg", 0.9)]}, 0.95) == {}
    assert regole.famiglie_doppioni({}, 0.95) == {}


# ---------------------------------------------------------------- combina

def test_combina_sceglie_il_punteggio_piu_alto():
    p = regole.combina([("A", 0.65, "sequenza", "m1"), ("B", 0.9, "cartella", "m2")])
    assert p["documento"] == "B" and "in disaccordo" in p["motivo"]


def test_combina_regole_concordi_alzano_il_punteggio():
    p = regole.combina([("A", 0.65, "sequenza", "m1"), ("A", 0.9, "cartella", "m2")])
    assert p["documento"] == "A" and p["punteggio"] == 0.93 and p["regola"] == "cartella+sequenza"


def test_combina_il_punteggio_non_supera_099():
    p = regole.combina([("A", 0.98, "registro", "m")] + [("A", 0.9, "cartella", "m")] * 5)
    assert p["punteggio"] == 0.99


def test_combina_senza_candidati():
    assert regole.combina([]) is None


def test_proponi_foto_senza_etichetta_della_cartella():
    f = foto("archivio/fascicoli/Causa Rossi/2.JPG", 105.0)
    con = regole.proponi_foto(f, NOTI, {}, [], REGISTRO, CARTELLE, 90, 0.95)
    senza = regole.proponi_foto(f, NOTI, {}, [], REGISTRO, CARTELLE, 90, 0.95, usa_cartella=False)
    assert "cartella" in con["regola"] and senza["regola"] == "sequenza"


# ---------------------------------------------------------------- misura

def _serie():
    """Due fascicoli da 4 foto, scattati uno dopo l'altro; una copia di una foto in entrambi."""
    fs, et = [], {}
    for i in range(4):
        f = foto(f"archivio/fascicoli/Uno/{i}.jpg", 10.0 * i)
        fs.append(f)
        et[f["rel"]] = "doc-uno"
    for i in range(4):
        f = foto(f"archivio/fascicoli/Due/{i}.jpg", 1000.0 + 10.0 * i)
        fs.append(f)
        et[f["rel"]] = "doc-due"
    return fs, et


def test_misura_conta_giuste_e_errori():
    fs, et = _serie()
    m = misura_mod.misura(fs, et, {}, [], CARTELLE, 90, 0.95)
    assert m["casi"] == 8 and m["con_proposta"] == 8
    assert m["giuste"] == 8 and m["su_tutti"] == 1.0
    assert m["errori"] == [] and m["per_regola"]["sequenza"]["proposte"] == 8


def test_misura_non_usa_le_copie_della_foto_nascosta():
    """Una foto in due fascicoli (stesso nome e stessa ora): giusti sono entrambi e la copia non è un vicino."""
    fs, et = _serie()
    copia = {**fs[0], "rel": "archivio/fascicoli/Due/0.jpg"}  # stesso nome e ora di Uno/0.jpg
    et2 = {**et, copia["rel"]: "doc-due"}
    m = misura_mod.misura(fs + [copia], et2, {}, [], CARTELLE, 90, 0.95)
    assert m["errori"] == []
    # se la copia valesse come vicino, la foto sarebbe «ritrovata» con punteggio 0,85 da lei stessa: qui no
    giuste_uno = [e for e in m["errori"] if e["rel"] == fs[0]["rel"]]
    assert giuste_uno == []


def test_misura_con_quota_nascosta_usa_solo_le_foto_restanti():
    fs, et = _serie()
    m = misura_mod.misura(fs, et, {}, [], CARTELLE, 90, 0.95, quota_nascosta=0.5)
    assert 0 < m["casi"] < 8                      # solo una parte, scelta in modo stabile
    assert m == misura_mod.misura(fs, et, {}, [], CARTELLE, 90, 0.95, quota_nascosta=0.5)
    tutte = misura_mod.misura(fs, et, {}, [], CARTELLE, 90, 0.95, quota_nascosta=1.0)
    assert tutte["casi"] == 8 and tutte["con_proposta"] == 0  # senza nessuna foto nota non c'è sequenza


def test_misura_nascosta_stabile_tra_percorsi():
    assert misura_mod._nascosta("a/b.jpg", 0.5) == misura_mod._nascosta("a/b.jpg", 0.5)
    assert not misura_mod._nascosta("a/b.jpg", 0.0) and misura_mod._nascosta("a/b.jpg", 1.0)


def test_misura_senza_vicini_dice_nessuna_proposta():
    f = [foto("archivio/fascicoli/Uno/0.jpg", 0.0)]
    m = misura_mod.misura(f, {f[0]["rel"]: "doc-uno"}, {}, [], CARTELLE, 90, 0.95)
    assert m["con_proposta"] == 0 and m["senza_proposta"] == [f[0]["rel"]] and m["su_tutti"] == 0.0


def test_misura_soglia_di_punteggio_scarta_le_proposte_deboli():
    fs, et = _serie()
    m = misura_mod.misura(fs, et, {}, [], CARTELLE, 90, 0.95, soglia_punteggio=0.8)
    assert m["con_proposta"] < 8  # i bordi hanno un solo vicino, 0,65


# ---------------------------------------------------------------- unione delle firme

PROP = [
    {"foto": "a.jpg", "gruppo": "g1", "documento": "doc-uno", "segnatura": "S1", "punteggio": "0.90",
     "regola": "cartella", "motivo": "m", "verificato": "no", "note": ""},
    {"foto": "b.jpg", "gruppo": "g1", "documento": "doc-uno", "segnatura": "S1", "punteggio": "0.65",
     "regola": "sequenza", "motivo": "m", "verificato": "no", "note": ""},
    {"foto": "c.jpg", "gruppo": "g2", "documento": "", "segnatura": "", "punteggio": "",
     "regola": "", "motivo": "", "verificato": "no", "note": ""},
]
DOCS = {"doc-uno": {"id": "doc-uno", "segnatura": "S1"}, "doc-due": {"id": "doc-due", "segnatura": "S2"}}


def firma(**kw):
    return {"foto": "a.jpg", "esito": "conferma", "documento": "", "firmato_da": "Rita Test",
            "data": "2026-12-08", "note": "", **kw}


def test_unisci_conferma_marca_la_persona_e_tiene_la_proposta_nelle_note():
    out = firme.unisci(PROP, [firma()], DOCS)
    assert out[0]["verificato"] == "persona: Rita Test, 2026-12-08"
    assert out[0]["documento"] == "doc-uno" and "[automatico: doc-uno, cartella, 0.90]" in out[0]["note"]
    assert out[1]["verificato"] == "no"  # senza conferma resta non verificata


def test_unisci_corretto_cambia_documento_e_segnatura():
    out = firme.unisci(PROP, [firma(foto="b.jpg", esito="corretto", documento="doc-due")], DOCS)
    assert (out[1]["documento"], out[1]["segnatura"], out[1]["regola"]) == ("doc-due", "S2", "manuale")


def test_unisci_nessuno_svuota_il_documento():
    out = firme.unisci(PROP, [firma(foto="b.jpg", esito="nessuno")], DOCS)
    assert out[1]["documento"] == "" and out[1]["verificato"].startswith("persona:")


def test_unisci_non_cambia_le_liste_di_partenza():
    copia = json.loads(json.dumps(PROP))
    firme.unisci(PROP, [firma()], DOCS)
    assert PROP == copia


def test_unisci_si_ferma_su_un_esito_non_ammesso():
    """Il difetto di foglio.py --unisci (dh-unica-skill#11): l'esito sconosciuto veniva ignorato."""
    with pytest.raises(firme.ErroreFirme, match="non ammesso"):
        firme.unisci(PROP, [firma(esito="forse")], DOCS)


def test_unisci_si_ferma_su_una_riga_senza_firma():
    with pytest.raises(firme.ErroreFirme, match="campi vuoti"):
        firme.unisci(PROP, [firma(firmato_da="")], DOCS)


def test_unisci_si_ferma_su_corretto_senza_documento_o_con_documento_sconosciuto():
    with pytest.raises(firme.ErroreFirme, match="senza il documento giusto"):
        firme.unisci(PROP, [firma(esito="corretto")], DOCS)
    with pytest.raises(firme.ErroreFirme, match="sconosciuto"):
        firme.unisci(PROP, [firma(esito="corretto", documento="inventato")], DOCS)


def test_unisci_si_ferma_su_foto_ignota_o_doppia():
    with pytest.raises(firme.ErroreFirme, match="non è nel CSV"):
        firme.unisci(PROP, [firma(foto="z.jpg")], DOCS)
    with pytest.raises(firme.ErroreFirme, match="già alla riga 2"):
        firme.unisci(PROP, [firma(), firma()], DOCS)


def test_unisci_elenca_tutti_i_problemi_in_un_colpo_solo():
    with pytest.raises(firme.ErroreFirme) as e:
        firme.unisci(PROP, [firma(esito="boh"), firma(foto="b.jpg", firmato_da="")], DOCS)
    assert "riga 2" in str(e.value) and "riga 3" in str(e.value)


def test_csv_andata_e_ritorno_con_virgole_e_bom():
    testo = firme.scrivi_csv([{"foto": "a, b.jpg", "esito": "conferma"}], ["foto", "esito"])
    assert firme.leggi_csv("﻿" + testo) == [{"foto": "a, b.jpg", "esito": "conferma"}]


# ---------------------------------------------------------------- pagina

def test_pagina_ha_foto_proposta_e_avviso_di_non_verificato():
    html = pagina.genera("prova", "Prova <x>", PROP, [{"id": "doc-uno", "titolo": "Uno & Due"}],
                         {"a.jpg": "miniature/a.jpg"}, "2026-12-08")
    assert 'src="miniature/a.jpg"' in html and "non sono verificate" in html
    assert "Prova &lt;x&gt;" in html and "Uno &amp; Due" in html
    assert 'id="esito-0"' in html and 'id="esito-2"' in html and "nessuna proposta" in html
    assert "anteprima non disponibile" in html  # b.jpg e c.jpg senza miniatura
    for esito in firme.ESITI:
        assert f'value="{esito}"' in html
    assert "Applica al gruppo e alle copie" in html and '"gruppo": "g1"' in html and '"famiglia": ""' in html


def test_pagina_non_si_rompe_con_caratteri_speciali_nel_nome():
    p = [{**PROP[0], "foto": 'x"><script>.jpg'}]
    html = pagina.genera("p", "t", p, [], {}, "2026-12-08")
    assert "<script>.jpg" not in html.split("<script>")[0]


# ---------------------------------------------------------------- configurazione

def test_config_riempie_i_predefiniti_e_valida():
    c = config.valida({"foto": ["x"]})
    assert c["soglie"]["pausa_s"] == 90 and c["documenti"] == []


@pytest.mark.parametrize("dati,msg", [
    ({}, "almeno una cartella"),
    ({"foto": ["x"], "boh": 1}, "campi sconosciuti"),
    ({"foto": ["x"], "soglie": {"zzz": 1}}, "soglie sconosciute"),
    ({"foto": ["x"], "documenti": [{"id": "A b"}]}, "id di documento non valido"),
    ({"foto": ["x"], "documenti": [{"id": "a"}, {"id": "a"}]}, "doppio"),
    ({"foto": ["x"], "documenti": [{"id": "a", "parole": ["scarcerati"]}]}, "lista di liste"),
    ({"foto": ["x"], "soglie": {"doppione": 0}}, "doppione"),
])
def test_config_rifiuta_valori_sbagliati(dati, msg):
    with pytest.raises(config.ErroreConfigurazione, match=msg):
        config.valida(dati)


def test_config_legge_file_con_commenti(tmp_path):
    f = tmp_path / "c.json"
    f.write_text('// commento\n{"foto": ["a"], "uscita": "out"}\n')
    c = config.leggi(f)
    assert c["_uscita"] == (tmp_path / "out").resolve() and c["_media"] == tmp_path.resolve()


def test_config_media_relativo_diventa_assoluto(tmp_path, monkeypatch):
    f = tmp_path / "c.json"
    f.write_text('{"foto": ["a"]}')
    (tmp_path / "a").mkdir()
    foto_ = tmp_path / "a" / "x.jpg"
    foto_.write_bytes(b"x")
    monkeypatch.chdir(tmp_path)
    c = config.leggi(Path("c.json"), Path("."))
    assert c["_media"].is_absolute() and c["_media"] == tmp_path.resolve()
    assert (c["_media"] / "a" / "x.jpg").resolve().relative_to(c["_media"]).as_posix() == "a/x.jpg"


# ---------------------------------------------------------------- indice delle impronte (modulo condiviso)

def test_indice_immagini_trova_il_doppione(tmp_path):
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("imagehash")
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(PLUGIN / "scripts"))
    indice_immagini = importlib.import_module("indice_immagini")

    def disegna(nome, spostamento=0, quadrato=True):
        im = Image.new("L", (256, 256), 200)
        d = ImageDraw.Draw(im)
        d.rectangle([40 + spostamento, 40, 120 + spostamento, 200], fill=30)
        d.ellipse([140, 60, 220, 140], fill=90) if quadrato else d.line([0, 0, 255, 255], fill=0, width=9)
        im.save(tmp_path / nome, quality=95)

    disegna("a.jpg")
    disegna("b.jpg")                       # uguale
    disegna("c.jpg", quadrato=False)       # diversa
    (tmp_path / "lavoro").mkdir()
    indice = indice_immagini.costruisci_indice([tmp_path], [], 1.0, 0, tmp_path / "lavoro")
    per_nome = {Path(e["chiave"]).name: e for e in indice}
    assert set(per_nome) == {"a.jpg", "b.jpg", "c.jpg"}
    s = indice_immagini.distanze(per_nome["a.jpg"]["dhash"], per_nome["a.jpg"]["phash"], [per_nome["b.jpg"], per_nome["c.jpg"]])
    assert s[0] > 0.95 > s[1]
