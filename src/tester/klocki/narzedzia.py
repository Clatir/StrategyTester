"""Indicators and swings shared by blocks. Everything uses only closed candles."""

from __future__ import annotations

import numpy as np
from numba import njit

from ..silnik.zlecenia import NIGDY

EPS = 1e-9
BUFOR = 0.1  # "behind" a level means this part of ATR(14) further


def sma(x: np.ndarray, n: int) -> np.ndarray:
    w = np.full(len(x), np.nan)
    if len(x) >= n:
        # Summing windows directly keeps a value independent of how much history precedes it.
        w[n - 1 :] = np.lib.stride_tricks.sliding_window_view(x, n).mean(axis=1)
    return w


@njit(cache=True)
def _wilder(x, n, start):
    w = np.full(len(x), np.nan)
    if len(x) < start + n:
        return w
    w[start + n - 1] = x[start : start + n].mean()
    for i in range(start + n, len(x)):
        w[i] = (w[i - 1] * (n - 1) + x[i]) / n
    return w


def atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int) -> np.ndarray:
    if not len(c):
        return np.empty(0)
    pc = np.r_[c[0], c[:-1]]
    return _wilder(np.maximum(h, pc) - np.minimum(l, pc), n, 0)


def rsi(c: np.ndarray, n: int) -> np.ndarray:
    d = np.diff(c, prepend=c[:1])
    zysk, strata = _wilder(np.maximum(d, 0), n, 1), _wilder(np.maximum(-d, 0), n, 1)
    suma = zysk + strata
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(suma > 0, 100 * zysk / suma, np.where(np.isnan(suma), np.nan, 50.0))


@njit(cache=True)
def pierwsze_zamkniecie_za(c, znane, od, poziom, kier):
    """Close time of the first candle from index `od` that closes beyond `poziom` against `kier`."""
    w = np.full(len(od), NIGDY)
    for a in range(len(od)):
        for i in range(od[a], len(c)):
            if kier[a] * (c[i] - poziom[a]) < -EPS:
                w[a] = znane[i]
                break
    return w


@njit(cache=True)
def odcinki(stan, znane):
    """Runs of True as [known from, known until): rows of (index of first, start, end)."""
    w = np.empty((len(stan), 3), np.int64)
    n = 0
    for i in range(len(stan)):
        if stan[i] and (i == 0 or not stan[i - 1]):
            w[n, 0], w[n, 1], w[n, 2] = i, znane[i], NIGDY
            n += 1
        elif not stan[i] and i > 0 and stan[i - 1]:
            w[n - 1, 2] = znane[i]
    return w[:n]
