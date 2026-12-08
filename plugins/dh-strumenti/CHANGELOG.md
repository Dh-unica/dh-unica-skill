# Changelog: dh-strumenti

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.0.1] - 2026-12-08

### Corretto
- `scaffold.py`: la riga del catalogo nel README del marketplace si ferma al primo punto seguito da
  spazio o dalla fine del testo, non dentro un nome di file come `PLAN.md` (issue #14).

## [1.0.0] - 2026-10-10

### Aggiunto
- Skill `crea-skill`: intervista, struttura dai modelli (`scaffold.py`), controlli dello standard DH
  (`check_skills.py`).
