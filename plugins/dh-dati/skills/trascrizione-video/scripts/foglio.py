"""Foglio di controllo delle scene (HTML statico) e unione delle firme.

Il foglio mostra per ogni scena il fotogramma del video, il candidato proposto dal programma e il
punteggio; chi controlla sceglie un esito, firma ed esporta un CSV. Le scene restano `verificato=no`
finché una persona non firma: l'unione (`unisci_firme`) non tocca mai una scena senza firma e si ferma
con un errore se una firma ha un esito che non è tra quelli ammessi.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re

ESITI = {"conferma": "il candidato è giusto", "corretto": "il candidato è sbagliato, indico quello giusto",
         "nessuno": "nessun file da abbinare (titolo, nero, ripresa non in archivio)"}
COLONNE_FIRME = ["scena", "esito", "file_corretto", "firmato_da", "data", "note"]


def parse_candidato(valore: str) -> tuple[str, float | None]:
    """«percorso@MM:SS.ss» → (percorso, secondi); senza tempo → (percorso, None)."""
    valore = (valore or "").strip()
    m = re.fullmatch(r"(.*)@(\d+):(\d+(?:\.\d+)?)", valore)
    if not m:
        return valore, None
    return m[1], int(m[2]) * 60 + float(m[3])


def leggi_csv(testo: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(testo)))


def scrivi_csv(righe: list[dict], colonne: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=colonne, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(righe)
    return buf.getvalue()


def _cella_immagine(src: str | None, alt: str) -> str:
    if not src:
        return '<span class="vuoto">nessuna immagine</span>'
    return f'<img loading="lazy" src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}">'


CSS = """
body{font:15px/1.45 system-ui,sans-serif;margin:0;color:#1d2a24;background:#f6f7f5}
header{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #cfd6d1;padding:.7rem 1.2rem;display:flex;gap:1rem;flex-wrap:wrap;align-items:end}
header h1{font-size:1.1rem;margin:0 1rem 0 0;flex:1 1 100%}
label{display:flex;flex-direction:column;font-size:.8rem;gap:.15rem}
input,select,textarea{font:inherit;padding:.3rem .4rem;border:1px solid #9aa79f;border-radius:4px}
button{font:inherit;padding:.45rem .9rem;border:0;border-radius:4px;background:#1d5c43;color:#fff;cursor:pointer}
.avviso{background:#fff4d6;border-bottom:1px solid #e0c36a;padding:.5rem 1.2rem;font-size:.9rem}
main{padding:1rem 1.2rem;display:grid;gap:1rem}
.scena{background:#fff;border:1px solid #cfd6d1;border-radius:6px;padding:.8rem;display:grid;grid-template-columns:repeat(2,minmax(220px,1fr)) minmax(260px,1.2fr);gap:.8rem}
.scena.firmata{border-color:#1d5c43;box-shadow:inset 4px 0 0 #1d5c43}
.scena h2{grid-column:1/-1;font-size:1rem;margin:0}
figure{margin:0}figcaption{font-size:.8rem;color:#4a5b52}
img{max-width:100%;height:auto;border:1px solid #cfd6d1;background:#111}
.vuoto{display:block;padding:2rem 0;text-align:center;color:#6b7a72;border:1px dashed #9aa79f}
.punti{font-variant-numeric:tabular-nums}
.parlato{grid-column:1/-1;font-size:.85rem;color:#3d4c44;margin:0}
.campi{display:grid;gap:.4rem;align-content:start}
@media (max-width:760px){.scena{grid-template-columns:1fr}}
"""

JS = """
const ID=%(id)s, SCENE=%(scene)s;
const chiave=n=>'foglio:'+ID+':'+n;
const campi=['esito','file_corretto','note'];
function carica(){
  document.getElementById('firmato_da').value=localStorage.getItem('foglio:'+ID+':firmato_da')||'';
  for(const n of SCENE){const v=JSON.parse(localStorage.getItem(chiave(n))||'{}');
    for(const c of campi){const e=document.getElementById(c+'-'+n);if(e&&v[c]!==undefined)e.value=v[c];}
    segna(n);}
}
function salva(n){const v={};for(const c of campi)v[c]=document.getElementById(c+'-'+n).value;
  localStorage.setItem(chiave(n),JSON.stringify(v));segna(n);}
function segna(n){const ok=document.getElementById('esito-'+n).value&&document.getElementById('firmato_da').value.trim();
  document.getElementById('scena-'+n).classList.toggle('firmata',!!ok);}
function csv(v){v=String(v);return /[",\\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;}
function esporta(){
  const chi=document.getElementById('firmato_da').value.trim();
  if(!chi){alert('Scrivi il tuo nome in «Verificato da» prima di esportare.');return;}
  localStorage.setItem('foglio:'+ID+':firmato_da',chi);
  const data=document.getElementById('data').value;
  const righe=['scena,esito,file_corretto,firmato_da,data,note'];
  for(const n of SCENE){const esito=document.getElementById('esito-'+n).value;
    if(!esito)continue;
    righe.push([n,esito,document.getElementById('file_corretto-'+n).value,chi,data,document.getElementById('note-'+n).value].map(csv).join(','));}
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([righe.join('\\n')+'\\n'],{type:'text/csv'}));
  a.download='firme-'+ID+'.csv';a.click();
}
document.getElementById('firmato_da').addEventListener('input',()=>SCENE.forEach(segna));
document.getElementById('esporta').addEventListener('click',esporta);
carica();
"""


def genera(id_: str, titolo: str, scene: list[dict], data: str, miniature: dict[int, str],
           candidati: dict[int, str]) -> str:
    """HTML del foglio. `miniature`: scena → percorso relativo del fotogramma; `candidati`: scena →
    percorso relativo dell'immagine del candidato (assente se non c'è)."""
    blocchi = []
    for s in scene:
        n = int(s["scena"])
        cand, tempo = parse_candidato(s.get("file_trovato", ""))
        didascalia = (f"{html.escape(cand) or 'nessun candidato'}"
                      + (f" a {int(tempo // 60):02d}:{tempo % 60:05.2f}" if tempo is not None else ""))
        opzioni = '<option value="">da decidere</option>' + "".join(
            f'<option value="{k}">{html.escape(v)}</option>' for k, v in ESITI.items())
        blocchi.append(f"""
<section class="scena" id="scena-{n}">
 <h2>Scena {n} · {html.escape(s.get('inizio', ''))}–{html.escape(s.get('fine', ''))}</h2>
 <figure>{_cella_immagine(miniature.get(n), f'fotogramma della scena {n}')}<figcaption>Fotogramma del video</figcaption></figure>
 <figure>{_cella_immagine(candidati.get(n), f'candidato della scena {n}')}<figcaption>Candidato proposto: {didascalia}<br>
  <span class="punti">punteggio {html.escape(s.get('somiglianza', '') or '–')}, metodo {html.escape(s.get('metodo', '') or '–')}</span> · stato: {html.escape(s.get('verificato', 'no') or 'no')}</figcaption></figure>
 <div class="campi">
  <label>Esito<select id="esito-{n}" onchange="salva({n})">{opzioni}</select></label>
  <label>File giusto (se il candidato è sbagliato)<input id="file_corretto-{n}" oninput="salva({n})"></label>
  <label>Note<textarea id="note-{n}" rows="2" oninput="salva({n})"></textarea></label>
 </div>
 <p class="parlato"><strong>Parlato:</strong> {html.escape(s.get('parlato', '') or '(nessuno)')}</p>
 <p class="parlato">{html.escape(s.get('note', ''))}</p>
</section>""")
    js = JS % {"id": json.dumps(id_), "scene": json.dumps([int(s["scena"]) for s in scene])}
    return f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Foglio di controllo · {html.escape(titolo)}</title><style>{CSS}</style></head>
<body>
<header><h1>Foglio di controllo delle scene · {html.escape(titolo)}</h1>
<label>Verificato da<input id="firmato_da" autocomplete="name" placeholder="nome e cognome"></label>
<label>Data<input id="data" type="date" value="{html.escape(data)}"></label>
<button id="esporta" type="button">Esporta le firme (CSV)</button></header>
<p class="avviso">I candidati sono proposti da un programma e <strong>non sono verificati</strong>. Una scena
vale come verificata solo con l'esito scelto e il tuo nome: il CSV esportato si unisce alle scene con
<code>capitolo.py {html.escape(id_)} --unisci firme-{html.escape(id_)}.csv</code>. Le scelte restano nel browser finché non esporti.</p>
<main>{''.join(blocchi)}</main>
<script>{js}</script></body></html>
"""


def unisci_firme(scene: list[dict], firme: list[dict]) -> list[dict]:
    """Scene con le firme applicate (le liste di partenza non cambiano). Una scena senza esito e senza
    firma resta `verificato=no`; con firma, `verificato` diventa «persona: Nome, data»."""
    per_scena = {}
    for f in firme:
        esito = (f.get("esito") or "").strip().lower()
        if esito and esito not in ESITI:
            raise ValueError(f"scena {str(f.get('scena', '?')).strip()}: esito «{f['esito'].strip()}» non ammesso "
                             f"(ammessi: {', '.join(ESITI)})")
        if esito and (f.get("firmato_da") or "").strip():
            per_scena[str(f["scena"]).strip()] = {**f, "esito": esito}
    out = []
    for s in scene:
        f = per_scena.get(str(s["scena"]).strip())
        if not f:
            out.append({**s, "verificato": s.get("verificato") or "no"})
            continue
        nuovo = {**s, "verificato": f"persona: {f['firmato_da'].strip()}, {f.get('data', '').strip()}"}
        automatico = f"[automatico: {s.get('file_trovato') or 'nessun abbinamento'}, {s.get('metodo', '')}]"
        nota = " ".join(x for x in [(f.get("note") or "").strip(), automatico] if x)
        if f["esito"] == "corretto":
            if not (f.get("file_corretto") or "").strip():
                raise ValueError(f"scena {s['scena']}: esito «corretto» senza il file giusto")
            nuovo.update(file_trovato=f["file_corretto"].strip(), metodo="manuale", somiglianza="")
        elif f["esito"] == "nessuno":
            nuovo.update(file_trovato="", metodo="manuale", somiglianza="")
        nuovo["note"] = nota
        out.append(nuovo)
    return out
