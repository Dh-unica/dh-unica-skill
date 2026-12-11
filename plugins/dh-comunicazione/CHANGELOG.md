# Changelog: dh-comunicazione

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.3.3] - 2026-12-11

### Aggiunto
- `creazione-slide`: nel §3 del riferimento la slide finale con i ringraziamenti e l'invito ad aderire al DH
  (indirizzo e codice QR generato in locale, una riga su chi può aderire); nel §7 la lettura del QR dalla
  foto della slide e dal PDF (#38).

## [1.3.2] - 2026-12-11

### Corretto
- `creazione-slide`: nel §1 del riferimento, quando il DH presenta il progetto di un altro soggetto la slide
  del progetto viene subito dopo la copertina (chi, quando, che tipo di progetto, chi l'ha finanziato) e il
  Centro dopo; i crediti si scrivono come li dà l'autore e il contrasto con le fonti si segnala (#36).

## [1.3.1] - 2026-12-11

### Corretto
- `creazione-slide`: la storia pubblica (e il public engagement) è la co-produzione della conoscenza del
  passato con pubblici diversi, non il racconto per chi non è specialista. Corretto l'esempio della scheda
  comune nel §3 del riferimento, aggiunte la formula di Giampaolo Salice e le formule da evitare, e la regola
  11 in `SKILL.md` (#34).

## [1.3.0] - 2026-12-08

### Aggiunto
- Skill `controllo-testi` (sola lettura): controlla i testi visibili di file HTML, JS e Markdown con le
  regole di una configurazione JSON del progetto (parole e formule da segnalare con gravità e fonte, gergo
  da tenere fuori dallo schermo, glossario dei termini da spiegare, regole per vicinanza, cartelle ed
  esclusioni, eccezioni con `tranne`). Uscita file, riga, regola, messaggio; `--json`; codice d'uscita 1 se c'è un errore. Nessuna
  parola di progetto nel codice.

## [1.2.0] - 2026-12-07

### Aggiunto
- `references/presentazioni-istituzionali.md`: esempi storici e documentati al posto degli apologhi (la
  scacchiera e il grano sostituita dalla crescita di Internet 1981-2000), scala dei grafici dichiarata a
  schermo con selettore lineare/logaritmica, niente slide sull'organizzazione interna né riepiloghi «in N
  punti» per un pubblico esterno, versione PPTX di riserva fatta dalle foto delle slide (titoli, testo
  alternativo, note per chi parla, clic animato per il passaggio essenziale), controlli corrispondenti.

## [1.1.0] - 2026-12-07

### Aggiunto
- `references/presentazioni-istituzionali.md`: regole di contenuto, opportunità, grafica, microapp e
  comandi emerse dalla revisione di una presentazione del Centro a un pubblico esterno (relatore e
  promotori in copertina, niente riferimenti interni né progetti non pubblicati, niente distinzioni tra
  attivo e in arrivo, cifre esplose in laboratori, strumenti e pratiche, caso concreto, chiusura di
  respiro, controllo con screenshot).
- Modello HTML: clic sulla metà destra o sinistra della slide per andare avanti o indietro (non su link,
  pulsanti ed elementi interattivi, né dopo un trascinamento o una selezione); anteprima di tutte le
  slide in miniatura con `G` o con il pulsante «Anteprima», `Esc` per chiudere.

### Modificato
- `SKILL.md`: regole 8-10 (registro istituzionale, relatore e promotori, controllo a schermo),
  eccezione alla regola dei layout per le microapp chieste dall'utente, domande all'avvio su relatore,
  promotori e tipo di pubblico, verifica con screenshot e prova dei comandi.

## [1.0.0] - 2026-10-10

### Aggiunto
- Skill `creazione-slide`, portata nello standard DH dalla skill personale `dh-unica-slides`:
  renderer HTML/Marp, estrattore da .pptx/.pdf, schema del deck, esempio (deck DOG), loghi e temi.

### Modificato
- Frontmatter con `when_to_use` (il campo `triggers` non è supportato da Claude Code), percorsi con
  `${CLAUDE_SKILL_DIR}`, domande all'avvio.
