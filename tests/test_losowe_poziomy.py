"""Random levels in place of the levels a block has found: the same moments, another price."""

import numpy as np
import pytest

from tester.klocki.narzedzia import ulamki
from tester.strategia import _moneta


def test_ulamki_sa_rowno_rozlozone_i_zawsze_te_same():
    t = 1_600_000_000 + 60 * np.arange(20_000)
    x = ulamki(3, t, np.tile([1, -1], 10_000))
    assert x.min() >= 0 and x.max() < 1 and np.histogram(x, 10, (0, 1))[0] == pytest.approx(2000, abs=200)
    assert np.array_equal(x, ulamki(3, t, np.tile([1, -1], 10_000)))
    assert np.array_equal(x[:50], ulamki(3, t[:50], np.tile([1, -1], 25))), (
        "późniejsze zdarzenia nic nie zmieniają"
    )


def test_kazde_losowanie_strona_i_chwila_daja_inna_liczbe():
    t = 1_600_000_000 + 3600 * np.arange(5000)
    a, b, c = ulamki(0, t, 1), ulamki(1, t, 1), ulamki(0, t, -1)
    for x, y in ((a, b), (a, c), (a[1:], a[:-1])):
        assert abs(np.corrcoef(x, y)[0, 1]) < 0.05


def test_moneta_zostaje_ta_sama():
    """Tossed for strategies that have already been counted."""
    assert _moneta(1_600_000_000 + 3600 * np.arange(16)).tolist() == [
        -1, -1, -1, 1, 1, -1, 1, -1, 1, -1, -1, 1, 1, 1, 1, 1,
    ]  # fmt: skip
