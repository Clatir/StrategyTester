"""Data quality control: coverage, gaps, agreement with EODHD's own H1, conflicting days.

The only module allowed to read vault prices without a pass, because it returns quality
measures and never a trade result. `tests/test_sejf.py` keeps the engine from importing it.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import numpy as np

from .. import czas
from ..czas import braki_minut
from ..swiece import DaneM1, zloz
from . import jakosc
from .magazyn import BrakDanych, Magazyn, sprawdz_swiece
from .zrodlo import SwieceSurowe

LUKA_MIN = 30  # minutes without M1 inside the trading week
ZGODNOSC_PIPSY = 5.0
DNI_PROBNE = ("2009-10-14", "2012-03-14", "2016-03-16", "2020-03-18", "2026-03-18")


def surowe_utc(m: Magazyn, para: str, do: int) -> SwieceSurowe:
    s = jakosc.popraw_zegar(m.czytaj_surowe(para, "M1", 0, do))
    if not len(s):
        raise BrakDanych(f"Brak świec M1 dla {para}. Najpierw je pobierz.")
    return s.wybierz(sprawdz_swiece(s) & czas.rynek_otwarty(s.t))


@dataclass(frozen=True)
class Luka:
    od: int
    do: int
    minuty: int  # open-market minutes without a candle


def luki(d: DaneM1, minuty: int = LUKA_MIN) -> list[Luka]:
    """Missing candles while the market is open, also when the hole runs across a weekend."""
    brak = braki_minut(d.t)
    return [Luka(int(d.t[i - 1]) + 60, int(d.t[i]), int(brak[i])) for i in np.flatnonzero(brak >= minuty)]


def rok(t: np.ndarray) -> np.ndarray:
    return np.asarray(t).astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970


@dataclass(frozen=True)
class ZgodnoscH1:
    tygodnie: int
    pominiete: int
    zle_przesuniete: list[str]
    korelacja: float
    roznica: dict[str, float]
    tygodnie_zmian: int
    zle_zmiany: list[str]


def zgodnosc_h1(m: Magazyn, d: DaneM1, od: int, do: int) -> ZgodnoscH1:
    """Compares H1 built from M1 with H1 served by EODHD: clock alignment and prices."""
    r = m.czytaj_surowe(d.para, "H1", od, do)
    z = zloz(d, "H1").okno(od - 7 * 3600, do + 7 * 3600)
    ruch = r.h > r.l
    rt, rz = r.t[ruch], np.log(r.c[ruch] / r.o[ruch])
    zz = np.log(z.c / z.o)
    nr = czas.numer_tygodnia_fx(rt)
    zle, kor, zmiany, zle_zm, pominiete = [], [], 0, [], 0
    for ty in np.unique(nr):
        w = nr == ty
        if w.sum() < 60:
            pominiete += 1
            continue
        p, q = np.searchsorted(z.t, [rt[w][0] - 7 * 3600, rt[w][-1] + 7 * 3600])
        wynik = {}
        for g in range(-6, 7):
            _, i, j = np.intersect1d(rt[w] + g * 3600, z.t[p:q], return_indices=True)
            if len(i) > 40:
                wynik[g] = float(np.corrcoef(rz[w][i], zz[p:q][j])[0, 1])
        if not wynik:
            pominiete += 1
            continue
        poniedzialek = dt.datetime.fromtimestamp(int(rt[w][-1]), dt.UTC).date().isoformat()
        najl = max(wynik, key=lambda g: wynik[g])
        kor.append(wynik.get(0, 0.0))
        if najl != 0:
            zle.append(poniedzialek)
        if _tydzien_roznych_zegarow(int(rt[w][-1])):
            zmiany += 1
            if najl != 0:
                zle_zm.append(poniedzialek)
    _, i, j = np.intersect1d(r.t, z.t, return_indices=True)
    rozn = {k: float(np.median(np.abs(getattr(r, k)[i] - getattr(z, k)[j]))) / d.pip for k in "ohlc"}
    return ZgodnoscH1(len(kor), pominiete, zle, float(np.median(kor)) if kor else 0.0, rozn, zmiany, zle_zm)


def _tydzien_roznych_zegarow(t: int) -> bool:
    """Weeks between the USA and Europe clock changes: New York is 4 hours behind London."""
    from zoneinfo import ZoneInfo

    x = dt.datetime.fromtimestamp(t, dt.UTC)
    a, b = x.astimezone(czas.NY).utcoffset(), x.astimezone(ZoneInfo("Europe/London")).utcoffset()
    assert a is not None and b is not None
    return b - a == dt.timedelta(hours=4)


def dni_sprzeczne_z_h1(m: Magazyn, d: DaneM1, do: int) -> list[int]:
    """FX days after the mixed period on which M1 and H1 disagree by more than their usual offset."""
    r = m.czytaj_surowe(d.para, "H1", jakosc.SKAZONE_DO, do)
    z = zloz(d, "H1")
    _, i, j = np.intersect1d(r.t, z.t, return_indices=True)
    rozn = (r.c[i] - z.c[j]) / d.pip
    doba = czas.numer_doby_fx(z.t[j])
    zle = []
    for x in np.unique(doba):
        # H1 comes from a differently rounded stream, so its constant offset is removed.
        tlo = np.median(rozn[(doba >= x - 20) & (doba <= x + 20)])
        if np.median(np.abs(rozn[doba == x] - tlo)) > ZGODNOSC_PIPSY:
            zle.append(int(x))
    return zle


@dataclass(frozen=True)
class Trojkat:
    """Difference between cross a and b / c, in pips, on every shared minute."""

    t: np.ndarray
    odch: np.ndarray

    @staticmethod
    def licz(a: DaneM1, b: DaneM1, c: DaneM1) -> Trojkat:
        def na(t: np.ndarray, x: DaneM1) -> tuple[np.ndarray, np.ndarray]:
            i = np.searchsorted(x.t, t)
            i[i == len(x.t)] = 0
            return x.t[i] == t, x.c[i]

        jest_b, cb = na(a.t, b)
        jest_c, cc = na(a.t, c)
        w = jest_b & jest_c
        return Trojkat(a.t[w], (a.c[w] - cb[w] / cc[w]) / a.pip)

    def mediany_lat(self) -> dict[int, float]:
        """Zero for mid prices, clearly negative for bid prices."""
        r = rok(self.t)
        return {int(x): float(np.median(self.odch[r == x])) for x in np.unique(r)}

    def zle_dni(self) -> list[int]:
        """FX days with a difference over 10 pips in a fifth of liquid minutes."""
        md = czas.minuta_doby(self.t)
        w = (md >= 180) & (md < 660)
        dni, poz = np.unique(czas.numer_doby_fx(self.t[w]), return_inverse=True)
        udzial = np.bincount(poz, np.abs(self.odch[w]) > 10) / np.bincount(poz)
        return [int(x) for x in dni[udzial > 0.2]]
