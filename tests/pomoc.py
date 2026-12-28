"""Synthetic M1 for engine tests. Prices are made up on purpose."""

from dataclasses import replace

import numpy as np

from tester import czas
from tester.dane.makro import KONTRAKTY, WALUTY, znane_cot, znane_stopy
from tester.dane.zrodlo import SwieceSurowe
from tester.klocki.pary import KOSZYK
from tester.makro import Makro, Szereg
from tester.swiece import DaneM1, oczysc, zloz


def m1_z_cen(od: int, ceny: list[tuple[float, float, float, float]], para="EURUSD", minuty=None) -> DaneM1:
    """Consecutive minutes from `od`, or at the given minute offsets."""
    o, h, l, c = (np.array(x, float) for x in zip(*ceny, strict=True))
    k = np.arange(len(o)) if minuty is None else np.array(minuty)
    t = od + 60 * k
    return oczysc(para, SwieceSurowe(t, o, h, l, c), int(t[-1]) + 60, prawdziwe=False)


def z_sasiadami(m1: DaneM1, dla) -> DaneM1:
    """`m1` with the other pairs of the basket next to it; `dla(pair, number)` makes their candles."""
    return replace(m1, obok=tuple(dla(p, i) for i, p in enumerate(KOSZYK) if p != m1.para))


def z_makro(m1: DaneM1, ziarno: int = 0) -> DaneM1:
    """`m1` with made-up yields and COT reports, three years of them before the first candle."""
    g = np.random.default_rng(ziarno)
    pierwszy, koniec = (np.datetime64(int(x), "s").astype("datetime64[D]") for x in (m1.t[0], m1.wiedza_do))
    dni = np.arange(pierwszy - np.timedelta64(1200, "D"), koniec)
    dni = dni[np.is_busday(dni)]
    wtorki = dni[(dni.astype(np.int64) + 3) % 7 == 1]

    def szereg(d, znane, x):
        return Szereg(d.astype(np.int64) * czas.DOBA, znane(d), x)

    stopy = {
        w: szereg(dni, znane_stopy, np.round(1 + np.cumsum(g.normal(0, 0.05, len(dni))), 2)) for w in WALUTY
    }
    cot = {w: szereg(wtorki, znane_cot, g.uniform(-0.5, 0.5, len(wtorki))) for w in KONTRAKTY}
    return replace(m1, makro=Makro(stopy, cot))


def zdarzenia(k, s, m1: DaneM1, p: dict):
    """Events of any block, also of those that need other pairs."""
    return k.zdarzenia(s, m1, p, *(({x.para: zloz(x, s.interwal) for x in m1.obok},) if k.obok else ()))


def plasko(cena: float, ile: int) -> list[tuple[float, float, float, float]]:
    return [(cena, cena, cena, cena)] * ile


def bladzenie(
    od: int, dni: float, ziarno: int, para="EURUSD", krok=0.00012, start=1.2, w_minucie=8
) -> DaneM1:
    """Random walk without edge; high and low come from smaller steps inside each minute."""
    n = int(dni * 1440)
    g = np.random.default_rng(ziarno)
    x = start * np.exp(np.cumsum(g.normal(0, krok / np.sqrt(w_minucie), n * w_minucie)))
    x = np.r_[start, x]
    k = np.arange(n)[:, None] * w_minucie + np.arange(w_minucie + 1)
    w = x[k]
    t = od + 60 * np.arange(n)
    s = SwieceSurowe(t, w[:, 0], w.max(1), w.min(1), w[:, -1])
    return oczysc(para, s, int(t[-1]) + 60, prawdziwe=False)


def sciezka(od: int, punkty: list[tuple[float, float]], para="EURUSD") -> DaneM1:
    """Straight lines between (hour, price) points, minute by minute. Hours of open market only."""
    g, c = (np.array(x, float) for x in zip(*punkty, strict=True))
    m = np.arange(round(g[-1] * 60) + 1)
    x = np.interp(m, g * 60, c)
    o, z = x[:-1], x[1:]
    t = np.array([godzina(od, i / 60) for i in m[:-1]])
    return oczysc(
        para, SwieceSurowe(t, o, np.maximum(o, z), np.minimum(o, z), z), int(t[-1]) + 60, prawdziwe=False
    )


def godzina(od: int, g: float) -> int:
    """Start of the minute that comes after `g` hours of open market."""
    start = czas.minuty_rynku(np.array([od]))[0] + round(g * 60)
    tydzien, reszta = divmod(int(start), 5 * 1440)
    lokalny = tydzien * czas.TYDZIEN + reszta * 60 - czas.PRZESUNIECIE_DOBY - 3 * czas.DOBA
    return int(czas.z_lokalnego(np.array([lokalny]))[0])


def ze_swiec(
    od: int, swiece: list[tuple[float, float, float, float]], minuty: int = 60, para="EURUSD"
) -> DaneM1:
    """M1 that add up to the given candles: open, then low or high first, then close."""
    ceny = []
    for o, h, l, c in swiece:
        dol = (o, o, l, l)
        gora = (l, h, l, h)
        ceny += [(o, o, o, o), dol, gora, (h, h, c, c), *plasko(c, minuty - 4)]
    return m1_z_cen(od, ceny, para)
