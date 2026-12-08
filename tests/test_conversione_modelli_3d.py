"""Test delle funzioni pure della skill conversione-modelli-3d (senza Blender)."""
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "dh-dati" / "skills" / "conversione-modelli-3d" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def _carica(nome):
    spec = importlib.util.spec_from_file_location(nome, SCRIPTS / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nome] = modulo
    spec.loader.exec_module(modulo)
    return modulo


comune = _carica("modelli3d_comune")
confronto = _carica("confronto_glb")
terzi = _carica("terzi_modelli")
serie = _carica("serie_modelli")


def fai_glb(nodi, extras_asset=None, binario=b"BINARIO!"):
    j = {"asset": {"version": "2.0"}, "nodes": nodi}
    if extras_asset is not None:
        j["asset"]["extras"] = extras_asset
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * ((4 - len(t) % 4) % 4)
    corpo = struct.pack("<II", len(t), comune.CHUNK_JSON) + t + struct.pack("<II", len(binario), 0x004E4942) + binario
    return struct.pack("<III", comune.MAGIA_GLB, 2, 12 + len(corpo)) + corpo


# --- configurazione -------------------------------------------------------------------------------

def test_config_valida_minima():
    assert comune.controlla_config_senza_stanze({"id": "villaggio-1", "versione": "VILLAGGIO 1.skp"}) == []


def test_config_elenca_tutti_i_problemi():
    p = comune.controlla_config_senza_stanze({"id": "Villaggio 1", "terzi": "Barrel", "area_edificio": {"x": [5, 1], "y": [0, 1]}})
    testo = " ".join(p)
    assert "`id`" in testo and "`versione`" in testo and "`terzi`" in testo and "area_edificio.x" in testo
    assert "provenienza" in testo


def test_config_non_oggetto():
    assert comune.controlla_config_senza_stanze([1]) == ["la configurazione non è un oggetto JSON"]


def test_leggi_config_errore(tmp_path):
    f = tmp_path / "c.json"
    f.write_text('{"id": "x"}', encoding="utf-8")
    with pytest.raises(comune.ModelloErrore) as e:
        comune.leggi_config(f)
    assert any("versione" in p for p in e.value.problemi)


# --- COLLADA --------------------------------------------------------------------------------------

DAE = """<?xml version="1.0"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema"><asset><unit meter="0.0254" name="inch"/></asset>
<library_geometries><geometry id="g1"/></library_geometries>
<library_visual_scenes><visual_scene id="s">
 <node name="splitLog2"><instance_geometry url="#g1"/></node>
 <node name="splitLog2"><node name="figlio"><instance_geometry url="#g2"/></node></node>
 <node name="muro"><instance_geometry url="#g3"/></node>
</visual_scene></library_visual_scenes></COLLADA>"""


def test_unita_dae(tmp_path):
    f = tmp_path / "a.dae"
    f.write_text(DAE, encoding="utf-8")
    assert comune.unita_dae(f) == pytest.approx(0.0254)


def test_unita_dae_assente_e_uno(tmp_path):
    f = tmp_path / "a.dae"
    f.write_text('<COLLADA xmlns="x"><library_geometries/></COLLADA>', encoding="utf-8")
    assert comune.unita_dae(f) == 1.0


def test_geometrie_di_terzi_include_i_figli(tmp_path):
    f = tmp_path / "a.dae"
    f.write_text(DAE, encoding="utf-8")
    r = comune.geometrie_di_terzi(f, ["splitLog"])
    assert r["geometrie"] == {"g1", "g2"} and r["nodi"] == {"splitLog2": 2}


def test_e_di_terzi():
    assert comune.e_di_terzi("Barrel#2", ["Barrel"]) and not comune.e_di_terzi("muro", ["Barrel"])


# --- GLB e inventario -----------------------------------------------------------------------------

def test_sha256_binario_non_dipende_da_asset_extras(tmp_path):
    a, b = tmp_path / "a.glb", tmp_path / "b.glb"
    a.write_bytes(fai_glb([{"name": "x"}], {"commit": "1"}))
    b.write_bytes(fai_glb([{"name": "x"}], {"commit": "2", "altro": "più lungo di prima"}))
    assert comune.sha256_binario(a) == comune.sha256_binario(b)


