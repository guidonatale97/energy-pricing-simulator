"""Crea i dati finti del progetto: 18 mesi di storico e una curva forward a 36 mesi.

Il seed è fisso, quindi i dati sono sempre gli stessi. La curva scende nel tempo con una
stagionalità invernale, come spesso accade sui mercati dell'energia; i numeri non riproducono
quotazioni reali.
"""
import math
import random
from pathlib import Path

import pandas as pd

RADICE = Path(__file__).resolve().parent
SEED = 42


def mese(anno: int, numero: int, avanti: int) -> str:
    totale = anno * 12 + numero - 1 + avanti
    return f"{totale // 12}-{totale % 12 + 1:02d}"


def stagionalita(etichetta: str) -> float:
    """Più alta in inverno, più bassa in primavera."""
    return math.cos((int(etichetta[5:]) - 1) / 12 * 2 * math.pi)


def main() -> None:
    rnd = random.Random(SEED)
    (RADICE / "data").mkdir(exist_ok=True)

    storico = []
    for i in range(18):
        m = mese(2025, 1, i)
        kwh = 12_000_000 * (1 + 0.12 * stagionalita(m)) * rnd.uniform(0.97, 1.03)
        pun = 112 + 14 * stagionalita(m) + rnd.uniform(-6, 6)
        costo_energia = kwh * (pun + rnd.uniform(9, 11)) / 1000          # prezzo di mercato più spread
        costo_totale = costo_energia + kwh * rnd.uniform(0.078, 0.082)   # trasporto, oneri, struttura
        kwh_fatturati = kwh * rnd.uniform(0.985, 0.995)                  # perdite e rettifiche
        storico.append({
            "mese": m,
            "kwh_acquistati": round(kwh),
            "kwh_fatturati": round(kwh_fatturati),
            "pun": round(pun, 2),
            "costo_energia": round(costo_energia, 2),
            "costo_totale": round(costo_totale, 2),
            "ricavi": round(costo_totale / (1 - rnd.uniform(0.09, 0.13)), 2),
        })

    forward = []
    for i in range(36):
        m = mese(2026, 7, i)
        prezzo = 108 - 0.75 * i + 9 * stagionalita(m) + rnd.uniform(-1.5, 1.5)
        forward.append({"mese": m, "prezzo": round(prezzo, 2)})

    pd.DataFrame(storico).to_csv(RADICE / "data" / "storico_mensile.csv", index=False)
    pd.DataFrame(forward).to_csv(RADICE / "data" / "curva_forward.csv", index=False)
    print(f"storico: {len(storico)} mesi, curva forward: {len(forward)} mesi")


if __name__ == "__main__":
    main()
