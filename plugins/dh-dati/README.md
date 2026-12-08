# dh-dati

> Dati di ricerca del DH: dalla fonte (PDF/OCR, fogli, archivi, Zenodo) a esperienze esplorabili
> pubblicabili su GitHub Pages e nei portali WordPress del DH.

| Skill | Comando | Livello |
|---|---|---|
| `pubblicazione-dataset` | `/dh-dati:pubblicazione-dataset` | bozze |
| `trascrizione-video` | `/dh-dati:trascrizione-video` | bozze |

## Cosa fa

Trasforma una raccolta di dati o documenti di ricerca in un'applicazione web statica: galleria, mappa,
linea del tempo, edizione consultabile. La si apre con un doppio clic, si pubblica su GitHub Pages e si
incorpora in una pagina WordPress. Prima di costruire studia la fonte: cos'è davvero, chi la userà, cosa
nasconde. Poi fa controllare il progetto da un revisore critico, perché il risultato non sia banale.

**`trascrizione-video`**: da un capitolo video di una ricerca passata (un DVD, un archivio di riprese)
produce con un solo comando la trascrizione e i sottotitoli, il confronto con il copione, le immagini e le
riprese che compaiono in ogni scena e un foglio di controllo da firmare. Sono bozze: finché una persona
non firma, nulla è verificato.

## Quando usarla

**Sì:** «voglio mettere online le schede delle torri costiere», «facciamo una mappa dei luoghi del
fondo X», «i PDF dell'Almanacco su Zenodo: come li rendiamo esplorabili?», «mi serve un iframe per la
pagina WordPress del progetto».

**No:** pubblicare direttamente su WordPress o depositare su Zenodo (la skill prepara i file, la
pubblicazione la fai tu); basi dati con aggiornamenti continui e utenti autenticati.

