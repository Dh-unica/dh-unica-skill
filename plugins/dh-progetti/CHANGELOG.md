# Changelog: dh-progetti

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.0.0] - 2026-12-08

### Aggiunto
- Skill `documentazione-attivita`: `init`, `stato` (con `--dry-run`, registro dei cambi fuori dal
  repository e `annulla`), `immagine`, `link`, `commento` (bozza di avvio, avanzamento, chiusura),
  `documentazione` (controllo delle issue documentate) e `piano`, tutti guidati da `.dh/progetto.json`.
- Skill `controllo-prima-della-pr`: controlli incorporati (`branch`, `modifiche`, `piano`) e controlli del
  progetto dalla configurazione, `--rapido`, `--solo`, `--elenco`, codice d'uscita diverso da zero se
  un controllo fallisce.
- Test unitari con `gh` simulato.
