---
name: conversione-modelli-3d
description: >-
  Converte i modelli 3D di una ricerca (COLLADA esportato da SketchUp, o glTF) in GLB leggeri per il web con
  Blender 4.5, uno dopo l'altro, e consegna per ogni modello il GLB, l'inventario CSV, un render di controllo a
  tratto e un rapporto con i tempi e i triangoli prima e dopo; più un rapporto unico dei componenti di terzi
  (3D Warehouse) trovati in tutti i modelli e il confronto del GLB con l'inventario o con un GLB già consegnato.
when_to_use: >-
  Quando una ricerca ha più modelli SketchUp o COLLADA da portare sul web: "converti tutte le fasi del
  castello in GLB", "fammi il GLB del villaggio senza stanze", "quali componenti del 3D Warehouse ci sono nei
  modelli?", "il GLB del sito coincide con l'inventario?", "rifai la fase 4 e dimmi se è uguale a quella
  consegnata"; oppure invoca /dh-dati:conversione-modelli-3d. Non per disegnare o ricostruire geometrie
  (le ricostruzioni sono ipotesi di chi ricerca), non per decidere le licenze, non per modelli senza
  Blender 4.5 sulla macchina.
argument-hint: "[cartella del progetto con i modelli .dae o .skp]"
---

# /dh-dati:conversione-modelli-3d

Porta i modelli 3D di una ricerca (di norma `.skp` di SketchUp, esportati in COLLADA) a **GLB leggeri per il
web**, in serie e in modo ripetibile. Per ogni modello scrive nella cartella di lavoro il GLB, l'inventario, i
render a tratto e un `rapporto.json`; alla fine un rapporto unico dei componenti di terzi e il confronto con
quanto è già stato consegnato. Lavora a bozze: non scrive nel sito né nelle fonti del progetto.

## Regole (non negoziabili)

1. **Si chiede, non si indovina.** Ogni scelta variabile (quali modelli, quale versione di un file, area
   dell'edificio, componenti da togliere, budget di peso) passa da `AskUserQuestion`, con un'opzione
   «(Consigliata)» motivata. Se la risposta è già nella richiesta, la riporti nel riepilogo.
2. **Gli originali non si toccano.** I `.skp` e i `.dae` si leggono e basta; le uscite vanno in una cartella
   di lavoro fuori da Git, mai nel sito o nelle fonti (`raw/`). Chi consegna un GLB al sito lo copia dopo
   il confronto, a mano.
3. **Le ricostruzioni sono ipotesi.** Il modello non si disegna né si corregge: l'AI non genera geometrie,
   texture o immagini del passato. Il render è a tratto, a colori piatti.
4. **Se si semplifica, lo si dice.** Quando la pipeline decima le mesh o toglie oggetti, il rapporto, i
   metadati del GLB (`asset.extras.semplificata`) e ogni didascalia scrivono «semplificata» con i triangoli
   prima e dopo. Mai «la geometria non viene modificata» se non è vero.
5. **Il nord si dichiara.** Se il modello non lo indica (il COLLADA di SketchUp non lo porta) lo dicono i
   metadati del GLB e il rapporto.
6. **Le licenze non le decide la skill.** Il rapporto dei terzi riporta nome, segnali di sospetto, istanze e
   posizione; la licenza è quella scritta da una persona nel manifesto, altrimenti «non nota». Decidere se un
   componente si pubblica spetta a chi ha i diritti.
7. **Il generato in automatico è etichettato** come non verificato finché una persona non l'ha controllato.
8. **Un Blender alla volta**, in background (`blender -b`), senza GPU. Blender 4.5 LTS: la serie 5 non
   importa più COLLADA, non aggiornarlo.
9. Gli script si lanciano con `python3 -I ${CLAUDE_SKILL_DIR}/scripts/<script>.py`; quelli Blender con
   `blender -b --python ${CLAUDE_SKILL_DIR}/scripts/converti_modello.py -- …`.

## Domande all'avvio

1. **Dove sono i modelli** (cartella dei `.skp` o dei `.dae`) e dove sta il progetto (radice del repository).
2. **Quali modelli e in quale modalità**: «con stanze» (la pipeline del progetto, con volumi e livelli; la
   scrive il progetto) o «senza stanze» (un modello intero, per villaggi e fasi senza stanze nominate).
3. **Quale versione** di un modello se ci sono più file (es. due versioni della stessa fase): la scelta
   spetta agli autori, tu la riporti nella configurazione.
4. **Budget di peso** per il mobile (proposta: GLB sotto 3 MB e al massimo 150.000 triangoli) e se togliere gli
   oggetti sparsi fuori dall'edificio (serve un'area misurata: vedi `references/pipeline.md`).
