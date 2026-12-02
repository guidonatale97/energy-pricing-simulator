"""Pagina HTML del risultato: indicatori, grafico SVG e tabella mensile. Nessuna libreria esterna."""
from html import escape

import pandas as pd

from .model import Baseline, Scenario

MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]

STILE = """
body{font-family:system-ui,sans-serif;margin:32px auto;max-width:980px;padding:0 16px;color:#1c2733}
h1{font-size:22px;margin:0 0 4px} h2{font-size:15px;margin:28px 0 8px;color:#1f3864}
p.nota{color:#5b6672;font-size:13px;margin:0 0 16px}
.kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.kpi div{border:1px solid #d9dee5;border-radius:8px;padding:12px}
.kpi b{display:block;font-size:20px;margin-top:4px} .kpi span{font-size:12px;color:#5b6672}
table{border-collapse:collapse;width:100%;font-size:13px} th,td{padding:6px 8px;text-align:right;border-bottom:1px solid #e6e9ee}
th{background:#1f3864;color:#fff;font-weight:600} td:first-child,th:first-child{text-align:left}
tr.fisso td{background:#eef6ee} svg{width:100%;height:auto} svg text{font-size:11px;fill:#5b6672}
"""


def numero(valore: float, decimali: int = 0) -> str:
    """Formato italiano: punto per le migliaia, virgola per i decimali."""
    testo = f"{valore:,.{decimali}f}"
    return testo.replace(",", "§").replace(".", ",").replace("§", ".")


def etichetta(mese: str) -> str:
    anno, numero_mese = mese.split("-")
    return f"{MESI[int(numero_mese) - 1]} {anno[2:]}"


def grafico(piano: pd.DataFrame, prezzo_fisso: float) -> str:
    """Curva forward, linea del prezzo fisso e fascia verde sui mesi in cui si compra a fisso."""
    larghezza, altezza, sx, dx, su, giu = 900, 280, 48, 16, 14, 28
    valori = list(piano["forward"]) + [prezzo_fisso]
    minimo, massimo = min(valori) * 0.95, max(valori) * 1.05
    passo = (larghezza - sx - dx) / len(piano)

    def x(i): return sx + (i + 0.5) * passo
    def y(v): return su + (altezza - su - giu) * (1 - (v - minimo) / (massimo - minimo))

    parti = []
    for i, quota in enumerate(piano["quota_fissa"]):
        if quota > 0:
            parti.append(f'<rect x="{sx + i * passo:.1f}" y="{su}" width="{passo:.1f}" '
                         f'height="{altezza - su - giu}" fill="#dff0df"/>')
    for k in range(5):
        v = minimo + (massimo - minimo) * k / 4
        parti.append(f'<line x1="{sx}" x2="{larghezza - dx}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e6e9ee"/>'
                     f'<text x="{sx - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{numero(v)}</text>')
    ogni = max(1, len(piano) // 12)
    for i, mese in enumerate(piano["mese"]):
        if i % ogni == 0:
            parti.append(f'<text x="{x(i):.1f}" y="{altezza - 8}" text-anchor="middle">{etichetta(mese)}</text>')
    punti = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(piano["forward"]))
    parti.append(f'<polyline points="{punti}" fill="none" stroke="#1f3864" stroke-width="2.2"/>')
    parti.append(f'<line x1="{sx}" x2="{larghezza - dx}" y1="{y(prezzo_fisso):.1f}" y2="{y(prezzo_fisso):.1f}" '
                 f'stroke="#c0392b" stroke-width="1.6" stroke-dasharray="6 4"/>')
    return f'<svg viewBox="0 0 {larghezza} {altezza}" role="img">{"".join(parti)}</svg>'


def pagina(piano: pd.DataFrame, base: Baseline, scenario: Scenario, confronto: dict, stress: list[dict]) -> str:
    ricavi, margine = piano["ricavi"].sum(), piano["margine"].sum()
    indicatori = [
        ("Ricavi previsti", f"{numero(ricavi / 1000)} k€"),
        ("Margine previsto", f"{numero(margine / 1000)} k€ ({numero(margine / ricavi * 100, 1)}%)"),
        ("Mesi con acquisto a fisso", f"{confronto['mesi_a_fisso']} su {len(piano)}"),
        ("Risparmio sul tutto variabile", f"{numero(confronto['risparmio'] / 1000)} k€"),
    ]
    righe = "".join(
        f'<tr class="{"fisso" if r.quota_fissa > 0 else ""}"><td>{etichetta(r.mese)}</td>'
        f"<td>{numero(r.forward, 1)}</td><td>{numero(r.quota_fissa * 100)}%</td>"
        f"<td>{numero(r.costo_energia / 1000)}</td><td>{numero(r.costo_totale / 1000)}</td>"
        f"<td>{numero(r.prezzo_vendita, 4)}</td><td>{numero(r.ricavi / 1000)}</td><td>{numero(r.margine / 1000)}</td></tr>"
        for r in piano.itertuples()
    )
    righe_stress = "".join(
        f"<tr><td>{'+' if s['variazione'] > 0 else ''}{numero(s['variazione'] * 100)}%</td>"
        f"<td>{numero(s['margine'] / 1000)}</td><td>{numero(s['margine_pct'] * 100, 1)}%</td>"
        f"<td>{numero(s['margine_senza_fisso'] / 1000)}</td><td>{numero(s['margine_pct_senza_fisso'] * 100, 1)}%</td></tr>"
        for s in stress
    )
    kpi = "".join(f"<div><span>{escape(t)}</span><b>{escape(v)}</b></div>" for t, v in indicatori)
    return f"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Simulazione quota a prezzo fisso</title><style>{STILE}</style></head><body>
<h1>Simulazione quota a prezzo fisso</h1>
<p class="nota">{numero(scenario.quota_fissa * 100)}% dei volumi a {numero(scenario.prezzo_fisso, 1)} €/MWh
da {etichetta(scenario.mese_inizio)} per {scenario.mesi} mesi, margine obiettivo {numero(scenario.margine_obiettivo * 100, 1)}%.
Base: {numero(base.kwh_mese / 1e6, 2)} mln kWh al mese, spread {numero(base.spread, 1)} €/MWh,
altri costi {numero(base.altri_costi_kwh, 4)} €/kWh.</p>
<div class="kpi">{kpi}</div>
<h2>Curva forward (blu) e prezzo fisso (rosso), €/MWh. In verde i mesi in cui si compra a fisso</h2>
{grafico(piano, scenario.prezzo_fisso)}
<h2>Se il mercato si muove dopo aver fissato i prezzi al cliente</h2>
<table><tr><th>Variazione del mercato</th><th>Margine con quota fissa (k€)</th><th>Margine %</th>
<th>Margine tutto variabile (k€)</th><th>Margine %</th></tr>{righe_stress}</table>
<h2>Dettaglio mensile</h2>
<table><tr><th>Mese</th><th>Forward €/MWh</th><th>Quota fissa</th><th>Costo energia (k€)</th><th>Costo totale (k€)</th>
<th>Prezzo di vendita €/kWh</th><th>Ricavi (k€)</th><th>Margine (k€)</th></tr>{righe}</table>
</body></html>"""
