"""Trend following: direction from moving averages and their crossing."""

from __future__ import annotations

import numpy as np

from ..silnik.stale import DYSTANS, NIGDY
from ..silnik.zlecenia import Wyjscia
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import atr, odcinki, sma

NURT = "Podążanie za trendem"
SREDNIE = (
    Parametr("szybka", "Szybka średnia", 50, 2, 400, jednostka="świec"),
    Parametr("wolna", "Wolna średnia", 200, 3, 800, jednostka="świec"),
)


def _kolejnosc(p: dict) -> None:
    if p["szybka"] >= p["wolna"]:
        raise ValueError("Szybka średnia musi mieć mniej świec niż wolna.")


def _srednie(s: Swiece, p: dict) -> tuple[np.ndarray, np.ndarray]:
    return sma(s.c, p["szybka"]), sma(s.c, p["wolna"])


def kierunek(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    a, b = _srednie(s, p)
    gora, dol = odcinki((a > b) & (s.c > a), s.znane), odcinki((a < b) & (s.c < a), s.znane)
    w = np.r_[gora, dol]
    i = w[:, 0]
    return zdarzenia(
        w[:, 1],
        np.r_[np.ones(len(gora)), -np.ones(len(dol))],
        niewazne=w[:, 2],
        punkty={"trend": (s.t[i], s.c[i])},
    )


def _przeciecia(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """+1/-1 at the candle whose close puts the fast average on the other side of the slow one."""
    znak = np.sign(a - b)
    znak[np.isnan(znak)] = 0
    # An exact tie keeps the previous side.
    i = np.where(znak != 0, np.arange(len(znak)), 0)
    strona = znak[np.maximum.accumulate(i)] if len(znak) else znak
    poprzednia = np.r_[0, strona[:-1]] if len(strona) else strona
    return np.where((strona != poprzednia) & (poprzednia != 0), strona, 0).astype(np.int64)


def przeciecie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    a, b = _srednie(s, p)
    x = _przeciecia(a, b)
    i = np.flatnonzero(x)
    return zdarzenia(
        s.znane[i], x[i],
        strefa_od=s.l[i], strefa_do=s.h[i],
        niewazne=np.r_[s.znane[i[1:]], NIGDY] if len(i) else i,  # the next crossing is the opposite one
        sl_typ=DYSTANS, sl=p["sl_atr"] * atr(s.h, s.l, s.c, 14)[i],
        punkty={"przecięcie": (s.t[i], s.c[i])},
    )  # fmt: skip


def przeciecie_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    a, b = _srednie(s, p)
    return Wyjscia.stany(s.znane, a < b, a > b)


zarejestruj(Klocek(
    "trend", NURT, "Kierunek trendu ze średnich", ("kontekst",), SREDNIE, kierunek,
    lambda p: f"trend ze średnich SMA {p['szybka']} i {p['wolna']} (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie)",
    sprawdz=_kolejnosc,
))  # fmt: skip
zarejestruj(Klocek(
    "przeciecie", NURT, "Przecięcie średnich", ("sygnal", "potwierdzenie"),
    (*SREDNIE, Parametr("sl_atr", "SL: ile razy ATR(14) od wejścia", 2.0, 0.5, 10, 0.5)), przeciecie,
    lambda p: f"SMA {p['szybka']} przecina SMA {p['wolna']} w stronę transakcji", przeciecie_wyjscia,
    sprawdz=_kolejnosc, opis_sl="{sl_atr:g} × ATR(14) od wejścia", opis_tp="brak, wychodzę przy przeciwnym przecięciu średnich",
))  # fmt: skip
