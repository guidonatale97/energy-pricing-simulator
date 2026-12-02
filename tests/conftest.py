import sys
from pathlib import Path

import pandas as pd
import pytest

# Permette ai test di importare il pacchetto "simulator" dalla radice del progetto
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from simulator.model import Baseline  # noqa: E402


@pytest.fixture
def base():
    """Numeri tondi per fare i conti a mano: 1 milione di kWh al mese."""
    return Baseline(kwh_mese=1_000_000, spread=10.0, altri_costi_kwh=0.05, margine_reale=0.10)


@pytest.fixture
def forward():
    """Curva che scende: sopra 90 nei primi due mesi, sotto dal terzo, di nuovo sopra al quinto."""
    return pd.DataFrame({
        "mese": ["2027-01", "2027-02", "2027-03", "2027-04", "2027-05"],
        "prezzo": [110.0, 100.0, 90.0, 80.0, 95.0],
    })
