# Come leggere il rapporto dei componenti di terzi

`rapporto-terzi.md` (e il suo `rapporto-terzi.json`) lo scrive `terzi_modelli.py`, di solito alla fine di una
serie. Mette insieme gli alberi JSON di tutti i modelli e, dove la conversione è stata fatta, il
`rapporto.json` con gli oggetti tolti.

## Che cosa è un componente «sospetto»

Un componente di terzi è un oggetto non disegnato da chi ha fatto il modello (di norma scaricato dal 3D
Warehouse di SketchUp). Dal file non si può dire con certezza da dove venga: lo script cerca **segnali**, e ogni
segnale è solo un indizio:

| Segnale | Perché | Si regola con |
|---|---|---|
| nome che comincia con un prefisso dell'elenco del progetto | nomi già riconosciuti da una persona (es. `Barrel`, `splitLog`) | `terzi.criteri.nomi` nel manifesto |
| nome in scrittura non latina | gruppi creati con l'interfaccia di SketchUp in cinese o giapponese (`群組#1`, `グループ#2`) | `scrittura_non_latina` |
| descrizione presente | i componenti scaricati ne portano spesso una («A wooden barrel»), quelli disegnati a mano di rado | `descrizione_presente` |

Le definizioni con zero istanze restano nel file ma non nella geometria: si contano a parte (colonna «Non usate»)
e non sono sospette da sole.

## Le colonne

- **Istanze**: quante volte il componente compare nel modello (dall'albero di SketchUp).
- **Dove**: il percorso nell'albero (i genitori, dalla radice). I gruppi non hanno nome d'istanza e per loro il
  rapporto dà solo il numero di istanze; per gli oggetti tolti dalla pipeline il rapporto riporta anche il
  centro in metri (coordinate del modello).
- **Tolto dalla pipeline**: oggetti e triangoli che la conversione ha tolto per i prefissi di `terzi` nella
  configurazione del modello; «pipeline non eseguita» se manca il `rapporto.json`.
- **Licenza**: quella scritta da una persona in `terzi.licenze` del manifesto, con la fonte; altrimenti «non
  nota». **La skill non decide le licenze**: il rapporto è l'elenco da portare a chi ha i diritti sul modello.

## Che cosa non fa

- Non verifica la licenza in rete e non interroga il 3D Warehouse.
- Non riconosce i componenti che hanno nome e descrizione generici (`Component#3`) anche se vengono da terzi:
  un elenco di nomi sospetti si allarga a mano, dopo averli guardati nel modello.
- Non toglie niente dal GLB oltre ai prefissi di `terzi`: gli altri sospetti restano finché una persona decide.
