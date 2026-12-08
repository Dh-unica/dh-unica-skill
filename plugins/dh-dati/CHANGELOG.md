# Changelog: dh-dati

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.4.1] - 2026-12-08

### Aggiunto
- `trascrizione-video`: chiave comune `escludi` nella configurazione (nomi o schemi di file mai proposti come
  candidati delle scene, per tutti i capitoli), che si somma agli `escludi` del capitolo.

### Modificato
- `trascrizione-video`: `escludi` accetta schemi `fnmatch` (`corredo-*.mp4`) oltre ai nomi esatti, che si
  comportano come prima. Serve a non usare come candidati i montaggi degli altri capitoli (Dh-unica/villasor_casa_castello#165).

## [1.4.0] - 2026-12-08

### Aggiunto
- Skill `conversione-modelli-3d`: porta in serie i modelli 3D di una ricerca (COLLADA di SketchUp o glTF) a GLB
  leggeri per il web con Blender 4.5. `serie_modelli.py` lancia un Blender alla volta su un manifesto JSON
  (`--tutte`, `--solo`, `--elenco`, `--dry-run`), misura tempo e memoria e confronta il risultato con un GLB e un
  inventario già consegnati; `converti_modello.py` (Blender) converte un modello intero «senza stanze»
  (componenti di terzi tolti, oggetti sparsi tolti se c'è un'area, mesh ridotte, colori piatti, GLB con Draco,
  inventario, render a tratto, `rapporto.json`) e dichiara «semplificata» con i triangoli prima e dopo e il nord
  non indicato; `terzi_modelli.py` scrive il rapporto unico dei componenti di terzi (nome, segnali, istanze,
  posizione, licenza se nota: non le decide); `confronto_glb.py` confronta un GLB con l'inventario e due GLB tra
  loro (identici byte per byte, o uguali nel contenuto tranne `asset.extras`). Modelli di configurazione e di
  manifesto in `assets/`. Un solo giro alla volta per cartella di lavoro (blocco `.serie.lock`); `esporta_env` per
  le variabili dell'esportazione di un modello (es. esportazione senza istanze); il rapporto dei terzi avvisa
  quando i prefissi da togliere corrispondono a componenti in uso ma la pipeline non ha tolto nulla (nodi senza
  nome). 48 test sulle parti senza Blender (issue Villasor #210).

## [1.3.2] - 2026-12-08

### Corretto
- `abbinamento-immagini`: `--media` con un percorso relativo (`--media .`) non fa più fallire `proponi` con
  «is not in the subpath»: il percorso si risolve appena letto (issue #22).

## [1.3.1] - 2026-12-08

### Aggiunto
- `trascrizione-video`: `sostituzioni` nella configurazione (comuni e per capitolo): coppie
  «sbagliato»: «giusto» applicate dopo Whisper, a parole intere, per i nomi propri che il glossario non
  basta a far scrivere bene. Ogni coppia è contata e annotata nell'intestazione del Markdown, nelle `NOTE`
  del WebVTT e nel rapporto; la trascrizione resta «generato in automatico, non verificato» (issue #11).

### Corretto
- `trascrizione-video`: `capitolo.py --unisci` si ferma con un errore che elenca gli esiti ammessi
  (conferma, corretto, nessuno) se una firma ne ha uno diverso, invece di ignorarla senza avviso; gli
  errori delle firme escono con codice 2 e senza traccia dello stack (issue #11).

### Documentato
- Nel README: lo scarto sul taglio 7/8 del capitolo 04 (un movimento del modellino 3D, non la dissolvenza) e il tempo del passo
  `scene` con e senza indice delle impronte (issue #11).

## [1.3.0] - 2026-12-08

### Aggiunto
- Skill `abbinamento-immagini`: propone a quale documento e segnatura appartiene ogni foto (registro dei
  documenti, cartella-fascicolo, doppioni per impronta, sequenza per ora di scatto), con punteggio e motivo
  e `verificato=no`; `misura` (leave-one-out sui casi noti), pagina statica di conferma con la foto accanto
  alla proposta e `unisci`, che si ferma con un errore, senza scrivere, se una conferma ha un esito non
  ammesso, manca della firma o cita un documento sconosciuto (il difetto di `foglio.py --unisci`,
  dh-unica-skill#11). Nessuna lettura del testo delle foto, nessun ritocco delle immagini.
- Modulo condiviso `scripts/indice_immagini.py` (impronte dHash/pHash, ORB, cache): estratto da
  `trascrizione-video/scripts/riconosci.py`, che lo importa e si comporta come prima.

## [1.2.1] - 2026-12-08

### Corretto
- `ingresso-fonti`: `catalogo.py --controlla` non chiede più `--selezione` (i percorsi si leggono dal CSV);
  la SKILL.md mostra il comando completo del controllo (issue #12).

## [1.2.0] - 2026-12-08

### Aggiunto
- Skill `trascrizione-video`: un comando per capitolo video (`capitolo.py`) che converte in H.264,
  trascrive con Whisper in locale (Markdown con i minuti e WebVTT), confronta il parlato con il copione,
  propone i candidati delle immagini e delle riprese in ogni scena, rifà il video con la sola voce se
  serve, scrive un rapporto per video e un foglio di controllo HTML da firmare. `--tutti` lancia tutti i
  capitoli e riprende da dove si era fermato. Configurazione JSON per progetto; test sulle parti pure.

## [1.1.0] - 2026-12-08

### Aggiunto
- Skill `ingresso-fonti`: porta il materiale di una ricerca passata in fonti riusabili. `catalogo.py`
  (catalogo CSV con impronte SHA-256, durata e codec, idempotente, con `--controlla`) e
  `converti_testi.py` (un Markdown per riga di un manifesto CSV, con intestazione YAML configurabile,
  `--solo` e `--verifica`; testo mai corretto). Generalizzati dagli strumenti del progetto
  *Villasor, dal DVD al web*.

## [1.0.0] - 2026-10-10

### Aggiunto
- Skill `pubblicazione-dataset`, portata nello standard DH dalla skill `dh-pubblica-dataset` del
  progetto *Almanacco della Sardegna* (commit `00a40b4`, già collaudata): metodo in sette fasi,
  riferimenti, script (profilo dati, testo da PDF, download Zenodo, controllo privacy), modelli per
  WordPress, istruzioni del revisore critico.

### Modificato
- Frontmatter diviso in `description` e `when_to_use`; regole e domande all'avvio esplicite; percorsi
  relativi a `${CLAUDE_SKILL_DIR}`. Valutazioni e cartelle di lavoro restano nel progetto d'origine.
