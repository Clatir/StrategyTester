"""Oscillators: RSI leaving an extreme and RSI divergence."""

from __future__ import annotations

from typing import Any

import numpy as np
from numba import njit

from ..silnik.zlecenia import Wyjscia
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import BUFOR, atr, pierwsze_zamkniecie_za, rsi, swingi

NURT = "Oscylatory"
OKRES = Parametr("okres", "Okres RSI", 14, 2, 100, jednostka="świec")
WYJSCIE = 50.0


@njit(cache=True)
def _powroty(r, h, l, prog, okres):
    """Candles where RSI closes back between the thresholds.

    Rows: candle, direction, candle of the price extreme. The extreme covers the whole stay beyond
    the threshold and at least the last `okres` candles, because RSI often crosses back and forth.
    """
    w = np.empty((len(r), 3), np.int64)
    ile = 0
    for k in (1, -1):
        prog_k = prog if k > 0 else 100 - prog
        od = -1
        for i in range(len(r)):
            if np.isnan(r[i]):
                continue
            if k * (r[i] - prog_k) < 0:
                if od < 0:
                    od = i
                continue
            # A jump straight to the other extreme is not a return between the thresholds.
            if od >= 0 and k * (r[i] - (100 - prog_k)) <= 0:
                ix = i
                for j in range(i - 1, max(-1, min(od, i - okres + 1) - 1), -1):
                    if (l[j] < l[ix]) if k > 0 else (h[j] > h[ix]):
                        ix = j
                w[ile, 0], w[ile, 1], w[ile, 2] = i, k, ix
                ile += 1
            od = -1
    return w[:ile]


def powrot(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    r = rsi(s.c, p["okres"])
    i, k, ix = _powroty(r, s.h, s.l, float(p["prog"]), p["okres"]).T
    x = np.where(k > 0, s.l[ix], s.h[ix])
    prog = np.where(k > 0, float(p["prog"]), 100.0 - p["prog"])
    c = s.c[i]
    return zdarzenia(
        s.znane[i], k, strefa_od=np.minimum(x, c), strefa_do=np.maximum(x, c),
        # RSI back beyond the threshold cancels a signal that has not been used yet.
        niewazne=pierwsze_zamkniecie_za(r, s.znane, i + 1, prog, k),
        sl=x - k * BUFOR * atr(s.h, s.l, s.c, 14)[i],
        punkty={"ekstremum": (s.t[ix], x), "powrót RSI": (s.t[i], c)},
    )  # fmt: skip


@njit(cache=True)
def _dywergencje(h, l, r, sw, sw_r, p, maks):
    """Two neighbouring swings common to price and RSI, going opposite ways. The second has to be
    a new extreme of price: nothing between them goes further."""
    w = np.empty((len(sw), 3), np.int64)
    ile = 0
    jest = np.zeros(len(h), np.int64)
    for i, typ in sw_r:
        jest[i] |= 1 if typ > 0 else 2
    for typ, bit in ((1, 1), (-1, 2)):
        poprz = -1
        for i, t in sw:
            if t != typ or not jest[i] & bit:
                continue
            j, poprz = poprz, i
            if j < 0 or i - j > maks:
                continue
            cena = (h[i] - h[j]) if typ > 0 else (l[j] - l[i])
            sila = (r[j] - r[i]) if typ > 0 else (r[i] - r[j])
            dalej = (h[j:i].max() > h[i]) if typ > 0 else (l[j:i].min() < l[i])
            if cena > 0 and sila > 0 and not dalej:
                w[ile, 0], w[ile, 1], w[ile, 2] = j, i, -typ
                ile += 1
    return w[:ile]


def dywergencja(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    r = rsi(s.c, p["okres"])
    n = p["swing"]
    # Swings of an undefined RSI cannot exist: comparisons with NaN are false.
    w = _dywergencje(s.h, s.l, r, swingi(s.h, s.l, n), swingi(r, r, n), n // 2, p["maks_swiec"])
    j, i, k = w.T
    z = i + n // 2
    x = np.where(k > 0, s.l[i], s.h[i])
    return zdarzenia(
        s.znane[z], k, strefa_od=np.minimum(x, s.c[z]), strefa_do=np.maximum(x, s.c[z]),
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, z + 1, x, k),
        sl=x - k * BUFOR * atr(s.h, s.l, s.c, 14)[z],
        punkty={"swing 1": (s.t[j], np.where(k > 0, s.l[j], s.h[j])), "swing 2": (s.t[i], x)},
    )  # fmt: skip


def wyjscia(s: Swiece, p: dict) -> Wyjscia:
    r = rsi(s.c, p["okres"])
    return Wyjscia.stany(s.znane, r >= WYJSCIE, r <= WYJSCIE)


SL_TP: dict[str, Any] = {
    "opis_sl": "za ostatnim ekstremum ceny",
    "opis_tp": "brak, wychodzę, gdy RSI dojdzie do 50",
}
zarejestruj(Klocek(
    "rsi", NURT, "RSI wraca z wyprzedania lub wykupienia", ("sygnal", "potwierdzenie"),
    (OKRES, Parametr("prog", "Próg wyprzedania (wykupienie = 100 − próg)", 30, 5, 45)), powrot,
    lambda p: f"RSI({p['okres']}) zamyka się z powrotem nad {p['prog']:g} (dla short pod {100 - p['prog']:g})", wyjscia, **SL_TP,
))  # fmt: skip
zarejestruj(Klocek(
    "dywergencja", NURT, "Dywergencja RSI", ("sygnal", "potwierdzenie"),
    (OKRES, SWING, Parametr("maks_swiec", "Największy odstęp swingów", 60, 5, 300, jednostka="świec")), dywergencja,
    lambda p: f"dywergencja RSI({p['okres']}): nowy dołek ceny i wyższy dołek RSI (dla short odwrotnie)", wyjscia, **SL_TP,
))  # fmt: skip
