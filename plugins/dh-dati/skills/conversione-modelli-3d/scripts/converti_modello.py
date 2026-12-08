"""converti_modello.py · da un modello COLLADA (o glTF) a un GLB leggero per il web, senza stanze.

Si lancia con Blender 4.5 LTS in background (Blender 5 non importa più COLLADA):

  blender -b --python converti_modello.py -- --config villaggio-1.json --dae villaggio1.dae \
      --uscita lavoro/villaggio-1 [--glb lavoro/villaggio-1/villaggio-1.glb] [--inventario lavoro/villaggio-1/inventario.csv] \
      [--compressione draco|nessuna] [--risoluzione 1600x900] [--senza-render] [--salva-blend]

`--dae` accetta anche un .glb o .gltf. La configurazione è un JSON (modello in `assets/modello-fase.json`,
parti obbligatorie `id` e `versione`). Che cosa fa, nell'ordine (ogni passo è cronometrato in `rapporto.json`):
 1. importa il modello e lo porta in metri (l'unità si legge dal COLLADA);
 2. toglie i componenti di terzi elencati in `terzi` (prefissi dei nomi dei nodi) e li registra;
 3. se la configurazione ha `area_edificio`, toglie gli oggetti con il centro fuori dall'area e li conta;
 4. riduce una volta sola le mesh pesanti condivise e unisce tutto in una mesh con un materiale piatto per colore;
 5. salda i vertici doppi e riduce le facce fino a `riduzione.facce_massime` (predefinito 150.000);
 6. esporta un GLB (un nodo, `extras` con id, fase, certezza, fonti, ingombro, triangoli prima e dopo; `asset.extras`
    con il file d'origine, il nord e la dichiarazione «semplificata»), scrive l'inventario CSV e `rapporto.json`;
 7. render di controllo a tratto (Workbench piatto e Freestyle): angolo e pianta. Niente texture.

Il modello non cambia di significato ma **si semplifica**: il rapporto e i metadati dicono i triangoli prima e dopo.
Nessuna geometria nuova. Il nord: se il modello non lo indica (SketchUp non lo esporta) i metadati lo dicono.
"""
import argparse
import datetime
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import modelli3d_comune as c  # noqa: E402

GENERATORE = "converti_modello.py (skill conversione-modelli-3d, plugin dh-dati), lanciato da un agente AI (Claude)"


def argomenti():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", required=True)
    p.add_argument("--dae", "--modello", dest="modello", required=True, help="COLLADA (.dae) o glTF (.glb, .gltf)")
    p.add_argument("--uscita", required=True)
    p.add_argument("--glb")
    p.add_argument("--inventario")
    p.add_argument("--compressione", choices=("draco", "nessuna"), default="draco")
    p.add_argument("--risoluzione", default="1600x900")
    p.add_argument("--senza-render", action="store_true")
    p.add_argument("--salva-blend", action="store_true")
    return p.parse_args(argv)


class Cronometro:
    def __init__(self):
        self.t, self._p = {}, time.time()

    def passo(self, nome):
        ora = time.time()
        self.t[nome] = round(ora - self._p, 1)
        self._p = ora


def bbox_mondo(o):
    pts = [o.matrix_world @ Vector(p) for p in o.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def triangoli(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons) if o.type == "MESH" else 0


def importa(percorso):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = Path(percorso)
    if p.suffix.lower() == ".dae":
        bpy.ops.wm.collada_import(filepath=str(p), import_units=True, auto_connect=False, fix_orientation=False)
        f = c.unita_dae(p)
        for o in [o for o in bpy.context.scene.objects if o.parent is None]:
            o.scale = o.scale * f
            o.location = o.location * f
    elif p.suffix.lower() in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(p))
    else:
        raise SystemExit(f"formato non supportato: {p.suffix} (servono .dae, .glb, .gltf)")
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.context.view_layer.update()


