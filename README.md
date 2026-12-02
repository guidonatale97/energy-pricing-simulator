# energy-pricing-simulator

Simulatore per un fornitore di energia che deve decidere **quanta parte dei volumi comprare a prezzo fisso**: confronta il prezzo fisso con la curva forward, calcola costi, prezzo di vendita e margine mese per mese e mostra cosa succede al margine se il mercato si muove. Il risultato è una pagina HTML con grafico e tabelle, più un CSV.

> Tutti i dati sono inventati e generati da `generate_data.py` con seed fisso: la curva non riproduce quotazioni reali.

## Il problema

Chi vende energia a prezzo bloccato e la compra a prezzo variabile guadagna finché il mercato resta fermo. Se il mercato sale, il margine sparisce. Comprare una quota a prezzo fisso riduce il rischio, ma costa quando il mercato scende. Le domande da cui parte il simulatore:

- a questo prezzo fisso, **in quali mesi conviene** rispetto alla curva forward?
- quanto si risparmia, o si perde, rispetto a comprare tutto a variabile?
- con il 20% di rincaro, **quanto margine resta** con e senza quota fissa?

Su Excel ogni nuova ipotesi diventa un'altra copia del foglio. Qui si cambia un parametro e si rilancia.

## Come funziona il calcolo

1. **Base di partenza** (`calcola_baseline`): dagli ultimi mesi reali ricava kWh mensili, spread pagato al grossista sopra il prezzo di mercato e altri costi per kWh. Le medie sono pesate sui volumi.
2. **Piano mensile** (`simula`): per ogni mese della curva

   ```
   costo energia = kWh a fisso × (prezzo fisso + spread) + kWh a variabile × (forward + spread)
   prezzo di vendita = (costo energia + altri costi) / kWh / (1 − margine obiettivo)
   ```

   Con l'opzione di stop, dal primo mese in cui il forward scende al prezzo fisso non si compra più a fisso.
3. **Confronto** (`confronta_con_variabile`): stesso piano con quota fissa a zero, e differenza di costo.
4. **Stress test** (`stress_test`): i prezzi al cliente restano quelli del piano, il mercato si sposta di una percentuale e si ricalcola solo il costo della parte a variabile.

## Struttura

| File | Ruolo |
|---|---|
| `simulator/model.py` | Il modello: solo calcoli, senza file né stampe |
| `simulator/report.py` | Pagina HTML con indicatori, grafico SVG e tabelle, senza librerie esterne |
| `simulator/main.py` | Punto di ingresso da riga di comando |
| `generate_data.py` | Crea 18 mesi di storico e una curva forward a 36 mesi |
| `tests/` | Test con pytest: ogni formula verificata con numeri tondi |

## Come eseguirlo

Con Python 3.11:

```bash
pip install -r requirements.txt
python generate_data.py
python -m simulator.main --fisso 95 --quota 0.30 --margine 0.12 --mesi 24
```

I risultati sono in `output/simulazione.html` e `output/simulazione.csv`. I test si lanciano con `pytest`.

| Parametro | Significato | Predefinito |
|---|---|---|
| `--fisso` | Prezzo fisso in €/MWh | 95 |
| `--quota` | Quota dei volumi comprata a fisso, tra 0 e 1 | 0.30 |
| `--margine` | Margine obiettivo sui ricavi, tra 0 e 1 | 0.12 |
| `--mesi` | Durata della simulazione | 24 |
| `--inizio` | Primo mese (`AAAA-MM`) | primo mese della curva |
| `--mesi-media` | Mesi di storico usati per le medie | 6 |
| `--sempre-fisso` | Compra a fisso anche con il forward sotto il prezzo fisso | no |

Per usare dati propri basta sostituire i due CSV nella cartella `data/` mantenendo le stesse colonne.

## Scelte tecniche

- **Modello separato dalla presentazione**: `model.py` riceve DataFrame e restituisce DataFrame o dizionari. Si prova con numeri piccoli e si può riusare in un notebook o dietro un'altra interfaccia.
- **Test con numeri tondi**: un milione di kWh, spread 10, forward 110. Il costo atteso di ogni caso sta in un commento di una riga e si ricalcola a mente.
- **Parametri validati alla creazione**: una quota del 120% o un margine del 100% fermano subito l'esecuzione con un messaggio chiaro, senza produrre una pagina sbagliata.
- **Grafico SVG scritto a mano**: la pagina è un solo file che si apre ovunque e si allega a un'email, senza JavaScript e senza dipendenze.
- **Unità dichiarate**: prezzi all'ingrosso in €/MWh, prezzi al cliente in €/kWh, scritto in cima al modello. Confondere le due scale è l'errore più facile in questi calcoli.

## Possibili miglioramenti

- Più tranche a prezzi fissi diversi e con scadenze diverse.
- Profilo dei consumi per fascia oraria (F1, F2, F3) al posto del volume mensile.
- Stress test con scenari diversi mese per mese e non una sola percentuale.
- Churn dei clienti nel tempo, che riduce i volumi ma non la quota già comprata a fisso.
