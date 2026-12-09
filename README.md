<p align="center">
  <a href="https://dh.unica.it">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/img/dh-logo-white.png">
      <img src="docs/img/dh-logo-black.png" alt="DH UNICA - Digital Humanities, Università di Cagliari" width="300">
    </picture>
  </a>
</p>

<h1 align="center">dh-unica-skill</h1>

<p align="center">
  <strong>Le procedure del Centro DH UNICA, pronte da usare con gli agenti di intelligenza artificiale.</strong>
</p>

<p align="center">
  <a href="https://dh.unica.it"><img alt="DH UNICA" src="https://img.shields.io/badge/DH-UNICA-2f4299?style=for-the-badge"></a>
  <a href="https://storia.dh.unica.it"><img alt="Storia digitale" src="https://img.shields.io/badge/storia.dh.unica.it-portale-3980bf?style=for-the-badge"></a>
  <a href="https://github.com/Dh-unica"><img alt="GitHub Dh-unica" src="https://img.shields.io/badge/GitHub-Dh--unica-163a6b?style=for-the-badge&logo=github"></a>
</p>
<p align="center">
  <a href="https://agentskills.io"><img alt="Standard Agent Skills" src="https://img.shields.io/badge/standard-Agent%20Skills-27a7e5"></a>
  <a href="https://code.claude.com/docs/en/plugins/install"><img alt="Marketplace Claude Code" src="https://img.shields.io/badge/Claude%20Code-marketplace-163a6b"></a>
  <a href="https://github.com/Dh-unica/dh-unica-skill/actions/workflows/validate.yml"><img alt="Validazione" src="https://github.com/Dh-unica/dh-unica-skill/actions/workflows/validate.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licenza MIT" src="https://img.shields.io/badge/licenza-MIT-green"></a>
</p>

---

## Che cos'è