def togli_terzi(percorso, prefissi):
    """Toglie gli oggetti le cui mesh sono geometrie di nodi di terzi (COLLADA) o i cui nomi cominciano con un prefisso."""
    if not prefissi:
        return {"nodi_nel_dae": {}, "oggetti_tolti": [], "prefissi_cercati": []}
    trovati = c.geometrie_di_terzi(percorso, prefissi) if Path(percorso).suffix.lower() == ".dae" else {"geometrie": set(), "nodi": {}}
    da_togliere = [o for o in bpy.data.objects
                   if o.type == "MESH" and (o.data.name.split(".")[0] in trovati["geometrie"] or c.e_di_terzi(o.name, prefissi))]
    elenco = []
    for o in sorted(da_togliere, key=lambda o: o.name):
        lo, hi = bbox_mondo(o)
        elenco.append({"oggetto": o.name, "geometria": o.data.name, "triangoli": triangoli(o),
                       "centro_m": [round((lo[i] + hi[i]) / 2, 2) for i in range(3)]})
    for o in da_togliere:
        bpy.data.objects.remove(o, do_unlink=True)
    return {"nodi_nel_dae": trovati["nodi"], "oggetti_tolti": elenco, "prefissi_cercati": list(prefissi)}


def tieni(area):
    tenute, scartate = [], []
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type != "MESH" or len(o.data.polygons) == 0:
            continue
        if area:
            lo, hi = bbox_mondo(o)
            cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
            if not (area["x"][0] <= cx <= area["x"][1] and area["y"][0] <= cy <= area["y"][1]):
                scartate.append(o)
                continue
        tenute.append(o)
    return tenute, scartate


def colore_esadecimale(mat):
    if mat is None:
        return "d9d9d9"
    col = list(mat.diffuse_color)[:3]
    if mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                col = list(n.inputs["Base Color"].default_value)[:3]
                break
    lin = [max(0.0, min(1.0, x)) for x in col]
    srgb = [12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in lin]
    return "".join(f"{round(x * 255):02x}" for x in srgb)


def materiale_piatto(esa):
    nome = f"colore-{esa}"
    m = bpy.data.materials.get(nome)
    if m:
        return m
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    rgb = [int(esa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb]
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*lin, 1.0)
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Metallic"].default_value = 0.0
    m.diffuse_color = (*lin, 1.0)
    return m


def alleggerisci_condivise(oggetti, soglia, quota):
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for me in sorted({o.data for o in oggetti}, key=lambda m: m.name):
        if len(me.polygons) <= soglia:
            continue
        utenti = sorted((o for o in oggetti if o.data == me), key=lambda o: o.name)
        if len(utenti) < 2:
            continue
        o = utenti[0]
        m = o.modifiers.new("alleggerisci", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = max(quota, 300 / len(me.polygons))
        dg.update()
        nuova = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.remove(m)
        for u in utenti:
            u.data = nuova
        n += 1
    return n


def unisci(oggetti, nome):
    """Una mesh in coordinate del mondo, un materiale piatto per colore, ordine fisso (per nome)."""
    indice, nomi_col = {}, []
    tutti_v, tutti_l, tutti_t, tutti_m = [], [], [], []
    base = 0
    for o in sorted(oggetti, key=lambda o: o.name):
        me = o.data
        nv, npoly = len(me.vertices), len(me.polygons)
        co = np.empty(nv * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        mw = np.array(o.matrix_world)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        tot = np.empty(npoly, dtype=np.int64)
        me.polygons.foreach_get("loop_total", tot)
        mi = np.empty(npoly, dtype=np.int64)
        me.polygons.foreach_get("material_index", mi)
        mappa = []
        for slot in (list(o.material_slots) or [None]):
            esa = colore_esadecimale(slot.material if slot else None)
            if esa not in indice:
                indice[esa] = len(nomi_col)
                nomi_col.append(esa)
            mappa.append(indice[esa])
        mappa = np.array(mappa, dtype=np.int64)
        tutti_v.append(co)
        tutti_l.append(lv + base)
        tutti_t.append(tot)
        tutti_m.append(mappa[np.clip(mi, 0, len(mappa) - 1)])
        base += nv
    co, loops = np.concatenate(tutti_v), np.concatenate(tutti_l)
    tot, mats = np.concatenate(tutti_t), np.concatenate(tutti_m)
    me = bpy.data.meshes.new(nome)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops.astype(np.int32))
    me.polygons.add(len(tot))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(tot)[:-1]]).astype(np.int32))
    me.polygons.foreach_set("loop_total", tot.astype(np.int32))
    me.polygons.foreach_set("material_index", mats.astype(np.int32))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    for esa in nomi_col:
        me.materials.append(materiale_piatto(esa))
    return me


