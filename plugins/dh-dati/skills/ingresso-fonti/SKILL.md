---
name: ingresso-fonti
description: >-
  Porta il materiale di una ricerca passata (un DVD, cartelle di lavoro, file Word e PDF) in fonti
  riusabili: un catalogo CSV con percorso, tipo, impronta SHA-256, durata e codec, e un file Markdown
  per ogni testo, con intestazione YAML (segnatura, data, lingua, origine con impronta, chi ha
  prodotto il testo, stato di verifica) generato da un manifesto CSV. Il testo non si corregge mai.
when_to_use: >-
  Quando qualcuno del DH ha il materiale di una ricerca vecchia da riportare in un progetto: "ho il DVD
  della ricerca del 2011", "catalogami i file con le impronte", "converti in Markdown le trascrizioni
  dei documenti", "fammi il manifesto dei testi", "controlla che i file d'origine non siano cambiati";
  oppure invoca /dh-dati:ingresso-fonti. Non per pubblicare i dati sul sito (usa pubblicazione-dataset),
  né per trascrivere video o audio, né per correggere o normalizzare il contenuto dei testi.
argument-hint: "[cartella con il materiale della ricerca]"
---

# /dh-dati:ingresso-fonti

Porta il materiale di una ricerca passata dentro un progetto come fonti riusabili: un **catalogo** dei
file con le impronte e un **Markdown per ogni testo**, con un'intestazione che dice da dove viene, chi
l'ha prodotto e se una persona l'ha controllato. Lavora a bozze: scrive file nel repository del
progetto, non pubblica nulla.

## Regole (non negoziabili)

1. **Si chiede, non si indovina.** Ogni scelta variabile (cartelle, selezione dei file, colonne del
   manifesto, campi dell'intestazione) passa da `AskUserQuestion`, con un'opzione «(Consigliata)»
   motivata. Se la risposta è già nella richiesta, la riporti nel riepilogo senza richiederla.
2. **I file d'origine non si toccano.** Né spostati, né rinominati, né salvati di nuovo. Le conversioni
   scrivono solo nella cartella di uscita.
3. **Il testo non si corregge.** Refusi, grafie, punteggiatura e note di lavoro lasciate nel file
   restano come sono. Gli errori si segnalano nel campo `note` o in una issue, mai nel testo.
4. **Niente dati inventati.** Segnatura, data, lingua, istituto e titolo vengono dal file o da chi
   conosce la fonte. Se non ci sono si scrive «non indicata» (istituto: «non indicato») e si apre un
   dubbio. Una data o un'attribuzione dedotte si dichiarano come tali nelle `note`.
5. **Il generato in automatico si dichiara.** Ogni file ha `prodotto_da` e `verifica`; `verifica` resta
   «non verificato» finché una persona non l'ha controllato davvero (un controllo fatto da un agente
   non conta).
6. **I media non entrano nel repository**: il catalogo li descrive, i file restano dove sono.
7. Gli script si lanciano con `python3 -I ${CLAUDE_SKILL_DIR}/scripts/<script>.py`.

## Domande all'avvio

1. **Dove sono i file** del materiale (cartella d'origine) e **dove sta il progetto** (radice del
   repository in cui scrivere).
2. **Che cosa catalogare**: tutto o una parte (un capitolo, un tema)? Proponi di partire da un pilota
   piccolo e di allargare dopo.
3. **Dove scrivere** catalogo, manifesto e testi: proponi `raw/` e le sue sottocartelle se esiste, altrimenti
   `fonti/`.
4. **Chi ha prodotto i testi** e che cosa scrivere in `prodotto_da` e `conversione_chi` (persone della
   ricerca, quale modello fa la conversione).
5. **Campi dell'intestazione** oltre al minimo (`id`, `titolo`, `data`, `segnatura`, `lingua`, `forma`,
   `istituto`, `capitolo`, `note`, origine, impronta, `prodotto_da`, `verifica`): ne servono altri?

## Procedura

1. **Prerequisiti.** Controlla `python3`, `ffprobe` (media), `soffice` (.doc, .odt, .docx), `pdftotext`
   (PDF). Se manca uno strumento che serve, dillo prima di cominciare.
2. **Selezione.** Parti da `${CLAUDE_SKILL_DIR}/assets/selezione.txt`: copiala nel progetto e compilala
   con l'utente (righe `@tipo` e glob, una nota per i casi dubbi). Cerca i file nella cartella
   d'origine e decidi uno per uno con l'utente ciò che entra; ciò che si esclude lo si scrive in
   commento nella selezione, con il motivo.
3. **Catalogo.**
   ```bash
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/catalogo.py --origine <cartella> \
     --selezione <selezione.txt> --csv <progetto>/raw/catalogo.csv
   ```
   Ripetibile: a parità di file dà lo stesso CSV. I file con la stessa impronta si catalogano una volta
   sola e l'altra copia resta nelle note (`--tieni-doppioni` li tiene tutti). Per sapere se qualche file
   d'origine è cambiato o sparito: `python3 -I ${CLAUDE_SKILL_DIR}/scripts/catalogo.py --controlla --origine <cartella>
   --csv <progetto>/raw/catalogo.csv` (non serve `--selezione`: i percorsi si leggono dal CSV).
4. **Manifesto dei testi.** Parti da `${CLAUDE_SKILL_DIR}/assets/manifesto-testi.csv` e dalla
   configurazione `${CLAUDE_SKILL_DIR}/assets/ingresso-fonti.json` (copiala nella radice del progetto e
   adattala). Una riga per testo: `id`, `file`, `titolo`, `data`, `segnatura`, `lingua`, `forma`
   (trascrizione, traduzione, regesto, copione…), `istituto` (o «non indicato»), `capitolo`, `note`.
   Colonne facoltative: `data_incerta`, `trascrizione`, `prodotto_da`, `verifica`, `destinazione`.
   Compila le righe dai dati che ci sono; dove un dato manca scrivi «non indicata», mai un'ipotesi.
   Il manifesto lo controlla una persona prima della conversione.
5. **Conversione.**
   ```bash
   python3 -I ${CLAUDE_SKILL_DIR}/scripts/converti_testi.py --radice <progetto> [--solo ID]
   ```
   Idempotente: un file già scritto con lo stesso contenuto resta com'è (la data della riga
   `conversione` non conta). Un testo vuoto (file senza contenuto) produce la sola intestazione, con
   una riga che lo dichiara.
6. **Verifica.** `python3 -I ${CLAUDE_SKILL_DIR}/scripts/converti_testi.py --radice <progetto> --verifica`:
   controlla che l'origine non sia cambiata dopo la conversione (impronta), che l'intestazione sia
   completa e che nessun file del manifesto manchi. Esce con 1 se trova un problema.
7. **Controllo a campione.** Apri con l'utente due o tre file convertiti accanto all'originale e
   verifica che il testo coincida (accenti, tabelle, note a piè di pagina).

## Output per l'utente

Riporta: quanti file sono nel catalogo (per tipo, con dimensione totale e doppioni), quante righe del
manifesto sono state convertite e quante no (con il perché), l'esito di `--verifica`, i dubbi da
chiarire con gli autori (da proporre come issue) e dove stanno i file prodotti, con i percorsi. Ricorda
che tutto è «non verificato» finché una persona non l'ha controllato. Non fare commit né push senza che
l'utente lo chieda.
