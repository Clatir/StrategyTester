"""Synthetic M1 for engine tests. Prices are made up on purpose."""

import numpy as np

from tester.dane.zrodlo import SwieceSurowe
from tester.swiece import DaneM1, oczysc


def m1_z_cen(od: int, ceny: list[tuple[float, float, float, float]], para="EURUSD", minuty=None) -> DaneM1:
    """Consecutive minutes from `od`, or at the given minute offsets."""
    o, h, l, c = (np.array(x, float) for x in zip(*ceny, strict=True))
    k = np.arange(len(o)) if minuty is None else np.array(minuty)
    t = od + 60 * k
    return oczysc(para, SwieceSurowe(t, o, h, l, c), int(t[-1]) + 60, prawdziwe=False)


def plasko(cena: float, ile: int) -> list[tuple[float, float, float, float]]:
    return [(cena, cena, cena, cena)] * ile


def bladzenie(
    od: int, dni: float, ziarno: int, para="EURUSD", krok=0.00012, start=1.2, w_minucie=8
) -> DaneM1:
    """Random walk without edge; high and low come from smaller steps inside each minute."""
    n = int(dni * 1440)
    g = np.random.default_rng(ziarno)
    x = start * np.exp(np.cumsum(g.normal(0, krok / np.sqrt(w_minucie), n * w_minucie)))
    x = np.r_[start, x]
    k = np.arange(n)[:, None] * w_minucie + np.arange(w_minucie + 1)
    w = x[k]
    t = od + 60 * np.arange(n)
    s = SwieceSurowe(t, w[:, 0], w.max(1), w.min(1), w[:, -1])
    return oczysc(para, s, int(t[-1]) + 60, prawdziwe=False)