def riduci(me, facce, saldatura):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=saldatura)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    prima = len(bm.faces)
    bm.to_mesh(me)
    bm.free()
    if prima > facce:
        ob = bpy.data.objects.new("riduzione", me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        m = ob.modifiers.new("riduci", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = facce / prima
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(ob, do_unlink=True)
    return prima, len(me.polygons)


def esporta_glb(percorso, compressione):
    Path(percorso).parent.mkdir(parents=True, exist_ok=True)
    opz = dict(filepath=str(percorso), export_format="GLB", export_extras=True, export_apply=False,
               export_cameras=False, export_lights=False, export_yup=True, export_materials="EXPORT",
               export_image_format="NONE", export_texcoords=False)
    if compressione == "draco":
        opz.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                   export_draco_position_quantization=14, export_draco_normal_quantization=8,
                   export_draco_generic_quantization=12)
    bpy.ops.export_scene.gltf(**opz)


def estremi_robusti(me, quota=0.02):
    """Estremi dei vertici tra il 2% e il 98%: l'inquadratura non si lascia trascinare da qualche oggetto lontano."""
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    return [float(np.quantile(co[:, i], quota)) for i in range(3)], [float(np.quantile(co[:, i], 1 - quota)) for i in range(3)]


def viste_predefinite(lo, hi):
    ctr = [(lo[i] + hi[i]) / 2 for i in range(3)]
    dx, dy, dz = (hi[i] - lo[i] for i in range(3))
    raggio = math.sqrt(dx * dx + dy * dy + dz * dz) / 2
    return {"angolo": {"centro": ctr, "distanza": raggio * 2.4, "azimut": 35, "elevazione": 30, "focale": 35},
            "pianta": {"centro": ctr, "distanza": raggio * 3, "azimut": 0, "elevazione": 90, "ortografica": max(dx, dy) * 1.1}}


def prepara_render(w, h):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_object_outline = "FLAT", "MATERIAL", False
    sc.world = bpy.data.worlds.new("sfondo")
    sc.world.color = (0.80, 0.72, 0.60)
    sc.render.use_freestyle = True
    vl = sc.view_layers[0]
    vl.use_freestyle = True
    ls = vl.freestyle_settings.linesets[0] if vl.freestyle_settings.linesets else vl.freestyle_settings.linesets.new("linee")
    ls.linestyle = bpy.data.linestyles.new("tratto")
    ls.select_silhouette = ls.select_border = ls.select_crease = True
    ls.linestyle.color = (0.1, 0.1, 0.1)
    ls.linestyle.thickness = 1.2
    sc.render.line_thickness_mode = "ABSOLUTE"


def renderizza(viste, uscita, nome, w, h):
    sc = bpy.context.scene
    prepara_render(w, h)
    cam_dati = bpy.data.cameras.new("c")
    cam = bpy.data.objects.new("c", cam_dati)
    sc.collection.objects.link(cam)
    sc.camera = cam
    tempi = {}
    for chiave, vi in viste.items():
        t = time.time()
        az, el = math.radians(vi["azimut"]), math.radians(vi["elevazione"])
        ctr = Vector(vi["centro"])
        cam.location = ctr + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * vi["distanza"]
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        if vi.get("ortografica"):
            cam_dati.type, cam_dati.ortho_scale = "ORTHO", vi["ortografica"]
            cam_dati.clip_start, cam_dati.clip_end = 0.1, vi["distanza"] * 3
            sc.render.resolution_x = h
        else:
            cam_dati.type, cam_dati.lens = "PERSP", vi["focale"]
            cam_dati.clip_start, cam_dati.clip_end = 0.1, vi["distanza"] * 4
            sc.render.resolution_x = w
        sc.render.filepath = str(Path(uscita) / f"{nome}_{chiave}.png")
        bpy.ops.render.render(write_still=True)
        tempi[chiave] = round(time.time() - t, 1)
    return tempi


def main():
    a = argomenti()
    cron = Cronometro()
    config = c.leggi_config(a.config)
    uscita = Path(a.uscita)
    uscita.mkdir(parents=True, exist_ok=True)
    nome = config["id"]
    rapporto = {"id": nome, "modalita": "senza-stanze", "config": str(a.config), "sorgente": str(a.modello),
                "versione": config["versione"]}

    importa(a.modello)
    rapporto["oggetti_importati"] = len(bpy.data.objects)
    rapporto["triangoli_importati"] = sum(triangoli(o) for o in bpy.data.objects)
    cron.passo("importa")

    rapporto["terzi"] = togli_terzi(a.modello, config.get("terzi", []))
    tenute, scartate = tieni(config.get("area_edificio"))
    rapporto["sparsi"] = {"oggetti": len(scartate), "triangoli": sum(triangoli(o) for o in scartate)}
    rapporto["tenuti_prima"] = {"oggetti": len(tenute), "triangoli": sum(triangoli(o) for o in tenute)}
    cron.passo("pulizia")

    rid = {"soglia_condivise": 1500, "quota_condivise": 0.08, "facce_massime": 150000, "saldatura_m": 0.001, **config.get("riduzione", {})}
    rapporto["mesh_condivise_alleggerite"] = alleggerisci_condivise(tenute, rid["soglia_condivise"], rid["quota_condivise"])
    me = unisci(tenute, nome)
    cron.passo("unione")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    prima, dopo = riduci(me, rid["facce_massime"], rid["saldatura_m"])
    rapporto["riduzione"] = {"triangoli_prima": prima, "triangoli_dopo": dopo, "facce_massime": rid["facce_massime"]}
    cron.passo("riduzione")

    ob = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(ob)
    semplificata = {"triangoli_modello_importato": rapporto["triangoli_importati"], "triangoli_glb": triangoli(ob),
                    "oggetti_sparsi_tolti": rapporto["sparsi"]["oggetti"], "oggetti_di_terzi_tolti": len(rapporto["terzi"]["oggetti_tolti"])}
    lo, hi = bbox_mondo(ob)
    ing = "x".join(f"{hi[i] - lo[i]:.2f}" for i in range(3))
    for k, v in {"tipo": config.get("tipo", "modello"), "wiki_id": config.get("wiki_id", ""), "fase": config.get("fase", nome),
                 "certezza": config.get("certezza", "non-valutato"), "fonti": ",".join(config.get("fonti", [])),
                 "versione": config["versione"], "semplificata": True, "triangoli_importati": rapporto["triangoli_importati"],
                 "dichiarazione": "geometria del modello del 2011, semplificata (colori piatti, mesh condivise alleggerite, facce ridotte); ricostruzione, non rilievo"}.items():
        ob[k] = v
    cron.passo("proprietà")

    glb = Path(a.glb) if a.glb else uscita / f"{nome}.glb"
    esporta_glb(glb, a.compressione)
    c.scrivi_asset_extras(glb, c.asset_extras(GENERATORE, datetime.date.today().isoformat(), a.modello, config["versione"],
                                              config.get("nord"), semplificata))
    cron.passo("esporta_glb")
    rapporto["glb"] = {"percorso": str(glb), "byte": glb.stat().st_size, "compressione": a.compressione,
                       "sha256": hashlib.sha256(glb.read_bytes()).hexdigest(), "sha256_binario": c.sha256_binario(glb)}
    riga = {"oggetto": nome, "tipo": ob["tipo"], "wiki_id": ob["wiki_id"], "fase": ob["fase"], "certezza": ob["certezza"],
            "fonti": ob["fonti"], "ingombro_m": ing, "triangoli": triangoli(ob),
            "provenienza": config.get("provenienza", f"{config['versione']}; area, riduzione e terzi dalla configurazione {Path(a.config).name}")}
    rapporto["triangoli_glb"] = riga["triangoli"]
    rapporto["oggetti_glb"] = 1
    testo = c.inventario_csv([riga])
    (uscita / f"{nome}-inventario.csv").write_text(testo, encoding="utf-8")
    if a.inventario:
        Path(a.inventario).parent.mkdir(parents=True, exist_ok=True)
        Path(a.inventario).write_text(testo, encoding="utf-8")
    rapporto["inventario_sha256"] = c.sha256_testo(testo)
    rapporto["ingombro_m"] = ing
    cron.passo("inventario")

    if not a.senza_render:
        w, h = (int(x) for x in a.risoluzione.split("x"))
        rapporto["tempi_render"] = renderizza(config.get("viste") or viste_predefinite(*estremi_robusti(me)), uscita, nome, w, h)
        cron.passo("render")
    if a.salva_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(uscita / f"{nome}.blend"))
    rapporto["tempi_s"] = cron.t
    rapporto["tempo_totale_s"] = round(sum(cron.t.values()), 1)
    (uscita / "rapporto.json").write_text(json.dumps(rapporto, indent=2, ensure_ascii=False), encoding="utf-8")
    print("RAPPORTO", json.dumps({k: rapporto[k] for k in ("oggetti_glb", "triangoli_importati", "triangoli_glb", "glb", "tempi_s")}, ensure_ascii=False))


main()
