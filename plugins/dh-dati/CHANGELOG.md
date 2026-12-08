# Changelog: dh-dati

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.2.2] - 2026-12-08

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