Al [Centro interdipartimentale per l'Umanistica Digitale](https://dh.unica.it) dell'Università di
Cagliari molti lavori si ripetono di progetto in progetto: riportare nei portali del DH il sito di una
ricerca, preparare le fonti di una ricerca passata, pubblicare un dataset, fare una presentazione con
l'identità visiva del Centro. Finora le scelte, le cautele e gli errori già fatti restavano nella memoria
di chi aveva fatto il lavoro.

Questo repository raccoglie quelle procedure come **skill**: istruzioni operative che un agente di IA
(Claude Code, ma anche Codex, Copilot, Cursor, Gemini e altri) segue per conto tuo. Ogni skill porta con sé
le regole del DH (la name convention `{ambito}.dh.unica.it/{progetto}`, la tutela dei dati personali,
nessuna pubblicazione senza conferma) e gli script già collaudati sui progetti reali.

**A cosa serve:** meno lavoro ripetitivo, risultati uniformi tra persone e progetti, conoscenza che resta
quando le persone cambiano.

**Come si usa:** chiedi in linguaggio naturale, per esempio «porta il sito del progetto X dentro
storia.dh.unica.it». La skill si attiva da sola, ti fa le domande sulle scelte che spettano a te, esegue,
verifica e ti riporta l'esito.

<p align="center">
  <img src="docs/img/come-funziona.svg" alt="Schema: il marketplace contiene cinque plugin per area, i plugin contengono skill, le skill si usano in Claude Code e in molti altri agenti" width="900">
</p>

<p align="center">
  <a href="#installazione"><img alt="Installa: due comandi in Claude Code" src="https://img.shields.io/badge/Installa-due_comandi_in_Claude_Code-2f4299?style=for-the-badge"></a>
</p>

<p align="center">
  <b><a href="#installazione">Installazione</a></b> ·
  <a href="#catalogo">Catalogo</a> ·
  <a href="#esempi">Esempi</a> ·
  <a href="#altri-agenti">Altri agenti</a> ·
  <a href="#contribuire">Contribuire</a> ·
  <a href="#licenza-e-crediti">Licenza</a>
</p>

> [!TIP]
> **Hai già Claude Code?** Scrivi questi due comandi nella chat, poi apri una nuova sessione:
>
> ```text
> /plugin marketplace add Dh-unica/dh-unica-skill
> /plugin install dh-dati@dh-unica-skill
> ```
>
> Al posto di `dh-dati` metti il plugin che ti serve: l'elenco è nel [catalogo](#catalogo).

## Installazione

### Claude Code (consigliato)

**1. Aggiungi il marketplace**, una volta sola:

```text
/plugin marketplace add Dh-unica/dh-unica-skill
```

**2. Installa i plugin che ti servono:**

```text
/plugin install dh-comunicazione@dh-unica-skill
/plugin install dh-dati@dh-unica-skill
/plugin install dh-progetti@dh-unica-skill
/plugin install dh-siti@dh-unica-skill
/plugin install dh-strumenti@dh-unica-skill
```

**3. Apri una nuova sessione** e chiedi quello che ti serve, oppure richiama una skill per nome
(`/dh-dati:ingresso-fonti`).

Gli stessi passi dal terminale, con tutti i plugin in un colpo:

```bash
claude plugin marketplace add Dh-unica/dh-unica-skill
for p in dh-comunicazione dh-dati dh-progetti dh-siti dh-strumenti; do
  claude plugin install "$p@dh-unica-skill"
done
```

<p align="center">
  <img src="docs/img/installazione-claude-code.png" alt="Terminale: claude plugin marketplace add Dh-unica/dh-unica-skill aggiunge il marketplace, claude plugin install dh-dati@dh-unica-skill installa il plugin, claude plugin details mostra le cinque skill di dh-dati" width="860">
  <br><sub>L'installazione dal terminale, con l'output vero di Claude Code (9 dicembre 2026).</sub>
</p>

| Per | Comando |
|---|---|
| aggiornare | `/plugin marketplace update dh-unica-skill`, oppure l'aggiornamento automatico in `/plugin › Marketplaces` |
| vedere che cosa contiene un plugin | `claude plugin details dh-dati@dh-unica-skill` |
| rimuovere un plugin | `claude plugin uninstall dh-dati@dh-unica-skill` |

Un plugin si aggiorna quando cambia la sua versione.

### In un progetto del DH, già configurato

Nel repository del progetto si aggiunge a `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "dh-unica-skill": {
      "source": { "source": "github", "repo": "Dh-unica/dh-unica-skill" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "dh-siti@dh-unica-skill": true
  }
}
```

Chi apre il progetto e accetta la richiesta di fiducia della cartella trova il marketplace già registrato;
il plugin va comunque installato una volta (`claude plugin install dh-siti@dh-unica-skill`).

### Con un altro agente

Si copia la cartella della skill dove l'agente la cerca, quasi sempre `.agents/skills/`:

```bash
git clone https://github.com/Dh-unica/dh-unica-skill.git
mkdir -p ~/.agents/skills
cp -r dh-unica-skill/plugins/dh-comunicazione/skills/creazione-slide ~/.agents/skills/
```

La cartella giusta per ogni agente è in [Altri agenti](#altri-agenti). Per aggiornare: `git pull` e una
nuova copia.

## Catalogo

| Plugin | Comando | A cosa serve | Livello |
|---|---|---|---|
| `dh-comunicazione` | `/dh-comunicazione:creazione-slide` | Genera presentazioni nello stile grafico ufficiale DH UNICA | bozze |
| `dh-comunicazione` | `/dh-comunicazione:controllo-testi` | Controlla i testi visibili di file HTML, JS e Markdown con le regole del progetto | sola lettura |
| `dh-dati` | `/dh-dati:ingresso-fonti` | Porta il materiale di una ricerca passata in fonti riusabili: catalogo con impronte e testi in Markdown | bozze |
| `dh-dati` | `/dh-dati:trascrizione-video` | Da un capitolo video produce trascrizione, sottotitoli e scene riconosciute, da far verificare a una persona | bozze |
| `dh-dati` | `/dh-dati:abbinamento-immagini` | Propone a quale documento appartiene ogni foto, con una pagina di conferma da firmare | bozze |
| `dh-dati` | `/dh-dati:conversione-modelli-3d` | Converte i modelli 3D di una ricerca (COLLADA o glTF) in GLB leggeri per il web, con inventario | bozze |
| `dh-dati` | `/dh-dati:pubblicazione-dataset` | Trasforma un dataset di ricerca in un'app statica esplorabile per GitHub Pages e WordPress | bozze |
| `dh-progetti` | `/dh-progetti:documentazione-attivita` | Racconta le attività nelle issue con commenti firmati e screenshot e tiene PLAN.md allineato alle issue | produzione |
| `dh-progetti` | `/dh-progetti:controllo-prima-della-pr` | Lancia i controlli del progetto prima di aprire una pull request | sola lettura |
| `dh-siti` | `/dh-siti:ricognizione-minisito` | Analizza un minisito di progetto e prepara il piano di migrazione | sola lettura |
| `dh-siti` | `/dh-siti:migrazione-minisito` | Migra un minisito di progetto nel portale `{ambito}.dh.unica.it` | produzione |
| `dh-siti` | `/dh-siti:controllo-anteprima` | Controlla nel browser le pagine di un sito statico prima della pubblicazione, con schermate desktop e mobile | sola lettura |
| `dh-strumenti` | `/dh-strumenti:crea-skill` | Crea una nuova skill secondo lo standard DH | bozze |
<!-- fine-catalogo -->

Il **livello** dice che cosa può modificare una skill: *sola lettura* non cambia nulla; *bozze* crea file o
contenuti non pubblicati; *produzione* pubblica su servizi reali, sempre dopo la tua conferma e con un modo
per tornare indietro.

Ogni plugin ha un README con le stesse sezioni (che cosa fa, quando usarla, prerequisiti, domande che ti
farà, che cosa modifica, come tornare indietro, sicurezza, limiti):
[`dh-comunicazione`](plugins/dh-comunicazione/README.md) ·
[`dh-dati`](plugins/dh-dati/README.md) ·
[`dh-progetti`](plugins/dh-progetti/README.md) ·
[`dh-siti`](plugins/dh-siti/README.md) ·
[`dh-strumenti`](plugins/dh-strumenti/README.md).

## Esempi

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/img/esempio-migrazione-minisito.jpg" alt="Pagina Equipe del progetto La ricchezza della Chiesa su storia.dh.unica.it, con barra di sezione del progetto">
      <br><sub><b>dh-siti · migrazione-minisito</b>: il sito <i>La ricchezza della Chiesa</i> migrato in
      <a href="https://storia.dh.unica.it/laricchezzadellachiesa/">storia.dh.unica.it/laricchezzadellachiesa</a>,
      con percorso e menu del progetto.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="docs/img/esempio-menu-progetti.jpg" alt="Menu Progetti di storia.dh.unica.it aperto, con il sottomenu del progetto La ricchezza della Chiesa">
      <br><sub><b>dh-siti · migrazione-minisito</b>: il progetto migrato entra nel menu <i>Progetti</i> del
      portale, con le sue pagine nel sottomenu.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/img/esempio-controllo-anteprima.png" alt="Terminale: il controllo dell'anteprima trova su una pagina di prova 4 errori e 4 avvisi, tra cui un collegamento rotto, lo scorrimento orizzontale su telefono, un testo poco contrastato e una misura senza circa">
      <br><sub><b>dh-siti · controllo-anteprima</b>: su una pagina di prova con difetti voluti trova il
      collegamento rotto, lo scorrimento orizzontale su telefono, il testo troppo chiaro e una misura senza
      «circa».</sub>
    </td>
    <td width="50%" valign="top">
      <img src="docs/img/esempio-abbinamento-immagini.png" alt="Pagina di conferma: la foto di una pagina accanto al documento proposto, con segnatura, punteggio, motivo e i campi per l'esito e la firma">
      <br><sub><b>dh-dati · abbinamento-immagini</b>: la pagina di conferma mette ogni foto accanto al
      documento proposto e al motivo; la foto vale come verificata solo con l'esito e il nome di chi
      controlla. Foto di prova disegnate per l'esempio.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/img/esempio-documentazione-attivita.png" alt="Issue 22 di questo repository: il difetto, il commento di avvio e il commento di chiusura firmati con ruolo e modello">
      <br><sub><b>dh-progetti · documentazione-attivita</b>: un'attività di questo repository raccontata
      nell'<a href="https://github.com/Dh-unica/dh-unica-skill/issues/22">issue #22</a>, con i commenti di
      avvio e chiusura firmati da ruolo e modello.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="docs/img/esempio-creazione-slide.jpg" alt="Slide con card colorate nello stile grafico DH UNICA">
      <br><sub><b>dh-comunicazione · creazione-slide</b>: una slide nello stile DH UNICA (deck di esempio sul
      progetto DOG).</sub>
    </td>
  </tr>
</table>

## Altri agenti

Le skill seguono lo **standard aperto [Agent Skills](https://agentskills.io/specification)**, nato in
Anthropic e adottato da molti agenti: lo stesso `SKILL.md` funziona anche fuori da Claude Code. Sono
sviluppate e collaudate con Claude Code, che le installa come plugin e le aggiorna da solo.

<details>
<summary><b>Dove mettere le skill in ogni agente</b> (percorsi verificati sulla documentazione ufficiale a ottobre 2026)</summary>

| Agente | Produttore | Dove si mettono le skill |
|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/skills) | Anthropic | plugin da questo marketplace (consigliato), `.claude/skills/` |
| [Claude (app e API)](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) | Anthropic | caricamento della cartella in archivio zip |
| [Codex e ChatGPT](https://learn.chatgpt.com/docs/build-skills) | OpenAI | `.agents/skills/`, `~/.agents/skills/` |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) e [VS Code](https://code.visualstudio.com/docs/copilot/customization/agent-skills) | GitHub / Microsoft | `.github/skills/`, `.agents/skills/`, `.claude/skills/` |
| [Cursor](https://cursor.com/docs/context/skills) | Anysphere | `.agents/skills/`, `.cursor/skills/` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | Google | `.agents/skills/`, `.gemini/skills/` |
| [Junie](https://junie.jetbrains.com/docs/agent-skills.html) | JetBrains | `.agents/skills/`, `.junie/skills/` |
| [Kiro](https://kiro.dev/docs/skills/) | AWS | `.kiro/skills/` |
| [OpenCode](https://opencode.ai/docs/skills/) | SST | `.agents/skills/`, `.opencode/skills/` |
| [Goose](https://goose-docs.ai/docs/guides/context-engineering/using-skills) | Block | `.agents/skills/` |
| [Amp](https://ampcode.com/docs/customize/skills) | Amp | `.agents/skills/` |
| [Factory Droid](https://docs.factory.com/cli/configuration/skills) | Factory | `.agents/skills/`, `.factory/skills/` |
| [Letta Code](https://docs.letta.com/letta-code/skills/) | Letta | `.agents/skills/` |
| [Mistral Vibe](https://github.com/mistralai/mistral-vibe) | Mistral AI | `.agents/skills/`, `.vibe/skills/` |
| [Cline](https://docs.cline.bot/customization/skills) | Cline | `.cline/skills/`, `.claude/skills/` |
| [Devin Desktop (ex Windsurf)](https://docs.devin.ai/desktop/cascade/skills) | Cognition | `.agents/skills/`, `.devin/skills/` |

L'elenco aggiornato è nel [Client Showcase di agentskills.io](https://agentskills.io/clients).

</details>

Fuori da Claude Code cambiano tre cose:
- `${CLAUDE_SKILL_DIR}` e `${CLAUDE_PLUGIN_ROOT}` indicano la cartella della skill e quella del plugin;
- le domande all'utente passano dallo strumento di domande dell'agente, se c'è;
- le skill di `dh-siti` usano script condivisi dal plugin: va copiata l'intera cartella `plugins/dh-siti/`.

## Contribuire

Le regole comuni (nomi, struttura, README, versioni, sicurezza, git) sono in
[CONTRIBUTING.md](CONTRIBUTING.md). Il modo più semplice per rispettarle è la skill
`/dh-strumenti:crea-skill`, che fa l'intervista, crea la struttura e la controlla. Prima di ogni merge:

```bash
python3 plugins/dh-strumenti/skills/crea-skill/scripts/check_skills.py .   # standard DH
claude plugin validate . --strict                                          # formato Claude Code
python3 -m pytest -q                                                       # test del marketplace
```

Gli stessi controlli girano su GitHub a ogni pull request, che va approvata dai revisori in
[`.github/CODEOWNERS`](.github/CODEOWNERS). Proposte e segnalazioni:
[issue](https://github.com/Dh-unica/dh-unica-skill/issues).

<details>
<summary><b>Struttura del repository</b></summary>

```text
.claude-plugin/marketplace.json     elenco dei plugin
plugins/<dh-area>/
  .claude-plugin/plugin.json        nome, versione, descrizione, licenza
  README.md                         documentazione standard per le persone
  CHANGELOG.md                      storia delle versioni
  scripts/                          codice condiviso tra le skill del plugin (facoltativo)
  skills/<azione-oggetto>/
    SKILL.md                        istruzioni per l'agente
    references/ assets/ scripts/    materiali della skill (facoltativi)
docs/img/                           immagini di questo README
tests/                              test dei controlli del marketplace
```

</details>

## Licenza e crediti

Il codice e i testi sono rilasciati con [licenza MIT](LICENSE). I **loghi DH UNICA** sono un marchio del
Centro e sono esclusi dalla licenza: si usano solo per materiali del DH.

A cura del [Centro DH UNICA](https://dh.unica.it), Università degli Studi di Cagliari.
Manutentore: [@caprowsky](https://github.com/caprowsky).
