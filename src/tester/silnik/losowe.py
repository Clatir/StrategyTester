"""Random entries with everything else kept: pair, direction, hour, SL, TP, way of closing, costs."""

from __future__ import annotations

import numpy as np
from numba import njit

from .. import czas, licznik, sejf
from ..czas import lokalny
from ..swiece import DaneM1
from .koszty import Koszty
from .realizacja import EPS, MAKS_CZAS, Transakcje, _prowadz
from .tasma import Tasma
from .zlecenia import Wyjscia


def _wolno_wejsc(d: DaneM1, wy: Wyjscia, d_bid: np.ndarray, d_ask: np.ndarray, kier: int) -> np.ndarray:
    """Minutes in which the engine would not reject an entry because of the way of closing.

    It rejects those with the exit condition already met or the trailing stop on the losing side.
    """
    if not len(wy.znane):
        return np.ones(len(d), bool)
    j = np.searchsorted(wy.znane, d.t, side="right") - 1
    stan, sl = (wy.long, wy.sl_long) if kier > 0 else (wy.short, wy.sl_short)
    stop = np.where(j >= 0, sl[j], np.nan)
    za_stopem = kier * (d.o + (-d_bid if kier > 0 else d_ask) - stop) <= EPS
    return ~(za_stopem | (stan[j] & (j >= 0)))


@njit(cache=True)
def _policz(
    minuty, k, sl, tp1, tp2, udzial, limit, maks,
    t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, w_znane, w_long, w_short, w_sl_l, w_sl_s,
):  # fmt: skip
    """`minuty`: entry minute, trades x repeats. Returns results in R; NaN when data ended first."""
    r = np.full(minuty.shape, np.nan)
    for a in range(minuty.shape[0]):
        for b in range(minuty.shape[1]):
            i = minuty[a, b]
            # The original paid no slippage when it was filled by a waiting order.
            cena = o[i] + (d_ask[i] if k[a] > 0 else -d_bid[i]) + (0.0 if limit[a] else k[a] * posl)
            w = _prowadz(
                i, t, o, h, l, d_bid, d_ask, doba, piatek, luka, posl, swap, len(t),
                k[a], cena, cena - k[a] * sl[a], cena + k[a] * tp1[a], cena + k[a] * tp2[a], udzial[a], limit[a],
                False, maks[a], w_znane, w_long if k[a] > 0 else w_short, w_sl_l if k[a] > 0 else w_sl_s,
            )  # fmt: skip
            if w[0] >= 0:
                r[a, b] = (w[4] - w[7]) / sl[a]
    return r