**`trascrizione-video`.** **Sì:** «trascrivi i capitoli del DVD», «fai i sottotitoli del video 04»,
«confronta il parlato con il copione», «quali documenti compaiono in ogni scena?», «lancia tutti i
capitoli». **No:** call e riunioni (c'è la skill di trascrizione delle call), montaggio e ritaglio dei
video, correzione del testo: il confronto elenca le differenze e non le risolve.

## Installazione

```
/plugin marketplace add Dh-unica/dh-unica-skill
/plugin install dh-dati@dh-unica-skill
```

Aggiornamento: `/plugin marketplace update dh-unica-skill` (o aggiornamento automatico da `/plugin`).

## Prerequisiti

- `python3` (bastano le librerie standard).
- Per i PDF: `poppler-utils` (`pdftotext`, `pdfinfo`).
- Per la verifica finale: un browser headless (Chromium o Playwright).
- Nessun account: i record Zenodo pubblici si scaricano senza credenziali.

Per `trascrizione-video`:
- `ffmpeg` e `ffprobe`;
- [`uv`](https://docs.astral.sh/uv/), che al primo avvio scarica Whisper (`faster-whisper`, modello
  large-v3), `numpy`, `Pillow`, `imagehash` e OpenCV;
- una GPU NVIDIA per Whisper (senza, va sulla CPU, molto più lenta; con 8 GB di memoria basta);
- una configurazione JSON del progetto (modello in `skills/trascrizione-video/assets/`).

## Come si avvia

Scrivi a Claude, per esempio:

> Ho il CSV delle torri costiere con coordinate e date: voglio pubblicarlo sul sito del DH

oppure usa il comando `/dh-dati:pubblicazione-dataset`.

Per `trascrizione-video`:

> Trascrivi il capitolo 04 del DVD e confrontalo con il copione

oppure `/dh-dati:trascrizione-video`. Da terminale, per un capitolo o per tutti:

```
python3 <plugin>/skills/trascrizione-video/scripts/capitolo.py --config capitoli.jsonc capitolo-04
python3 <plugin>/skills/trascrizione-video/scripts/capitolo.py --config capitoli.jsonc --tutti
```

## Domande che ti farà

1. Dove sono i dati e qual è la versione canonica da citare.
2. Cartella di lavoro e nome del progetto.
3. Licenza e titolare dei dati, se non risultano dai metadati.
4. Dove finirà: solo GitHub Pages o anche WordPress.
5. **Punto di decisione 1:** livello di lavoro (vetrina, esplorazione, edizione di ricerca).
6. **Punto di decisione 2:** figure di utenti, domande concrete e funzioni da costruire.
7. **Punto di decisione 3:** cosa cambiare dopo la revisione critica, prima di costruire.

Per `trascrizione-video`:
1. Il file di configurazione (o come crearlo dal modello).
2. Quali capitoli: uno, alcuni o tutti.
3. Per ogni capitolo: file video, copione, glossario, versione con la sola voce, cartelle dei candidati.
4. Dove scrivere le uscite e dove stanno i media.
5. Se fare prima la prova a vuoto (`--elenco`).

## Cosa modifica

**Livello:** bozze

Crea solo file locali nella cartella di lavoro:
- schede di analisi;
- dati normalizzati con manifest delle fonti;
- l'app statica;
- i due blocchi HTML per WordPress.

Non fa push, non scrive su WordPress e non deposita su Zenodo.

Per `trascrizione-video` (**Livello:** bozze): scrive solo nella cartella di uscita, una sottocartella per
capitolo: video H.264, `trascrizione.md`, `sottotitoli.vtt`, `confronto-copione.md`, `scene.csv`,
fotogrammi e miniature, `foglio-controllo.html`, versione con la sola voce, rapporto e registro del «già
fatto». Non tocca i file d'origine e non pubblica nulla. Le scene restano `verificato=no` finché una
persona non firma.

## Come tornare indietro

Non serve: basta cancellare la cartella di lavoro.

Per `trascrizione-video`: basta cancellare la cartella del capitolo (o la cartella di uscita): i file
d'origine non vengono mai modificati. `--forza --passi trascrizione,scene` rifà solo quei passi.

## Sicurezza e dati personali

Le fonti storiche contengono spesso persone, anche viventi: nomi, nascite, residenze, recapiti. La skill
segue `references/privacy.md` dalla prima fase e controlla l'app finale con `controlla_privacy.py`
(recapiti, date di nascita, codici fiscali). Le versioni canoniche dei dati (Zenodo, DOI) si citano,
non si duplicano.

`trascrizione-video` elabora in locale (Whisper gira sul tuo computer, nessun servizio esterno). Il parlato
può contenere nomi di persone: la trascrizione è una bozza non verificata e va controllata prima di
pubblicarla. Nessuna credenziale.

## Limiti noti

- Al livello *edizione di ricerca* il lavoro richiede settimane: la skill imposta metodo e pilota, non
  sostituisce la ricerca.
- Le estrazioni automatiche (entità, geocodifica) vanno misurate su un campione: la precisione dichiarata
  vale per quel campione.
- L'app è statica: niente aggiornamenti dagli utenti né aree riservate.

- `trascrizione-video`: il riconoscimento delle scene è una proposta. Sul video di prova (96 s) sbaglia o
  non vede le diapositive composte, le riprese ritagliate e ricolorate, e confonde le copie dello stesso
  render; il foglio di controllo serve a questo. Fotogrammi neri o uniformi non si abbinano.
- Il confronto con il copione è parola per parola, senza maiuscole e punteggiatura: scrive in cifre i numeri a
  lettere fino a venti (esclusi «uno», «una», «sei») e non riconosce sinonimi o grafie diverse.
- Una GPU occupata da altri processi rallenta o ferma la trascrizione.

## Manutenzione

- **Manutentore:** Alessandro Capra (@caprowsky)
- **Versione:** vedi `.claude-plugin/plugin.json` e [CHANGELOG](CHANGELOG.md)
- **Origine e valutazioni:** progetto `Dh-unica/almanaccostampasarda-analisi` (cartella `skills/`)
- **Segnalazioni:** issue su GitHub con l'etichetta `dh-dati`