def test_scrivi_asset_extras_e_campi_di_agente(tmp_path):
    f = tmp_path / "a.glb"
    f.write_bytes(fai_glb([{"name": "v", "extras": {"tipo": "volume"}}, {"name": "e", "extras": {"tipo": "edificio"}}]))
    prima = comune.sha256_binario(f)
    comune.scrivi_asset_extras(f, {"nord": "non indicato nel modello"}, {"autore": "agente", "ai": True})
    j, _ = comune.spacchetta_glb(f.read_bytes())
    assert j["asset"]["extras"]["nord"] == "non indicato nel modello"
    assert j["nodes"][0]["extras"]["ai"] is True and "autore" not in j["nodes"][1]["extras"]
    assert comune.sha256_binario(f) == prima
    assert len(f.read_bytes()) % 4 == 0


def test_non_e_un_glb():
    with pytest.raises(comune.ModelloErrore):
        comune.spacchetta_glb(b"niente")


def test_asset_extras_dichiara_il_nord_e_la_semplificazione(tmp_path):
    s = tmp_path / "m.dae"
    s.write_bytes(b"abc")
    e = comune.asset_extras("gen", "2026-12-08", s, "v1", None, {"triangoli_glb": 10})
    assert e["nord"] == comune.NORD_PREDEFINITO and e["semplificata"]["triangoli_glb"] == 10
    assert e["file_origine"]["sha256"].startswith("ba7816bf")
    assert comune.asset_extras("gen", "d", s, "v", "asse y")["nord"] == "asse y"


def test_inventario_csv_ordinato_e_senza_doppi():
    t = comune.inventario_csv([{"oggetto": "b", "tipo": "modello"}, {"oggetto": "a", "tipo": "modello"}])
    assert t.splitlines()[0].startswith("oggetto,tipo") and t.splitlines()[1].startswith("a,")
    with pytest.raises(comune.ModelloErrore):
        comune.inventario_csv([{"oggetto": "a"}, {"oggetto": "a"}])
    with pytest.raises(comune.ModelloErrore):
        comune.inventario_csv([{"oggetto": "a", "colonna_strana": 1}])


# --- confronto GLB-inventario ---------------------------------------------------------------------

NODO = {"name": "carcere", "extras": {"wiki_id": "carcere", "fase": "fase-4", "tipo": "volume", "certezza": "ipotetico",
                                      "fonti": "b,a", "autore": "x", "ai": True}}
RIGA = {"oggetto": "carcere", "wiki_id": "carcere", "fase": "fase-4", "tipo": "volume", "certezza": "ipotetico", "fonti": "a,b"}


def test_confronto_coincide_e_le_fonti_sono_un_insieme():
    assert confronto.confronta([NODO], [RIGA], "fase-4") == []


def test_confronto_vede_la_certezza_persa():
    nodo = {"name": "carcere", "extras": {**NODO["extras"], "certezza": "non-valutato", "fonti": ""}}
    campi = {d.campo for d in confronto.confronta([nodo], [RIGA], "fase-4")}
    assert campi == {"certezza", "fonti"}


def test_confronto_presenza():
    d = confronto.confronta([NODO, {"name": "extra"}], [RIGA, {**RIGA, "oggetto": "senza-nodo"}], "m")
    assert {(x.oggetto, x.glb) for x in d} == {("extra", "c'è"), ("senza-nodo", "manca")}


def test_confronto_nodo_di_agente_senza_autore():
    nodo = {"name": "carcere", "extras": {k: v for k, v in NODO["extras"].items() if k not in ("autore", "ai")}}
    assert {d.campo for d in confronto.confronta([nodo], [RIGA], "m")} == {"autore", "ai"}
    assert confronto.confronta([nodo], [RIGA], "m", tipi_di_agente=()) == []


def test_controlla_file_inventario_assente(tmp_path):
    g = tmp_path / "a.glb"
    g.write_bytes(fai_glb([NODO]))
    d = confronto.controlla_file(g, tmp_path / "manca.csv")
    assert d[0].campo == "inventario"


def test_controlla_file_glb_rotto(tmp_path):
    g, c = tmp_path / "a.glb", tmp_path / "a.csv"
    g.write_bytes(b"x" * 30)
    c.write_text("oggetto\n", encoding="utf-8")
    assert confronto.controlla_file(g, c)[0].campo == "glb"


def test_confronta_glb_identici():
    a = fai_glb([{"name": "x"}], {"c": 1})
    r = confronto.confronta_glb(a, a)
    assert r["identici_byte"] and r["contenuto_uguale"]
    assert "identici byte per byte" in confronto.descrivi_confronto(r)


