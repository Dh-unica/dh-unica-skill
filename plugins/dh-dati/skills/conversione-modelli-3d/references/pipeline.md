# La conversione «senza stanze»: passi, scelte e limiti

`converti_modello.py` fa lavorare Blender 4.5 LTS in background su un modello intero: nessuna stanza, nessun
volume, nessun taglio per livelli. È la parte generale della pipeline di un progetto; la parte con le stanze
(volumi misurati sulla geometria, livelli, proprietà dal wiki) la scrive il progetto e la serie la lancia con
la modalità `con-stanze`.

## Passi (ognuno cronometrato in `rapporto.json`)

1. **Importa** il COLLADA (o il glTF) e porta in metri: l'unità si legge da `<unit meter="…">` (SketchUp esporta
   in pollici, 0,0254).
2. **Toglie i componenti di terzi** elencati in `terzi` (prefissi dei nomi dei nodi del COLLADA: Blender perde i
   nomi, ma il file li conserva, e lo script risale alle geometrie dei nodi con quel nome e ai loro figli). Li
   registra con triangoli e centro.
3. **Toglie gli oggetti sparsi** fuori da `area_edificio`, se la configurazione ne ha una. Senza area non toglie
   nulla, e il rapporto lo dice (`sparsi.oggetti: 0`).
4. **Alleggerisce le mesh condivise pesanti** (più di `soglia_condivise` facce, usate da più oggetti) con Decimate
   «collapse» a `quota_condivise`, una volta sola per mesh; poi **unisce** tutto in una mesh con un materiale
   piatto per colore (i colori sono quelli del modello, senza texture), in ordine fisso per nome.
5. **Salda i vertici doppi** (`saldatura_m`) e **riduce le facce** fino a `facce_massime`.
6. **Esporta il GLB** (un nodo con il nome dell'`id`; `extras`: tipo, wiki_id, fase, certezza, fonti, versione,
   `semplificata`, triangoli del modello importato; Draco di Blender), scrive l'inventario CSV e `rapporto.json`.
   In `asset.extras`: file d'origine con SHA-256, versione, **nord**, e il blocco `semplificata` (triangoli del
   modello importato e del GLB, oggetti sparsi e di terzi tolti).
7. **Render di controllo** a tratto (Workbench piatto e Freestyle, CPU): `<id>_angolo.png` e `<id>_pianta.png`, con
   le viste di `viste` oppure due viste calcolate dall'ingombro. Niente texture, niente fotorealismo.

## Che cosa si perde, dichiarato

Il GLB è una **versione semplificata** del modello: i triangoli sono ridotti (mesh condivise all'8%, tetto alle
facce), le texture non ci sono, i colori sono uno per materiale. Lo dicono il rapporto, `asset.extras.semplificata`
e le didascalie. Se una mesh condivisa pesante è importante per la lettura del modello (alberi, ringhiere),
aumenta `quota_condivise` o alza la soglia e misura il peso: il budget per il mobile è una proposta (GLB sotto 3 MB,
al massimo 150.000 triangoli), non una regola.

## Istanze condivise e componenti ridimensionati

Se SketchUp esporta con le istanze condivise (`preserve_instancing`, il predefinito dello script Ruby del progetto di
origine), Blender importa un oggetto per istanza ma può comporre male le trasformazioni annidate quando un componente
è stato ridimensionato dentro un altro: nel caso provato (un villaggio modellato in scala ridotta) le case a graticcio,
istanze di un componente grande ridotto al 2-5%, restavano puntini di 4 cm in un modello di 1,2 m, mentre la fase di un
castello senza ridimensionamenti si importava giusta. La cura provata: esportare la geometria **senza istanze**
(`SKP_ISTANZE=0` nello script di esportazione), che dà un COLLADA più pesante (54 MB invece di 6 MB per il villaggio provato) ma con le
coordinate già composte. Si riconosce il caso dal render di controllo: confrontalo sempre con un fotogramma del
render originale. Un modello molto grande (1,4 milioni di triangoli) può non finire l'esportazione senza istanze
nel tempo massimo dello script.

## Modelli in scala ridotta

I modelli possono essere costruiti a una scala che non è quella reale (i villaggi provati misurano 1-2 m): l'ingombro
in metri dell'inventario non è una misura. Il parametro `saldatura_m` (distanza sotto cui i vertici doppi si fondono) è
assoluto: con 1 mm in un modello di 1,2 m sparisce la geometria sottile, e va ridotto (0,2 mm nei villaggi provati).
Il rapporto non lo sa dire da solo: lo vedono il numero di triangoli dopo la saldatura e il render.

## Il nord

Il COLLADA di SketchUp non porta l'orientamento rispetto al nord (nei file provati la parola non compare). Il campo
`nord` della configurazione si compila solo con una fonte; altrimenti i metadati dicono «non indicato nel modello».

## Confronti

- `confronto_glb.py --glb X --inventario Y`: ogni nodo del GLB contro la riga dell'inventario (id, fase, tipo,
  certezza, fonti come insieme, autore e `ai` dei nodi creati dalla pipeline).
- `confronto_glb.py --glb nuovo --con consegnato`: identici byte per byte, oppure uguali nel contenuto tranne
  `asset.extras` (commit e data della rigenerazione), oppure diversi.
- Il manifesto può indicare un `riferimento` (GLB e inventario consegnati): la serie li confronta da sé.

## Prestazioni (macchina di sviluppo, 8/12/2026, senza GPU)

Vedi i numeri misurati nel README del progetto che usa la skill; l'ordine di grandezza è di decine di secondi per
modello, con 1-6 GB di memoria secondo i triangoli importati.