def _inne_tygodnie(t: np.ndarray, od: int, do: int, ile: int, ziarno: int) -> np.ndarray:
    """New York time of each trade moved to a random week, trades x `ile`.

    The weeks do not depend on the pair, so trades opened together on several pairs stay together. Moved
    one by one they would lose what the pairs have in common, and random strategies would spread too
    little: a strategy that opens one idea on three pairs would look better than 95% of them too often.
    """
    pocz, lok = int(lokalny(np.array([od]))[0]), lokalny(t)
    tygodni = max(1, (do - od) // czas.TYDZIEN)
    skad = (lok - pocz) // czas.TYDZIEN
    dokad = np.random.default_rng(ziarno).integers(0, tygodni, (tygodni + 2, ile))
    return (lok - skad * czas.TYDZIEN)[:, None] + dokad[skad] * czas.TYDZIEN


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
    ostatnia = DOBA_DO - najdluzej // 60
    return ostatnia if najdluzej and ostatnia > DOBA_OD else DOBA_DO


def _inna_godzina(cel: np.ndarray, ostatnia: int, ziarno: int) -> np.ndarray:
    """The same days, but every random strategy has its own hour, common to all its trades and pairs."""
    minuta = np.random.default_rng([ziarno, 1]).integers(DOBA_OD, ostatnia, cel.shape[1])
    doba = (cel + czas.PRZESUNIECIE_DOBY) // czas.DOBA
    return doba * czas.DOBA - czas.PRZESUNIECIE_DOBY + minuta * 60


def _planowany_czas(x: Transakcje, wy: Wyjscia) -> np.ndarray:
    """Seconds from each entry to the hour at which its strategy closes the position anyway."""
    w = np.full(len(x), MAKS_CZAS)
    for k, stan in ((1, wy.long), (-1, wy.short)):
        chwile = wy.znane[stan]
        m = np.flatnonzero(x.kier == k)
        j = np.searchsorted(chwile, x.wejscie_t[m], side="right")
        jest = j < len(chwile)
        w[m[jest]] = np.minimum(MAKS_CZAS, chwile[j[jest]] - x.wejscie_t[m[jest]])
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
    """
    d = tasma.dane
    sejf.pilnuj(d.wiedza_do, d.prawdziwe, przepustka, skrot)
    if d.prawdziwe:
        licznik.pilnuj(proba, zasady=skrot, koszty=koszty.slownik(), para=d.para, od=od, do=d.wiedza_do)
    if not len(x):
        return np.empty((0, ile))
    spread = np.where(tasma.rollover, koszty.mnoznik_1700, 1.0) * koszty.spread[d.para] * d.pip
    d_bid, d_ask = (np.zeros(len(d)), spread) if koszty.wykres == "bid" else (spread / 2, spread / 2)
    # Close to the end of the data a random trade could not be followed to its exit.
    do = min(do, d.wiedza_do - MAKS_CZAS - 86400)
    wolno = tasma.dozwolone([] if zegar else godziny) & (d.t >= od) & (d.t < do)
    godz = np.zeros(len(d), np.int64) if zegar else tasma.minuta // 60
    maks = np.full(len(x), MAKS_CZAS)
    if zegar:
        ostatnia, maks = _ostatnia_minuta(wyjscia), _planowany_czas(x, wyjscia)
        wyjscia = Wyjscia.brak()
        if maski is not None:
            w_dobie = (tasma.minuta - 17 * 60) % 1440
            wolno &= (w_dobie >= DOBA_OD) & (w_dobie < ostatnia)
    we = np.searchsorted(d.t, x.wejscie_t)
    minuty = np.empty((len(x), ile), np.int64)
    lok = lokalny(d.t)
    if maski is None:
        cel = _inne_tygodnie(x.wejscie_t, od, do, ile, ziarno)
        if zegar:
            cel = _inna_godzina(cel, ostatnia, ziarno)
    else:
        los = np.random.default_rng(ziarno).random((len(x), ile))
    for kier in (1, -1):
        m = wolno & _wolno_wejsc(d, wyjscia, d_bid, d_ask, kier)
        if maski is not None:
            m &= maski[kier]
        for g in np.unique(godz[we[x.kier == kier]]):
            c = np.flatnonzero(m & (godz == g))
            w = np.flatnonzero((x.kier == kier) & (godz[we] == g))
            if not len(c):
                # No such minute at all: the trade itself stands in, which can only make the comparison harder.
                minuty[w] = we[w, None]
            elif maski is None:
                # The first one after, never the nearest: the last minute before a condition ends is known
                # only from the future.
                minuty[w] = c[np.searchsorted(lok[c], cel[w]) % len(c)]
            else:
                minuty[w] = c[(los[w] * len(c)).astype(np.int64)]
    return _policz(
        minuty, x.kier.astype(np.int64), x.kier * (x.wejscie - x.sl), x.kier * (x.tp1 - x.wejscie),
        x.kier * (x.tp2 - x.wejscie), udzial1, limit, maks, d.t, d.o, d.h, d.l, d_bid, d_ask, tasma.doba, tasma.piatek,
        tasma.luka, koszty.poslizg * d.pip, koszty.swap * d.pip, wyjscia.znane, wyjscia.long, wyjscia.short,
        wyjscia.sl_long, wyjscia.sl_short,
    )  # fmt: skip
