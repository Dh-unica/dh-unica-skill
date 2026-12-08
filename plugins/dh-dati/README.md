# dh-dati

> Dati di ricerca del DH: dal materiale di una ricerca passata (DVD, cartelle di lavoro) a fonti
> riusabili e da queste (PDF/OCR, fogli, archivi, Zenodo) a esperienze esplorabili pubblicabili su
> GitHub Pages e nei portali WordPress del DH.

| Skill | Comando | Livello |
|---|---|---|
| `pubblicazione-dataset` | `/dh-dati:pubblicazione-dataset` | bozze |
| `ingresso-fonti` | `/dh-dati:ingresso-fonti` | bozze |
| `trascrizione-video` | `/dh-dati:trascrizione-video` | bozze |
| `abbinamento-immagini` | `/dh-dati:abbinamento-immagini` | bozze |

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

**`trascrizione-video`**: da un capitolo video di una ricerca passata (un DVD, un archivio di riprese)
produce con un solo comando la trascrizione e i sottotitoli, il confronto con il copione, le immagini e le
riprese che compaiono in ogni scena e un foglio di controllo da firmare. Sono bozze: finché una persona
non firma, nulla è verificato.

**`abbinamento-immagini`**: da centinaia di foto di documenti propone a quale documento e a quale segnatura
appartiene ognuna, usando la cartella, il nome del file, l'ora di scatto e l'indice delle impronte delle
immagini (somiglianze e doppioni), mai il testo letto dalla foto. Scrive un CSV con punteggio e motivo, una
pagina statica con la foto accanto alla proposta da far firmare a una persona e l'unione delle firme, che si
ferma con un errore se una conferma non è valida. Sono proposte: nulla è verificato senza una firma.

## Quando usarla

**`pubblicazione-dataset`, sì:** «voglio mettere online le schede delle torri costiere», «facciamo una mappa dei luoghi del
fondo X», «i PDF dell'Almanacco su Zenodo: come li rendiamo esplorabili?», «mi serve un iframe per la
pagina WordPress del progetto».

**`ingresso-fonti`, sì:** «ho il DVD della ricerca del 2011, catalogami i file», «converti in Markdown le
trascrizioni dei documenti», «controlla che i file d'origine non siano cambiati». **No:** trascrivere video
o audio, correggere il testo, pubblicare sul sito.

**`pubblicazione-dataset`, no:** pubblicare direttamente su WordPress o depositare su Zenodo (la skill prepara i file, la
pubblicazione la fai tu); basi dati con aggiornamenti continui e utenti autenticati.

