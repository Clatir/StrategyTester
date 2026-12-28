"""Candles of every interval, built only from M1. A candle is known when it closes."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np
from numba import njit

from . import czas
from .dane import jakosc
from .dane.magazyn import sprawdz_swiece
from .dane.zrodlo import SwieceSurowe
from .makro import Makro

INTERWALY = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D": 86400}


def pip(para: str) -> float:
    return 0.01 if para.endswith("JPY") else 0.0001


@dataclass(frozen=True)
class DaneM1:
    """Clean M1 of one pair. `wiedza_do`: moment up to which the data are known."""

    para: str
    t: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    wiedza_do: int
    prawdziwe: bool
    zakaz: np.ndarray  # no entries here: prices cannot be trusted
    wiedza_od: int = -(2**62)  # moment from which the data are complete
    obok: tuple[
        DaneM1, ...
    ] = ()  # other pairs, for blocks that compare them; always cut together with this one
    makro: Makro | None = None  # numbers from outside the charts, cut by the moment they became known
    skrot: Skrot | None = field(default=None, compare=False, repr=False)  # only a faster way to the same

    def __len__(self) -> int:
        return len(self.t)

    @property
    def pip(self) -> float:
        return pip(self.para)

    def do(self, chwila: int) -> DaneM1:
        """The same data as they were known at `chwila`: only M1 candles already closed."""
        n = int(np.searchsorted(self.t, chwila - 60, side="right"))
        return DaneM1(
            self.para, self.t[:n], self.o[:n], self.h[:n], self.l[:n], self.c[:n],
            min(chwila, self.wiedza_do), self.prawdziwe, self.zakaz[:n], self.wiedza_od,
            tuple(x.do(chwila) for x in self.obok), self.makro and self.makro.do(chwila),
        )  # fmt: skip


class Gotowe:
    """What closed candles and past minutes say, computed once on all data.

    The future guard builds a strategy on hundreds of cuts of the same data. `do` gives the same cut as
    `DaneM1.do`, but it takes the beginning of these arrays instead of computing them again. Only facts
    that later minutes cannot change belong here. A few cuts of every version are still built from raw
    minutes, so a mistake here would most likely stop the strategy.
    """

    def __init__(self, m1: DaneM1) -> None:
        self.m1 = m1
        self.obok = tuple(Gotowe(x) for x in m1.obok)
        self._pamiec: dict[object, object] = {}

    def wez[T](self, klucz: object, policz: Callable[[DaneM1], T]) -> T:
        if klucz not in self._pamiec:
            self._pamiec[klucz] = policz(self.m1)
        return self._pamiec[klucz]  # type: ignore[return-value]

    def swiece(self, interwal: str) -> Swiece:
        return self.wez(("swiece", interwal), lambda d: _zloz(d, interwal))

    def do(self, chwila: int) -> DaneM1:
        return self._podepnij(self.m1.do(chwila))

    def _podepnij(self, d: DaneM1) -> DaneM1:
        obok = tuple(g._podepnij(x) for g, x in zip(self.obok, d.obok, strict=True))
        return replace(d, skrot=Skrot(self, len(d)), obok=obok)


@dataclass(frozen=True)
class Skrot:
    calosc: Gotowe
    minut: int  # this many first minutes are the same as in the whole data; what follows is made up

    def wiedza_do(self, m1: DaneM1) -> int:
        """Candles closed by this moment consist only of the shared minutes."""
        return m1.wiedza_do if self.minut == len(m1) else int(m1.t[self.minut - 1]) + 60


@dataclass(frozen=True)
class Swiece:
    """Closed candles of one interval. `t`: open time, `znane`: close time = known_at."""

    para: str
    interwal: str
    t: np.ndarray
    znane: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    n: np.ndarray  # M1 candles inside
    h_t: np.ndarray  # minute of the high and of the low; of equal ones the last
    l_t: np.ndarray

    def __len__(self) -> int:
        return len(self.t)

    @property
    def pip(self) -> float:
        return pip(self.para)

    def _wytnij(self, a: int, b: int) -> Swiece:
        pola = (self.t, self.znane, self.o, self.h, self.l, self.c, self.n, self.h_t, self.l_t)
        return Swiece(self.para, self.interwal, *(x[a:b] for x in pola))

    def pierwsze(self, ile: int) -> Swiece:
        return self._wytnij(0, ile)

    def od_numeru(self, i: int) -> Swiece:
        return self._wytnij(i, len(self))

    def dopisz(self, s: Swiece) -> Swiece:
        x, y = ((q.t, q.znane, q.o, q.h, q.l, q.c, q.n, q.h_t, q.l_t) for q in (self, s))
        return Swiece(self.para, self.interwal, *(np.concatenate(q) for q in zip(x, y, strict=True)))

    def okno(self, od: int, do: int) -> Swiece:
        return self._wytnij(*(int(i) for i in np.searchsorted(self.t, [od, do])))


def oczysc(
    para: str,
    s: SwieceSurowe,
    wiedza_do: int,
    *,
    prawdziwe: bool = True,
    zle_dni: np.ndarray | None = None,
    od: int | None = None,
) -> DaneM1:
    """Cleaning in memory; raw files stay untouched.

    `s` must already be in UTC (see `jakosc.popraw_zegar`). Drops impossible candles and
    weekend quotes, then isolated false ticks. `od` cuts the margin needed to judge the first ticks.
    """
    s = s.wybierz(sprawdz_swiece(s) & czas.rynek_otwarty(s.t))
    if prawdziwe:
        # The older source has no false ticks; there a lone wick is a real, fast move.
        s = s.wybierz(~(jakosc.kolce(s, pip(para)) & (s.t >= jakosc.SKAZONE_OD)))
    poczatek = int(s.t[0]) if len(s) else wiedza_do
    if od is not None:
        s = s.wybierz(s.t >= od)
        poczatek = max(od, poczatek)
    zakaz = jakosc.zakaz_wejsc(s.t, zle_dni) if prawdziwe else np.zeros(len(s), bool)
    return DaneM1(
        para, s.t, s.o, s.h, s.l, s.c, wiedza_do, prawdziwe, zakaz, poczatek if prawdziwe else -(2**62)
    )


@njit(cache=True)
def _skrajne(h, l, poz, konce):
    w, m = poz.copy(), poz.copy()
    for e in range(len(poz)):
        for i in range(poz[e], konce[e] + 1):
            if h[i] >= h[w[e]]:
                w[e] = i
            if l[i] <= l[m[e]]:
                m[e] = i
    return w, m


def zloz(m1: DaneM1, interwal: str) -> Swiece:
    if not m1.skrot or not m1.skrot.minut:
        return _zloz(m1, interwal)
    cale = m1.skrot.calosc.swiece(interwal)
    s = cale.pierwsze(int(np.searchsorted(cale.znane, m1.skrot.wiedza_do(m1), side="right")))
    if m1.skrot.minut == len(m1):
        return s
    od = int(np.searchsorted(m1.t, s.znane[-1])) if len(s) else 0
    return s.dopisz(_zloz(_od_minuty(m1, od), interwal))


def _od_minuty(m1: DaneM1, od: int) -> DaneM1:
    ceny = {k: getattr(m1, k)[od:] for k in ("t", "o", "h", "l", "c", "zakaz")}
    return replace(m1, **ceny, obok=(), makro=None, skrot=None)


def po_minutach(
    m1: DaneM1, nazwa: str, policz: Callable[[DaneM1], tuple[np.ndarray, ...]]
) -> tuple[np.ndarray, ...]:
    """`policz(m1)`, for arrays in which every minute follows from this minute alone, like the clock."""
    if not m1.skrot:
        return policz(m1)
    n = m1.skrot.minut
    w = tuple(x[:n] for x in m1.skrot.calosc.wez(("minuty", nazwa), policz))
    if n == len(m1):
        return w
    return tuple(np.concatenate(x) for x in zip(w, policz(_od_minuty(m1, n)), strict=True))


def po_swiecach(
    s: Swiece, m1: DaneM1, nazwa: str, policz: Callable[[Swiece, DaneM1], tuple[np.ndarray, ...]]
) -> tuple[np.ndarray, ...]:
    """`policz(s, m1)`, for arrays in which every candle follows from its own minutes alone."""
    if not m1.skrot or not m1.skrot.minut:
        return policz(s, m1)
    calosc = m1.skrot.calosc
    cale = calosc.swiece(s.interwal)
    n = int(np.searchsorted(s.znane, m1.skrot.wiedza_do(m1), side="right"))
    if not all(np.array_equal(x[:n], y[:n]) for x, y in ((s.t, cale.t), (s.znane, cale.znane))):
        return policz(s, m1)  # other candles than usual: nothing ready for them
    w = tuple(x[:n] for x in calosc.wez((nazwa, s.interwal), lambda d: policz(cale, d)))
    if n == len(s):
        return w
    return tuple(np.concatenate(x) for x in zip(w, policz(s.od_numeru(n), m1), strict=True))


def _zloz(m1: DaneM1, interwal: str) -> Swiece:
    sek = INTERWALY[interwal]
    if len(m1) == 0:
        z = np.empty(0)
        i = np.empty(0, np.int64)
        return Swiece(m1.para, interwal, i, i, z, z, z, z, i, i, i)
    start = czas.poczatek_swiecy(m1.t, sek)
    poz = np.flatnonzero(np.r_[True, start[1:] != start[:-1]])
    konce = np.r_[poz[1:], len(start)] - 1
    t = start[poz]
    znane = t + sek
    # An open candle would leak the future: it appears only after its close.
    k = int(np.searchsorted(znane, m1.wiedza_do, side="right"))
    # A first candle cut by the start of the range would have a false open, high and low.
    a = min(k, int(np.searchsorted(t, m1.wiedza_od)))
    w, m = _skrajne(m1.h, m1.l, poz, konce)
    return Swiece(
        m1.para, interwal, t[a:k], znane[a:k], m1.o[poz][a:k],
        np.maximum.reduceat(m1.h, poz)[a:k], np.minimum.reduceat(m1.l, poz)[a:k],
        m1.c[konce][a:k], (konce - poz + 1)[a:k], m1.t[w][a:k], m1.t[m][a:k],
    )  # fmt: skip
