"""Breakouts: Donchian channel and the Asian range. A break is the first M1 candle beyond the level."""

from __future__ import annotations

from typing import Any

import numpy as np
from numba import njit

from .. import czas
from ..silnik.stale import DYSTANS
from ..silnik.zlecenia import Wyjscia
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import EPS, atr

NURT = "Wybicia"
KANAL_WYJSCIA = 10
MIN_MINUT_ZAKRESU = 0.5  # a range built from fewer candles than this part of it is not a range


def _kanal(x: np.ndarray, n: int, najwyzej: bool) -> np.ndarray:
    """Highest (lowest) of the last n candles, including the current one."""
    w = np.full(len(x), np.nan)
    if len(x) >= n:
        okna = np.lib.stride_tricks.sliding_window_view(x, n)
        w[n - 1 :] = okna.max(axis=1) if najwyzej else okna.min(axis=1)
    return w


@njit(cache=True)
def _przebicia(t, h, l, znane, gora, dol, sh, sl):
    """First minute beyond the channel after each closed candle, if that candle stayed inside its own.

    Rows: M1 index, last closed candle, direction. The candle that is still open counts too.
    """
    w = np.empty((2 * len(znane), 3), np.int64)
    ile = 0
    for q in range(1, len(znane)):
        if np.isnan(gora[q - 1]):
            continue
        a = np.searchsorted(t, znane[q])
        b = np.searchsorted(t, znane[q + 1]) if q + 1 < len(znane) else len(t)
        nowy_gora, nowy_dol = sh[q] <= gora[q - 1] + EPS, sl[q] >= dol[q - 1] - EPS
        for i in range(a, b):
            if nowy_gora and h[i] > gora[q] + EPS:
                w[ile, 0], w[ile, 1], w[ile, 2] = i, q, 1
                ile, nowy_gora = ile + 1, False
            if nowy_dol and l[i] < dol[q] - EPS:
                w[ile, 0], w[ile, 1], w[ile, 2] = i, q, -1
                ile, nowy_dol = ile + 1, False
            if not (nowy_gora or nowy_dol):
                break
    return w[:ile]


def donchian(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    gora, dol = _kanal(s.h, p["kanal"], True), _kanal(s.l, p["kanal"], False)
    w = _przebicia(m1.t, m1.h, m1.l, s.znane, gora, dol, s.h, s.l)
    i, q, k = w.T
    poziom = np.where(k > 0, gora[q], dol[q])
    return zdarzenia(
        m1.t[i] + 60, k, strefa_od=poziom, strefa_do=poziom,
        sl_typ=DYSTANS, sl=p["sl_atr"] * atr(s.h, s.l, s.c, 20)[q],
        punkty={"przebicie kanału": (m1.t[i], poziom)},
    )  # fmt: skip


@njit(cache=True)
def _z_zakresu(minuta, doba, h, l, od, do, min_minut):
    """Range of [od, do) minutes of the FX day, then the first break on each side the same day."""
    w, f = np.empty((2 * (doba[-1] - doba[0] + 1) if len(doba) else 0, 4), np.int64), np.empty(0)
    f = np.empty(len(w))
    ile, d, n, g, x, kiedy_g, kiedy_x, juz = 0, -1, 0, -np.inf, np.inf, -1, -1, 0
    for i in range(len(doba)):
        if doba[i] != d:
            d, n, g, x, juz = doba[i], 0, -np.inf, np.inf, 0
        m = minuta[i]
        if od <= m < do:
            n += 1
            if h[i] > g:
                g, kiedy_g = h[i], i
            if l[i] < x:
                x, kiedy_x = l[i], i
        elif m >= do and n >= min_minut:
            if not juz & 1 and h[i] > g + EPS:
                w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3], f[ile] = i, 1, kiedy_g, kiedy_x, g
                ile, juz = ile + 1, juz | 1
            if not juz & 2 and l[i] < x - EPS:
                w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3], f[ile] = i, -1, kiedy_g, kiedy_x, x
                ile, juz = ile + 1, juz | 2
    return w[:ile], f[:ile]


def _od_17(godzina: int) -> int:
    return (godzina - 17) % 24 * 60


def zakres(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    od, do = _od_17(p["od"]), _od_17(p["do"])
    minuta = (czas.minuta_doby(m1.t) - 17 * 60) % 1440
    w, poziom = _z_zakresu(
        minuta, czas.numer_doby_fx(m1.t), m1.h, m1.l, od, do, MIN_MINUT_ZAKRESU * (do - od)
    )
    i, k, ig, ix = w.T
    # ATR from the last candle closed before the break.
    a = np.r_[np.nan, atr(s.h, s.l, s.c, 20)][np.searchsorted(s.znane, m1.t[i], side="right")]
    z = zdarzenia(
        m1.t[i] + 60, k, strefa_od=poziom, strefa_do=poziom, sl_typ=DYSTANS, sl=p["sl_atr"] * a,
        punkty={"szczyt zakresu": (m1.t[ig], m1.h[ig]), "dołek zakresu": (m1.t[ix], m1.l[ix]), "przebicie": (m1.t[i], poziom)},
    )  # fmt: skip
    return z.wybierz(~np.isnan(z.sl))


def _godziny(p: dict) -> None:
    if _od_17(p["od"]) >= _od_17(p["do"]):
        raise ValueError("Zakres musi zmieścić się w jednej dobie FX, od 17:00 do 17:00 NY.")


def wyjscia(s: Swiece, p: dict) -> Wyjscia:
    n = p.get("kanal_wyjscia", KANAL_WYJSCIA)
    return Wyjscia.kroczacy(s.znane, _kanal(s.l, n, False), _kanal(s.h, n, True))


SL = Parametr("sl_atr", "SL: ile razy ATR(20) od wejścia", 2.0, 0.5, 10, 0.5)
OPIS: dict[str, Any] = {
    "opis_sl": "{sl_atr:g} × ATR(20) od wejścia",
    "opis_tp": "brak, wychodzę po przebiciu kanału z 10 świec w drugą stronę",
}
zarejestruj(Klocek(
    "donchian", NURT, "Wybicie z kanału Donchiana", ("sygnal", "potwierdzenie"),
    (
        Parametr("kanal", "Długość kanału", 20, 5, 500, jednostka="świec"), SL,
        Parametr("kanal_wyjscia", "Kanał, po którego przebiciu wychodzę", KANAL_WYJSCIA, 2, 500, jednostka="świec", dodany=True,
                 podpowiedz="Większa wartość dłużej trzyma pozycję i oddaje więcej zysku na końcu ruchu."),
    ),
    donchian, lambda p: f"cena przebija kanał z {p['kanal']} świec w stronę transakcji", wyjscia,
    opis_sl=OPIS["opis_sl"], opis_tp="brak, wychodzę po przebiciu kanału z {kanal_wyjscia} świec w drugą stronę",
))  # fmt: skip
zarejestruj(Klocek(
    "zakres", NURT, "Wybicie z zakresu Asia", ("sygnal", "potwierdzenie"),
    (Parametr("od", "Zakres od godziny (NY)", 20, 0, 23), Parametr("do", "Zakres do godziny (NY)", 0, 0, 23), SL), zakres,
    lambda p: f"cena przebija zakres z godzin {p['od']:02d}:00–{p['do']:02d}:00 NY w stronę transakcji", wyjscia,
    sprawdz=_godziny, **OPIS,
))  # fmt: skip
