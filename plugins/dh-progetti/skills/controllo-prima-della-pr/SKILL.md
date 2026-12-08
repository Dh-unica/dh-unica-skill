---
name: controllo-prima-della-pr
description: >-
  Lancia i controlli del progetto prima di aprire una pull request: branch aggiornato, nessuna modifica non committata, piano allineato e i controlli elencati nella configurazione.
when_to_use: >-
  Quando l'utente sta per aprire una pull request o chiede «è tutto a posto prima della PR?», «lancia i
  controlli», «controlla che il branch sia aggiornato», oppure invoca /dh-progetti:controllo-prima-della-pr.
  Non usarla per correggere gli errori che trova né per fare la revisione del codice: riporta l'esito.
argument-hint: "[--rapido] [--fetch] [--solo NOME] [--elenco]"
---

# /dh-progetti:controllo-prima-della-pr

Lancia in ordine i controlli del progetto, riporta esito e tempo di ciascuno e dà un codice d'uscita
diverso da zero se uno fallisce. Non modifica file e non scrive su GitHub.

## Regole (non negoziabili)

1. **Ogni scelta variabile si chiede all'utente** con `AskUserQuestion` (massimo 4 domande per chiamata),
   proponendo un'opzione «(Consigliata)». Mai decidere al suo posto.
2. **Credenziali fuori dalla chat**: i controlli non ne richiedono; l'unico che usa `gh` è `piano`, col
   login già fatto dall'utente.
3. **Livello: sola lettura.** Un controllo fallito si riporta, non si corregge senza che l'utente lo chieda.
4. **Git**: un branch per ogni task, commit convenzionali, pull request. Mai commit diretti su `main`.
5. Testi per l'utente in italiano corretto, con gli accenti. Esiti e tempi si copiano dall'uscita del
   comando, non dal ricordo.

## Domande all'avvio

1. **Controllo completo o rapido?** `--rapido` lancia solo i controlli toccati dai file cambiati
   (Consigliata prima di un commit intermedio); il completo prima di aprire la PR.
2. Se manca `.dh/progetto.json` o l'elenco `controlli`: quali comandi lanciare, con nome e, se si vuole,
   i percorsi che li riguardano (vedi `${CLAUDE_SKILL_DIR}/assets/progetto.esempio.json`).

## Procedura

1. Dalla radice del repository: `python3 ${CLAUDE_SKILL_DIR}/scripts/controllo.py --elenco` mostra i
   controlli che girerebbero, senza lanciarli.
2. `python3 ${CLAUDE_SKILL_DIR}/scripts/controllo.py [--rapido] [--fetch] [--solo NOME …]` li esegue. Prima i
   controlli incorporati: `branch` (non indietro rispetto a `base`, di norma `origin/main`; il comando
   non usa la rete e avvisa se l'ultimo `git fetch` risale a più di un giorno fa; con `--fetch` aggiorna
   prima la base, e senza rete prosegue con un avviso), `modifiche` (nulla di non committato, file nuovi
   compresi) e `piano` (solo se la configurazione indica un file del piano); poi quelli di `controlli`,
   dalla radice, con `timeout` in secondi (default 600).
3. Con `--rapido` girano i controlli senza `percorsi` e quelli i cui `percorsi` (modelli con `*` e `**`)
   toccano un file cambiato rispetto alla base, tra commit, modifiche e file nuovi.
4. Il codice d'uscita è 0 se tutto passa, 1 se almeno un controllo fallisce.

I file della skill si richiamano con `${CLAUDE_SKILL_DIR}/…`; quelli condivisi del plugin con
`${CLAUDE_PLUGIN_ROOT}/…`.

## Output per l'utente

La tabella dei controlli (esito e secondi), per ogni fallito le ultime righe d'uscita e il riepilogo
(«N ok, N falliti, N saltati in N s»). Se qualcosa fallisce, proporre il passo successivo senza
eseguirlo.
