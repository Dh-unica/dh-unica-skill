"""Pagina statica di conferma: ogni foto accanto alla proposta, esito da scegliere e firma.

Un file HTML senza server né rete: si apre nel browser, si sceglie l'esito per ogni foto (la proposta è
giusta, è sbagliata e si indica il documento, nessun documento), si scrive il proprio nome e si esporta
`firme-<id>.csv`, che `abbina_immagini.py unisci` applica alle proposte. Le scelte restano nel browser
(localStorage) finché non si esporta. Le proposte sono generate in automatico e non verificate.
"""
from __future__ import annotations

import html
import json

from abbinamento_firme import ESITI

CSS = """
body{font:15px/1.45 system-ui,sans-serif;margin:0;color:#1d2a24;background:#f6f7f5}
header{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #cfd6d1;padding:.6rem 1.2rem;display:flex;gap:1rem;flex-wrap:wrap;align-items:end}
header h1{font-size:1.05rem;margin:0;flex:1 1 100%}
label{display:flex;flex-direction:column;font-size:.8rem;gap:.15rem}
input,select,textarea{font:inherit;padding:.3rem .4rem;border:1px solid #9aa79f;border-radius:4px;max-width:100%}
button{font:inherit;padding:.45rem .9rem;border:0;border-radius:4px;background:#1d5c43;color:#fff;cursor:pointer}
.avviso{background:#fff4d6;border-bottom:1px solid #e0c36a;padding:.5rem 1.2rem;font-size:.9rem;margin:0}
#conteggio{font-size:.85rem;color:#3d4c44;align-self:center}
main{padding:1rem 1.2rem;display:grid;gap:.8rem}
.foto{background:#fff;border:1px solid #cfd6d1;border-radius:6px;padding:.7rem;display:grid;grid-template-columns:minmax(200px,1fr) minmax(260px,1.4fr);gap:.8rem}
.foto.firmata{border-color:#1d5c43;box-shadow:inset 4px 0 0 #1d5c43}
.foto h2{grid-column:1/-1;font-size:.95rem;margin:0;word-break:break-all}
figure{margin:0}figcaption{font-size:.78rem;color:#4a5b52}
img{max-width:100%;height:auto;border:1px solid #cfd6d1;background:#111}
.vuoto{display:block;padding:2rem 0;text-align:center;color:#6b7a72;border:1px dashed #9aa79f}
.proposta{font-size:.9rem}.proposta dt{font-weight:600;font-size:.78rem;color:#4a5b52}.proposta dd{margin:0 0 .3rem}
.campi{grid-column:1/-1;display:grid;gap:.4rem;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));align-items:end}
@media (max-width:760px){.foto{grid-template-columns:1fr}header{position:static}}
"""

JS = """
const ID=%(id)s, FOTO=%(foto)s;
const k=n=>'abbinamento:'+ID+':'+n, campi=['esito','documento','note'];
const $=i=>document.getElementById(i);
function carica(){$('firmato_da').value=localStorage.getItem('abbinamento:'+ID+':firmato_da')||'';
  FOTO.forEach((f,n)=>{const v=JSON.parse(localStorage.getItem(k(n))||'{}');
    for(const c of campi){if(v[c]!==undefined)$(c+'-'+n).value=v[c];} segna(n);});filtra();}
function salva(n){const v={};for(const c of campi)v[c]=$(c+'-'+n).value;
  localStorage.setItem(k(n),JSON.stringify(v));segna(n);filtra();}
function segna(n){const ok=$('esito-'+n).value&&$('firmato_da').value.trim();
  $('foto-'+n).classList.toggle('firmata',!!ok);conta();}
function conta(){const d=FOTO.filter((f,n)=>$('esito-'+n).value).length;
  $('conteggio').textContent=d+' foto con esito su '+FOTO.length;}
function filtra(){const m=$('filtro').value,s=parseFloat($('soglia').value)||0;
  FOTO.forEach((f,n)=>{const el=$('foto-'+n),e=$('esito-'+n).value;let v=true;
    if(m==='aperte')v=!e; else if(m==='senza')v=!f.documento; else if(m==='deboli')v=!e&&f.punteggio<s;
    else if(m==='fatte')v=!!e; el.hidden=!v;});}
function gruppo(n){const g=FOTO[n].gruppo,f0=FOTO[n].famiglia,e=$('esito-'+n).value,d=$('documento-'+n).value;
  if(!e){alert('Scegli prima l\\u2019esito di questa foto.');return;}
  const dest=FOTO.map((f,i)=>i).filter(i=>i!==n&&(FOTO[i].gruppo===g||(f0&&FOTO[i].famiglia===f0))&&!$('esito-'+i).value);
  if(!dest.length){alert('Le altre foto del gruppo e le copie hanno gi\\u00e0 un esito.');return;}
  if(!confirm('Applico lo stesso esito'+(d?' e documento':'')+' a '+dest.length+' foto dello stesso gruppo o copie che non ne hanno uno? Guardale prima.'))return;
  dest.forEach(i=>{$('esito-'+i).value=e;$('documento-'+i).value=d;salva(i);});}
function csv(v){v=String(v);return /[",\\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;}
function esporta(){const chi=$('firmato_da').value.trim();
  if(!chi){alert('Scrivi il tuo nome in «Verificato da» prima di esportare.');return;}
  localStorage.setItem('abbinamento:'+ID+':firmato_da',chi);
  const data=$('data').value, righe=['foto,esito,documento,firmato_da,data,note'];
  FOTO.forEach((f,n)=>{const e=$('esito-'+n).value;if(!e)return;
    righe.push([f.foto,e,$('documento-'+n).value,chi,data,$('note-'+n).value].map(csv).join(','));});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([righe.join('\\n')+'\\n'],{type:'text/csv'}));
  a.download='firme-'+ID+'.csv';a.click();}
$('firmato_da').addEventListener('input',()=>FOTO.forEach((f,n)=>segna(n)));
$('filtro').addEventListener('change',filtra);$('soglia').addEventListener('input',filtra);
$('esporta').addEventListener('click',esporta);carica();
"""


