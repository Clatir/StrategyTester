"""How long a test will take: said before it starts, and corrected by the tests this computer has finished.

The check for knowledge of the future takes most of the time. It builds every version of a strategy again at
a few hundred moments, so what counts is how many versions there are, how short their candles are, and
whether an order waits at a level: each such level is tried with several made-up minutes.
"""

from __future__ import annotations

import logging
import statistics
from collections.abc import Sequence
from math import ceil
from pathlib import Path
from typing import TYPE_CHECKING

from .. import pliki, rownolegle, sciezki
from ..badanie import GB_NA_PROCES, GB_Z_OBOK, Badana, wersje_bez
from ..bledy import BladUzytkownika
from ..historia import skrot
from ..klocki import REJESTR
from ..strategia import wczytaj
from ..swiece import INTERWALY
from . import wyniki

if TYPE_CHECKING:
    from .testy import Zlecony

log = logging.getLogger(__name__)
ROK, DOBA = 365.25 * 86400, 86400
# Seconds of one core, measured on made-up prices.
S_STARTU = 5.0  # new processes load the program and its compiled code
S_OCENY = 2.5  # statistics of one strategy, made in one process after everything else
S_NA_ROK = 0.11  # checking one version: one pair, one year
S_NA_SWIECE = 0.0017  # and more for each candle of a day
LAT_ROZBIEGU = 0.7  # what even the shortest check costs, in years
RAZY_POZIOM = 2.3  # when an order waits at a level
S_LOSOWYCH = 0.6  # 1000 random entries of one chosen version: one pair, one year
# All versions of one chosen version with random levels: one pair, one year, and more for each candle of a day.
S_POZIOMOW, S_POZIOMOW_NA_SWIECE = 0.2, 0.0027
# Signals that may wait at a level when nothing has to confirm them.
NA_POZIOMIE = {"harmoniczne", "luka", "struktura", "blok", "breaker", "ote", "korekta"}

OSTATNIE = 5
# A shorter test says more about starting the processes, and after an update about compiling, than about counting.
MIN_SEKUND = 30.0
_STALE = (S_STARTU, S_OCENY, S_NA_ROK, S_NA_SWIECE, LAT_ROZBIEGU, RAZY_POZIOM, S_LOSOWYCH, S_POZIOMOW, S_POZIOMOW_NA_SWIECE, rownolegle.WCZYTANIE)  # fmt: skip
_WZOR = skrot([*_STALE, sorted(NA_POZIOMIE)])


def _klocki(d: dict) -> list[dict]:
    return [*d["kontekst"], d["sygnal"], *d["potwierdzenie"]]


def _swiec(d: dict) -> float:
    """The shortest candles of a strategy that fit in a day."""
    return DOBA / min(INTERWALY[k["interwal"]] for k in _klocki(d))


def _kontrola(d: dict, lat: float) -> float:
    """Checking one version on one pair."""
    na_poziomie = not d["potwierdzenie"] and d["sygnal"]["klocek"] in NA_POZIOMIE
    return (LAT_ROZBIEGU + lat) * (S_NA_ROK + S_NA_SWIECE * _swiec(d)) * (RAZY_POZIOM if na_poziomie else 1)


def _procesy(badane: Sequence[Badana], procesy: int | None) -> int:
    """As `rownolegle.naraz` in the study, but before there are any processes."""
    obok = any(REJESTR[k["klocek"]].obok for b in badane for k in _klocki(b.warianty[0]))
    gb = GB_Z_OBOK if obok else GB_NA_PROCES
    n = procesy or rownolegle.rdzenie()
    return max(1, int(min(n, rownolegle.pamiec_gb() / gb)))


def szacunek(z: Zlecony, swiece_od: int, procesy: int | None, gotowe_pary: int = 0) -> float:
    """Seconds on a computer like the one it was measured on.

    `swiece_od`: the first candle. Those before the range warm up the indicators and are checked like the rest.
    `gotowe_pary`: checked before the test was interrupted.
    """
    u = z.ustawienia
    pary, n = len(u.zakres.pary), _procesy(z.badane, procesy)
    lat, lat_swiec = (u.zakres.do - u.zakres.od) / ROK, (u.zakres.do - swiece_od) / ROK
    kontrola = losowe = 0.0
    for b in z.badane:
        wersje = [*b.warianty, *(wersje_bez(b).values() if u.wklad else ())]
        # What the versions share costs about as much as one more of them.
        kontrola += sum(_kontrola(d, lat_swiec) for d in (b.warianty[0], *wersje))
        d = b.warianty[0]
        poziomy = (
            S_POZIOMOW + S_POZIOMOW_NA_SWIECE * _swiec(d)
            if u.wklad and any(wczytaj(w).z_poziomami for w in b.warianty)
            else 0
        )
        # Every variant that wins in some year gets its own random entries. Usually about half of them do.
        wybrane = (1 + min(len(u.okna), len(b.warianty))) / 2
        losowe += wybrane * (lat * S_LOSOWYCH * u.ile_losowych / 1000 + lat_swiec * poziomy)
    ile = len(z.badane)
    # The check is cut into pieces for all cores, random entries of one pair stay in one process.
    czesci = rownolegle.czas_zadan((pary - gotowe_pary) * ile, n) / ile
    licz = u.straznik * kontrola * czesci + losowe * ceil(pary / n)
    return S_STARTU + licz + S_OCENY * ile


# --- what this computer has shown


def poprawka(stosunki: Sequence[float]) -> float | None:
    """How many times longer than estimated the last jobs took. The middle one: a single odd job changes nothing."""
    return min(10.0, max(0.1, statistics.median(stosunki[-OSTATNIE:]))) if stosunki else None


def _plik() -> Path:
    return sciezki.dane() / "czasy_testow.json"


def _zmierzone() -> list[list[float]]:
    """Estimate and real time of the last tests, in seconds. Losing them costs a worse estimate and nothing else."""
    plik = _plik()
    try:
        x: dict = pliki.czytaj_slownik(plik) if plik.exists() else {"wzor": None}
        wyniki._format(x)
        # Times of another formula cannot be compared with this one.
        return [[float(a), float(b)] for a, b in x["testy"] if a > 0] if x["wzor"] == _WZOR else []
    except (pliki.ZlyPlik, LookupError, TypeError, ValueError) as e:
        log.warning("Czasy testów zaczynają od nowa: %s", e)
        pliki.podmien(plik, plik.with_suffix(".uszkodzone"))
        return []


def poprawka_komputera() -> float | None:
    """None before the first measured test."""
    try:
        return poprawka([sekundy / ile for ile, sekundy in _zmierzone()])
    except (BladUzytkownika, OSError):
        return None


def zapamietaj(ile: float, sekundy: float) -> None:
    """`ile`: the estimate before any correction. The test has its result by now, so nothing here may fail it."""
    if ile < MIN_SEKUND:
        return
    try:
        testy = [*_zmierzone(), [round(ile, 1), round(sekundy, 1)]][-OSTATNIE:]
        pliki.zapisz_json(_plik(), {"format": wyniki.FORMAT, "wzor": _WZOR, "testy": testy})
    except (BladUzytkownika, OSError) as e:
        log.warning("Nie zapisano, ile trwał test: %s", e)