def test_confronta_glb_diversi_solo_in_asset_extras():
    r = confronto.confronta_glb(fai_glb([{"name": "x"}], {"commit": "1"}), fai_glb([{"name": "x"}], {"commit": "2"}))
    assert not r["identici_byte"] and r["contenuto_uguale"] and not r["asset_extras_uguali"]
    assert "asset.extras" in confronto.descrivi_confronto(r)


def test_confronta_glb_contenuto_diverso():
    r = confronto.confronta_glb(fai_glb([{"name": "x"}], binario=b"AAAA"), fai_glb([{"name": "y"}], binario=b"BBBB"))
    t = confronto.descrivi_confronto(r)
    assert not r["contenuto_uguale"] and "chunk binario diverso" in t and "nodes" in t


# --- terzi ----------------------------------------------------------------------------------------

ALBERO = {
    "definizioni": [
        {"nome": "Barrel#2", "istanze": 2, "descrizione": "A wooden barrel"},
        {"nome": "splitLog2", "istanze": 2, "descrizione": ""},
        {"nome": "群組#1", "istanze": 4, "descrizione": ""},
        {"nome": "muro", "istanze": 10, "descrizione": ""},
        {"nome": "c_oke02", "istanze": 0, "descrizione": ""},
    ],
    "gruppi_e_componenti": [
        {"tipo": "group", "nome": "", "definizione": None, "figli": [
            {"tipo": "component", "nome": "", "definizione": "Barrel#2", "figli": []},
            {"tipo": "component", "nome": "", "definizione": "splitLog2", "figli": []}]},
        {"tipo": "component", "nome": "", "definizione": "Barrel#2", "figli": []},
    ],
}
CRITERI = {"nomi": ["splitLog", "c_"]}


def test_motivi_per_nome_scrittura_e_descrizione():
    m = terzi.motivi_di({"nome": "splitLog2", "descrizione": ""}, CRITERI)
    assert len(m) == 1 and "splitLog" in m[0]
    assert "non latina" in terzi.motivi_di({"nome": "グループ#2"}, CRITERI)[0]
    assert "descrizione" in terzi.motivi_di({"nome": "x", "descrizione": "A wooden barrel"}, CRITERI)[0]
    assert terzi.motivi_di({"nome": "muro", "descrizione": ""}, CRITERI) == []


def test_criteri_si_possono_spegnere():
    c = {"scrittura_non_latina": False, "descrizione_presente": False}
    assert terzi.motivi_di({"nome": "群組#1", "descrizione": "boh"}, c) == []


def test_posizioni_percorsi_e_massimo():
    n, esempi = terzi.posizioni(ALBERO, "Barrel#2")
    assert n == 2 and esempi == ["group > Barrel#2", "Barrel#2"]
    assert terzi.posizioni(ALBERO, "Barrel#2", massimo=1)[1] == esempi[:1]
    assert terzi.posizioni(ALBERO, "assente") == (0, [])


def test_analizza_albero_ordina_e_conta_le_non_usate():
    a = terzi.analizza_albero(ALBERO, CRITERI, {"Barrel#2": {"licenza": "da verificare", "fonte": "scheda"}})
    nomi = [s["definizione"] for s in a["sospetti"]]
    assert nomi == ["群組#1", "Barrel#2", "splitLog2", "c_oke02"]
    assert a["definizioni_totali"] == 5 and a["definizioni_non_usate"] == 1
    barrel = a["sospetti"][1]
    assert barrel["licenza"] == "da verificare" and a["sospetti"][2]["licenza"] == terzi.NON_NOTA


def test_pipeline_cosa_toglie():
    assert terzi.cosa_toglie_la_pipeline(None) == {"eseguita": False}
    r = {"terzi": {"prefissi_cercati": ["Barrel"], "nodi_nel_dae": {"Barrel_1": 1},
                   "oggetti_tolti": [{"triangoli": 10, "centro_m": [1, 2, 3]}, {"triangoli": 5, "centro_m": [4, 5, 6]}]}}
    p = terzi.cosa_toglie_la_pipeline(r)
    assert p["eseguita"] and p["oggetti_tolti"] == 2 and p["triangoli_tolti"] == 15 and p["centri_m"][0] == [1, 2, 3]


