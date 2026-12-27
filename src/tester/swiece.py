"""Candles of every interval, built only from M1. A candle is known when it closes."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import czas
from .dane import jakosc
from .dane.magazyn import sprawdz_swiece
from .dane.zrodlo import SwieceSurowe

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
            min(chwila, self.wiedza_do), self.prawdziwe, self.zakaz[:n],
        )  # fmt: skip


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

    def __len__(self) -> int:
        return len(self.t)

    @property
    def pip(self) -> float:
        return pip(self.para)

    def _wytnij(self, a: int, b: int) -> Swiece:
        pola = (self.t, self.znane, self.o, self.h, self.l, self.c, self.n)
        return Swiece(self.para, self.interwal, *(x[a:b] for x in pola))

    def pierwsze(self, ile: int) -> Swiece:
        return self._wytnij(0, ile)

    def okno(self, od: int, do: int) -> Swiece:
        return self._wytnij(*(int(i) for i in np.searchsorted(self.t, [od, do])))


def oczysc(
    para: str, s: SwieceSurowe, wiedza_do: int, *, prawdziwe: bool = True, zle_dni: np.ndarray | None = None
) -> DaneM1:
    """Cleaning in memory; raw files stay untouched.

    `s` must already be in UTC (see `jakosc.popraw_zegar`). Drops impossible candles,
    isolated false ticks and quotes from the weekend.
    """
    m = sprawdz_swiece(s) & czas.rynek_otwarty(s.t)
    if prawdziwe:
        # The older source has no false ticks; there a lone wick is a real, fast move.
        m &= ~(jakosc.kolce(s, pip(para)) & (s.t >= jakosc.SKAZONE_OD))
    zakaz = jakosc.zakaz_wejsc(s.t[m], zle_dni) if prawdziwe else np.zeros(int(m.sum()), bool)
    return DaneM1(para, s.t[m], s.o[m], s.h[m], s.l[m], s.c[m], wiedza_do, prawdziwe, zakaz)


def zloz(m1: DaneM1, interwal: str) -> Swiece:
    sek = INTERWALY[interwal]
    if len(m1) == 0:
        z = np.empty(0)
        i = np.empty(0, np.int64)
        return Swiece(m1.para, interwal, i, i, z, z, z, z, i)
    start = czas.poczatek_swiecy(m1.t, sek)
    poz = np.flatnonzero(np.r_[True, start[1:] != start[:-1]])
    konce = np.r_[poz[1:], len(start)] - 1
    t = start[poz]
    znane = t + sek
    # An open candle would leak the future: it appears only after its close.
    k = int(np.searchsorted(znane, m1.wiedza_do, side="right"))
    return Swiece(
        m1.para, interwal, t[:k], znane[:k], m1.o[poz][:k],
        np.maximum.reduceat(m1.h, poz)[:k], np.minimum.reduceat(m1.l, poz)[:k],
        m1.c[konce][:k], (konce - poz + 1)[:k],
    )  # fmt: skip