5. **Componenti di terzi**: prefissi dei nomi da togliere dal GLB in via prudenziale e licenze già verificate da
   una persona (se non ce ne sono, restano «non nota»).
6. **Esiste già un GLB consegnato** da usare come riferimento del confronto?

## Procedura

1. **Prerequisiti.** `blender --version` deve dire 4.5 (LTS). Se i modelli sono `.skp` e mancano i `.dae`,
   serve l'esportazione da SketchUp (nel progetto: un container Docker con Wine e SketchUp Make 2017); la skill
   non la fornisce. Per l'albero JSON dei componenti serve lo script Ruby di esportazione del progetto.
2. **Configurazioni.** Per ogni modello un JSON (modello in `${CLAUDE_SKILL_DIR}/assets/modello-senza-stanze.json`,
   spiegato in `references/pipeline.md`) e un manifesto della serie
   (`${CLAUDE_SKILL_DIR}/assets/serie-modelli.json`: lo copi nel progetto e lo adatti). I valori di un progetto
   stanno lì, mai negli script.
3. **Controllo e prova a vuoto.**
   ```bash
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/serie_modelli.py --manifesto <serie.json> --radice <progetto> --elenco
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/serie_modelli.py --manifesto <serie.json> --radice <progetto> --tutte --dry-run
   ```
   `--elenco` controlla il manifesto e dice se i file sorgente ci sono; `--dry-run` stampa i comandi Blender.
4. **Serie.**
   ```bash
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/serie_modelli.py --manifesto <serie.json> --radice <progetto> --tutte
   # oppure un modello solo: --solo villaggio-1
   ```
   Per ogni modello scrive `<cartella_lavoro>/<id>/` (GLB, `inventario.csv`, render PNG, `rapporto.json`,
   `blender.log`); alla fine `serie-rapporto.md` (tempi, memoria, triangoli prima e dopo, confronti) e
   `rapporto-terzi.md`. Esce con 1 se un modello fallisce o un confronto con il riferimento non coincide.
5. **Confronto con quanto è già consegnato** (se il manifesto indica un `riferimento`, lo fa la serie). Da solo:
   ```bash
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/confronto_glb.py --glb nuovo.glb --inventario nuovo.csv \
       --con consegnato.glb --con-inventario consegnato.csv
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/confronto_glb.py --glb <cartella dei GLB> --inventario <cartella dei CSV>
   ```
   Un GLB rigenerato cambia in `asset.extras` (commit, data): il confronto dice se i file sono identici byte
   per byte e, se no, se il contenuto (JSON senza `asset.extras` e chunk binario) è lo stesso. Se non lo è, spiega
   perché: non si dichiara «identico» un file che non lo è.
6. **Rapporto dei terzi.** `rapporto-terzi.md` elenca i componenti sospetti di tutti i modelli: leggilo con
   `references/rapporto-terzi.md` e portalo a chi decide. Per rifarlo senza Blender:
   `serie_modelli.py --solo-rapporti`.
7. **Render di controllo.** Apri almeno un render per modello (`<id>_angolo.png`, `<id>_pianta.png`) e, se c'è
   un fotogramma del render originale, affiancalo: serve a vedere se la conversione ha perso qualcosa.
8. **Verifica.** `python3 -m pytest -q tests/test_conversione_modelli_3d.py` (nel marketplace) per le parti
   senza Blender; la prova reale è la serie stessa con i confronti.

## Output per l'utente

Riporta: i modelli convertiti con tempo, memoria e dimensione del GLB; per ognuno i triangoli prima e dopo
con la parola «semplificata» quando serve; l'esito del confronto con il GLB consegnato (identico byte per
byte, uguale nel contenuto con la spiegazione della differenza, o diverso); i componenti di terzi trovati con la
nota che le licenze non sono decise; i file prodotti (percorsi assoluti) e i punti aperti. Il nord non indicato
va scritto.

I file della skill si richiamano con `${CLAUDE_SKILL_DIR}/…`; quelli condivisi del plugin con
`${CLAUDE_PLUGIN_ROOT}/…`.