def test_avviso_se_i_terzi_in_uso_non_sono_stati_tolti():
    sosp = terzi.analizza_albero(ALBERO, {"nomi": ["Barrel", "splitLog"]})["sospetti"]
    nulla = {"eseguita": True, "prefissi": ["Barrel", "splitLog"], "oggetti_tolti": 0}
    a = terzi.avvisi_di_rimozione(sosp, nulla)
    assert len(a) == 1 and "Barrel#2" in a[0] and "splitLog2" in a[0] and "RESTANO" in a[0]
    assert terzi.avvisi_di_rimozione(sosp, {**nulla, "oggetti_tolti": 3}) == []
    assert terzi.avvisi_di_rimozione(sosp, {"eseguita": False}) == []
    assert terzi.avvisi_di_rimozione(sosp, {**nulla, "prefissi": []}) == []
    assert terzi.avvisi_di_rimozione(sosp, {**nulla, "prefissi": ["Zzz"]}) == []


def test_avviso_compare_nel_rapporto_markdown():
    rap = {"terzi": {"prefissi_cercati": ["Barrel"], "nodi_nel_dae": {}, "oggetti_tolti": []}}
    r = terzi.rapporto_unico([{"id": "v1", "tipo": "villaggio", "albero": ALBERO, "rapporto": rap}], CRITERI)
    assert r["modelli"][0]["avvisi"]
    t = terzi.rapporto_markdown(r)
    assert "## Avvisi" in t and "**v1**" in t and "RESTANO nel GLB" in t


def test_rapporto_unico_unisce_per_componente():
    modelli = [{"id": "fase-4", "tipo": "fase", "albero": ALBERO, "rapporto": None},
               {"id": "villaggio-1", "tipo": "villaggio", "albero": {"definizioni": [{"nome": "Barrel#2", "istanze": 1, "descrizione": "A wooden barrel"}]}, "rapporto": None},
               {"id": "villaggio-2", "tipo": "villaggio", "albero": None, "rapporto": None}]
    r = terzi.rapporto_unico(modelli, CRITERI)
    barrel = next(c for c in r["componenti"] if c["definizione"] == "Barrel#2")
    assert barrel["modelli"] == {"fase-4": 2, "villaggio-1": 1}
    assert [c["definizione"] for c in r["componenti"]][:2] == ["群組#1", "Barrel#2"]  # per istanze totali: 4, poi 3
    assert r["modelli"][2]["albero"] is False
    assert "non verificato" in r["stato"] and "non sono decise" in r["stato"]


def test_rapporto_markdown_dice_licenza_non_nota_e_albero_assente():
    modelli = [{"id": "fase-4", "tipo": "fase", "albero": ALBERO, "rapporto": None},
               {"id": "villaggio-2", "tipo": "villaggio", "albero": None, "rapporto": None}]
    t = terzi.rapporto_markdown(terzi.rapporto_unico(modelli, CRITERI))
    assert "non nota" in t and "albero assente" in t and "### fase-4" in t and "pipeline non eseguita" in t
    assert terzi.rapporto_markdown(terzi.rapporto_unico([{"id": "a", "albero": {"definizioni": []}, "rapporto": None}], {})).count("Nessun componente sospetto") == 1


# --- serie ----------------------------------------------------------------------------------------

MAN = {"cartella_lavoro": "lavoro/serie", "blender": "blender",
       "script": {"con-stanze": "tools/pipeline.py", "senza-stanze": "{skill}/scripts/converti_modello.py"},
       "modelli": [{"id": "fase-4", "modalita": "con-stanze", "config": "fasi/fase-4.json", "sorgente": "out/fase4b.dae",
                    "argomenti": ["--wiki", "wiki"], "riferimento": {"glb": "site/fase-4.glb", "inventario": "raw/fase-4.csv"}},
                   {"id": "villaggio-1", "modalita": "senza-stanze", "config": "fasi/villaggio-1.json", "sorgente": "out/v1.dae"}]}


def test_manifesto_valido():
    assert serie.controlla_manifesto(MAN) == []


def test_manifesto_elenca_i_problemi():
    brutto = {"script": {"con-stanze": "x"}, "modelli": [{"id": "A b", "modalita": "boh"}, {"id": "A b"},
                                                         {"id": "ok", "modalita": "con-stanze", "config": "c", "sorgente": "s", "riferimento": {"glb": "x"}}]}
    t = " ".join(serie.controlla_manifesto(brutto))
    for atteso in ("cartella_lavoro", "senza-stanze", "id non valido", "id doppio", "modalita", "`config`", "`riferimento`"):
        assert atteso in t


def test_seleziona():
    assert [m["id"] for m in serie.seleziona(MAN, True, [])] == ["fase-4", "villaggio-1"]
    assert [m["id"] for m in serie.seleziona(MAN, False, ["villaggio-1"])] == ["villaggio-1"]
    with pytest.raises(comune.ModelloErrore, match="sconosciuti: nuovo"):
        serie.seleziona(MAN, False, ["nuovo"])
    with pytest.raises(comune.ModelloErrore, match="--tutte"):
        serie.seleziona(MAN, False, [])


