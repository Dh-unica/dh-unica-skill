# dh-siti

> Ricognizione e migrazione di minisiti di progetto nei portali del Centro DH UNICA
> (`{ambito}.dh.unica.it/{progetto}/`), e controllo nel browser delle pagine di un sito statico prima della pubblicazione.

| Skill | Comando | Livello |
|---|---|---|
| `ricognizione-minisito` | `/dh-siti:ricognizione-minisito` | sola lettura |
| `migrazione-minisito` | `/dh-siti:migrazione-minisito` | produzione |
| `controllo-anteprima` | `/dh-siti:controllo-anteprima` | sola lettura |

## Cosa fa

Porta dentro il portale DH giusto (storia, musica, cinema, archivistica, geografia) un piccolo sito di
progetto, oggi su un dominio esterno: pagine, immagini, video e mappe. Alla fine il progetto ha la sua
URL istituzionale, una voce sotto «Progetti» nel menu del portale e una barra di navigazione propria.
Il vecchio dominio si può dismettere con i redirect 301 già pronti.

`ricognizione-minisito` analizza il sito e prepara il piano senza toccare nulla;
`migrazione-minisito` esegue la migrazione.

`controllo-anteprima` è un'altra cosa: apre nel browser le pagine di un sito statico (un'anteprima, prima di
pubblicarlo) e controlla quello che un lettore vedrebbe. Errori nella console e risposte 4xx/5xx (favicon
compresa), scorrimento orizzontale a 390 px, collegamenti relativi che non si aprono in una scheda nuova,
testi sotto i 18 px e contrasti (axe-core), pagina senza WebGL, rapporto d'aspetto del video uguale a quello
del CSS, misure con i decimali senza «circa». Fa anche le schermate desktop e mobile di ogni pagina e il
confronto del testo e dei collegamenti tra due anteprime.

## Quando usarla

**Sì:** «porta il sito laricchezzadellachiesa.com dentro storia.dh.unica.it», «quanto è complicato
migrare il sito del progetto X nel DH?», «prepara il piano di migrazione», «dismettiamo il dominio del
progetto Y».

