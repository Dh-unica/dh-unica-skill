# Changelog: dh-progetti

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.0.2] - 2026-12-08

### Corretto
- `documentazione`: riconosce le firme combinate e quelle con una specificazione tra parentesi. «avvio e
  avanzamento» conta come avvio e come avanzamento, «chiusura (parte di X)» come chiusura; un tipo
  sconosciuto («revisione») resta fuori. Nuova funzione `tipi_firma` in `commenti.py` (issue #18).

## [1.0.1] - 2026-12-08

### Corretto
- `documentazione`: il tempo dichiarato sotto un titolo Markdown («## Tempo e uso dell'AI» seguito dal
  testo, o «## Tempo: 45 min») conta come dichiarato (issue #13).
- `controllo-prima-della-pr`: il controllo `branch` avvisa, senza fallire, se l'ultimo `git fetch` risale a
  più di un giorno fa o non c'è mai stato; nuova opzione `--fetch` per aggiornare prima la base (30 s al
  massimo, senza rete prosegue con un avviso). Il controllo resta senza rete di default (issue #13).

## [1.0.0] - 2026-12-08

### Aggiunto
- Skill `documentazione-attivita`: `init`, `stato` (con `--dry-run`, registro dei cambi fuori dal
  repository e `annulla`), `immagine`, `link`, `commento` (bozza di avvio, avanzamento, chiusura),
  `documentazione` (controllo delle issue documentate) e `piano`, tutti guidati da `.dh/progetto.json`.
- Skill `controllo-prima-della-pr`: controlli incorporati (`branch`, `modifiche`, `piano`) e controlli del
  progetto dalla configurazione, `--rapido`, `--solo`, `--elenco`, codice d'uscita diverso da zero se
  un controllo fallisce.
- Test unitari con `gh` simulato.
