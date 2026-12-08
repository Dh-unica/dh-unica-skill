# Regole di abbinamento e formato della configurazione

## Come nasce una proposta

Ogni regola dà un candidato (documento, punteggio da 0 a 1, motivo). Vince il punteggio più alto; se più
regole propongono lo stesso documento il punteggio sale di 0,03 per regola (massimo 0,99) e i motivi si
uniscono; se propongono documenti diversi il motivo lo dice («in disaccordo»).

| Regola | Quando scatta | Punteggio |
|---|---|---|
| `registro` | tutte le parole di un gruppo di `parole` di un documento compaiono (a parole intere, senza accenti né maiuscole) nel percorso della foto | 0,95 |
| `cartella` | la foto sta sotto una cartella di `cartelle_documento`, in una sottocartella: il nome della sottocartella è il documento (id stabile `fascicolo-<nome>-<sigla>`) | 0,90 |
| `doppione` | un'altra foto, già abbinata con `registro` o `cartella`, ha somiglianza ≥ `soglie.doppione` (dHash 16×16 e pHash 8×8, indice condiviso con `trascrizione-video`) | la somiglianza, al massimo 0,97 |
| `sequenza` | la foto abbinata appena prima e quella appena dopo (per ora di scatto EXIF) entro `soglie.pausa_s` secondi | 0,85 se le due sono dello stesso documento; 0,65 se ce n'è una sola; 0,45 se sono di documenti diversi (confine tra due fascicoli) |

`registro` e `cartella` danno l'etichetta; `doppione` e `sequenza` la estendono alle foto che non l'hanno
(un solo passaggio, senza catene). Le foto senza ora di scatto (nessun EXIF) non hanno `sequenza`.
Il `gruppo` di ogni foto è l'insieme degli scatti di seguito nella stessa cartella (pausa > `pausa_s` o
cartella diversa = nuovo gruppo): serve a chi controlla per decidere a colpo d'occhio. La `famiglia` raccoglie
le copie (somiglianza ≥ `soglie.doppione`, anche per catena) ed è vuota per le foto senza copie: la pagina
di conferma ha un pulsante che applica l'esito scelto a tutto il gruppo e alle copie che non ne hanno uno.

## Misura

`misura` prende le foto con etichetta sicura (`registro` o `cartella`), nasconde l'etichetta di una per
volta, e quella delle sue copie (stesso nome e stessa ora di scatto: una stessa foto può stare in due
fascicoli, e allora è giusto uno dei due), e guarda se `doppione` e `sequenza` la ritrovano. Dichiara
sempre da dove vengono i casi noti: la misura vale per quel tipo di foto.

## Configurazione (JSON con righe `//` di commento)

| Campo | Significato |
|---|---|
| `radice`, `media` | cartella della configurazione (default) e cartella da cui partono i percorsi delle foto |
| `uscita` | cartella di lavoro (fuori da Git, se pesa) |
| `titolo` | titolo della pagina di conferma |
| `foto` | cartelle delle foto, relative a `media` |
| `estensioni`, `escludi` | tipi di file; modelli `fnmatch` di percorsi relativi da saltare |
| `cartelle_documento` | cartelle i cui figli sono fascicoli |
| `documenti` | registro: `id` (minuscole, cifre, trattini), `titolo`, `segnatura`, `parole` |
| `soglie` | `pausa_s`, `doppione`, `minimo_byte`, `punteggio_minimo` |

## Uscite

- `proposte.csv`: `foto, gruppo, famiglia, documento, segnatura, punteggio, regola, motivo, verificato, note`
- `firme-<id>.csv` (esportato dalla pagina): `foto, esito, documento, firmato_da, data, note`; esiti
  `conferma`, `corretto` (serve `documento`, che deve stare nel registro o tra i fascicoli), `nessuno`
- `proposte-firmate.csv`: come `proposte.csv`, con `verificato = persona: Nome, data` per le foto firmate
  e la proposta automatica conservata in `note`
