"""Made-up M1 prices for calibration, tests and the trial mode of the program. Never a study result."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import czas
from .dane.makro import znane_cot, znane_stopy
from .dane.zrodlo import SwieceSurowe
from .makro import Makro, Szereg
from .swiece import DaneM1, oczysc, zloz

CENY = {"EURUSD": 1.2, "AUDUSD": 0.8, "EURAUD": 1.5, "EURGBP": 0.85, "USDCHF": 0.95}
WALUTY = ("EUR", "USD", "AUD", "GBP", "CHF")
ZMIENNOSC = 0.0065  # typical daily range of returns, close to real pairs
# Daily drift of the added trends in units of daily volatility. With 0.35 the same calibration found the edge
# in about 60% of sets: a study of this length cannot see less than that reliably.
TREND = 0.5
DNI_TRENDU = 15


@lru_cache(1)
def _czas(od: int, do: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Minutes of open market, number of the day, and how lively each hour is."""
    t = np.arange(od, do, 60)
    t = t[czas.rynek_otwarty(t)]
    doba = czas.numer_doby_fx(t)
    godzina = czas.minuta_doby(t) / 60
    # London and New York are busier than the night.
    pora = 0.6 + 0.9 * np.exp(-(((godzina - 9) / 4.5) ** 2))
    return t, doba - doba[0], pora / np.sqrt((pora**2).mean())


@lru_cache(5)  # strategies that compare pairs ask for the same five again and again
def swiece(ziarno: int, przewaga: bool, od: int, do: int, para: str) -> DaneM1:
    """M1 without edge: fat tails, quiet and wild weeks, but every step up is as likely as down."""
    g = np.random.default_rng([ziarno, list(CENY).index(para), int(przewaga)])
    t, doba, pora = _czas(od, do)
    dni = int(doba[-1]) + 1
    # Volatility drifts slowly, like in real markets: it says how much, never which way. It is the same
    # for all pairs, and so are the moves of each currency: EURUSD and AUDUSD both fall when the dollar
    # gains. Independent pairs would hide every mistake that comes from their dependence.
    rynek = np.random.default_rng([ziarno, 100, int(przewaga)])
    wstrzas = rynek.normal(0, 0.12, dni)
    log_zm = np.empty(dni)
    log_zm[0] = 0.0
    for i in range(1, dni):
        log_zm[i] = 0.97 * log_zm[i - 1] + wstrzas[i]
    zm = ZMIENNOSC * np.exp(log_zm - 0.125) / np.sqrt(1440)
    # Fat tails: every minute has its own volatility, which makes returns Student's t with 4 degrees.
    s = zm[doba] * pora * np.sqrt(2 / rynek.chisquare(4, len(t)))
    s = np.minimum(s, 0.005)
    baza, kwotowana = (
        np.random.default_rng([ziarno, 200 + WALUTY.index(w), int(przewaga)]).standard_normal(len(t))
        for w in (para[:3], para[3:])
    )
    ruch = (baza - kwotowana) / np.sqrt(2)
    dx = s * ruch - s**2 / 2  # the price itself, not its logarithm, has no drift
    if przewaga:
        kierunek = np.repeat(g.choice([-1.0, 1.0], dni // DNI_TRENDU + 1), DNI_TRENDU)[:dni]
        dx += (TREND * zm * np.sqrt(1440) * kierunek / 1440)[doba]
    x = np.r_[0.0, np.cumsum(dx)]
    o, c = x[:-1], x[1:]
    # Highs and lows of a continuous path between both ends. A path made of jumps would fill every SL
    # slightly better than the price really was and show an edge that does not exist.
    h, l = (
        (o + c + z * np.sqrt((c - o) ** 2 - 2 * s**2 * np.log(g.random(len(t)) + 1e-300))) / 2
        for z in (1, -1)
    )
    s_m1 = SwieceSurowe(t, *(CENY[para] * np.exp(v) for v in (o, h, l, c)))
    return oczysc(para, s_m1, do, prawdziwe=False)


STOPA = 0.045  # typical daily change of a two-year yield, in percentage points
WSPOLNE = 0.4  # how closely yields follow the currency on the same day, as they do in real life
RAPORTY_WCZESNIEJ = np.timedelta64(
    1200, "D"
)  # days before the first candle, so that three years of reports are known at once


@lru_cache(1)
def makro(ziarno: int, przewaga: bool, od: int, do: int) -> Makro:
    """Yields that move together with currencies and large traders who follow past prices, as in real life.

    Neither says anything about the next move: both are made from prices that are already there.
    """
    g = np.random.default_rng([ziarno, 300, int(przewaga)])
    pierwszy, koniec = (np.datetime64(x, "s").astype("datetime64[D]") for x in (od, do))
    wszystkie = np.arange(pierwszy - RAPORTY_WCZESNIEJ, koniec)
    dni = wszystkie[np.is_busday(wszystkie)]
    zamkniecia = (dni.astype(np.int64) + 1) * czas.DOBA
    log = {}
    for para, znak in (("EURUSD", 1), ("AUDUSD", 1), ("USDCHF", -1), ("EURGBP", -1)):
        s = zloz(swiece(ziarno, przewaga, od, do, para), "D")
        i = np.searchsorted(s.znane, zamkniecia, side="right") - 1
        log[para] = znak * np.where(i >= 0, np.log(s.c)[np.maximum(i, 0)], np.log(s.c[0]))
    poziom = {
        "USD": np.zeros(len(dni)), "EUR": log["EURUSD"], "AUD": log["AUDUSD"], "CHF": log["USDCHF"], "GBP": log["EURUSD"] + log["EURGBP"],
    }  # fmt: skip
    stopy, cot = {}, {}
    for w, x in poziom.items():
        ruch = np.diff(x, prepend=x[0]) / ZMIENNOSC
        szum = g.standard_normal(len(dni))
        stopa = g.uniform(0, 3) + np.cumsum(STOPA * (WSPOLNE * ruch + np.sqrt(1 - WSPOLNE**2) * szum))
        stopy[w] = Szereg(dni.astype(np.int64) * czas.DOBA, znane_stopy(dni), np.round(stopa, 3))
        if w == "USD":
            continue
        wtorki = np.flatnonzero((dni.astype(np.int64) + 3) % 7 == 1)
        pozycja = np.empty(len(wtorki))
        dawny = 0.0
        for j, d in enumerate(wtorki.tolist()):
            miesiac = (x[d] - x[max(0, d - 20)]) / (ZMIENNOSC * np.sqrt(20))
            dawny = 0.93 * dawny + 0.03 * miesiac + 0.05 * g.standard_normal()
            pozycja[j] = np.tanh(dawny)
        kiedy = dni[wtorki]
        cot[w] = Szereg(kiedy.astype(np.int64) * czas.DOBA, znane_cot(kiedy), pozycja)
    return Makro(stopy, cot).do(do)


@dataclass(frozen=True)
class Syntetyczne:
    """Source of candles; can be sent to another process."""

    ziarno: int
    przewaga: bool
    od: int
    do: int

    def __call__(self, para: str) -> DaneM1:
        return swiece(self.ziarno, self.przewaga, self.od, self.do, para)

    def makro(self) -> Makro:
        return makro(self.ziarno, self.przewaga, self.od, self.do)
