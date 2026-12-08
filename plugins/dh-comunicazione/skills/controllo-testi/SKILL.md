---
name: controllo-testi
description: >-
  Controlla i testi visibili di file HTML, JS e Markdown con le regole di una configurazione JSON del progetto: parole e formule da segnalare, gergo da tenere fuori dallo schermo, termini da spiegare al pubblico. Riporta file, riga, regola e messaggio, anche in JSON.
when_to_use: >-
  Quando l'utente chiede «controlla i testi del sito», «ripassa il lessico prima di mandare le slide»,
  «c'è gergo sullo schermo?», «lancia il controllo dei testi», oppure invoca /dh-comunicazione:controllo-testi.
  Non usarla per riscrivere i testi, per correggere la grammatica o per controllare le citazioni verso le
  fonti: riporta i rilievi di regole che il progetto ha già deciso.
argument-hint: "[--config FILE] [--json] [--solo ID] [--avvisi-come-errori] [file ...]"
---

# /dh-comunicazione:controllo-testi

Legge il testo che un lettore vede in file HTML, JS e Markdown e lo confronta con le regole di una
configurazione JSON del progetto. Riporta file, riga, regola e messaggio; con `--json` lo stesso elenco in
JSON; esce con 1 se c'è un rilievo di gravità «errore». Non modifica nulla.

## Regole (non negoziabili)

1. **Ogni scelta variabile si chiede all'utente** con `AskUserQuestion` (massimo 4 domande per chiamata),
   proponendo un'opzione «(Consigliata)». Mai decidere al suo posto.
2. **Credenziali fuori dalla chat**: la skill non ne usa.
3. **Livello: sola lettura.** I rilievi si riportano, non si correggono senza che l'utente lo chieda. Un
   rilievo è una proposta di lettura, non un verdetto: le regole sono del progetto, non della skill.
4. **Nessuna parola di un progetto nel codice.** Lessico, gergo e glossario stanno nella configurazione
   del progetto (`controllo-testi.json`); la skill non ne aggiunge di suoi.
5. **Git**: un branch per ogni task, commit convenzionali, pull request. Mai commit diretti su `main`.
6. Testi per l'utente in italiano corretto, con gli accenti. Conteggi e rilievi si copiano dall'uscita del
   comando, non dal ricordo.

## Domande all'avvio

1. **Dov'è la configurazione?** Se manca `controllo-testi.json` nella radice, chiedere se crearla da
   `${CLAUDE_SKILL_DIR}/assets/controllo-testi.esempio.json` (Consigliata) o dove si trova.
2. **Che cosa controllare?** Tutti gli insiemi della configurazione (Consigliata) o solo alcuni file.
3. **Gli avvisi fanno fallire il controllo?** No, solo gli errori (Consigliata per i testi in lavorazione);
   sì, con `--avvisi-come-errori`, per un controllo prima della consegna.

## Procedura

1. Dalla radice del progetto: `python3 ${CLAUDE_SKILL_DIR}/scripts/controllo_testi.py` (opzioni:
   `--config FILE`, `--radice DIR`, `--json`, `--solo ID` ripetibile, `--avvisi-come-errori`, e file
   espliciti in coda).
2. Per ogni rilievo leggere la riga nel file: se la regola ha una fonte (`fonte`) citarla; distinguere i
   rilievi veri dai falsi positivi, e per i falsi positivi proporre di cambiare la regola nella
   configurazione (per esempio un'esclusione), non di ignorarli a voce.
3. La configurazione è documentata nel README del plugin: `insiemi` (file, esclusioni, gruppi di regole),
   `regole` (modello, `flags`, `messaggio`, `gravita`, `fonte`, `citazioni`, `vicino`, `senza`,
   `tranne`, `distanza`, `tipi`) e `glossario` (termine, spiegazione). La skill controlla che la configurazione sia
   valida prima di leggere i file.

I file della skill si richiamano con `${CLAUDE_SKILL_DIR}/…`; quelli condivisi del plugin con
`${CLAUDE_PLUGIN_ROOT}/…`.

## Output per l'utente

Il numero di rilievi (errori e avvisi), per ogni file l'elenco `riga · regola · messaggio`, e le azioni
proposte: quali correggere nel testo, quali sono falsi positivi da togliere dalla configurazione. Mai
correggere i testi senza che l'utente lo chieda.
