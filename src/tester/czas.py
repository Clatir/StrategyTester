"""New York clock for UTC data. The FX day, H4 and D candles start at 17:00 New York time."""

from __future__ import annotations

import datetime as dt
from functools import lru_cache
from zoneinfo import ZoneInfo

import numpy as np
from numba import njit

NY = ZoneInfo("America/New_York")
MINUTA, GODZINA, DOBA, TYDZIEN = 60, 3600, 86400, 604800
# 17:00 plus 7 hours is midnight, so local time shifted by 7 hours counts FX days.
PRZESUNIECIE_DOBY = 7 * GODZINA
DUZO = 10_000


@lru_cache(8)
def _przejscia(strefa: str = NY.key) -> tuple[np.ndarray, np.ndarray]:
    """UTC moments when the offset of a zone changes, found by checking every hour of a change day."""
    tz = ZoneInfo(strefa)
    czasy, offsety = [-(2**62)], []
    t = int(dt.datetime(1999, 1, 1, tzinfo=dt.UTC).timestamp())
    koniec = int(dt.datetime(2060, 1, 1, tzinfo=dt.UTC).timestamp())

    def off(x: int) -> int:
        delta = dt.datetime.fromtimestamp(x, tz).utcoffset()
        assert delta is not None
        return int(delta.total_seconds())

    biezacy = off(t)
    offsety.append(biezacy)
    while t < koniec:
        if off(t + DOBA) != biezacy:
            g = next(g for g in range(t, t + DOBA + 1, GODZINA) if off(g) != biezacy)
            biezacy = off(g)
            czasy.append(g)
            offsety.append(biezacy)
        t += DOBA
    return np.array(czasy, np.int64), np.array(offsety, np.int64)


@njit(cache=True)
def _dodaj_offset(t, czasy, offsety):
    """Minutes come mostly in order, so the last change of the clock is nearly always still the right one."""
    w, j, n = np.empty(len(t), np.int64), 0, len(czasy)
    for i in range(len(t)):
        while j + 1 < n and t[i] >= czasy[j + 1]:
            j += 1
        while j > 0 and t[i] < czasy[j]:
            j -= 1
        w[i] = t[i] + offsety[j]
    return w


def lokalny(t: np.ndarray, strefa: str = NY.key) -> np.ndarray:
    """UTC epoch seconds -> wall clock of a zone (New York by default) expressed as seconds."""
    t = np.asarray(t, np.int64)
    czasy, offsety = _przejscia(strefa)
    if t.ndim == 1 and len(t) > DUZO:
        return _dodaj_offset(t, czasy, offsety)
    return t + offsety[np.searchsorted(czasy, t, side="right") - 1]


def z_lokalnego(l: np.ndarray, strefa: str = NY.key) -> np.ndarray:
    """Wall clock of a zone (New York by default) expressed as seconds -> UTC epoch seconds."""
    l = np.asarray(l, np.int64)
    czasy, offsety = _przejscia(strefa)
    # Change moments on the local clock, read with the offset valid before the change.
    lokalne = np.r_[czasy[:1], czasy[1:] + offsety[:-1]]
    return l - offsety[np.searchsorted(lokalne, l, side="right") - 1]


def minuta_doby(t: np.ndarray) -> np.ndarray:
    return (lokalny(t) % DOBA) // MINUTA


def dzien_tygodnia(t: np.ndarray) -> np.ndarray:
    """Calendar day in New York: Monday = 0 ... Sunday = 6."""
    return (lokalny(t) // DOBA + 3) % 7


def numer_doby_fx(t: np.ndarray) -> np.ndarray:
    """FX day number; the day that ends on Friday 17:00 belongs to Friday."""
    return (lokalny(t) + PRZESUNIECIE_DOBY) // DOBA


def numer_tygodnia_fx(t: np.ndarray) -> np.ndarray:
    """FX week number, changing on Sunday at 17:00 New York time."""
    return (numer_doby_fx(t) + 3) // 7


def rynek_otwarty(t: np.ndarray) -> np.ndarray:
    """Sunday 17:00 to Friday 17:00 New York time."""
    return (numer_doby_fx(t) + 3) % 7 < 5


def minuty_rynku(t: np.ndarray) -> np.ndarray:
    """Open-market minutes counted from a fixed point; weekends add nothing."""
    l = lokalny(t) + PRZESUNIECIE_DOBY + 3 * DOBA
    return (l // TYDZIEN) * 5 * 1440 + np.minimum(l % TYDZIEN, 5 * DOBA) // MINUTA


def braki_minut(t: np.ndarray) -> np.ndarray:
    """Open-market minutes missing before each M1 candle."""
    return np.diff(minuty_rynku(t), prepend=minuty_rynku(t[:1]) - 1) - 1


def poczatek_swiecy(t: np.ndarray, sekundy: int) -> np.ndarray:
    """UTC open time of the candle that contains t. Candles longer than H1 count from 17:00 NY."""
    t = np.asarray(t, np.int64)
    if sekundy <= GODZINA:
        return t - t % sekundy
    l = lokalny(t) + PRZESUNIECIE_DOBY
    # The clock changes on Sunday at 2:00, while the market is closed, so within
    # one candle the offset is constant.
    return t - l % sekundy


def tekst_ny(t: int) -> str:
    return dt.datetime.fromtimestamp(int(t), NY).strftime("%Y-%m-%d %H:%M")


def z_ny(tekst: str) -> int:
    """New York wall clock text -> UTC epoch seconds."""
    return int(dt.datetime.fromisoformat(tekst).replace(tzinfo=NY).timestamp())


def z_utc(tekst: str) -> int:
    return int(dt.datetime.fromisoformat(tekst).replace(tzinfo=dt.UTC).timestamp())


def dodaj_minuty_rynku(t: np.ndarray, minuty: int) -> np.ndarray:
    """Moment after `minuty` of open market; a weekend in between does not count."""
    t = np.asarray(t, np.int64)
    cel = minuty_rynku(t) + minuty
    tydzien, reszta = np.divmod(cel, 5 * 1440)
    # A target at Friday 17:00 stays there: nothing can happen before the market opens again.
    na_koniec = (reszta == 0) & (minuty > 0)
    tydzien, reszta = tydzien - na_koniec, np.where(na_koniec, 5 * 1440, reszta)
    return z_lokalnego(tydzien * TYDZIEN + reszta * MINUTA - PRZESUNIECIE_DOBY - 3 * DOBA)
