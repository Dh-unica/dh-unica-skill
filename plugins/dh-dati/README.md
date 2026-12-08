# dh-dati

> Dati di ricerca del DH: dal materiale di una ricerca passata (DVD, cartelle di lavoro) a fonti
> riusabili e da queste (PDF/OCR, fogli, archivi, Zenodo) a esperienze esplorabili pubblicabili su
> GitHub Pages e nei portali WordPress del DH.

| Skill | Comando | Livello |
|---|---|---|
| `pubblicazione-dataset` | `/dh-dati:pubblicazione-dataset` | bozze |
| `ingresso-fonti` | `/dh-dati:ingresso-fonti` | bozze |

## Cosa fa

**`ingresso-fonti`** porta il materiale di una ricerca passata in fonti riusabili: un catalogo dei file con
impronta SHA-256, durata e codec, e un file Markdown per ogni testo (da Word, ODT o PDF) con
un'intestazione che dice da dove viene, chi l'ha prodotto e se una persona l'ha verificato. Il testo non
si corregge mai.

**`pubblicazione-dataset`**:

Trasforma una raccolta di dati o documenti di ricerca in un'applicazione web statica: galleria, mappa,
linea del tempo, edizione consultabile. La si apre con un doppio clic, si pubblica su GitHub Pages e si
incorpora in una pagina WordPress. Prima di costruire studia la fonte: cos'è davvero, chi la userà, cosa
nasconde. Poi fa controllare il progetto da un revisore critico, perché il risultato non sia banale.

## Quando usarla

**`pubblicazione-dataset`, sì:** «voglio mettere online le schede delle torri costiere», «facciamo una mappa dei luoghi del
fondo X», «i PDF dell'Almanacco su Zenodo: come li rendiamo esplorabili?», «mi serve un iframe per la
pagina WordPress del progetto».

**`ingresso-fonti`, sì:** «ho il DVD della ricerca del 2011, catalogami i file», «converti in Markdown le
trascrizioni dei documenti», «controlla che i file d'origine non siano cambiati». **No:** trascrivere video
o audio, correggere il testo, pubblicare sul sito.

**`pubblicazione-dataset`, no:** pubblicare direttamente su WordPress o depositare su Zenodo (la skill prepara i file, la
pubblicazione la fai tu); basi dati con aggiornamenti continui e utenti autenticati.

## Installazione

```
/plugin marketplace add Dh-unica/dh-unica-skill
/plugin install dh-dati@dh-unica-skill
```

Aggiornamento: `/plugin marketplace update dh-unica-skill` (o aggiornamento automatico da `/plugin`).

## Prerequisiti

- `python3` (bastano le librerie standard).
- Per i PDF: `poppler-utils` (`pdftotext`, `pdfinfo`).
- Per `ingresso-fonti`: `ffprobe` (pacchetto `ffmpeg`) per i media; LibreOffice (`soffice`) per i file
  `.doc`, `.docx`, `.odt`, `.rtf`.
- Per la verifica finale: un browser headless (Chromium o Playwright).
- Nessun account: i record Zenodo pubblici si scaricano senza credenziali.

## Come si avvia

Scrivi a Claude, per esempio:

> Ho il CSV delle torri costiere con coordinate e date: voglio pubblicarlo sul sito del DH

oppure usa il comando `/dh-dati:pubblicazione-dataset`. Per `ingresso-fonti`:

> Ho il materiale della ricerca del 2011: voglio catalogare i file e convertire le trascrizioni

o il comando `/dh-dati:ingresso-fonti`.

Il progetto che usa `ingresso-fonti` tiene nella radice un file `ingresso-fonti.json` con i propri valori
(cartelle, campi dell'intestazione, `prodotto_da`, `verifica`, chi fa la conversione): il modello è in
`skills/ingresso-fonti/assets/`. I valori di un progetto stanno lì, mai negli script.

## Domande che ti farà

**`ingresso-fonti`:** dove sono i file e dove sta il progetto; che cosa catalogare (tutto o un pilota);
dove scrivere catalogo, manifesto e testi; chi ha prodotto i testi e quale modello li converte; quali
campi dell'intestazione servono oltre al minimo.

**`pubblicazione-dataset`:**

1. Dove sono i dati e qual è la versione canonica da citare.
2. Cartella di lavoro e nome del progetto.
3. Licenza e titolare dei dati, se non risultano dai metadati.
4. Dove finirà: solo GitHub Pages o anche WordPress.
5. **Punto di decisione 1:** livello di lavoro (vetrina, esplorazione, edizione di ricerca).
6. **Punto di decisione 2:** figure di utenti, domande concrete e funzioni da costruire.
7. **Punto di decisione 3:** cosa cambiare dopo la revisione critica, prima di costruire.

## Cosa modifica

**Livello:** bozze

`ingresso-fonti` scrive nel repository del progetto il catalogo CSV, i file Markdown dei testi e, se
mancano, la configurazione e il manifesto d'esempio; non tocca i file d'origine.

`pubblicazione-dataset` crea solo file locali nella cartella di lavoro:
- schede di analisi;
- dati normalizzati con manifest delle fonti;
- l'app statica;
- i due blocchi HTML per WordPress.

Non fa push, non scrive su WordPress e non deposita su Zenodo.

## Come tornare indietro

Non serve: basta cancellare la cartella di lavoro. Per `ingresso-fonti`, i file prodotti sono nel
repository del progetto: si annullano con `git restore` o `git clean`, e i file d'origine non sono mai stati modificati.

## Sicurezza e dati personali

`ingresso-fonti` non usa credenziali. I testi di una ricerca possono nominare persone: la conversione li
riporta fedelmente, quindi prima di pubblicarli valgono le regole sulla privacy del progetto.

Le fonti storiche contengono spesso persone, anche viventi: nomi, nascite, residenze, recapiti. La skill
segue `references/privacy.md` dalla prima fase e controlla l'app finale con `controlla_privacy.py`
(recapiti, date di nascita, codici fiscali). Le versioni canoniche dei dati (Zenodo, DOI) si citano,
non si duplicano.

## Limiti noti

- `ingresso-fonti` converte testo, non impaginazione: corsivi, grassetti, tabelle e note a piè di
  pagina non si rendono. I PDF scansionati senza testo non si convertono (serve prima l'OCR).
- Con `--verifica` controlla l'impronta dell'origine e la completezza dell'intestazione, non la
  fedeltà del testo: quella si controlla a campione, a mano.
- Le intestazioni speciali (testi presi da un'appendice, traduzioni, testi con più sorgenti) si scrivono
  a mano o con uno script del progetto: il manifesto descrive un file d'origine per riga.

- Al livello *edizione di ricerca* il lavoro richiede settimane: la skill imposta metodo e pilota, non
  sostituisce la ricerca.
- Le estrazioni automatiche (entità, geocodifica) vanno misurate su un campione: la precisione dichiarata
  vale per quel campione.
- L'app è statica: niente aggiornamenti dagli utenti né aree riservate.

## Manutenzione

- **Manutentore:** Alessandro Capra (@caprowsky)
- **Versione:** vedi `.claude-plugin/plugin.json` e [CHANGELOG](CHANGELOG.md)
- **Origine e valutazioni:** progetto `Dh-unica/almanaccostampasarda-analisi` (cartella `skills/`)
- **Segnalazioni:** issue su GitHub con l'etichetta `dh-dati`
