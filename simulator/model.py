"""Modello di calcolo: nessuna lettura di file e nessuna stampa, solo numeri in ingresso e in uscita.

Unità di misura: energia in kWh, prezzi all'ingrosso in €/MWh, prezzi al cliente e costi unitari
in €/kWh, importi in euro.
"""
from dataclasses import dataclass, replace

import pandas as pd


@dataclass(frozen=True)
class Baseline:
    """Valori medi ricavati dagli ultimi mesi reali, usati come base delle previsioni."""
    kwh_mese: float             # energia venduta in un mese
    spread: float               # €/MWh pagati al grossista oltre il prezzo di mercato
    altri_costi_kwh: float      # €/kWh di costi diversi dall'energia (trasporto, oneri, struttura)
    margine_reale: float        # margine sui ricavi nel periodo, come quota (0.12 = 12%)


@dataclass(frozen=True)
class Scenario:
    mese_inizio: str                 # "AAAA-MM"
    mesi: int                        # durata della simulazione
    prezzo_fisso: float              # €/MWh a cui si compra la quota fissa
    quota_fissa: float               # quota dei kWh comprata a prezzo fisso (0.15 = 15%)
    margine_obiettivo: float         # margine voluto sui ricavi
    stop_sotto_fisso: bool = True    # smettere di comprare a fisso quando il forward scende sotto il fisso

    def __post_init__(self):
        if not 0 <= self.quota_fissa <= 1:
            raise ValueError("quota_fissa deve essere tra 0 e 1")
        if not 0 <= self.margine_obiettivo < 1:
            raise ValueError("margine_obiettivo deve essere tra 0 e 1 (escluso)")
        if self.mesi < 1:
            raise ValueError("mesi deve essere almeno 1")


def calcola_baseline(storico: pd.DataFrame, mesi: int = 6) -> Baseline:
    """Medie pesate sui kWh degli ultimi `mesi` mesi dello storico.

    Colonne attese: mese, kwh_acquistati, kwh_fatturati, pun, costo_energia, costo_totale, ricavi.
    """
    if len(storico) < mesi:
        raise ValueError(f"servono almeno {mesi} mesi di storico, trovati {len(storico)}")
    ultimi = storico.sort_values("mese").tail(mesi)
    kwh = ultimi["kwh_acquistati"].sum()
    prezzo_acquisto = ultimi["costo_energia"].sum() / kwh * 1000
    pun_pesato = (ultimi["pun"] * ultimi["kwh_acquistati"]).sum() / kwh
    return Baseline(
        kwh_mese=kwh / mesi,
        spread=prezzo_acquisto - pun_pesato,
        altri_costi_kwh=(ultimi["costo_totale"] - ultimi["costo_energia"]).sum() / kwh,
        margine_reale=(ultimi["ricavi"] - ultimi["costo_totale"]).sum() / ultimi["ricavi"].sum(),
    )


def simula(forward: pd.DataFrame, base: Baseline, scenario: Scenario) -> pd.DataFrame:
    """Una riga per mese con quantità, costi, prezzo di vendita e margine.

    Il prezzo di vendita è quello che, dati i costi previsti del mese, lascia esattamente il
    margine obiettivo:  prezzo = costo unitario / (1 - margine).
    """
    curva = forward[forward["mese"] >= scenario.mese_inizio].sort_values("mese").head(scenario.mesi)
    if curva.empty:
        raise ValueError(f"la curva forward non copre {scenario.mese_inizio}")

    sotto = curva.loc[curva["prezzo"] <= scenario.prezzo_fisso, "mese"]
    primo_mese_sotto = sotto.iloc[0] if len(sotto) else None

    righe = []
    for mese, prezzo_forward in zip(curva["mese"], curva["prezzo"]):
        fermo = scenario.stop_sotto_fisso and primo_mese_sotto is not None and mese >= primo_mese_sotto
        quota = 0.0 if fermo else scenario.quota_fissa
        kwh_fisso = base.kwh_mese * quota
        kwh_variabile = base.kwh_mese - kwh_fisso
        costo_energia = (kwh_fisso * (scenario.prezzo_fisso + base.spread)
                         + kwh_variabile * (prezzo_forward + base.spread)) / 1000
        altri_costi = base.altri_costi_kwh * base.kwh_mese
        costo_totale = costo_energia + altri_costi
        ricavi = costo_totale / (1 - scenario.margine_obiettivo)
        righe.append({
            "mese": mese,
            "forward": prezzo_forward,
            "quota_fissa": quota,
            "kwh_fisso": kwh_fisso,
            "kwh_variabile": kwh_variabile,
            "costo_energia": costo_energia,
            "altri_costi": altri_costi,
            "costo_totale": costo_totale,
            "prezzo_vendita": ricavi / base.kwh_mese,
            "ricavi": ricavi,
            "margine": ricavi - costo_totale,
        })
    return pd.DataFrame(righe)


def confronta_con_variabile(forward: pd.DataFrame, base: Baseline, scenario: Scenario) -> dict:
    """Quanto costa l'energia con la quota fissa rispetto a comprare tutto a prezzo variabile."""
    con_fisso = simula(forward, base, scenario)
    tutto_variabile = simula(forward, base, replace(scenario, quota_fissa=0.0))
    costo_fisso = con_fisso["costo_energia"].sum()
    costo_variabile = tutto_variabile["costo_energia"].sum()
    return {
        "costo_con_quota_fissa": costo_fisso,
        "costo_tutto_variabile": costo_variabile,
        "risparmio": costo_variabile - costo_fisso,
        "mesi_a_fisso": int((con_fisso["quota_fissa"] > 0).sum()),
    }


def stress_test(forward: pd.DataFrame, base: Baseline, scenario: Scenario, variazione: float) -> dict:
    """Margine se il mercato si muove di `variazione` (0.2 = +20%) dopo aver fissato i prezzi al cliente.

    I ricavi restano quelli calcolati sulla curva di oggi; cambia solo il costo della quota
    comprata a prezzo variabile. La quota fissa è la parte del costo che non si muove.
    """
    piano = simula(forward, base, scenario)
    reale = forward.assign(prezzo=forward["prezzo"] * (1 + variazione))
    # Le quantità a fisso sono già decise sul piano: sul mercato mosso si ricalcola solo il variabile.
    reale = reale[reale["mese"].isin(piano["mese"])].sort_values("mese")
    costo_energia = (piano["kwh_fisso"].to_numpy() * (scenario.prezzo_fisso + base.spread)
                     + piano["kwh_variabile"].to_numpy() * (reale["prezzo"].to_numpy() + base.spread)) / 1000
    margine = piano["ricavi"].sum() - costo_energia.sum() - piano["altri_costi"].sum()
    return {
        "variazione": variazione,
        "margine": margine,
        "margine_pct": margine / piano["ricavi"].sum(),
    }