def genera(id_: str, titolo: str, proposte: list[dict], documenti: list[dict], miniature: dict[str, str],
           data: str, comando_unione: str = "abbina_immagini.py unisci") -> str:
    """HTML della pagina. `miniature`: foto (rel) → percorso relativo della miniatura."""
    per_id = {d["id"]: d for d in documenti}
    datalist = "".join(f'<option value="{html.escape(d["id"], quote=True)}">{html.escape(d.get("titolo", ""))}</option>'
                       for d in documenti)
    opzioni = '<option value="">da decidere</option>' + "".join(
        f'<option value="{k}">{html.escape(v)}</option>' for k, v in ESITI.items())
    blocchi = []
    meta = []
    for n, p in enumerate(proposte):
        doc = per_id.get(p.get("documento", ""), {})
        src = miniature.get(p["foto"])
        img = (f'<img loading="lazy" src="{html.escape(src, quote=True)}" alt="foto {html.escape(p["foto"], quote=True)}">'
               if src else '<span class="vuoto">anteprima non disponibile</span>')
        try:
            punti = float(p.get("punteggio") or 0)
        except ValueError:
            punti = 0.0
        meta.append({"foto": p["foto"], "gruppo": p.get("gruppo", ""), "famiglia": p.get("famiglia", ""), "documento": p.get("documento", ""), "punteggio": punti})
        proposta = (f'{html.escape(doc.get("titolo") or p["documento"])}' if p.get("documento")
                    else '<em>nessuna proposta</em>')
        blocchi.append(f"""
<section class="foto" id="foto-{n}">
 <h2>{html.escape(p['foto'])}</h2>
 <figure>{img}<figcaption>Gruppo di scatti: {html.escape(p.get('gruppo', '') or '–')}{(' · copie: ' + html.escape('/'.join(p['famiglia'].rsplit('/', 2)[-2:]))) if p.get('famiglia') else ''}</figcaption></figure>
 <dl class="proposta">
  <dt>Documento proposto (generato in automatico, non verificato)</dt><dd>{proposta}</dd>
  <dt>Segnatura</dt><dd>{html.escape(p.get('segnatura', '') or doc.get('segnatura', '') or 'non indicata')}</dd>
  <dt>Punteggio e regola</dt><dd>{html.escape(str(p.get('punteggio') or '–'))} · {html.escape(p.get('regola', '') or '–')}</dd>
  <dt>Motivo</dt><dd>{html.escape(p.get('motivo', '') or '–')}</dd>
  <dt>Stato</dt><dd>{html.escape(p.get('verificato', 'no') or 'no')}</dd>
 </dl>
 <div class="campi">
  <label>Esito<select id="esito-{n}" onchange="salva({n})">{opzioni}</select></label>
  <label>Documento giusto (se la proposta è sbagliata)<input id="documento-{n}" list="documenti" oninput="salva({n})"></label>
  <label>Note<textarea id="note-{n}" rows="2" oninput="salva({n})"></textarea></label>
  <button type="button" onclick="gruppo({n})" title="Copia esito e documento sulle altre foto dello stesso gruppo di scatti, o copie di questa, che non hanno un esito">Applica al gruppo e alle copie</button>
 </div>
</section>""")
    js = JS % {"id": json.dumps(id_), "foto": json.dumps(meta)}
    return f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conferma degli abbinamenti · {html.escape(titolo)}</title><style>{CSS}</style></head>
<body>
<header><h1>Conferma degli abbinamenti foto-documento · {html.escape(titolo)}</h1>
<label>Verificato da<input id="firmato_da" autocomplete="name" placeholder="nome e cognome"></label>
<label>Data<input id="data" type="date" value="{html.escape(data)}"></label>
<label>Mostra<select id="filtro"><option value="tutte">tutte</option><option value="aperte">senza esito</option>
<option value="deboli">senza esito e sotto il punteggio</option><option value="senza">senza proposta</option>
<option value="fatte">con esito</option></select></label>
<label>Punteggio<input id="soglia" type="number" min="0" max="1" step="0.05" value="0.7" style="width:5rem"></label>
<span id="conteggio"></span>
<button id="esporta" type="button">Esporta le firme (CSV)</button></header>
<p class="avviso">Le proposte sono generate da un programma (cartella, nome, ora di scatto, impronte delle
immagini) e <strong>non sono verificate</strong>; il programma non legge il testo delle foto. Una foto vale
come verificata solo con l'esito scelto e il tuo nome: il CSV esportato si unisce alle proposte con
<code>{html.escape(comando_unione)} firme-{html.escape(id_)}.csv</code>. Le scelte restano nel browser finché non esporti.</p>
<datalist id="documenti">{datalist}</datalist>
<main>{''.join(blocchi)}</main>
<script>{js}</script></body></html>
"""
