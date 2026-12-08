# Modelli dei commenti

Ogni commento si apre con la firma: ruolo, tipo di commento e, per gli agenti, il modello. Per esempio
`**archivista** · avvio · Claude Sonnet 5.5`. Il comando `attivita.py commento <issue> <tipo>` prepara la
bozza con firma, branch, file toccati e commit; le sezioni da completare restano segnate.

## Avvio

Quando l'issue passa a «In Progress».

```markdown
**archivista** · avvio · Claude Sonnet 5.5

**Branch:** `feat/7-trascrizioni`
**Fonti:** `fonti/cartella/` (cinque file .doc)

**Passi previsti**
1. Conversione dei .doc in testo, senza correggere il testo
2. Un file Markdown per documento, con segnatura, data, lingua, checksum
3. Controllo a mano del documento che non si converte in automatico
```

## Avanzamento

A ogni passo che conta, e comunque a fine sessione se l'attività resta aperta.

```markdown
**archivista** · avanzamento · Claude Sonnet 5.5

**Fatto:** convertiti quattro documenti su cinque con `soffice --headless --convert-to txt`.

**Risultato:** 2.034 parole, 1.210 parole, …

**Problema:** il quinto .doc è un'immagine incollata in Word: niente testo da estrarre.
Tentato `pdftotext` sull'esportazione PDF: vuoto. Si trascrive a mano o con OCR.

![Il documento aperto in LibreOffice](https://github.com/…/blob/<sha>/docs/attivita/7/doc.png?raw=true)
```

Il tentativo fallito si scrive sempre: serve a non rifarlo e alle stime dei tempi.

## Chiusura

Prima di aprire la PR, o insieme.

```markdown
**archivista** · chiusura · Claude Sonnet 5.5

**Fatto quando** (dall'issue): i cinque documenti sono in `raw/` e le discrepanze annotate. ✔

**Prodotti:** `raw/documenti/…` (link al commit)
**Verifica:** confronto riga per riga di 20 righe a campione con il .doc; nessuna differenza.
**Dubbi aperti:** #nn, #nn
**Tempo:** circa 1 h 20 min di lavoro dell'agente, 15 min di controllo umano
**AI:** conversione con LibreOffice (nessuna AI); metadati compilati da Claude e controllati a mano
**PR:** #nn
```

La riga «Tempo:» serve al comando `documentazione`, che la cerca nel commento di chiusura; la riga «AI:» dichiara l'uso dell'AI.

## Screenshot

Ogni risultato che si vede va mostrato nell'issue: pagine e interfacce, render, fotogrammi, grafici,
confronti prima e dopo. Per un risultato solo testuale va un estratto nel commento (una tabella, alcune
righe del file).

`gh` non carica allegati: le immagini stanno nel repository, in `immagini.cartella` (default
`docs/attivita/<issue>/`), larghe al massimo `immagini.larghezza_max` pixel, sotto gli 800 KB.

```bash
attivita.py immagine 7 ~/schermata.png --nome doc-libreoffice       # prepara l'immagine
git add docs/attivita/7/ && git commit -m "docs: screenshot per #7" && git push
attivita.py link docs/attivita/7/doc-libreoffice.png --alt "Il documento aperto in LibreOffice"
```

L'indirizzo usa il commit, non il branch: resta valido dopo il merge e la cancellazione del branch, e nel
repository privato si vede solo da chi ha accesso. Se il `.gitignore` esclude le immagini, aggiungi
l'eccezione per quella cartella.

Regole per le immagini: PNG per schermate e testi, JPG (`--jpg`) per foto e render; nome che dice che cosa
mostra; testo alternativo su ogni immagine; le immagini generate in automatico lo dichiarano; niente dati
personali di persone viventi. Per le pagine locali serve `python3 -m http.server`: le pagine `file://`
vengono bianche negli screenshot.
