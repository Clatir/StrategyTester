"""Random entries with everything else kept: pair, direction, hour, SL, TP, way of closing, costs."""

from __future__ import annotations

import numpy as np
from numba import njit

from .. import czas, licznik, sejf
from ..czas import lokalny, numer_tygodnia_fx
from ..swiece import DaneM1
from .koszty import Koszty
from .realizacja import (
    BEZ_ZARZADZANIA,
    EPS,
    Transakcje,
    Zarzadzanie,
    _odleglosci,
    _parametry,
    _prowadz,
    piatki,
)
from .tasma import Tasma
from .zlecenia import DO_PIATKU, Trzymanie, Wyjscia


def _wolno_wejsc(d: DaneM1, wy: Wyjscia, d_bid: np.ndarray, d_ask: np.ndarray, kier: int) -> np.ndarray:
    """Minutes in which the engine would not reject an entry because of the way of closing.

    It rejects those with the exit condition already met or the trailing stop on the losing side.
    """
    if not len(wy.znane):
        return np.ones(len(d), bool)
    stan, sl = (wy.long, wy.sl_long) if kier > 0 else (wy.short, wy.sl_short)
    return _bez_wyjscia(d.t, d.o + (-d_bid if kier > 0 else d_ask), wy.znane, stan, sl, kier)


@njit(cache=True)
def _bez_wyjscia(t, cena, znane, stan, sl, kier):
    w, j = np.ones(len(t), np.bool_), -1
    for i in range(len(t)):
        while j + 1 < len(znane) and znane[j + 1] <= t[i]:
            j += 1
        w[i] = j < 0 or not (stan[j] or kier * (cena[i] - sl[j]) <= EPS)
    return w