def test_percorso():
    assert serie.percorso("/r", "a/b") == Path("/r/a/b")
    assert serie.percorso("/r", "/x") == Path("/x")
    assert serie.percorso("/r", None) is None
    assert serie.percorso("/r", "{skill}/scripts/x.py") == serie.SKILL / "scripts" / "x.py"


def test_comando_blender_scrive_solo_nella_cartella_di_uscita():
    uscita = Path("/lavoro/serie/fase-4")
    cmd = serie.comando_blender(MAN, MAN["modelli"][0], "/proj", "/media", uscita)
    assert cmd[:5] == ["blender", "-b", "--python", "/proj/tools/pipeline.py", "--"]
    assert cmd[cmd.index("--dae") + 1] == "/media/out/fase4b.dae"
    assert cmd[cmd.index("--glb") + 1] == "/lavoro/serie/fase-4/fase-4.glb"
    assert cmd[cmd.index("--inventario") + 1] == "/lavoro/serie/fase-4/inventario.csv"
    assert cmd[-2:] == ["--wiki", "wiki"]
    assert cmd[cmd.index("--python") + 1] != cmd[cmd.index("--config") + 1]


def test_comando_blender_senza_stanze_usa_lo_script_della_skill():
    cmd = serie.comando_blender(MAN, MAN["modelli"][1], "/proj", "/media", Path("/u"))
    assert cmd[3] == str(serie.SKILL / "scripts" / "converti_modello.py")


def test_comando_esportazione_con_variabili_del_modello():
    man = {**MAN, "esporta": "tools/esporta.sh"}
    m = {"id": "v", "sorgente": "out-piatti/v1.dae", "skp": "modelli/VILLAGGIO 1.skp", "esporta_env": {"SKP_ISTANZE": 0}}
    cmd, env = serie.comando_esportazione(man, m, "/proj", "/media")
    assert cmd == ["/proj/tools/esporta.sh", "/media/modelli/VILLAGGIO 1.skp", "/media/out-piatti", "v1"]
    assert env["SKP_ISTANZE"] == "0" and "PATH" in env
    _, env2 = serie.comando_esportazione(man, {**m, "esporta_env": {}}, "/proj", "/media")
    assert "SKP_ISTANZE" not in env2 or env2["SKP_ISTANZE"] != "0"


def test_riga_semplificazione():
    assert serie.riga_semplificazione(None) == ""
    assert serie.riga_semplificazione({"triangoli_importati": 5}) == ""
    assert serie.riga_semplificazione({"triangoli_importati": 281446, "triangoli_glb": 16703}) == \
        "semplificata: 281.446 triangoli nel modello importato, 16.703 nel GLB"
    assert serie.riga_semplificazione({"triangoli_importati": 10, "triangoli_glb": 10}).startswith("non semplificata")


def test_confronta_riferimento_uguale_e_diverso(tmp_path):
    uscita, media = tmp_path / "u", tmp_path / "m"
    uscita.mkdir(), (media / "site").mkdir(parents=True), (media / "raw").mkdir()
    nodo = {"name": "fase-4", "extras": {"wiki_id": "", "fase": "fase-4", "tipo": "edificio", "certezza": "x", "fonti": ""}}
    (uscita / "fase-4.glb").write_bytes(fai_glb([nodo], {"commit": "nuovo"}))
    (media / "site" / "fase-4.glb").write_bytes(fai_glb([nodo], {"commit": "vecchio"}))
    csv_t = "oggetto,tipo,wiki_id,fase,certezza,fonti\nfase-4,edificio,,fase-4,x,\n"
    (uscita / "inventario.csv").write_text(csv_t, encoding="utf-8")
    (media / "raw" / "fase-4.csv").write_text(csv_t, encoding="utf-8")
    m = MAN["modelli"][0]
    c = serie.confronta_riferimento(m, uscita, media)
    assert c["esito"] == "uguale" and not c["glb_identico_byte"] and c["glb_contenuto_uguale"] and c["inventario_identico"]
    (media / "raw" / "fase-4.csv").write_text(csv_t + "altro\n", encoding="utf-8")
    assert serie.confronta_riferimento(m, uscita, media)["esito"] == "diverso"
    (media / "raw" / "fase-4.csv").unlink()
    assert serie.confronta_riferimento(m, uscita, media)["esito"] == "riferimento assente"


