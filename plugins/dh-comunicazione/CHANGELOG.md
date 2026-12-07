# Changelog: dh-comunicazione

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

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