**`trascrizione-video`.** **Sì:** «trascrivi i capitoli del DVD», «fai i sottotitoli del video 04»,
«confronta il parlato con il copione», «quali documenti compaiono in ogni scena?», «lancia tutti i
capitoli». **No:** call e riunioni (c'è la skill di trascrizione delle call), montaggio e ritaglio dei
video, correzione del testo: il confronto elenca le differenze e non le risolve.

**`abbinamento-immagini`.** **Sì:** «a quale documento appartengono queste foto?», «abbina le foto dei
fascicoli alle segnature», «trova i doppioni», «fammi la pagina per far confermare gli abbinamenti», «quanto
funziona l'abbinamento?». **No:** leggere o trascrivere il testo delle foto, ingrandire o ritoccare le riprese,
abbinare i fotogrammi di un video (c'è `trascrizione-video`).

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

Per `trascrizione-video`:
- `ffmpeg` e `ffprobe`;
- [`uv`](https://docs.astral.sh/uv/), che al primo avvio scarica Whisper (`faster-whisper`, modello
  large-v3), `numpy`, `Pillow`, `imagehash` e OpenCV;
- una GPU NVIDIA per Whisper (senza, va sulla CPU, molto più lenta; con 8 GB di memoria basta);
- una configurazione JSON del progetto (modello in `skills/trascrizione-video/assets/`).

## Come si avvia

Scrivi a Claude, per esempio:

> Ho il CSV delle torri costiere con coordinate e date: voglio pubblicarlo sul sito del DH

oppure usa il comando `/dh-dati:pubblicazione-dataset`. Per `ingresso-fonti`:

> Ho il materiale della ricerca del 2011: voglio catalogare i file e convertire le trascrizioni

o il comando `/dh-dati:ingresso-fonti`.

Il progetto che usa `ingresso-fonti` tiene nella radice un file `ingresso-fonti.json` con i propri valori
(cartelle, campi dell'intestazione, `prodotto_da`, `verifica`, chi fa la conversione): il modello è in
`skills/ingresso-fonti/assets/`. I valori di un progetto stanno lì, mai negli script.

Per `trascrizione-video`:

> Trascrivi il capitolo 04 del DVD e confrontalo con il copione

oppure `/dh-dati:trascrizione-video`. Da terminale, per un capitolo o per tutti:

```
python3 <plugin>/skills/trascrizione-video/scripts/capitolo.py --config capitoli.jsonc capitolo-04
python3 <plugin>/skills/trascrizione-video/scripts/capitolo.py --config capitoli.jsonc --tutti
```

Per `abbinamento-immagini`:

> Abbina le foto dei documenti ai loro documenti e fammi la pagina per confermarli

oppure `/dh-dati:abbinamento-immagini`. Da terminale: `abbina_immagini.py proponi|misura|pagina|unisci --config
abbinamento.json` (con `uv run`, che porta le dipendenze). I valori del progetto (cartelle, fascicoli,
registro dei documenti, soglie) stanno nella configurazione, mai negli script.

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

Per `trascrizione-video`:
1. Il file di configurazione (o come crearlo dal modello).
2. Quali capitoli: uno, alcuni o tutti.
3. Per ogni capitolo: file video, copione, glossario, versione con la sola voce, cartelle dei candidati.
4. Dove scrivere le uscite e dove stanno i media.
5. Se fare prima la prova a vuoto (`--elenco`).

Per `abbinamento-immagini`: la configurazione (se manca), quali cartelle delle foto e quali sono fascicoli, il
registro dei documenti con le segnature, quali sono i casi noti per la misura, dove scrivere le uscite.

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

Per `trascrizione-video` (**Livello:** bozze): scrive solo nella cartella di uscita, una sottocartella per
capitolo: video H.264, `trascrizione.md`, `sottotitoli.vtt`, `confronto-copione.md`, `scene.csv`,
fotogrammi e miniature, `foglio-controllo.html`, versione con la sola voce, rapporto e registro del «già
fatto». Non tocca i file d'origine e non pubblica nulla. Le scene restano `verificato=no` finché una
persona non firma.

Per `abbinamento-immagini` (**Livello:** bozze): scrive solo nella cartella di uscita `proposte.csv`,
`proposte-firmate.csv`, `misura.md`, `conferma.html`, le miniature ridotte e la cache delle impronte. Non tocca
le foto d'origine, non le ingrandisce e non pubblica nulla.

## Come tornare indietro

Non serve: basta cancellare la cartella di lavoro. Per `ingresso-fonti`, i file prodotti sono nel
repository del progetto: si annullano con `git restore` o `git clean`, e i file d'origine non sono mai stati modificati.

Per `trascrizione-video`: basta cancellare la cartella del capitolo (o la cartella di uscita): i file
d'origine non vengono mai modificati. `--forza --passi trascrizione,scene` rifà solo quei passi.

Per `abbinamento-immagini`: basta cancellare la cartella di uscita; le foto d'origine non vengono mai modificate.

## Sicurezza e dati personali

`ingresso-fonti` non usa credenziali. I testi di una ricerca possono nominare persone: la conversione li
riporta fedelmente, quindi prima di pubblicarli valgono le regole sulla privacy del progetto.

Le fonti storiche contengono spesso persone, anche viventi: nomi, nascite, residenze, recapiti. La skill
segue `references/privacy.md` dalla prima fase e controlla l'app finale con `controlla_privacy.py`
(recapiti, date di nascita, codici fiscali). Le versioni canoniche dei dati (Zenodo, DOI) si citano,
non si duplicano.

`trascrizione-video` elabora in locale (Whisper gira sul tuo computer, nessun servizio esterno). Il parlato
può contenere nomi di persone: la trascrizione è una bozza non verificata e va controllata prima di
pubblicarla. Nessuna credenziale.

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

- `trascrizione-video`: il riconoscimento delle scene è una proposta. Sul video di prova (96 s) sbaglia o
  non vede le diapositive composte, le riprese ritagliate e ricolorate, e confonde le copie dello stesso
  render; il foglio di controllo serve a questo. Fotogrammi neri o uniformi non si abbinano.
- Il confronto con il copione è parola per parola, senza maiuscole e punteggiatura: scrive in cifre i numeri a
  lettere fino a venti (esclusi «uno», «una», «sei») e non riconosce sinonimi o grafie diverse.
- Una GPU occupata da altri processi rallenta o ferma la trascrizione.
- **Un taglio può cadere su un movimento dentro la scena, non sulla dissolvenza.** Sul capitolo 04 del
  progetto di prova 9 tagli su 10 coincidono con la tabella del pilota; il settimo (diapositiva con la
  pianta → ripresa della sala) cade a 01:12.20 invece di 01:13.00. Spiegato con i fotogrammi: la
  diapositiva ha in alto a destra un modellino 3D animato per tutta la scena e il suo cambio di
  inquadratura a 72,2 s dà il primo salto d'impronta (il campionamento a 1 s con la ricerca a 10 fotogrammi
  al secondo lo trova); la vera dissolvenza (pianta che sfuma in bianco da 72,8 s circa, ripresa che esce dal
  nero a 73,4 s) è vista da ffmpeg a 73,36 s, ma quel taglio viene assorbito perché dista meno di
  `soglie.scena_minima` (1,5 s) dal primo. Il taglio del pilota (73,0 s, a metà della dissolvenza) è quello
  giusto a occhio; lo scarto di 0,8 s non cambia il candidato della scena 8 (stesso file e stesso minuto). Non
  dipende dalla soglia di ffmpeg né dal deinterlacciamento: sul video convertito in H.264 progressivo i tagli
  sono gli stessi, e il codice del pilota rilanciato oggi dà 01:12.20 anche lui (l'01:13.00 della sua tabella
  è quindi un ritocco a mano o l'esito di una versione precedente: non si può sapere, il file ha un solo
  commit). Il codice non cambia: tra i gruppi di tagli vicini del capitolo, la regola «vale il primo» dà il
  risultato del pilota in 4 su 5; una regola che dà 73,0 qui ne sposterebbe un'altra. Chi firma il foglio
  sposta il taglio dove serve.

- **Il tempo del passo `scene` dipende dall'indice delle impronte.** La prima esecuzione costruisce
  l'indice di tutti i candidati (nel progetto di prova 12.402 immagini e fotogrammi, circa 180 video): sul
  capitolo 04 (96 s di video, 22 thread) il passo ha preso 708 s, di cui circa 556 per l'indice. Con
  l'indice già nella cache (`<uscita>/_indice/`, condivisa tra i capitoli) lo stesso passo prende 152 s
  (il confronto di ogni scena con tutti i candidati): è il tempo di ogni capitolo successivo. Una prova che
  si interrompe e riprende riusa il lavoro fatto, perciò il tempo di un'esecuzione ripresa non è quello di
  una a freddo. Le misure sono state prese con la macchina carica da altri lavori (carico 25–30 su 22 core).

Per `abbinamento-immagini`: [`uv`](https://docs.astral.sh/uv/), che al primo avvio scarica `numpy`, `Pillow`,
`imagehash` e OpenCV; una configurazione JSON del progetto (modello in `skills/abbinamento-immagini/assets/`).
Niente GPU.

- `abbinamento-immagini`: le proposte vengono da cartella, nome, ora di scatto e impronte; non dicono nulla di
  una foto senza etichette vicine né copie (il testo non si legge). Sul fondo di prova ritrovano le foto di
  un fascicolo dalle foto scattate subito prima e dopo: dove i fascicoli si alternano o l'ora di scatto manca,
  la proposta manca o è debole. La percentuale vale per il tipo di foto su cui è misurata (`misura.md`).

## Manutenzione

- **Manutentore:** Alessandro Capra (@caprowsky)
- **Versione:** vedi `.claude-plugin/plugin.json` e [CHANGELOG](CHANGELOG.md)
- **Origine e valutazioni:** progetto `Dh-unica/almanaccostampasarda-analisi` (cartella `skills/`)
- **Segnalazioni:** issue su GitHub con l'etichetta `dh-dati`
