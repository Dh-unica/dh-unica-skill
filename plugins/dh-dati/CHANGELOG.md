# Changelog: dh-dati

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.3.0] - 2026-12-08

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
  manifesto in `assets/`. 43 test sulle parti senza Blender (issue Villasor #210).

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
