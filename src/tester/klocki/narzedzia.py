"""Indicators and swings shared by blocks. Everything uses only closed candles."""

from __future__ import annotations

import numpy as np
from numba import njit

from ..silnik.stale import NIGDY

EPS = 1e-9
MIEJSCA = 9  # averages are rounded here, so that equal values stay equal in comparisons
BUFOR = 0.1  # "behind" a level means this part of ATR(14) further
ZA_BLISKO = "za bliski SL"  # events a block has dropped because of `min_sl`
MIN_WCZESNIEJSZYCH = 20  # with fewer events to draw from, a random level would keep repeating the same few
NA_MIEJSCU = -1  # instead of a draw: true levels, but only those that the draws can move


def odmien(n: int, jeden: str, kilka: str, wiele: str) -> str:
    """Polish plural: 1 świeca, 2 świece, 5 świec, 12 świec, 22 świece."""
    if n == 1:
        return jeden
    return kilka if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else wiele


def mieszaj(t: np.ndarray) -> np.ndarray:
    """Numbers that look random, but are the same in every run and on every computer (splitmix64)."""
    with np.errstate(over="ignore"):  # it is meant to wrap around, and only single numbers would warn
        x = np.asarray(t).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)
        for przesun, razy in ((30, 0xBF58476D1CE4E5B9), (27, 0x94D049BB133111EB)):
            x = (x ^ (x >> np.uint64(przesun))) * np.uint64(razy)
    return x


def ulamki(los: int, *klucze: np.ndarray | int) -> np.ndarray:
    """From 0 to 1, one for every row of `klucze`, whole numbers such as the time and the direction of an event.

    Later candles cannot change a number already drawn, because it depends on its own event alone.
    """
    x = mieszaj(np.asarray(los + 1))
    for k in klucze:
        x = mieszaj(x ^ np.asarray(k).astype(np.uint64))
    return (x ^ (x >> np.uint64(31))).astype(float) / 2.0**64


def wczesniejsze(los: int, znane: np.ndarray, kier: np.ndarray) -> np.ndarray:
    """For each event the index of a random one of the same direction known strictly before it.

    -1 when there are fewer than `MIN_WCZESNIEJSZYCH` of them. With `NA_MIEJSCU` each event is its own.
    """
    w = np.full(len(znane), -1)
    for k in np.unique(kier):
        nr = np.flatnonzero(kier == k)
        nr = nr[np.argsort(znane[nr], kind="stable")]
        ile = np.searchsorted(znane[nr], znane[nr])
        # A fraction just below 1 may be rounded to 1.
        j = np.minimum((ulamki(los, znane[nr], k) * ile).astype(np.int64), ile - 1)
        dosc = ile >= MIN_WCZESNIEJSZYCH
        w[nr[dosc]] = nr[dosc] if los == NA_MIEJSCU else nr[j[dosc]]
    return w


def sma(x: np.ndarray, n: int) -> np.ndarray:
    w = np.full(len(x), np.nan)
    if len(x) >= n:
        # Summing windows directly keeps a value independent of how much history precedes it.
        w[n - 1 :] = np.lib.stride_tricks.sliding_window_view(x, n).mean(axis=1).round(MIEJSCA)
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
        r = np.where(suma > 0, 100 * zysk / suma, np.where(np.isnan(suma), np.nan, 50.0))
    return r.round(MIEJSCA)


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


@njit(cache=True)
def swingi(h, l, n):
    """Swings of `n` candles: rows of (candle, +1 high / -1 low). Known only at candle + n // 2.

    Of equal extremes the last one counts, so a flat top gives exactly one swing.
    """
    p = n // 2
    w = np.empty((2 * len(h), 2), np.int64)
    ile = 0
    for i in range(p, len(h) - p):
        gora = dol = True
        for k in range(1, p + 1):
            gora = gora and h[i] >= h[i - k] and h[i] > h[i + k]
            dol = dol and l[i] <= l[i - k] and l[i] < l[i + k]
        if gora:
            w[ile, 0], w[ile, 1] = i, 1
            ile += 1
        if dol:
            w[ile, 0], w[ile, 1] = i, -1
            ile += 1
    return w[:ile]


