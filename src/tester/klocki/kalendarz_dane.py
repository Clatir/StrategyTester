"""Days a strategy can trade on: holidays from rules, central bank decisions from lists.

A day is its number since 1970, the same as `czas.numer_doby_fx`: the FX day that ends on that date
at 17:00 New York time.
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache

import numpy as np

ZERO = dt.date(1970, 1, 1)
DZIEN = dt.timedelta(days=1)


def _daty(tekst: str) -> tuple[dt.date, ...]:
    """Lines "2010: 01-27 03-16" -> dates."""
    w = []
    for wiersz in tekst.split("\n"):
        rok, _, reszta = wiersz.partition(":")
        w += [dt.date.fromisoformat(f"{rok.strip()}-{x}") for x in reszta.split()]
    return tuple(w)


# Scheduled meetings only, the day of the announcement. Unscheduled decisions (March 2020) could not be
# known in advance, and the meeting planned for March 2020 was cancelled. No bank's page was reachable
# when the lists were written: days until 2023 were checked by the jump of M1 prices at the announcement,
# later ones not at all, because those prices are in the vault.
FED = _daty("""
2009: 11-04 12-16
2010: 01-27 03-16 04-28 06-23 08-10 09-21 11-03 12-14
2011: 01-26 03-15 04-27 06-22 08-09 09-21 11-02 12-13
2012: 01-25 03-13 04-25 06-20 08-01 09-13 10-24 12-12
2013: 01-30 03-20 05-01 06-19 07-31 09-18 10-30 12-18
2014: 01-29 03-19 04-30 06-18 07-30 09-17 10-29 12-17
2015: 01-28 03-18 04-29 06-17 07-29 09-17 10-28 12-16
2016: 01-27 03-16 04-27 06-15 07-27 09-21 11-02 12-14
2017: 02-01 03-15 05-03 06-14 07-26 09-20 11-01 12-13
2018: 01-31 03-21 05-02 06-13 08-01 09-26 11-08 12-19
2019: 01-30 03-20 05-01 06-19 07-31 09-18 10-30 12-11
2020: 01-29 04-29 06-10 07-29 09-16 11-05 12-16
2021: 01-27 03-17 04-28 06-16 07-28 09-22 11-03 12-15
2022: 01-26 03-16 05-04 06-15 07-27 09-21 11-02 12-14
2023: 02-01 03-22 05-03 06-14 07-26 09-20 11-01 12-13
2024: 01-31 03-20 05-01 06-12 07-31 09-18 11-07 12-18
2025: 01-29 03-19 05-07 06-18 07-30 09-17 10-29 12-10
2026: 01-28 03-18 04-29 06-17 07-29 09-16 10-28 12-09""")
EBC = _daty("""
2009: 10-08 11-05 12-03
2010: 01-14 02-04 03-04 04-08 05-06 06-10 07-08 08-05 09-02 10-07 11-04 12-02
2011: 01-13 02-03 03-03 04-07 05-05 06-09 07-07 08-04 09-08 10-06 11-03 12-08
2012: 01-12 02-09 03-08 04-04 05-03 06-06 07-05 08-02 09-06 10-04 11-08 12-06
2013: 01-10 02-07 03-07 04-04 05-02 06-06 07-04 08-01 09-05 10-02 11-07 12-05
2014: 01-09 02-06 03-06 04-03 05-08 06-05 07-03 08-07 09-04 10-02 11-06 12-04
2015: 01-22 03-05 04-15 06-03 07-16 09-03 10-22 12-03
2016: 01-21 03-10 04-21 06-02 07-21 09-08 10-20 12-08
2017: 01-19 03-09 04-27 06-08 07-20 09-07 10-26 12-14
2018: 01-25 03-08 04-26 06-14 07-26 09-13 10-25 12-13
2019: 01-24 03-07 04-10 06-06 07-25 09-12 10-24 12-12
2020: 01-23 03-12 04-30 06-04 07-16 09-10 10-29 12-10
2021: 01-21 03-11 04-22 06-10 07-22 09-09 10-28 12-16
2022: 02-03 03-10 04-14 06-09 07-21 09-08 10-27 12-15
2023: 02-02 03-16 05-04 06-15 07-27 09-14 10-26 12-14
2024: 01-25 03-07 04-11 06-06 07-18 09-12 10-17 12-12
2025: 01-30 03-06 04-17 06-05 07-24 09-11 10-30 12-18
2026: 02-05 03-19 04-30 06-11 07-23 09-10 10-29 12-17""")
# Hours of the announcement in New York: 14:15, on days with a press conference in 2011-2012 12:30, and
# 14:00 since the meeting of March 2013. In January 2013 the price still jumped at 14:15.
FED_1230 = _daty("""
2011: 04-27 06-22 11-02
2012: 01-25 04-25 06-20 09-13 12-12""")
FED_1400_OD = dt.date(2013, 3, 1)
# The London fixing took one minute, until 16:00:30, and since this day five, until 16:02:30.
FIXING_OD = dt.date(2015, 2, 16)
# ECB: decision 13:45 and conference 14:30 in Frankfurt, since this day 14:15 and 14:45.
EBC_OD = dt.date(2022, 7, 21)


def numer(d: dt.date) -> int:
    return (d - ZERO).days


def wielkanoc(rok: int) -> dt.date:
    """Easter Sunday (Meeus, Jones and Butcher)."""
    a, (b, c) = rok % 19, divmod(rok, 100)
    d, e = divmod(b, 4)
    h = (19 * a + b - d - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    miesiac, dzien = divmod(h + m - 7 * ((a + 11 * h + 22 * m) // 451) + 114, 31)
    return dt.date(rok, miesiac, dzien + 1)


def swieta_target(rok: int) -> set[dt.date]:
    """Days off in the payment system of the euro area, weekends aside."""
    w = wielkanoc(rok)
    stale = {dt.date(rok, m, d) for m, d in ((1, 1), (5, 1), (12, 25), (12, 26))}
    return stale | {w - 2 * DZIEN, w + DZIEN}


def _poniedzialek(rok: int, miesiac: int, ostatni: bool) -> dt.date:
    """First or last Monday of a month."""
    d = dt.date(rok, miesiac, 31 if ostatni else 1)
    return d - d.weekday() * DZIEN if ostatni else d + (-d.weekday() % 7) * DZIEN


# Holidays moved or added once, for jubilees, weddings, the coronation and the funeral: removed, added.
WYJATKI_LONDYN: dict[int, tuple[tuple[dt.date, ...], tuple[dt.date, ...]]] = {
    2011: ((), _daty("2011: 04-29")),
    2012: (_daty("2012: 05-28"), _daty("2012: 06-04 06-05")),
    2020: (_daty("2020: 05-04"), _daty("2020: 05-08")),
    2022: (_daty("2022: 05-30"), _daty("2022: 06-02 06-03 09-19")),
    2023: ((), _daty("2023: 05-08")),
}


def swieta_londyn(rok: int) -> set[dt.date]:
    """Bank holidays in England. One that falls on a weekend moves to the next free working day."""
    w = wielkanoc(rok)
    swieta = {w - 2 * DZIEN, w + DZIEN, _poniedzialek(rok, 5, False), _poniedzialek(rok, 5, True)}
    swieta.add(_poniedzialek(rok, 8, True))
    for d in (dt.date(rok, 1, 1), dt.date(rok, 12, 25), dt.date(rok, 12, 26)):
        while d.weekday() > 4 or d in swieta:
            d += DZIEN  # noqa: PLW2901
        swieta.add(d)
    bez, dodane = WYJATKI_LONDYN.get(rok, ((), ()))
    return (swieta - set(bez)) | set(dodane)


def ostatni_roboczy_londyn(rok: int, miesiac: int) -> dt.date:
    d = dt.date(rok + miesiac // 12, miesiac % 12 + 1, 1) - DZIEN
    while d.weekday() > 4 or d in swieta_londyn(rok):
        d -= DZIEN
    return d


@lru_cache(4)
def _wszystkie(kalendarz: str) -> np.ndarray:
    lata = range(1999, 2060)
    if kalendarz == "roboczy":
        wolne = {numer(d) for r in lata for d in swieta_target(r)}
        n = np.arange(numer(dt.date(lata[0], 1, 1)), numer(dt.date(lata[-1], 12, 31)) + 1)
        return n[((n + 3) % 7 < 5) & ~np.isin(n, list(wolne))]
    if kalendarz == "koniec_miesiaca":
        return np.array([numer(ostatni_roboczy_londyn(r, m)) for r in lata for m in range(1, 13)])
    return np.array([numer(d) for d in {"fed": FED, "ebc": EBC}[kalendarz]])


def dni(kalendarz: str, od: int, do: int) -> np.ndarray:
    """Days of a calendar from `od` to `do`, both included."""
    w = _wszystkie(kalendarz)
    return w[(w >= od) & (w <= do)]


def minuta_fed(doba: np.ndarray) -> np.ndarray:
    """New York minute at which the Fed announces on such a day, also when it does not that day."""
    w = np.where(doba < numer(FED_1400_OD), 14 * 60 + 15, 14 * 60)
    return np.where(np.isin(doba, [numer(d) for d in FED_1230]), 12 * 60 + 30, w)


def przesuniecie(zmiany: str, doba: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Minutes to add to the hour of entry and to the start of the measured move on each day."""
    zero = np.zeros(len(doba), np.int64)
    if zmiany == "fixing":
        # Only the end of the window moved, the time before it is still measured from the same hour.
        return np.where(doba < numer(FIXING_OD), -2, 0), zero
    if zmiany == "ebc":
        w = np.where(doba >= numer(EBC_OD), 30, 0)
        return w, w
    return zero, zero
