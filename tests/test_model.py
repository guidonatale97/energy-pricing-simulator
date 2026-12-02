import pandas as pd
import pytest

from simulator.model import Scenario, calcola_baseline, confronta_con_variabile, simula, stress_test


def scenario(**modifiche):
    valori = dict(mese_inizio="2027-01", mesi=5, prezzo_fisso=90.0, quota_fissa=0.2, margine_obiettivo=0.2)
    return Scenario(**{**valori, **modifiche})


def test_costo_del_primo_mese_calcolato_a_mano(forward, base):
    riga = simula(forward, base, scenario()).iloc[0]
    # 200.000 kWh a (90 + 10) €/MWh = 20.000 €; 800.000 kWh a (110 + 10) €/MWh = 96.000 €
    assert riga["costo_energia"] == pytest.approx(116_000)
    assert riga["altri_costi"] == pytest.approx(50_000)
    assert riga["costo_totale"] == pytest.approx(166_000)


def test_il_prezzo_di_vendita_lascia_il_margine_obiettivo(forward, base):
    piano = simula(forward, base, scenario())
    assert (piano["margine"] / piano["ricavi"]).tolist() == pytest.approx([0.2] * 5)
    # 166.000 € di costi con margine del 20%: ricavi 207.500 €, cioè 0,2075 €/kWh
    assert piano.loc[0, "prezzo_vendita"] == pytest.approx(0.2075)


def test_stop_quando_il_forward_scende_al_prezzo_fisso(forward, base):
    piano = simula(forward, base, scenario())
    # A marzo il forward tocca 90 (soglia inclusa): da lì in poi non si compra più a fisso,
    # nemmeno a maggio quando il forward risale a 95.
    assert piano["quota_fissa"].tolist() == [0.2, 0.2, 0.0, 0.0, 0.0]


def test_senza_stop_si_compra_a_fisso_tutti_i_mesi(forward, base):
    piano = simula(forward, base, scenario(stop_sotto_fisso=False))
    assert piano["quota_fissa"].tolist() == [0.2] * 5


def test_quota_zero_equivale_al_tutto_variabile(forward, base):
    piano = simula(forward, base, scenario(quota_fissa=0.0))
    assert piano["kwh_fisso"].sum() == 0
    assert piano.loc[0, "costo_energia"] == pytest.approx(120_000)   # 1 mln kWh a 120 €/MWh


def test_durata_e_mese_di_inizio(forward, base):
    piano = simula(forward, base, scenario(mese_inizio="2027-02", mesi=2))
    assert piano["mese"].tolist() == ["2027-02", "2027-03"]


def test_curva_che_non_copre_il_periodo(forward, base):
    with pytest.raises(ValueError, match="non copre"):
        simula(forward, base, scenario(mese_inizio="2030-01"))


@pytest.mark.parametrize("modifica", [{"quota_fissa": 1.2}, {"margine_obiettivo": 1.0}, {"mesi": 0}])
def test_parametri_non_validi(modifica):
    with pytest.raises(ValueError):
        scenario(**modifica)


def test_risparmio_rispetto_al_tutto_variabile(forward, base):
    confronto = confronta_con_variabile(forward, base, scenario())
    # Si compra a fisso solo a gennaio e febbraio: 200.000 kWh pagati 90 invece di 110 e di 100.
    # Risparmio = 200 MWh × 20 € + 200 MWh × 10 € = 6.000 €
    assert confronto["risparmio"] == pytest.approx(6_000)
    assert confronto["mesi_a_fisso"] == 2


def test_stress_senza_variazione_ridà_il_margine_del_piano(forward, base):
    piano = simula(forward, base, scenario())
    assert stress_test(forward, base, scenario(), 0.0)["margine"] == pytest.approx(piano["margine"].sum())


def test_la_quota_fissa_protegge_il_margine_se_il_mercato_sale(forward, base):
    s = scenario(stop_sotto_fisso=False, quota_fissa=0.5)
    con = stress_test(forward, base, s, 0.20)
    senza = stress_test(forward, base, scenario(stop_sotto_fisso=False, quota_fissa=0.0), 0.20)
    piano = simula(forward, base, s)
    # Il rincaro colpisce solo i kWh a variabile: metà dei volumi, quindi metà della perdita.
    rincaro = 0.20 * forward["prezzo"].sum() * 1_000_000 / 1000        # sul 100% dei volumi
    assert piano["margine"].sum() - con["margine"] == pytest.approx(rincaro * 0.5)
    assert con["margine_pct"] > senza["margine_pct"]


def test_baseline_medie_pesate_sugli_ultimi_mesi():
    storico = pd.DataFrame({
        "mese": ["2026-01", "2026-02", "2026-03"],
        "kwh_acquistati": [9_000_000, 1_000_000, 3_000_000],
        "kwh_fatturati": [9_000_000, 1_000_000, 3_000_000],
        "pun": [50.0, 100.0, 120.0],
        "costo_energia": [0.0, 110_000.0, 390_000.0],       # 110 e 130 €/MWh
        "costo_totale": [0.0, 150_000.0, 510_000.0],
        "ricavi": [0.0, 200_000.0, 600_000.0],
    })
    base = calcola_baseline(storico, mesi=2)                 # gennaio resta fuori
    assert base.kwh_mese == pytest.approx(2_000_000)
    # Prezzo di acquisto 500.000 € / 4.000 MWh = 125; mercato pesato (100×1 + 120×3) / 4 = 115
    assert base.spread == pytest.approx(10.0)
    assert base.altri_costi_kwh == pytest.approx(0.04)       # 160.000 € su 4 mln kWh
    assert base.margine_reale == pytest.approx(0.175)        # 140.000 € su 800.000 €


def test_baseline_con_storico_troppo_corto():
    with pytest.raises(ValueError, match="almeno 6 mesi"):
        calcola_baseline(pd.DataFrame({"mese": ["2026-01"]}))
