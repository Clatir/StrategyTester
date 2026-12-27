"""Known defects of EODHD M1 and what the program does about them.

Found on 27.12.2026 by checking the data themselves (docs/moduly/dane.md). All rules
were fixed before the first strategy result was computed.
"""

from __future__ import annotations

import numpy as np

from .. import czas
from .zrodlo import SwieceSurowe

# Until this raw stamp EODHD labels New York wall-clock time as UTC. Three independent
# signs: the week opens at "17:00" in summer and winter, NFP moves the price at "08:30",
# and returns match EODHD's own H1 only after a shift of 4 or 5 hours.
KONIEC_ZEGARA_NY = czas.z_utc("2021-01-08")

# In this period the feed mixes two quote streams: 70-99% of M1 lows sit on a full pip
# and 1.5-5 pips below the body, so stops and targets would be hit by quotes that
# never traded. Indicators may warm up on it, entries are forbidden.
SKAZONE_OD = czas.z_utc("2021-01-08")
SKAZONE_DO = czas.z_utc("2024-08-01")

# An isolated bad tick: a wick this many times longer than recent candles and at least
# this many pips, not confirmed by either neighbour.
KNOT_KROTNOSC, KNOT_PIPSY, KNOT_OKNO = 15.0, 30.0, 60
# Smaller lone wicks are left in the data, but a day with several of them is not trusted.
MALY_KROTNOSC, MALY_PIPSY, MALE_NA_DZIEN = 8.0, 10.0, 3


def popraw_zegar(s: SwieceSurowe) -> SwieceSurowe:
    """New York stamps -> UTC. The overlap at the switch keeps the newer, true UTC candles."""
    k = int(np.searchsorted(s.t, KONIEC_ZEGARA_NY))
    if k == 0:
        return s
    stare = czas.z_lokalnego(s.t[:k])
    zostaje = stare < KONIEC_ZEGARA_NY
    # The hour repeated in November falls on Sunday night, when the market is closed.
    zostaje[1:] &= np.diff(stare) > 0
    return SwieceSurowe(
        np.r_[stare[zostaje], s.t[k:]],
        *(np.r_[x[:k][zostaje], x[k:]] for x in (s.o, s.h, s.l, s.c)),
    )


def kolce(
    s: SwieceSurowe, pip: float, krotnosc: float = KNOT_KROTNOSC, pipsy: float = KNOT_PIPSY
) -> np.ndarray:
    """Mask of candles with an isolated false tick.

    The next candle is needed to recognise one, so every day with a removed tick is also
    a day without entries (`dni_z_kolcami`): no decision can depend on this knowledge.
    """
    n = len(s)
    if n < KNOT_OKNO + 2:
        return np.zeros(n, bool)
    gora, dol = np.maximum(s.o, s.c), np.minimum(s.o, s.c)
    kand = np.flatnonzero(np.maximum(s.h - gora, dol - s.l) > pipsy * pip)
    maska = np.zeros(n, bool)
    zakres = s.h - s.l
    for i in kand:
        a = max(0, i - KNOT_OKNO)
        if i == a:
            continue
        typowy = max(float(np.median(zakres[a:i])), 0.5 * pip)
        prog = krotnosc * typowy
        sasiedzi = [j for j in (i - 1, i + 1) if 0 <= j < n]
        for knot, skrajna, znak in ((s.h[i] - gora[i], s.h, 1.0), (dol[i] - s.l[i], s.l, -1.0)):
            if knot <= max(prog, pipsy * pip):
                continue
            # A real shock reaches into the neighbouring minute at least half-way.
            polowa = (gora[i] + knot / 2) if znak > 0 else (dol[i] - knot / 2)
            if all(znak * (skrajna[j] - polowa) < 0 for j in sasiedzi):
                maska[i] = True
    return maska


def dni_z_kolcami(s: SwieceSurowe, pip: float) -> list[int]:
    """FX days of the newer source with a removed false tick or several smaller ones."""
    w = s.t >= SKAZONE_OD
    doba = czas.numer_doby_fx(s.t)
    duze = np.unique(doba[kolce(s, pip) & w])
    dni, ile = np.unique(doba[kolce(s, pip, MALY_KROTNOSC, MALY_PIPSY) & w], return_counts=True)
    return sorted({int(x) for x in duze} | {int(x) for x in dni[ile >= MALE_NA_DZIEN]})


def zakaz_wejsc(t: np.ndarray, zle_dni: np.ndarray | None = None) -> np.ndarray:
    """M1 candles on which no trade may start because it would live through untrusted prices.

    Trades end before the weekend, so the ban also covers earlier days of the same FX week.
    """
    tydzien = czas.numer_tygodnia_fx(t)
    z = (tydzien >= czas.numer_tygodnia_fx(np.array([SKAZONE_OD]))[0]) & (t < SKAZONE_DO)
    if zle_dni is not None and len(zle_dni):
        doba = czas.numer_doby_fx(t)
        zle = np.sort(zle_dni)
        i = np.searchsorted(zle, doba)
        nastepny = zle[np.minimum(i, len(zle) - 1)]
        z |= (i < len(zle)) & ((nastepny + 3) // 7 == tydzien)
    return z
