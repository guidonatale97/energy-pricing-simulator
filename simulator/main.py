"""Simula l'acquisto di una quota di energia a prezzo fisso e scrive il risultato in output/.

Uso:  python -m simulator.main --fisso 95 --quota 0.30 --margine 0.12 --mesi 24
"""
import argparse
from dataclasses import replace
from pathlib import Path

import pandas as pd

from .model import Scenario, calcola_baseline, confronta_con_variabile, simula, stress_test
from .report import pagina

RADICE = Path(__file__).resolve().parents[1]
VARIAZIONI = [-0.20, -0.10, 0.0, 0.10, 0.20, 0.40]


def leggi_csv(percorso: Path, colonne: list[str]) -> pd.DataFrame:
    if not percorso.exists():
        raise SystemExit(f"File non trovato: {percorso}. Lancia prima 'python generate_data.py'.")
    df = pd.read_csv(percorso, dtype={"mese": str})
    mancanti = [c for c in colonne if c not in df.columns]
    if mancanti:
        raise SystemExit(f"{percorso.name}: colonne mancanti {mancanti}")
    return df


def main(argomenti: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fisso", type=float, default=95, help="prezzo fisso in €/MWh")
    parser.add_argument("--quota", type=float, default=0.30, help="quota dei volumi a fisso, tra 0 e 1")
    parser.add_argument("--margine", type=float, default=0.12, help="margine obiettivo sui ricavi, tra 0 e 1")
    parser.add_argument("--mesi", type=int, default=24, help="durata della simulazione")
    parser.add_argument("--inizio", default=None, help="primo mese, AAAA-MM (predefinito: primo mese della curva)")
    parser.add_argument("--mesi-media", type=int, default=6, help="mesi di storico usati per le medie")
    parser.add_argument("--sempre-fisso", action="store_true",
                        help="continua a comprare a fisso anche quando il forward scende sotto il prezzo fisso")
    parser.add_argument("--dati", type=Path, default=RADICE / "data")
    parser.add_argument("--output", type=Path, default=RADICE / "output")
    args = parser.parse_args(argomenti)

    storico = leggi_csv(args.dati / "storico_mensile.csv",
                        ["mese", "kwh_acquistati", "kwh_fatturati", "pun", "costo_energia", "costo_totale", "ricavi"])
    forward = leggi_csv(args.dati / "curva_forward.csv", ["mese", "prezzo"])

    base = calcola_baseline(storico, args.mesi_media)
    scenario = Scenario(
        mese_inizio=args.inizio or forward["mese"].min(),
        mesi=args.mesi,
        prezzo_fisso=args.fisso,
        quota_fissa=args.quota,
        margine_obiettivo=args.margine,
        stop_sotto_fisso=not args.sempre_fisso,
    )
    piano = simula(forward, base, scenario)
    confronto = confronta_con_variabile(forward, base, scenario)

    senza_fisso = replace(scenario, quota_fissa=0.0)
    stress = []
    for variazione in VARIAZIONI:
        con = stress_test(forward, base, scenario, variazione)
        senza = stress_test(forward, base, senza_fisso, variazione)
        stress.append({**con, "margine_senza_fisso": senza["margine"], "margine_pct_senza_fisso": senza["margine_pct"]})

    args.output.mkdir(parents=True, exist_ok=True)
    piano.round(4).to_csv(args.output / "simulazione.csv", index=False)
    (args.output / "simulazione.html").write_text(pagina(piano, base, scenario, confronto, stress), encoding="utf-8")

    print(f"Base ({args.mesi_media} mesi): {base.kwh_mese / 1e6:.2f} mln kWh/mese, spread {base.spread:.1f} €/MWh, "
          f"margine reale {base.margine_reale:.1%}")
    print(f"Simulazione: {len(piano)} mesi, {confronto['mesi_a_fisso']} con acquisto a fisso, "
          f"risparmio sul tutto variabile {confronto['risparmio']:,.0f} €")
    print(f"Risultati in {args.output / 'simulazione.html'} e simulazione.csv")


if __name__ == "__main__":
    main()
