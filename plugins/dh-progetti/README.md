# dh-progetti

> Progetti di ricerca del DH con Claude Code: attività raccontate nelle issue di GitHub, piano allineato alle issue, controlli prima della pull request.

| Skill | Comando | Livello |
|---|---|---|
| `documentazione-attivita` | `/dh-progetti:documentazione-attivita` | produzione |
| `controllo-prima-della-pr` | `/dh-progetti:controllo-prima-della-pr` | sola lettura |

## Cosa fa

Fa raccontare nelle issue di GitHub il lavoro di un progetto di ricerca: commenti firmati di avvio,
avanzamento e chiusura, screenshot dei risultati, stato dell'issue nel progetto GitHub e un file del
piano (per esempio `PLAN.md`) che resta allineato alle issue. Prima di aprire una pull request lancia i
controlli del progetto e dice quali falliscono. Chi non ha seguito la sessione, persona o autore, capisce
come si è arrivati al risultato e può verificarlo.

I valori del progetto (proprietario e numero del progetto GitHub, nomi dei campi, stati, fasi, cartella
delle immagini, controlli) stanno in un solo file del repository, `.dh/progetto.json`; il plugin non ne
contiene nessuno.

## Quando usarla

**Sì:** «metti l'issue 12 in corso e prepara il commento di avvio», «scrivi la bozza di chiusura per
l'issue 12», «allega questo screenshot all'issue», «le attività chiuse sono documentate?», «il piano è
allineato alle issue?», «lancia i controlli prima della PR».

**No:** creare le issue o decidere le attività; revisione del codice (per quella c'è la revisione di
codice di Claude Code); repository senza un progetto GitHub (lo stato nel progetto serve solo ai comandi
`stato`, `piano` e `documentazione`; `commento`, `immagine`, `link` e i controlli funzionano anche senza).

## Installazione

```
/plugin marketplace add Dh-unica/dh-unica-skill
/plugin install dh-progetti@dh-unica-skill
```

Aggiornamento: `/plugin marketplace update dh-unica-skill` (o aggiornamento automatico da `/plugin`).

## Prerequisiti

- `python3` 3.10 o successivo, `git` e `gh` (GitHub CLI) con login fatto da te: `gh auth login`.
- Per leggere e cambiare il progetto GitHub, `gh` deve avere il permesso `project`:
  `gh auth refresh -s project`.
- `ffmpeg`, solo per ridimensionare le immagini (`attivita.py immagine`).
- Nel repository del progetto, il file `.dh/progetto.json`: si crea con `attivita.py init` oppure si copia
  da `skills/documentazione-attivita/assets/progetto.esempio.json`.

Nessuna credenziale passa dalla chat: la skill usa il login di `gh`.

## Come si avvia

Scrivi a Claude, per esempio:

> Metti l'issue 12 in corso e preparami il commento di avvio

oppure usa `/dh-progetti:documentazione-attivita` e `/dh-progetti:controllo-prima-della-pr`.

## Domande che ti farà

La skill non decide al posto tuo: per ogni scelta variabile propone un'opzione consigliata e chiede.

1. Proprietario e numero del progetto GitHub, e quale campo indica la fase (se manca la configurazione).
2. Se usare un file del piano e quale.
3. Cartella delle immagini (la predefinita è `docs/attivita/<issue>/`).
4. Numero dell'issue, ruolo di chi firma e modello, per ogni commento.
5. Controllo completo o rapido, prima della pull request.

## Cosa modifica

**Livello:** produzione (`documentazione-attivita`); sola lettura (`controllo-prima-della-pr`)

- **Nel progetto GitHub**: i campi stato e fase di un'issue (`stato`), e l'aggiunta al progetto se
  l'issue non c'è. Ogni cambio si può provare a vuoto con `--dry-run`.
- **Nel repository**: `.dh/progetto.json` (`init`), le immagini nella cartella dell'issue (`immagine`) e,
  con `piano --correggi`, i soli segni di stato del file del piano. Il commit lo fai tu, su un branch.
- **Fuori dal repository**: cache dei campi del progetto e registro dei cambi di stato, in
  `${CLAUDE_PLUGIN_DATA}` o, in mancanza, in `~/.cache/dh-progetti/`.
- **Non pubblica commenti**: `commento` stampa una bozza; la pubblichi tu, o Claude dopo la tua conferma.
- `controllo-prima-della-pr` non scrive nulla: lancia i comandi che hai scritto in `controlli` (che
  possono fare quello che fanno) e git/gh in lettura.

## Come tornare indietro

- Cambio di stato: `attivita.py annulla` riporta l'ultimo cambio registrato al valore precedente (e toglie
  dal progetto l'issue che quel cambio aveva aggiunto); `annulla --dry-run` mostra che cosa farebbe.
- Immagini e configurazione: sono file del repository, si annullano con git.
- Segni di stato del piano: `git restore <file del piano>`.

## Sicurezza e dati personali

- Credenziali: nessuna propria; si usa il login di `gh`. Nel repository non entrano token.
- I commenti e le immagini finiscono nell'issue, visibile a chi ha accesso al repository (a tutti, se è
  pubblico): niente dati personali di persone viventi negli screenshot.
- I comandi in `controlli` sono eseguiti con la shell dalla radice del repository: scrivi in
  `.dh/progetto.json` solo comandi di cui ti fidi, come faresti con uno script del progetto.
- L'indirizzo delle immagini usa il commit, non il branch: resta valido dopo il merge.

## Limiti noti

- Lo stato nel progetto si legge e si scrive per un solo progetto GitHub alla volta (quello della
  configurazione).
- `documentazione` riconosce i commenti per la firma `**ruolo** · avvio|avanzamento|chiusura · modello`;
  il tipo può nominare più voci («avvio e avanzamento» conta come avvio e come avanzamento) o avere una
  specificazione tra parentesi («chiusura (parte di X)»); un tipo sconosciuto («revisione») e i commenti
  scritti in altra forma non contano.
- Il controllo `branch` non usa la rete: confronta con l'ultimo `origin/main` noto e avvisa (senza fallire) se l'ultimo `git fetch` risale a più di un giorno fa; `--fetch` aggiorna prima la base (senza rete prosegue con un avviso).
- I controlli girano uno dopo l'altro, non in parallelo.
- Il formato del piano riconosciuto è quello a schede `## Titolo {#id}` e compiti `- [ ] Titolo (#n) {#id}`.

## Manutenzione

- **Manutentore:** Alessandro Capra
- **Versione:** vedi `.claude-plugin/plugin.json` e [CHANGELOG](CHANGELOG.md)
- **Segnalazioni:** issue su GitHub con l'etichetta `dh-progetti`
