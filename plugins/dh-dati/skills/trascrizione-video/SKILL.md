---
name: trascrizione-video
description: >-
  Da un capitolo video di una ricerca passata (un DVD, una registrazione di archivio) produce, con un
  solo comando per capitolo, la trascrizione con Whisper in locale, i sottotitoli WebVTT, il confronto
  con il copione (frasi uguali, diverse, mancanti, con i minuti), i candidati delle immagini e delle
  riprese che compaiono in ogni scena, la versione con la sola voce se la musica non è riutilizzabile,
  un rapporto per video e un foglio di controllo in HTML da firmare. Tutto è in bozza e non verificato.
when_to_use: >-
  Quando qualcuno chiede di trascrivere un video o i capitoli di un DVD, di fare i sottotitoli, di
  confrontare il parlato con il copione, di capire quali documenti o immagini compaiono in ogni scena, di
  lanciare la stessa catena su tutti i capitoli, o invoca /dh-dati:trascrizione-video. Non per call e
  riunioni (usa la skill di trascrizione delle call), non per montare o ritagliare video, non per
  correggere il testo: il confronto elenca le differenze e non le risolve.
argument-hint: "[configurazione.json] [id-capitolo | --tutti]"
---

# /dh-dati:trascrizione-video

Porta ogni capitolo video di una ricerca passata da «file di un archivio» a «bozze pronte per la
verifica di una persona»: parlato trascritto, sottotitoli, differenze dal copione, scene con il loro
candidato. La macchina fa i passi uguali per ogni video; il giudizio sulle scene resta a chi firma.

## Regole (non negoziabili)

1. **Si chiede, non si indovina.** Ogni scelta variabile (quali capitoli, quale copione, glossario, dove
   scrivere, se rifare un passo già fatto) passa da `AskUserQuestion` (massimo 4 domande per chiamata),
   con un'opzione «(Consigliata)» motivata. Se la risposta è già nella richiesta, si riporta nel
   riepilogo.
2. **Tutto quello che esce è generato in automatico e non verificato.** Trascrizioni, confronti e
   candidati lo dicono nell'intestazione. Le scene restano `verificato=no` finché una persona non firma
   il foglio di controllo e le firme non si uniscono con `--unisci`: la skill non scrive mai «verificato»
   da sola.
3. **Il confronto con il copione non corregge.** Elenca le differenze (uguale, diversa, mancante, in più)
   con i minuti; correggere il testo o il copione spetta a chi conosce la ricerca.
4. **Gli originali non si toccano.** Video, voci e immagini si leggono soltanto; le uscite vanno in una
   cartella di lavoro scelta dall'utente (di norma fuori da Git, se i media pesano).
5. **Nessun montaggio come candidato.** Se le conversioni dei capitoli stanno nelle cartelle dei candidati, vanno
   escluse con la chiave comune `escludi` (schemi di nome come `corredo-*.mp4`): le scene si abbinano a fonti
   primarie, non ai montaggi degli altri capitoli.
6. **Nessun upscaling e nessuna immagine generata.** La conversione resta alla risoluzione nativa;
   l'AI trascrive e propone, non inventa immagini né voci.
7. **Glossario e sostituzioni si dichiarano.** Le parole suggerite a Whisper (nomi propri, toponimi) sono
   scritte nella configurazione e nell'intestazione della trascrizione. Se il glossario non basta («Vilasor»
   per «Villasor»), le `sostituzioni` della configurazione correggono dopo la trascrizione, a parole
   intere: ogni coppia è annotata con il numero di occorrenze nel Markdown, nel WebVTT e nel rapporto, e
   la trascrizione resta automatica e non verificata.
8. Testi per l'utente in italiano corretto, con gli accenti. Niente credenziali: la skill non ne usa.

## Domande all'avvio

Chiedi solo quello che non è già chiaro dalla richiesta o dalla configurazione.

1. **Configurazione**: esiste già un file di configurazione JSON del progetto? Se no, si crea dal modello
   in `${CLAUDE_SKILL_DIR}/assets/configurazione-modello.jsonc` (formato in
   `${CLAUDE_SKILL_DIR}/references/configurazione.md`).
2. **Capitoli**: uno, alcuni o tutti (`--tutti`)? Per ognuno: file video, copione (facoltativo, con la
   riga del titolo e quella del capitolo successivo), glossario, se serve la versione con la sola voce
   (e in tal caso il file della voce e i tratti di ritardo), cartelle delle immagini e dei video
   candidati.
3. **Dove scrivere** le uscite e dove stanno i media se sono fuori dal repository (`--uscita`, `--media`).
4. **Prima prova**: lanciare prima `--elenco` (a vuoto) e poi l'esecuzione? (Consigliata: sì.)

## Procedura

1. **Verifica i prerequisiti**: `ffmpeg`, `ffprobe`, `uv`, `python3`; per Whisper una GPU NVIDIA
   (altrimenti va sulla CPU, molto più lenta). Il primo avvio scarica le librerie e il modello large-v3.
2. **Prepara o controlla la configurazione** con l'utente; non scrivere percorsi indovinati.
3. **Prova a vuoto**: `python3 ${CLAUDE_SKILL_DIR}/scripts/capitolo.py --config <file> <id> --elenco`
   dice quali passi farebbe e perché.
4. **Esegui**: `python3 ${CLAUDE_SKILL_DIR}/scripts/capitolo.py --config <file> <id>` (o `--tutti`). I
   passi sono: conversione H.264 (deinterlaccio solo se `idet` supera il 15%), trascrizione e WebVTT,
   confronto con il copione, candidati delle scene, versione con la sola voce, foglio di controllo,
   rapporto. Un passo con uscite aggiornate e stessi parametri si salta; `--forza --passi a,b` lo rifà.
   Se un capitolo si ferma per un errore, `--tutti` passa al successivo e si riprende rilanciando.
5. **Leggi il rapporto** (`rapporto.md` in ogni cartella di capitolo, `riepilogo.md` per `--tutti`):
   durate, tempo di ogni passo, numero di scene, scarti dal copione. Riporta all'utente i numeri, non un
   «tutto bene».
6. **Foglio di controllo**: indica a chi verifica di aprire `foglio-controllo.html` nel browser, scegliere
   l'esito scena per scena (candidato giusto, sbagliato con il file giusto, nessun file da abbinare),
   scrivere il nome ed esportare `firme-<id>.csv`. Poi:
   `capitolo.py --config <file> <id> --unisci firme-<id>.csv` scrive `scene-firmate.csv`: solo le scene
   con esito e firma diventano «persona: Nome, data». Un esito che non è tra quelli ammessi (conferma,
   corretto, nessuno) ferma l'unione con un errore che li elenca. Il file automatico `scene.csv` non cambia.
7. **Git**, se il lavoro sta in un repository: un branch per task, commit convenzionali, mai su `main`;
   i media e le cartelle di lavoro non si committano.

## Output per l'utente

Riepilogo breve:
- capitoli elaborati e passi eseguiti o saltati, con i tempi (s per minuto di video);
- numeri del confronto con il copione (uguali, diverse, mancanti, in più) e delle scene (totale, con
  candidato, verificate);
- dove sono `trascrizione.md`, `sottotitoli.vtt`, `confronto-copione.md`, `scene.csv`,
  `foglio-controllo.html` e `rapporto.md`;
- che cosa resta a una persona: ascoltare, firmare il foglio, sciogliere le differenze dal copione.
Ricorda che nulla è verificato finché non c'è una firma.