@njit(cache=True)
def _pierwsza_od(cel, t, godz, wolno, godzin):
    """For each wanted time the first allowed minute of its hour, or the first of all when none is later.

    `t` is New York time. It never goes back, because clocks change when the market is closed. `godz`:
    the hour of each minute, or 0 everywhere with `godzin` = 1. Returns len(t) when the hour has no
    allowed minute at all.
    """
    od, brak = t[0] // 60, len(t)
    nastepna = np.full(godzin, brak)
    # One field for each minute of the calendar, filled from the end.
    siatka, i = np.empty(t[-1] // 60 - od + 1, np.int64), brak - 1
    for m in range(len(siatka) - 1, -1, -1):
        while i >= 0 and t[i] // 60 - od >= m:
            if wolno[i]:
                nastepna[godz[i]] = i
            i -= 1
        siatka[m] = nastepna[(od + m) // 60 % godzin]
    w = np.empty(cel.shape, np.int64)
    for a in range(cel.shape[0]):
        for b in range(cel.shape[1]):
            m = -(-cel[a, b] // 60) - od
            w[a, b] = siatka[m] if 0 <= m < len(siatka) else brak
            if w[a, b] == brak:
                w[a, b] = nastepna[(od + m) // 60 % godzin]
    return w


@njit(cache=True)
def _policz(
    minuty, k, sl, tp1, tp2, udzial, na_zero, limit, maks,
    t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, w_znane, w_long, w_short, w_sl_l, w_sl_s,
    gora, dol, spokojny, zarz,
):  # fmt: skip
    """`minuty`: entry minute, trades x repeats. Returns results in R; NaN when data ended first."""
    r = np.full(minuty.shape, np.nan)
    for a in range(minuty.shape[0]):
        for b in range(minuty.shape[1]):
            i = minuty[a, b]
            # The original paid no slippage when it was filled by a waiting order.
            cena = o[i] + (d_ask[i] if k[a] > 0 else -d_bid[i]) + (0.0 if limit[a] else k[a] * posl)
            stan, poziom = w_long if k[a] > 0 else w_short, w_sl_l if k[a] > 0 else w_sl_s
            w = _prowadz(
                i, t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, len(t),
                k[a], cena, cena - k[a] * sl[a], cena + k[a] * tp1[a], cena + k[a] * tp2[a], udzial[a], na_zero[a] > 0, limit[a],
                False, maks[a], w_znane, stan, poziom, gora, dol, spokojny, zarz, None,
            )  # fmt: skip
            if w[0] >= 0:
                r[a, b] = (w[4] - w[7]) / sl[a]
    return r


def _inne_tygodnie(t: np.ndarray, od: int, do: int, ile: int, ziarno: int, blok: int = 1) -> np.ndarray:
    """New York time of each trade moved to a random week, trades x `ile`.

    The weeks do not depend on the pair, so trades opened together on several pairs stay together. Moved
    one by one they would lose what the pairs have in common, and random strategies would spread too
    little: a strategy that opens one idea on three pairs would look better than 95% of them too often.

    A week is the one of the market, from Sunday 17:00. Counted from `od`, which can be any day, it would
    split a Monday from the Tuesday after it. Only weeks that lie wholly in [od, do) are drawn.

    `blok`: weeks that move as one run. Positions held for weeks overlap across weeks too, and moved week
    by week they would lose what they have in common.
    """
    przed, koniec = numer_tygodnia_fx(np.array([od - 1, do])).tolist()
    skad = numer_tygodnia_fx(t)
    # Drawn row by row, so the number of rows does not change the weeks of the earlier ones.
    los = np.random.default_rng(ziarno)
    nr, w_bloku = np.divmod(skad - przed, blok)
    dokad = los.integers(przed + 1, max(koniec - blok + 1, przed + 2), (int(nr.max()) + 1, ile))
    return lokalny(t)[:, None] + (dokad[nr] + w_bloku[:, None] - skad[:, None]) * czas.TYDZIEN


# Minutes of the FX day in which a position may live without touching 17:00 or the close on Friday.
DOBA_OD, DOBA_DO = 60, 1380


def _ostatnia_minuta(wy: Wyjscia) -> int:
    """Latest minute of the FX day to enter and still be held as long as the strategy would.

    Taken from the hours of the strategy, not from the trades of one pair, so that all pairs share it. A
    position not closed at an hour, or held for more than a day, may start at any minute: SL, TP and
    Friday close it like the original.
    """
    najdluzej = 0
    for stan in (wy.long, wy.short):
        otwarcia = wy.znane[stan]
        j = np.searchsorted(otwarcia, wy.znane[~stan])
        jest = j < len(otwarcia)
        najdluzej = max(najdluzej, int((otwarcia[j[jest]] - wy.znane[~stan][jest]).max(initial=0)))
    ostatnia, minut = DOBA_DO - najdluzej // 60, najdluzej // 60
    # With little room to move, every random strategy would hold almost the same hours as the real one.
    return ostatnia if minut and ostatnia - DOBA_OD > minut / 2 else DOBA_DO


def _inna_godzina(cel: np.ndarray, ostatnia: int, ziarno: int) -> np.ndarray:
    """The same days, but every random strategy has its own hour, common to all its trades and pairs."""
    minuta = np.random.default_rng([ziarno, 1]).integers(DOBA_OD, ostatnia, cel.shape[1])
    doba = (cel + czas.PRZESUNIECIE_DOBY) // czas.DOBA
    return doba * czas.DOBA - czas.PRZESUNIECIE_DOBY + minuta * 60


def _planowany_czas(x: Transakcje, wy: Wyjscia, maks: int) -> np.ndarray:
    """Seconds from each entry to the moment at which its strategy closes the position anyway."""
    w = np.full(len(x), maks)
    for k, stan in ((1, wy.long), (-1, wy.short)):
        chwile = wy.znane[stan]
        m = np.flatnonzero(x.kier == k)
        j = np.searchsorted(chwile, x.wejscie_t[m], side="right")
        jest = j < len(chwile)
        w[m[jest]] = np.minimum(maks, chwile[j[jest]] - x.wejscie_t[m[jest]])
    return w


def losowe(
    tasma: Tasma,
    x: Transakcje,
    udzial1: np.ndarray,
    limit: np.ndarray,
    koszty: Koszty,
    wyjscia: Wyjscia,
    godziny: list[tuple[int, int]],
    *,
    od: int,
    do: int,
    ile: int = 1000,
    ziarno: int = 0,
    maski: dict[int, np.ndarray] | None = None,
    zegar: bool = False,
    na_czas: bool = False,
    na_zero: np.ndarray | None = None,
    trzymanie: Trzymanie = DO_PIATKU,
    dni: tuple[int, ...] = (),
    blok: int = 1,
    zarzadzanie: Zarzadzanie = BEZ_ZARZADZANIA,
    za_swingiem: Wyjscia | None = None,
    przepustka: sejf.Przepustka | None = None,
    skrot: str | None = None,
    proba: licznik.Proba | None = None,
) -> np.ndarray:
    """Results in R, trades x `ile`. Column j is one random strategy with the same number of trades.

    `udzial1`, `limit`: from the orders of these trades. Every trade moves to another week of [od, do) at
    the same weekday and hour, and starts in the first minute in which its engine could open it. Weeks
    come from the whole range, not only from nearby: just before a signal the price makes the move that
    gives the signal, so entries from there would earn on knowing the future.

    `maski`: per direction, minutes in which a random entry is allowed (for a version that keeps the
    context). Then a minute is drawn evenly from all allowed ones of the same hour.

    `zegar`: the strategy is nothing but an hour. It is compared with the same rule at other hours, held
    for the same time, because at the same hour of another week it would be compared with itself.

    `na_czas`: the position ends when the context of the strategy does. A random trade is then held for as
    long as the real one would be and does not look at the context: otherwise it could only start in the
    same trend, and following that trend would be compared with itself.
    `blok`: see `_inne_tygodnie`.

    `zarzadzanie`, `za_swingiem`: as in the engine, in every mode. Unlike the context they say nothing about
    the moment of entry, so the random trade is managed by its own risk and by the swings of its own week.
    """
    d = tasma.dane
    sejf.pilnuj(d.wiedza_do, d.prawdziwe, przepustka, skrot)
    if d.prawdziwe:
        licznik.pilnuj(proba, zasady=skrot, koszty=koszty.slownik(), para=d.para, od=od, do=d.wiedza_do)
    if not len(x):
        return np.empty((0, ile))
    d_bid, d_ask = _odleglosci(tasma, koszty)
    # Close to the end of the data a random trade could not be followed to its exit.
    do = min(do, d.wiedza_do - trzymanie.sekundy - 86400)
    # Moved to another hour, a trade keeps its FX day, which may be another day of the calendar.
    dni = () if zegar and maski is None else dni
    wolno = tasma.dozwolone([] if zegar else godziny, dni) & (d.t >= od) & (d.t < do)
    godz = np.zeros(len(d), np.int64) if zegar else tasma.minuta // 60
    maks = np.full(len(x), trzymanie.sekundy)
    if zegar:
        ostatnia, maks = _ostatnia_minuta(wyjscia), _planowany_czas(x, wyjscia, trzymanie.sekundy)
        wyjscia = Wyjscia.brak()
        if maski is not None:
            w_dobie = (tasma.minuta - 17 * 60) % 1440
            wolno &= (w_dobie >= DOBA_OD) & (w_dobie < ostatnia)
    elif na_czas:
        maks, wyjscia = _planowany_czas(x, wyjscia, trzymanie.sekundy), Wyjscia.brak()
    we = np.searchsorted(d.t, x.wejscie_t)
    minuty = np.empty((len(x), ile), np.int64)
    lok = lokalny(d.t)
    if maski is None:
        cel = _inne_tygodnie(x.wejscie_t, od, do, ile, ziarno, blok)
        if zegar:
            cel = _inna_godzina(cel, ostatnia, ziarno)
    else:
        los = np.random.default_rng(ziarno).random((len(x), ile))
    for kier in (1, -1):
        moje = np.flatnonzero(x.kier == kier)
        if not len(moje):
            continue
        m = wolno & _wolno_wejsc(d, wyjscia, d_bid, d_ask, kier)
        if maski is None:
            # The first one after, never the nearest: the last minute before a condition ends is known
            # only from the future.
            minuty[moje] = _pierwsza_od(cel[moje], lok, godz, m, 1 if zegar else 24)
            continue
        m &= maski[kier]
        for g in np.unique(godz[we[moje]]):
            c, w = np.flatnonzero(m & (godz == g)), moje[godz[we[moje]] == g]
            minuty[w] = c[(los[w] * len(c)).astype(np.int64)] if len(c) else len(d)
    # No such minute at all: the trade itself stands in, which can only make the comparison harder.
    minuty = np.where(minuty < len(d), minuty, we[:, None])
    return _policz(
        minuty, x.kier.astype(np.int64), x.kier * (x.wejscie - x.sl), x.kier * (x.tp1 - x.wejscie),
        x.kier * (x.tp2 - x.wejscie), udzial1, np.zeros(len(x), np.int64) if na_zero is None else na_zero, limit, maks,
        d.t, d.o, d.h, d.l, d_bid, d_ask, tasma.doba, piatki(tasma, trzymanie),
        tasma.luka, koszty.poslizg * d.pip, koszty.swap * d.pip, wyjscia.znane, wyjscia.long, wyjscia.short,
        wyjscia.sl_long, wyjscia.sl_short, *tasma.bloki, _parametry(zarzadzanie, za_swingiem, d.pip),
    )  # fmt: skip
