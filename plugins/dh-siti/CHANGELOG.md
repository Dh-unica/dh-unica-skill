# Changelog: dh-siti

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/), versioni [SemVer](https://semver.org/lang/it/).
Ogni modifica pubblicata incrementa `version` in `.claude-plugin/plugin.json`: senza, i collaboratori
non ricevono l'aggiornamento.

## [1.2.0] - 2026-12-08

### Aggiunto
- Skill `controllo-anteprima` (sola lettura): apre nel browser (`playwright-cli`) le pagine di un sito statico
  elencate da una configurazione JSON del progetto e controlla errori nella console e risposte 4xx/5xx
  (favicon compresa), scorrimento orizzontale a 390 px, collegamenti relativi che non si aprono in una scheda
  nuova, testi sotto una soglia e contrasti (axe-core 4.14.1, MPL-2.0, in `assets/axe/`), pagina senza WebGL,
  rapporto d'aspetto del video (`ffprobe`) contro il CSS e misure con i decimali senza «circa» sul testo come
  lo vede il browser.
- `--schermate`: desktop e mobile di ogni pagina, con gli stati dichiarati e la versione con il movimento
  ridotto.
- `--confronta PRIMA DOPO`: testo e collegamenti di due anteprime, ignorando i richiami interni alle note.
- Nessuna parola di progetto nel codice: pagine, soglie, regole e gravità stanno nella configurazione.

## [1.1.0] - 2026-10-13

### Aggiunto
- Testata propria del progetto (`section_nav.header`): sulle pagine del progetto titolo, banner, menu e
  `<title>` sono quelli del progetto e il ritorno al portale sta nella barra alta, come in «Colonizzazioni
  interne». Risolve l'effetto «sito dentro un sito» segnalato dal PI di laricchezzadellachiesa.
- `dhmigrate menu` aggiorna anche barra di sezione e testata, senza riscrivere le pagine.
- Con la testata attiva nel menu globale resta solo la voce del progetto: `dhmigrate menu` non crea
  sottovoci, cancella quelle proprie rimaste e non ricrea quelle tolte a mano.
- La radice del progetto non mostra il titolo del tema (già nella testata e nel banner),
  configurabile con `section_nav.header.hide_root_title`.

## [1.0.2] - 2026-10-10

### Corretto
- `scripts/setup.sh`: il percorso del virtualenv veniva alterato (`/venv}`) per un'espansione di shell
  errata nel messaggio d'uso.

## [1.0.1] - 2026-10-10

### Modificato
- Credenziali nel percorso standard DH `~/.config/dh-unica/wp-<ambito>.env` (creato da
  `dhmigrate login`); il vecchio `~/.config/dh-wp/<ambito>.env` viene ancora letto, con un avviso.
- `survey` trova da solo il file credenziali dell'ambito: `--credentials` non è più necessario.

## [1.0.0] - 2026-10-10

### Aggiunto
- Skill `ricognizione-minisito` (sola lettura) e `migrazione-minisito` (produzione), portate dal
  progetto `skill_migrazione_minisito_wp` e collaudate sulla migrazione di laricchezzadellachiesa.com
  in storia.dh.unica.it/laricchezzadellachiesa/.
- Strumento `dhmigrate`: survey, extract, transform, load, verify, publish, menu, redirects, rollback,
  login.
- Navigazione su due livelli: voce sotto «Progetti» nel menu del portale e barra di sezione del
  progetto (pattern sincronizzato con blocco Navigation).

### Modificato
- Nomi delle skill secondo lo standard DH (prima `migrazione-minisito-dh` e `ricognizione-minisito-dh`).
- Virtualenv in `${CLAUDE_PLUGIN_DATA}/venv`, script condivisi in `${CLAUDE_PLUGIN_ROOT}/scripts/`.