def test_riepilogo_markdown():
    s = {"data": "2026-12-08 10:00", "modelli": [
        {"id": "v1", "modalita": "senza-stanze", "esito": "convertito", "secondi": 7.6, "ram_mb": 700,
         "rapporto": {"triangoli_importati": 100, "triangoli_glb": 50, "glb": {"byte": 1234}}},
        {"id": "v2", "modalita": "senza-stanze", "esito": "sorgente assente"}]}
    t = serie.riepilogo_markdown(s)
    assert "| v1 | senza-stanze | convertito | 7.6 | 700 | 50 | 1234 | semplificata" in t and "sorgente assente" in t


def test_cli_elenco_e_dry_run(tmp_path, capsys):
    man = dict(MAN)
    mf = tmp_path / "serie.json"
    mf.write_text(json.dumps(man), encoding="utf-8")
    assert serie.main(["--manifesto", str(mf), "--radice", str(tmp_path), "--elenco"]) == 0
    assert "ASSENTE" in capsys.readouterr().out
    assert serie.main(["--manifesto", str(mf), "--radice", str(tmp_path), "--tutte", "--dry-run"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 2 and all(r.startswith("blender -b --python") for r in out)
    assert serie.main(["--manifesto", str(mf), "--radice", str(tmp_path), "--solo", "boh"]) == 2
    assert serie.main(["--manifesto", str(mf), "--radice", str(tmp_path)]) == 2


def test_il_blocco_impedisce_due_serie_insieme(tmp_path):
    primo = serie.prendi_il_blocco(tmp_path / "lavoro")
    assert primo is not None
    assert serie.prendi_il_blocco(tmp_path / "lavoro") is None
    primo.close()
    secondo = serie.prendi_il_blocco(tmp_path / "lavoro")
    assert secondo is not None
    secondo.close()


def test_cli_rifiuta_una_seconda_serie(tmp_path, capsys):
    mf = tmp_path / "serie.json"
    mf.write_text(json.dumps(MAN), encoding="utf-8")
    preso = serie.prendi_il_blocco(tmp_path / "lavoro" / "serie")
    assert serie.main(["--manifesto", str(mf), "--radice", str(tmp_path), "--tutte"]) == 2
    assert "un'altra serie" in capsys.readouterr().err
    preso.close()


def test_cli_solo_rapporti_senza_blender(tmp_path, capsys):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "v1_albero.json").write_text(json.dumps(ALBERO), encoding="utf-8")
    man = {**MAN, "modelli": [{**MAN["modelli"][1], "albero": "out/v1_albero.json"}], "terzi": {"criteri": CRITERI, "licenze": {}}}
    mf = tmp_path / "serie.json"
    mf.write_text(json.dumps(man), encoding="utf-8")
    assert serie.main(["--manifesto", str(mf), "--radice", str(tmp_path), "--solo-rapporti"]) == 0
    assert (tmp_path / "lavoro" / "serie" / "rapporto-terzi.md").is_file()
    assert json.loads((tmp_path / "lavoro" / "serie" / "rapporto-terzi.json").read_text())["componenti"]


def test_cli_confronto_glb(tmp_path, capsys):
    g1, g2 = tmp_path / "a.glb", tmp_path / "b.glb"
    g1.write_bytes(fai_glb([NODO], {"c": 1}))
    g2.write_bytes(fai_glb([NODO], {"c": 2}))
    assert confronto.main(["--glb", str(g1), "--con", str(g2)]) == 0
    assert confronto.main(["--glb", str(g1)]) == 2
    csv_t = tmp_path / "a.csv"
    csv_t.write_text("oggetto,tipo,wiki_id,fase,certezza,fonti\ncarcere,volume,carcere,fase-4,ipotetico,\"a,b\"\n", encoding="utf-8")
    assert confronto.main(["--glb", str(g1), "--inventario", str(csv_t)]) == 0


# --- file di esempio della skill ------------------------------------------------------------------

ASSETS = SCRIPTS.parent / "assets"


def test_modello_senza_stanze_e_valido():
    assert comune.leggi_config(ASSETS / "modello-senza-stanze.json")["id"] == "villaggio-1"


def test_manifesto_di_esempio_e_valido():
    man = serie.leggi_manifesto(ASSETS / "serie-modelli.json")
    assert serie.controlla_manifesto(man) == []
    assert {m["modalita"] for m in man["modelli"]} == {"con-stanze", "senza-stanze"}
