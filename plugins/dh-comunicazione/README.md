# dh-comunicazione

> Comunicazione del DH: materiali nello stile grafico ufficiale DH UNICA, a partire dalle presentazioni, e controllo dei testi che le accompagnano.

| Skill | Comando | Livello |
|---|---|---|
| `creazione-slide` | `/dh-comunicazione:creazione-slide` | bozze |
| `controllo-testi` | `/dh-comunicazione:controllo-testi` | sola lettura |

## Cosa fa

Crea presentazioni con l'identità visiva del DH UNICA: palette blu, titoli Lora con barra verticale,
Titillium Web, logo DH. Parte da un tema, da materiali o da una presentazione esistente (.pptx o .pdf)
da rifare in stile DH. Consegna una presentazione HTML da proiettare (avanti e indietro con le frecce,
con un clic sui lati della slide o con i pulsanti, anteprima di tutte le slide con `G`), oppure Markdown
(Marp) o PDF. Per le presentazioni fuori dal Centro applica le regole del registro istituzionale: relatore
e promotori in copertina, nessun riferimento interno, cifre spiegate con laboratori, strumenti e pratiche.

## Quando usarla

**`creazione-slide`**

**Sì:** «prepara le slide DH per il seminario di giovedì», «rifai questa presentazione .pptx in stile
DH UNICA», «fammi un deck sul progetto X per la riunione del Centro».

**No:** presentazioni di altri enti o con altri marchi; documenti che non sono slide (relazioni,
locandine).

**`controllo-testi`**

**Sì:** «controlla i testi del sito prima della consegna», «c'è gergo sullo schermo delle slide?»,
«lancia il controllo del lessico sui documenti per gli autori».

**No:** riscrivere i testi, correggere la grammatica, controllare che le citazioni puntino alla riga giusta
di una fonte (è un controllo del progetto, che conosce le sue fonti).

## Installazione

```
/plugin marketplace add Dh-unica/dh-unica-skill
/plugin install dh-comunicazione@dh-unica-skill
```

Aggiornamento: `/plugin marketplace update dh-unica-skill` (o aggiornamento automatico da `/plugin`).

## Prerequisiti

- `python3` con PyYAML (`pip install pyyaml`) per i deck in YAML.
- Per il PDF: Google Chrome/Chromium (da HTML) oppure `marp` (da Markdown).
- Per ricreare un PDF esistente: `poppler-utils` (`pdftoppm`).

`controllo-testi` richiede solo `python3` (libreria standard) e un file `controllo-testi.json` nel progetto.

Non servono account né credenziali.

## Come si avvia

Scrivi a Claude, per esempio:

> Prepara 10 slide in stile DH UNICA sul progetto DOG per il convegno di novembre

oppure usa il comando `/dh-comunicazione:creazione-slide`.

Per il controllo dei testi:

> Controlla i testi del sito con le regole del progetto

oppure `/dh-comunicazione:controllo-testi`. Da terminale, dalla radice del progetto:

```bash
python3 <plugin>/skills/controllo-testi/scripts/controllo_testi.py [--json] [--solo ID] [--avvisi-come-errori] [file …]
```

## Domande che ti farà

1. Punto di partenza: tema, materiali o presentazione esistente da ricreare.
2. Formato di uscita: HTML (consigliato), Marp o PDF.
3. Occasione e durata: pubblico e numero indicativo di slide.
4. Copertina e chiusura: titolo, relatore con titolo accademico, autori con ruolo, contatti e sito.
5. Promotori: chi promuove il progetto, il ruolo del DH e il file del logo.
6. Pubblico esterno o riunione interna del Centro.

Per `controllo-testi`: dove sta la configurazione, che cosa controllare (tutti gli insiemi o alcuni
file) e se gli avvisi devono far fallire il controllo.

## Cosa modifica

**Livello:** bozze

Crea solo file locali nella cartella che indichi: il deck (YAML), la presentazione (HTML/Markdown/PDF) e
una cartella `assets/` con stili e loghi. Non pubblica nulla.

