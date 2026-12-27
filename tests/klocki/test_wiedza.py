"""Known_at of every block, checked at every candle close: nothing appears late, changes or vanishes."""

import numpy as np
import pytest
from pomoc import bladzenie
from test_harmoniczne import OD

from tester.klocki import REJESTR
from tester.swiece import zloz

WARIANTY = [
    *((k, {}) for k in REJESTR),
    ("harmoniczne", {"formacje": ["Gartley", "Bat", "Butterfly", "Crab", "Deep Crab"], "tolerancja": 8, "swing": 3}),
    ("fibo", {"strefa_od": 38.2, "strefa_do": 88.6, "min_atr": 1}),
    ("trend", {"szybka": 5, "wolna": 20}), ("przeciecie", {"szybka": 5, "wolna": 20}),
    ("dywergencja", {"swing": 3}), ("poziom", {"strefa": 1}), ("pin_bar", {"knot": 55}), ("donchian", {"kanal": 8}), ("zakres", {"od": 19, "do": 2}),
]  # fmt: skip


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 75, 21, krok=0.0002)


@pytest.mark.parametrize(("klocek", "p"), WARIANTY, ids=lambda x: x if isinstance(x, str) else str(len(x)))
def test_kazde_zdarzenie_jest_znane_na_czas_i_nie_zmienia_sie(dane, klocek, p):
    k = REJESTR[klocek]
    p = k.ustawienia(p)
    s = zloz(dane, "H1")
    pelne = k.zdarzenia(s, dane, p)
    g = np.random.default_rng(1)
    # Every candle close, plus moments inside candles right around every event.
    chwile = set(s.znane[30:].tolist()) | {int(t) + d for t in pelne.znane for d in (-60, 0, 60)}
    chwile |= set(g.choice(dane.t, 100).tolist())
    for t in sorted(chwile):
        m = dane.do(t)
        obciete = k.zdarzenia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), m, p)
        assert not (obciete.znane > t).any()
        assert pelne.rowne_do(obciete, t), (klocek, t)
        if k.wyjscia:
            a, b = k.wyjscia(s, p), k.wyjscia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), p)
            n = len(b.znane)
            for x in ("znane", "long", "short", "sl_long", "sl_short"):
                assert np.array_equal(getattr(a, x)[:n], getattr(b, x), equal_nan=x.startswith("sl"))


def test_probka_ma_zdarzenia_kazdego_klocka(dane):
    s = zloz(dane, "H1")
    ile = {}
    for klocek, p in WARIANTY:
        k = REJESTR[klocek]
        ile[klocek] = max(ile.get(klocek, 0), len(k.zdarzenia(s, dane, k.ustawienia(p))))
    assert min(ile.values()) >= 5, ile
