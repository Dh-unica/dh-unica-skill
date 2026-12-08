---
name: abbinamento-immagini
description: >-
  Propone a quale documento appartiene ogni foto di un fondo (foto di fascicoli, carte, rilievi) usando
  la cartella, il nome del file, l'ora di scatto e l'indice delle impronte delle immagini (somiglianze
  e doppioni), mai il testo letto dalla foto. Scrive un CSV con documento, segnatura, punteggio e motivo
  (verificato=no), una pagina statica di conferma con la foto accanto alla proposta che una persona
  firma, e unisce le firme nel CSV fermandosi con un errore se una conferma non è valida.
when_to_use: >-
  Quando qualcuno del DH ha centinaia di foto di documenti da abbinare alle trascrizioni e alle segnature:
  "a quale documento appartiene questa foto?", "abbina le foto dei fascicoli alle trascrizioni", "trova i
  doppioni tra le foto", "fammi la pagina per far confermare gli abbinamenti", "misura quanto funziona
  l'abbinamento"; oppure invoca /dh-dati:abbinamento-immagini. Non per leggere o trascrivere il testo delle
  foto, non per ingrandire o ritoccare le riprese, non per abbinare i fotogrammi di un video (usa
  trascrizione-video).
argument-hint: "[configurazione.json] [proponi | misura | pagina | unisci]"
---

# /dh-dati:abbinamento-immagini

Aiuta a ricondurre centinaia di foto di documenti al loro documento e alla loro segnatura, senza farlo
tutto a mano. Il programma fa le proposte con regole semplici e dichiarate; la persona le guarda e le
firma. Nulla è verificato finché non c'è una firma.

## Regole (non negoziabili)

1. **Si chiede, non si indovina.** Ogni scelta variabile (cartelle delle foto, quali cartelle sono
   fascicoli, registro dei documenti, dove scrivere) passa da `AskUserQuestion` (massimo 4 domande per
   chiamata), con un'opzione «(Consigliata)» motivata. Se la risposta è già nella richiesta o nella
   configurazione, si riporta nel riepilogo.
2. **Le proposte sono generate in automatico e non verificate.** Ogni riga ha `verificato=no`, il
   punteggio, la regola e il motivo. Diventa «persona: Nome, data» solo dopo una conferma firmata e
   unita con `unisci`. La skill non scrive mai «verificato» da sola.
3. **Il testo delle foto non si legge.** Nessuna lettura automatica del contenuto (OCR, modelli di
   immagini) entra nelle proposte né diventa trascrizione. Contano cartella, nome, ora di scatto,
   impronte.
4. **Gli originali non si toccano e le immagini non si ritoccano.** Le foto si leggono soltanto; le
   miniature della pagina sono solo ridotte, mai ingrandite né rielaborate; nessuna immagine generata.
5. **Un esito non ammesso ferma l'unione.** Se il CSV delle conferme ha un esito sconosciuto, una riga
   senza firma, una foto doppia o ignota, un documento che non esiste, `unisci` elenca tutti i problemi e
   non scrive niente (a differenza di `trascrizione-video/foglio.py`, dh-unica-skill#11).
6. **Si dichiara quanto funziona.** La percentuale di abbinamenti giusti si misura sui casi noti con
   `misura` e si riporta con il numero dei casi e da dove vengono; non si promette una percentuale su casi
   di tipo diverso.
7. Testi per l'utente in italiano corretto, con gli accenti. Niente credenziali: la skill non ne usa.

## Domande all'avvio

Chiedi solo quello che non è già chiaro.

1. **Configurazione**: esiste già un file JSON del progetto? Se no, si crea dal modello in
   `${CLAUDE_SKILL_DIR}/assets/configurazione-modello.jsonc` (formato in
   `${CLAUDE_SKILL_DIR}/references/regole.md`).
2. **Foto**: quali cartelle, dove sta la radice da cui partono i percorsi (`--media`), che cosa escludere.
3. **Fascicoli e registro**: quali cartelle hanno per figli i fascicoli (il nome della cartella è il
   documento) e l'elenco dei documenti già noti con la segnatura e le parole che li riconoscono nei nomi.
4. **Casi noti** per la misura: quali foto hanno già un documento sicuro e da dove viene l'elenco.

## Procedura

1. **Prerequisiti**: `python3` e [`uv`](https://docs.astral.sh/uv/), che al primo avvio scarica `numpy`,
   `Pillow`, `imagehash` e OpenCV. Niente GPU: le impronte bastano.
2. **Configurazione** con l'utente; non scrivere percorsi indovinati.
3. **Proposte**: `${CLAUDE_SKILL_DIR}/scripts/abbina_immagini.py proponi --config <file> [--media <radice>]`
   scrive `proposte.csv` (e la cache delle impronte in `indice/`, riusata al giro dopo).
4. **Misura** (prima di fidarsi): `abbina_immagini.py misura --config <file>` nasconde l'etichetta di una
   foto alla volta e scrive `misura.md` con i casi, le giuste, gli errori. Riporta i numeri.
5. **Pagina di conferma**: `abbina_immagini.py pagina --config <file> --id <nome>` scrive `conferma.html` e
   le miniature. Chi controlla la apre nel browser, sceglie l'esito per ogni foto (proposta giusta,
   sbagliata con il documento giusto, nessun documento), scrive il nome ed esporta `firme-<nome>.csv`.
6. **Unione**: `abbina_immagini.py unisci --config <file> --firme firme-<nome>.csv` scrive
   `proposte-firmate.csv`; `proposte.csv` non cambia. In caso di errore, correggi il CSV delle firme e
   rilancia.
7. **Git**: i media, le miniature e le cartelle di lavoro non si committano.

## Output per l'utente

Riepilogo breve:
- numero di foto, quante con una proposta e con quale regola, quante senza;
- i numeri di `misura` (casi, giuste su tutti, giuste sulle proposte) e da dove vengono i casi noti;
- dove sono `proposte.csv`, `conferma.html`, `misura.md`;
- che cosa resta a una persona: guardare le foto, firmare, decidere le foto senza proposta.
Ricorda che nulla è verificato finché non c'è una firma.
