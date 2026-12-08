---
name: controllo-anteprima
description: >-
  Controlla nel browser le pagine di un sito statico prima di pubblicarlo: errori nella console e risposte 4xx/5xx (favicon compresa), scorrimento orizzontale su telefono, collegamenti relativi che non si aprono in una scheda nuova, testi sotto una soglia e contrasti (axe-core), pagina senza WebGL, rapporto d'aspetto del video, misure senza «circa». Produce anche le schermate desktop e mobile di ogni pagina e il confronto del testo e dei collegamenti tra due anteprime.
when_to_use: >-
  Quando l'utente chiede «controlla l'anteprima», «prova le pagine nel browser», «fai le schermate del sito
  su desktop e telefono», «cosa è cambiato nel testo delle pagine rispetto a prima?», «il sito si apre su un
  telefono?», oppure invoca /dh-siti:controllo-anteprima. Non usarla per controllare il testo dei sorgenti
  (lo fa controllo-testi), per provare un sito già pubblicato con login o per misurare le prestazioni.
argument-hint: "[--config FILE] [--anteprima CARTELLA] [--pagina NOME] [--solo CONTROLLO] [--schermate CARTELLA] [--confronta PRIMA DOPO]"
---

# /dh-siti:controllo-anteprima

Apre ogni pagina di un'anteprima con un browser vero (`playwright-cli`), legge quello che il browser mostra e lo
confronta con le regole di una configurazione JSON del progetto. Riporta pagina, controllo, gravità e
messaggio; esce con 1 se c'è un errore. Non modifica il sito: scrive solo le schermate, se le chiedi.

## Regole (non negoziabili)

1. **Ogni scelta variabile si chiede all'utente** con `AskUserQuestion` (massimo 4 domande per chiamata),
   proponendo un'opzione «(Consigliata)». Mai decidere al suo posto.
2. **Credenziali fuori dalla chat**: la skill non ne usa; non apre siti con login.
3. **Livello: sola lettura.** I rilievi si riportano, non si correggono senza che l'utente lo chieda. Se il
   controllo trova errori veri nel sito, si elencano; non si correggono di nascosto.
4. **Nessuna parola di un progetto nel codice.** Pagine, soglie, regole e gravità stanno nella
   configurazione del progetto (`controllo-anteprima.json`).
5. **Browser: solo `playwright-cli`**, lanciato da una cartella temporanea fuori dal progetto (lo fa lo
   script). Mai gli strumenti MCP di Playwright, che aprono finestre. Il sito si serve con il server locale
   che lo script avvia da sé: le pagine `file://` vengono bianche.
6. **Git**: un branch per ogni task, commit convenzionali, pull request. Mai commit diretti su `main`.
7. Testi per l'utente in italiano corretto, con gli accenti. Conteggi e rilievi si copiano dall'uscita del
   comando, non dal ricordo.

## Domande all'avvio

1. **Dov'è la configurazione?** Se manca `controllo-anteprima.json` nella radice (o dove la indica il
   progetto), chiedere se crearla da `${CLAUDE_SKILL_DIR}/assets/controllo-anteprima.esempio.json`
   (Consigliata) o dove si trova.
2. **Quale anteprima?** La cartella della configurazione (Consigliata) o un'altra; se non è stata preparata, dirlo e
   chiedere come prepararla (il comando lo sa il progetto: la skill non lo conosce).
3. **Che cosa fare?** Tutti i controlli (Consigliata); solo alcuni (`--solo`); le schermate (`--schermate`);
   il confronto tra due anteprime (`--confronta`): in quel caso chiedere dove sta la cartella «prima».
4. **Gli avvisi fanno fallire il controllo?** No, solo gli errori (Consigliata per le pagine in lavorazione); sì, con
   `--avvisi-come-errori`, per un controllo prima della consegna.

## Procedura

1. Controlli: `python3 ${CLAUDE_SKILL_DIR}/scripts/controllo_anteprima.py --radice <progetto> --config <file>`
   (opzioni: `--anteprima DIR`, `--pagina NOME` e `--solo CONTROLLO` ripetibili, `--json`,
   `--avvisi-come-errori`). I controlli sono `console`, `http`, `icona`, `scorrimento`, `collegamenti`,
   `testo-piccolo`, `contrasto`, `senza-webgl`, `video`, `misure`.
2. Schermate: `--schermate CARTELLA` scrive `<pagina>-desktop.png` e `<pagina>-mobile.png` (con
   `--movimento-ridotto` anche le versioni `-ridotto`, con `prefers-reduced-motion`) e, per le pagine che
   hanno `stati` nella configurazione, una schermata per ogni stato (per esempio una stanza selezionata).
3. Confronto: `--confronta PRIMA DOPO` serve le due cartelle, estrae testo e collegamenti di ogni pagina e
   dice che cosa cambia (righe tolte `-` e aggiunte `+`, collegamenti persi e nuovi), ignorando i richiami
   interni come `#nota-3`. Esce con 1 se c'è una differenza.
4. Per ogni rilievo leggere la pagina: distinguere i rilievi veri dai falsi positivi e per questi proporre di
   cambiare la configurazione (`ignora`, `gravita`, un'azione in più), non di ignorarli a voce. Un rilievo è
   una proposta di lettura, non un verdetto. La configurazione è documentata nel README del plugin.
5. Le schermate che servono come prova in una issue si preparano con gli strumenti del progetto (qui la
   skill si ferma ai file PNG).

I file della skill si richiamano con `${CLAUDE_SKILL_DIR}/…`; quelli condivisi del plugin con
`${CLAUDE_PLUGIN_ROOT}/…`.

## Output per l'utente

Il numero di pagine controllate, il tempo, il numero di errori e di avvisi, per ogni pagina l'elenco
`gravità controllo: messaggio [dettaglio]` e le azioni proposte (che cosa correggere nel sito, che cosa
cambiare nella configurazione). Per le schermate, l'elenco dei file e il tempo. Per il confronto, le
differenze per pagina oppure «nessuna differenza» con i totali.