**Per `controllo-anteprima`, sì:** «controlla l'anteprima nel browser», «fai le schermate del sito su desktop e
telefono», «cosa è cambiato nel testo delle pagine rispetto a prima?». **No:** controllare il testo dei
sorgenti (c'è `controllo-testi` nel plugin `dh-comunicazione`), provare siti con login, misurare le prestazioni.

**No (per migrazione e ricognizione):** creare un sito o contenuti nuovi; siti grandi con blog, e-commerce o aree riservate; modificare
pagine che esistono già nel portale; pubblicare dataset (per quello c'è un'altra skill).

## Installazione

```
/plugin marketplace add Dh-unica/dh-unica-skill
/plugin install dh-siti@dh-unica-skill
```

Aggiornamento: `/plugin marketplace update dh-unica-skill` (o aggiornamento automatico da `/plugin`).
Al primo uso la skill prepara da sé l'ambiente Python (serve `python3` ≥ 3.10).

## Prerequisiti

Per `controllo-anteprima` bastano `python3` ≥ 3.10, `playwright-cli` (`npm install -g @playwright/cli`, con
il suo browser) e `ffprobe` (pacchetto `ffmpeg`) per il rapporto d'aspetto dei video; niente account, niente
rete. Per le due skill di migrazione:

- **Account sul portale di destinazione** con ruolo *Amministratore del sito*: servono pagine, media e
  menu. Con il ruolo *Editor* si possono fare pagine e media, ma non il menu.
- **Password applicazione** creata in WordPress: *Bacheca › Utenti › Profilo › Password applicazione*,
  con un nome riconoscibile (es. `dhmigrate-<cognome>-<progetto>`).
- La password va salvata **da te, nel tuo terminale**, senza incollarla in chat. Quando la skill te lo
  chiede, esegui il comando che ti propone (inizia con `!`). Il comando chiede utente e password
  (nascosta), li verifica e li salva in `~/.config/dh-unica/wp-<ambito>.env`, leggibile solo da te.

## Come si avvia

Scrivi a Claude, per esempio:

> Porta il sito https://laricchezzadellachiesa.com dentro storia.dh.unica.it

oppure usa `/dh-siti:ricognizione-minisito` (solo analisi) o `/dh-siti:migrazione-minisito`.

Per controllare un'anteprima: «controlla l'anteprima nel browser» oppure `/dh-siti:controllo-anteprima`.

## Domande che ti farà

`controllo-anteprima` chiede: dov'è la configurazione (`controllo-anteprima.json`), quale anteprima, che cosa
fare (controlli, schermate, confronto) e se gli avvisi devono far fallire il controllo. Le due skill di
migrazione:

La skill non decide al posto tuo: per ogni scelta propone un'opzione consigliata.

**Prima di analizzare il sito:**
1. URL del minisito da migrare.
2. Ambito DH (sottodominio), ricavato dalla disciplina del progetto.
3. Nome del progetto nella URL (es. `laricchezzadellachiesa`), con la URL finale.
4. Se la password applicazione è già salvata.

**Dopo l'analisi:**
5. Posizione nel menu del portale (es. sotto «Progetti») ed etichetta della voce.
6. Voci del sottomenu del progetto.
7. Barra di sezione: percorso e attivazione.
8. Albero delle URL e nomi da cambiare (es. `about` → `progetto`).
9. Titolo della pagina principale.
10. Cosa fare con gli elementi non trasferibili così come sono: moduli di contatto, loghi dei partner,
    articoli, incongruenze nei contenuti.
11. Se fermarsi alle bozze o pubblicare.

## Cosa modifica

`controllo-anteprima` è di **sola lettura**: legge la cartella dell'anteprima e non scrive niente, tranne le
schermate nella cartella che indichi con `--schermate`. Avvia un server locale su una porta libera e lo
ferma alla fine, e apre un browser senza finestre da una cartella temporanea.

### Configurazione di `controllo-anteprima`

Un file JSON del progetto (`controllo-anteprima.json` nella radice, oppure `--config`; modello in
`skills/controllo-anteprima/assets/controllo-anteprima.esempio.json`). Le regole sono del progetto: la
skill non ha parole sue.

| Chiave | Contenuto |
|---|---|
| `anteprima` | cartella da servire, relativa alla radice del progetto (si cambia con `--anteprima`) |
| `pagine[]` | percorsi, con glob (`documenti/*/`): una cartella vale per il suo `index.html`; una voce che non trova niente è un errore. Si può dare un oggetto: `nome`, `azioni` (clic `{"clic": selettore, "forza": true}`, tasti `{"tasto": "ArrowRight"}`, attese `{"attendi": ms}` da fare prima dei controlli, per aprire un pannello), `stati` (viste in più per le schermate: `nome` e `azioni`), `pagina_intera` (default `true`) |
| `viewport` | `desktop` e `mobile` come `[larghezza, altezza]` (default 1440×900 e 390×844; il mobile simula un telefono) |
| `attesa_ms` | pausa dopo il caricamento prima di leggere la pagina (default 1500) |
| `testo_min_px` | soglia dei testi piccoli (default 18) |
| `axe_regole` | regole di axe-core da eseguire (default `color-contrast`) |
| `gravita` | gravità di ogni controllo, `avviso` o `errore`. Default: errori per `console`, `http`, `icona`, `scorrimento`, `collegamenti`, `senza-webgl`, `video`; avvisi per `testo-piccolo`, `contrasto`, `misure` |
| `ignora` | `console` e `url`: espressioni regolari per rilievi già noti |
| `misure` | regola applicata al testo come lo vede il browser (`modello`, `flags`, `senza`, `tranne`, `distanza`, `messaggio`, `fonte`): per esempio una misura con decimali senza «circa» entro `distanza` caratteri |
| `confronto.ignora_collegamenti` | espressione sugli indirizzi da non confrontare (default `#nota-\d+$`, i richiami interni alle note) |
| `tolleranza_rapporto` | differenza ammessa tra il rapporto del CSS e quello del file video (default 0,01) |

**Che cosa controlla.** `console`: errori della console e eccezioni; `http`: risposte 4xx/5xx e richieste
fallite; `icona`: l'icona dichiarata, o `favicon.ico` alla radice se non c'è; `scorrimento`: pagina più larga
dello schermo a 390 px; `collegamenti`: ogni `href` relativo, risolto come lo risolve il browser, deve
rispondere (è quello che apre una scheda nuova); `testo-piccolo`: testi visibili sotto la soglia, raggruppati
per elemento; `contrasto`: axe-core; `senza-webgl`: la pagina caricata senza WebGL non deve lanciare
eccezioni non gestite; `video`: il rapporto d'aspetto del CSS deve essere quello del file (`ffprobe`, con il
SAR); `misure`: la regola del progetto sul testo della pagina.

**Schermate.** `--schermate CARTELLA`: `<pagina>-desktop.png` e `<pagina>-mobile.png`, più
`<pagina>-<vista>-<stato>.png` per ogni stato; con `--movimento-ridotto` anche le versioni `-ridotto`.

