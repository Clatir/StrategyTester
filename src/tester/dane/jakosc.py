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


def kolce(s: SwieceSurowe, pip: float) -> np.ndarray:
    """Mask of candles with an isolated false tick."""
    n = len(s)
    if n < KNOT_OKNO + 2:
        return np.zeros(n, bool)
    gora, dol = np.maximum(s.o, s.c), np.minimum(s.o, s.c)
    kand = np.flatnonzero(np.maximum(s.h - gora, dol - s.l) > KNOT_PIPSY * pip)
    maska = np.zeros(n, bool)
    zakres = s.h - s.l
    for i in kand:
        a = max(0, i - KNOT_OKNO)
        if i == a:
            continue
        typowy = max(float(np.median(zakres[a:i])), 0.5 * pip)
        prog = KNOT_KROTNOSC * typowy
        sasiedzi = [j for j in (i - 1, i + 1) if 0 <= j < n]
        for knot, skrajna, znak in ((s.h[i] - gora[i], s.h, 1.0), (dol[i] - s.l[i], s.l, -1.0)):
            if knot <= max(prog, KNOT_PIPSY * pip):
                continue
            # A real shock reaches into the neighbouring minute at least half-way.
            polowa = (gora[i] + knot / 2) if znak > 0 else (dol[i] - knot / 2)
            if all(znak * (skrajna[j] - polowa) < 0 for j in sasiedzi):
                maska[i] = True
    return maska


def zakaz_wejsc(t: np.ndarray, zle_dni: np.ndarray | None = None) -> np.ndarray:
    """M1 candles on which no trade may start because the prices cannot be trusted."""
    z = (t >= SKAZONE_OD) & (t < SKAZONE_DO)
    if zle_dni is not None and len(zle_dni):
        z |= np.isin(czas.numer_doby_fx(t), zle_dni)
    return z
