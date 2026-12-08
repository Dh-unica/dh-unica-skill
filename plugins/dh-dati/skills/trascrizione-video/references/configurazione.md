# Configurazione dei capitoli

Un file JSON per progetto, passato con `--config`. Le righe che cominciano con `//` sono commenti (il
resto deve essere JSON valido). Un modello commentato è in `assets/configurazione-modello.jsonc`.

## Radici dei percorsi

| Radice | Chiave | Di default | Vale per |
|---|---|---|---|
| `radice` | `radice` | cartella del file di configurazione | copioni, `mappa_fonti`, `uscita` |
| `media` | `media` (e `--media`) | la radice | video, voci, cartelle di immagini e di video candidati |

I percorsi relativi si risolvono rispetto a queste radici; `~` e percorsi assoluti vanno bene. `--media` e
`--uscita` da riga di comando sostituiscono le chiavi (utile in un worktree o su un'altra macchina).

## Valori comuni

| Chiave | Predefinito | Significato |
|---|---|---|
| `uscita` | `lavoro-video` | cartella delle uscite; ogni capitolo ha la sua sottocartella `<id>/` |
| `lingua` | `it` | lingua del parlato |
| `modello` | `large-v3` | modello Whisper |
| `crf`, `preset` | `19`, `medium` | qualità e velocità di x264 |
| `soglie.interlacciato` | `0.15` | quota di fotogrammi interlacciati (idet) oltre la quale si deinterlaccia |
| `soglie.scena` | `0.1` | soglia `scene` di ffmpeg per i tagli |
| `soglie.salto_hash` | `95` | bit di dHash (su 256) di differenza tra due fotogrammi a 1 s per un taglio |
| `soglie.scena_minima` | `1.5` | secondi: tagli più vicini si uniscono |
| `soglie.hash` | `0.88` | somiglianza minima (dHash+pHash) per accettare un candidato |
| `soglie.orb` | `30` | corrispondenze ORB coerenti per accettare un candidato |
| `soglie.passo` | `1.0` | secondi tra i fotogrammi dei video candidati |
| `sostituzioni` | nessuna | coppie `"sbagliato": "giusto"` applicate dopo Whisper, a parole intere (maiuscole e minuscole contano): per i nomi propri che il glossario non basta a far scrivere bene. Ogni coppia si conta e si dichiara (intestazione del Markdown, `NOTE` del WebVTT, rapporto); il testo resta «generato in automatico, non verificato». Cambiare le coppie rifà il passo di trascrizione. Ogni capitolo può aggiungerne o cambiarne |
| `mappa_fonti` | nessuna | CSV `file,segnatura,tipo` per riempire segnatura e tipo dei file trovati |
| `escludi` | nessuno | nomi di file, o schemi con `*`, `?`, `[...]` (fnmatch, maiuscole e minuscole contano), che non si propongono mai come candidati di nessun capitolo: per esempio i montaggi dei capitoli (`[0-9][0-9]-*.mp4`, `corredo-*.mp4`). Si sommano agli `escludi` del capitolo |
| `immagini`, `video_candidati` | vuote | cartelle dei candidati (ricorsive); ogni capitolo può sostituirle |

## Capitoli

| Chiave | Obbligatoria | Significato |
|---|---|---|
| `id` | sì | lettere, cifre, punto, trattino; è anche il nome della cartella di uscita |
| `video` | sì | file del video (qualunque formato legga ffmpeg) |
| `titolo` | no | titolo mostrato nei rapporti (default: l'id) |
| `sha256` | no | checksum dal catalogo, scritto nell'intestazione della trascrizione |
| `glossario` | no | elenco di parole suggerite a Whisper |
| `sostituzioni` | no | coppie `"sbagliato": "giusto"` in più rispetto a quelle comuni (a parità di «sbagliato» vale quella del capitolo) |
| `copione` | no | `{"file": ..., "da": "<espressione regolare>", "a": "<espressione regolare>"}`: il testo parte dalla riga che corrisponde a `da` (esclusa: è il titolo) e arriva alla riga che corrisponde ad `a` (esclusa) o alla fine. I commenti HTML (segnapagina) si ignorano |
| `voce_sola` | no | `{"voce": "<file audio>", "tratti": "inizio:ritardo,...", "punti": "s,s,s"}`: rifà il video con la sola voce. I tratti si misurano abbinando le parole della voce a quelle del video; `punti` (secondi su cui misurare lo scarto) è facoltativo |
| `immagini`, `video_candidati` | no | sostituiscono le cartelle comuni |
| `escludi` | no | nomi di file o schemi (fnmatch) da non proporre come candidati (il video stesso e i suoi montaggi), in più di quelli comuni |

## Uscite di un capitolo (`<uscita>/<id>/`)

`<id>.mp4`, `trascrizione.md`, `sottotitoli.vtt`, `confronto-copione.md` e `.json`, `scene.csv`
(candidati, `verificato=no`), `riconosci/` (fotogrammi chiave), `candidati/` (miniature),
`foglio-controllo.html`, `<id>-voce.mp4`, `rapporto.json` e `.md`, `stato.json` (regole del «già fatto»),
`scene-firmate.csv` (dopo `--unisci`). L'indice delle impronte, condiviso tra i capitoli, sta in
`<uscita>/_indice/`; `--tutti` scrive anche `<uscita>/riepilogo.md`.