**Confronto.** `--confronta PRIMA DOPO`: righe di testo tolte e aggiunte e collegamenti persi e nuovi, per
ogni pagina; esce con 1 se c'è una differenza.

Uscita: `pagina: gravità controllo: messaggio [dettaglio]`, o JSON con `--json`. Codice d'uscita 0 se non ci
sono errori, 1 se ce n'è almeno uno (con `--avvisi-come-errori` anche per gli avvisi), 2 se la
configurazione o il browser non vanno.

Per le due skill di migrazione:

**Livello:** produzione (per `migrazione-minisito`; `ricognizione-minisito` è in sola lettura)

Sul portale di destinazione crea:
- pagine;
- immagini nella libreria media;
- voci nel menu principale;
- un menu e un pattern per la barra di sezione.

Sposta in avanti le voci del menu che seguono quella del progetto. Prima lavora in bozza, verifica in
automatico, e pubblica e tocca il menu solo dopo la tua conferma. Non modifica mai contenuti che non
ha creato e non tocca il vecchio sito.

## Come tornare indietro

`controllo-anteprima` non ha niente da annullare: si cancellano le schermate prodotte. Per le due skill di
migrazione:

La skill tiene un registro di tutto ciò che ha creato (`state.json`). Con il rollback:
- elimina barra di sezione e voci di menu e rimette le altre nell'ordine di prima;
- sposta le pagine nel cestino;
- cancella solo le immagini che ha caricato lei.

Chiedi a Claude «annulla la migrazione di <progetto>».

## Sicurezza e dati personali

`controllo-anteprima` non usa credenziali e non esce dalla macchina: il server ascolta solo su `127.0.0.1` e
le pagine controllate non vengono mandate a nessuno. Le schermate possono mostrare nomi o contatti presenti
nelle pagine: controllale prima di allegarle altrove. In `skills/controllo-anteprima/assets/axe/` c'è una
copia di **axe-core 4.14.1** (Deque Systems), licenza **MPL-2.0** (testo in `LICENSE-axe-core.txt`), non
modificata: serve a leggere i contrasti senza rete. Per le due skill di migrazione:

- La password applicazione resta in un file locale con permessi 600 e non viene mai scritta nei
  repository. A fine lavoro conviene **revocarla** dal profilo WordPress.
- Le pagine migrate contengono spesso nomi, foto e contatti delle persone del progetto: prima di
  pubblicare verifica che il consenso alla pubblicazione valga anche per il portale DH.
- Le incongruenze trovate nei contenuti (es. e-mail sbagliate) vengono segnalate, non corrette d'ufficio.

## Limiti noti

- `controllo-anteprima`: guarda le pagine che la configurazione elenca, nello stato in cui si caricano (più le
  `azioni` che indichi): una vista che si apre solo con un gesto non descritto non viene letta. Il
  controllo dei collegamenti verifica solo quelli relativi (gli esterni non si aprono, perché la rete non
  serve) e usa `HEAD`; senza GPU il browser disegna il 3D col software, quindi le prestazioni non si
  misurano qui. I testi sotto i 18 px sono molti nei siti con corpo a 16 px: per questo sono avvisi di
  default. Il contrasto lo legge axe-core sulla pagina caricata, non sugli stati dopo un'azione. Le pagine che per
  scelta scorrono in orizzontale (un mazzo di diapositive) danno un falso errore di scorrimento: si
  porta quel controllo ad `avviso` con `gravita`, o si controllano le altre pagine con `--pagina`. Il confronto non sa che una pagina ha cambiato indirizzo: la vede
  come tolta e nuova.
- Migrazione: migra le **pagine**, non gli articoli del blog: per pochi articoli si concorda una soluzione.
- I moduli di contatto non si trasferiscono: diventano un testo con i recapiti.
- I siti costruiti con builder diversi da Elementor o Gutenberg vengono letti come HTML: serve un
  controllo visivo più accurato.
- I redirect dal vecchio dominio vanno applicati da chi gestisce quell'hosting.
- La barra di sezione richiede che l'utente abbia `unfiltered_html`, altrimenti manca l'evidenziazione.

## Manutenzione

- **Manutentore:** Centro DH UNICA
- **Versione:** vedi `.claude-plugin/plugin.json` e [CHANGELOG](CHANGELOG.md)
- **Codice e test di `dhmigrate`:** sviluppati nel progetto `skill_migrazione_minisito_wp`, poi copiati
  in `scripts/` con lo script di sincronizzazione di quel progetto.
- **Segnalazioni:** issue su GitHub con l'etichetta `dh-siti`