@njit(cache=True)
def _skrajne_konce(h, l, h_t, l_t, a, b, kier):
    """Real extremes of a move between two swings. One of them need not be a swing: right after the
    start price can go further than ever later, but not further than it was before the start."""
    zly, dobry = (l, h) if kier > 0 else (h, l)
    zly_t, dobry_t = (l_t, h_t) if kier > 0 else (h_t, l_t)
    start = a
    for i in range(a + 1, b + 1):
        if kier * (zly[i] - zly[start]) < 0 and (i < b or zly_t[i] < dobry_t[i]):
            start = i
    koniec = b
    for i in range(b - 1, start - 1, -1):
        if kier * (dobry[i] - dobry[koniec]) > 0 and (i > start or zly_t[i] < dobry_t[i]):
            koniec = i
    return start, koniec


@njit(cache=True)
def ruchy(h, l, h_t, l_t, a, sw, p, min_atr):
    """Moves between alternating swings, at least `min_atr` x ATR long, in the order they become known.

    Rows of (start candle, end candle, candle that confirms the end, direction). Both ends are the
    extremes of everything between them. A further swing in the same direction extends the move and
    gives a new row with the same start. A candle that is both a high and a low is read in the order
    of its minutes; when both fall in one minute, it may only extend the current move.
    """
    w = np.empty((len(sw), 4), np.int64)
    ile, a0, b0, kier = 0, -1, -1, 0  # pivots: start and end of the current move
    # Furthest opposite swing since the end of the move, too small to turn it: price and candle.
    prog, ip = 0.0, -1
    przed = -1  # while the start is unknown: the furthest opposite swing before the end
    for q in range(len(sw)):
        s, i = q, sw[q, 0]
        para = q + 1 < len(sw) and sw[q + 1, 0] == i
        obie = para or (q > 0 and sw[q - 1, 0] == i)
        if obie and l_t[i] < h_t[i]:  # rows hold the high first
            s = q + 1 if para else q - 1
        typ, k = sw[s, 1], i + p
        if obie and h_t[i] == l_t[i] and typ != kier:
            continue
        cena = h[i] if typ > 0 else l[i]
        if b0 < 0:
            b0, kier, prog = i, typ, cena
            continue
        koniec = h[b0] if kier > 0 else l[b0]
        if typ == kier:
            if typ * (cena - koniec) <= 0:
                continue
            if a0 < 0:
                z = l if typ > 0 else h
                if ip >= 0 and (przed < 0 or typ * (z[ip] - z[przed]) <= 0):
                    przed = ip
                if przed >= 0 and typ * (cena - z[przed]) >= min_atr * a[k]:
                    a0 = przed
            b0, prog, ip = i, cena, -1
            if a0 < 0:
                continue
        else:
            if typ * (cena - prog) <= 0:
                continue  # price has already been further
            prog, ip = cena, i
            if np.isnan(a[k]) or typ * (cena - koniec) < min_atr * a[k]:
                if a0 >= 0 and typ * (cena - (h[a0] if typ > 0 else l[a0])) > 0:
                    # Beyond the start: the move is over, the next one is still too short.
                    przed, a0, b0, kier, ip = b0, -1, i, typ, -1
                continue
            a0, b0, kier, ip = b0, i, typ, -1
        a0, b0 = _skrajne_konce(h, l, h_t, l_t, a0, b0, kier)
        prog, przed = h[b0] if kier > 0 else l[b0], -1
        if (h[b0] - l[a0] if kier > 0 else h[a0] - l[b0]) < min_atr * a[k]:
            continue  # extended, but ATR has grown faster
        w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3] = a0, b0, k, kier
        ile += 1
    return w[:ile]


@njit(cache=True)
def pierwszy_dotyk(t, h, l, od_t, do_t, poziom, kier, zakaz):
    """First minute from `od_t` in which price comes to `poziom` against `kier`.

    -1: not reached before `do_t`; -2: price went beyond `zakaz` first (or in the same minute).
    """
    w = np.full(len(od_t), -1)
    for e in range(len(od_t)):
        for i in range(np.searchsorted(t, od_t[e]), len(t)):
            if t[i] >= do_t[e]:
                break
            przeciw, z_nim = (l[i], h[i]) if kier[e] > 0 else (h[i], l[i])
            if kier[e] * (z_nim - zakaz[e]) > EPS:
                w[e] = -2
                break
            if kier[e] * (przeciw - poziom[e]) <= EPS:
                w[e] = i
                break
    return w
