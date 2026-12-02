from simulator.main import main
from simulator.report import etichetta, numero


def test_formato_italiano_dei_numeri():
    assert numero(1234567.891, 2) == "1.234.567,89"
    assert numero(0.2075, 4) == "0,2075"
    assert numero(-1500) == "-1.500"


def test_etichetta_del_mese():
    assert etichetta("2027-03") == "mar 27"


def test_esecuzione_completa(tmp_path):
    dati = tmp_path / "data"
    dati.mkdir()
    righe = ["mese,kwh_acquistati,kwh_fatturati,pun,costo_energia,costo_totale,ricavi"]
    righe += [f"2026-{m:02d},1000000,990000,100,110000,160000,180000" for m in range(1, 7)]
    (dati / "storico_mensile.csv").write_text("\n".join(righe), encoding="utf-8")
    (dati / "curva_forward.csv").write_text("mese,prezzo\n2026-07,105\n2026-08,98\n2026-09,90\n", encoding="utf-8")

    main(["--dati", str(dati), "--output", str(tmp_path / "out"), "--mesi", "3"])

    pagina = (tmp_path / "out" / "simulazione.html").read_text(encoding="utf-8")
    assert "<svg" in pagina and "lug 26" in pagina
    assert (tmp_path / "out" / "simulazione.csv").read_text(encoding="utf-8").count("\n") == 4