`controllo-testi` è di sola lettura: legge i file indicati dalla configurazione e stampa i rilievi. Non
scrive niente, nemmeno la configurazione, se non la crei tu da `assets/controllo-testi.esempio.json`.

### Configurazione di `controllo-testi`

Un file JSON nella radice del progetto (`controllo-testi.json`, oppure `--config`). Le regole sono del
progetto: la skill non ha parole sue.

| Chiave | Contenuto |
|---|---|
| `insiemi[]` | `nome`, `file` (glob, `**` ammesso), `escludi` (glob), `gruppi` (quali gruppi di regole valgono per quei file; senza `gruppi` valgono tutti) |
| `regole[]` | `id`, `gruppo` (per esempio `lessico`, `gergo`), `modello` (espressione regolare), `flags` (`i`, `m`, `s`), `messaggio`, `gravita` (`avviso` o `errore`, default `avviso`), `fonte` (da dove viene la regola), `citazioni` (`true` per cercare anche dentro «…», “…” e codice; il default li salta), `vicino` (seconda espressione che deve stare entro `distanza` caratteri), `senza` (la regola scatta solo se questa espressione **non** sta entro `distanza`), `tranne` (eccezione: se sta entro `distanza`, la regola non scatta), `distanza` (default 40), `tipi` (`html`, `js`, `md`; vuoto = tutti) |
| `glossario[]` | `termine` (espressione), `spiegazione` (espressione che dimostra che il termine è spiegato: deve stare entro `distanza` caratteri, default 150, da almeno un'occorrenza del termine), `distanza`, `messaggio`, `gravita`, `fonte` |

Che cosa si legge: in HTML il testo tra i tag più `alt`, `title`, `aria-label`, `data-titolo` e
`data-lettura`, senza script, stili e commenti; in JS le stringhe che contengono almeno due parole, senza
commenti (e, se la stringa contiene HTML, solo il testo che si vede); in Markdown il testo senza blocchi di codice, commenti, frontespizio YAML e destinazioni dei
link. Le righe riportate sono quelle del file originale.

Uscita: `file:riga: gravità regola: messaggio (fonte)`, o JSON con `--json` (campi `file`, `riga`,
`regola`, `gravita`, `messaggio`, `fonte`, `estratto`). Codice d'uscita 0 se non ci sono errori, 1 se ce
n'è almeno uno (con `--avvisi-come-errori` anche per gli avvisi), 2 se la configurazione non è valida.

## Come tornare indietro

Non serve: basta cancellare i file generati.

## Sicurezza e dati personali

Nessuna credenziale. Le slide possono contenere nomi, ruoli e contatti degli autori: inserisci solo
quelli che si possono mostrare in pubblico. I loghi DH UNICA sono un marchio del Centro, esclusi dalla
licenza MIT del repository: si usano solo per materiali del DH.

## Limiti noti

- `controllo-testi`: le regole sono espressioni regolari su una riga di testo visibile (o su una finestra di
  caratteri): non capiscono il senso della frase, quindi segnalano e non giudicano. Il glossario controlla
  la spiegazione vicino al termine, non per slide. Le stringhe di JS sono riconosciute da un'analisi semplice: una
  stringa con una sola parola non si controlla.
- Solo i 9 layout del catalogo: contenuti molto diversi vanno spezzati o adattati. Le microapp
  (animazioni e interazioni dentro una slide) si fanno a mano, solo su richiesta.
- Il renderer non gestisce ancora le note per chi parla né la vista per chi parla in una seconda
  finestra: per ora si aggiungono a mano, come descritto nel file di riferimento della skill.
- Dai PDF non si estraggono le immagini incorporate: servono gli originali o i ritagli delle pagine.
- I font arrivano da Google Fonts: senza connessione la resa usa font di sistema.

## Manutenzione

- **Manutentore:** Alessandro Capra (@caprowsky)
- **Versione:** vedi `.claude-plugin/plugin.json` e [CHANGELOG](CHANGELOG.md)
- **Segnalazioni:** issue su GitHub con l'etichetta `dh-comunicazione`
