---
name: documentazione-attivita
description: >-
  Racconta le attività nelle issue di GitHub con commenti firmati e screenshot, tiene PLAN.md allineato alle issue e controlla che il lavoro sia documentato.
when_to_use: >-
  Quando l'utente chiede di documentare un'attività nell'issue, di preparare il commento di avvio,
  avanzamento o chiusura, di allegare uno screenshot a un'issue, di mettere un'issue «in corso» o «fatta»
  nel progetto GitHub, di allineare il piano alle issue o di verificare che le attività siano documentate;
  oppure quando invoca /dh-progetti:documentazione-attivita. Non usarla per creare le issue né per
  scrivere codice: racconta il lavoro, non lo fa.
argument-hint: "[init | stato <issue> <stato> | commento <issue> <tipo> | immagine | link | documentazione | piano | annulla]"
---

# /dh-progetti:documentazione-attivita

Fa raccontare nelle issue di GitHub il lavoro di un progetto, di persone e di agenti: commenti firmati
di avvio, avanzamento e chiusura, screenshot, stato nel progetto GitHub, piano allineato alle issue. La
PR descrive le modifiche ai file; l'issue racconta come ci si è arrivati.

## Regole (non negoziabili)

1. **Ogni scelta variabile si chiede all'utente** con `AskUserQuestion` (massimo 4 domande per chiamata),
   proponendo un'opzione «(Consigliata)». Mai decidere al suo posto.
2. **Credenziali fuori dalla chat**: la skill usa il login di `gh` dell'utente (`gh auth login`, con il
   permesso `project` per il progetto). Mai token nel repository o in chat.
3. **Livello: produzione.** Cambia lo stato nel progetto GitHub: prima `--dry-run`, poi il cambio vero,
   che finisce nel registro e si annulla con `annulla`. I commenti li pubblica l'utente (o Claude dopo
   la sua conferma): `commento` prepara solo la bozza.
4. **Git**: un branch per ogni task, commit convenzionali, pull request. Mai commit diretti su `main`.
5. Testi per l'utente in italiano corretto, con gli accenti. Ogni affermazione sullo stato del lavoro si
   copia dall'uscita di un comando, non dal ricordo.

## Domande all'avvio

Se nel repository manca `.dh/progetto.json`:

1. **Proprietario e numero del progetto GitHub** (con `gh project list --owner <owner>` come aiuto).
2. **Campo delle fasi**: quale campo a scelta singola indica la fase, o nessuno.
3. **File del piano**: nessuno, `PLAN.md` o un altro percorso.
4. **Cartella delle immagini**: quella predefinita (Consigliata) o un'altra, con `{issue}`.

Poi, per ogni uso: il numero dell'issue, il ruolo di chi firma e il modello.

## Procedura

Lo strumento è `${CLAUDE_SKILL_DIR}/scripts/attivita.py`, da lanciare dalla radice del repository del
progetto; legge `.dh/progetto.json` (struttura in `${CLAUDE_SKILL_DIR}/assets/progetto.esempio.json`).
Solo Python 3 della libreria standard, `gh` e `git`; `ffmpeg` per ridimensionare le immagini.

1. **Configurazione**: `attivita.py init --owner <owner> --progetto <n> [--campo-fase <nome>]` crea
   `.dh/progetto.json` leggendo campi e opzioni del progetto. Controlla il file prima di proseguire.
2. **Avvio**: `attivita.py stato <issue> in-corso --dry-run` mostra i cambi; senza `--dry-run` li fa
   (una query e una mutation per campo cambiato). Poi `attivita.py commento <issue> avvio --ruolo <r>
   --modello <m>` stampa la bozza con firma, branch, file toccati rispetto alla base e commit: completa
   le sezioni segnate e pubblica con `gh api repos/<repo>/issues/<n>/comments -F body=@bozza.md`.
3. **Avanzamento e chiusura**: stesso comando con `avanzamento` o `chiusura`. I modelli e le regole di
   contenuto stanno in `${CLAUDE_SKILL_DIR}/references/modelli-commenti.md`. Il tentativo fallito si
   scrive sempre; la chiusura dichiara risultato, prodotti, verifica, dubbi, tempo e uso dell'AI.
4. **Screenshot**: `attivita.py immagine <issue> <file> [--nome N] [--jpg]` prepara l'immagine nella
   cartella dell'issue (larghezza massima da configurazione); si committa sul branch; `attivita.py link
   <file> --alt "…"` stampa il Markdown con l'indirizzo del commit, da incollare nel commento. Per un
   risultato solo testuale basta un estratto.
5. **Controllo**: `attivita.py documentazione [--issue N …]` verifica che le issue chiuse o in corso
   abbiano avvio e chiusura firmati, il tempo e almeno un'immagine o un estratto; esce con 1 se manca
   qualcosa. `attivita.py piano [--correggi]` allinea i segni di stato del piano alle issue.
6. **Errore di stato**: `attivita.py annulla --dry-run` mostra l'ultimo cambio registrato, `annulla` lo
   riporta al valore precedente.

I file della skill si richiamano con `${CLAUDE_SKILL_DIR}/…`; quelli condivisi del plugin con
`${CLAUDE_PLUGIN_ROOT}/…`; dati persistenti (cache dei campi, registro dei cambi) in
`${CLAUDE_PLUGIN_DATA}/…`.

## Output per l'utente

Dire che cosa è cambiato (stato, file creati) con il testo esatto dei comandi lanciati, mostrare la
bozza del commento da completare e segnalare le azioni residue: committare le immagini, pubblicare il
commento, aprire la PR. Se `documentazione` o `piano` trovano mancanze, elencarle per issue.
