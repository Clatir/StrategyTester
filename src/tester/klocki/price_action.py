"""Price action: support and resistance, pin bar, engulfing."""

from __future__ import annotations

from typing import Any

import numpy as np
from numba import njit

from ..silnik.stale import CENA, NIGDY, R
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import BUFOR, EPS, atr, odmien, pierwsze_zamkniecie_za, swingi, wczesniejsze

NURT = "Price action"
STREFA = 0.25  # half of the zone around a level, in ATR(14)
ODEJSCIE = 1.0  # between two bounces price has to leave the level by this many ATR(14)
OKNO = 250


@njit(cache=True)
def _poziomy(h, l, c, a, sw, p, strefa, odejscie, okno, ile_odbic):
    """Levels at the confirmation of each swing that completes the required number of bounces.

    Rows: confirming candle, first bounce, this bounce, direction; and: level, half of the zone.
    """
    w, f = np.empty((len(sw), 4), np.int64), np.empty((len(sw), 2))
    ile = 0
    for s in range(len(sw)):
        i, typ = sw[s]
        znany = i + p
        if np.isnan(a[znany]):
            continue
        pol, k = strefa * a[znany], -typ  # a swing low is support, so it speaks for a long
        cena = l[i] if k > 0 else h[i]
        suma, n, ostatni, pierwszy = cena, 1, i, i
        for q in range(s - 1, -1, -1):
            j = sw[q, 0]
            if j < i - okno:
                break
            if sw[q, 1] != typ:
                continue
            x = l[j] if k > 0 else h[j]
            if abs(x - cena) > pol:
                continue
            dalej = -np.inf
            for m in range(j + 1, ostatni):
                dalej = max(dalej, k * ((h[m] if k > 0 else l[m]) - cena))
            if dalej < odejscie * a[znany]:
                continue
            # A close beyond the zone ends a level, so bounces from before it belong to an older one.
            krawedz = (suma + x) / (n + 1) - k * pol
            zlamany = False
            for m in range(j + 1, znany + 1):
                zlamany = zlamany or k * (c[m] - krawedz) < -EPS
            if zlamany:
                continue
            suma, n, ostatni, pierwszy = suma + x, n + 1, j, j
        if n < ile_odbic:
            continue
        poziom = suma / n
        w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3] = znany, pierwszy, i, k
        f[ile, 0], f[ile, 1] = poziom, pol
        ile += 1
    return w[:ile], f[:ile]


def _znajdz(s: Swiece, p: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    a = atr(s.h, s.l, s.c, 14)
    sw = swingi(s.h, s.l, p["swing"])
    w, f = _poziomy(s.h, s.l, s.c, a, sw, p["swing"] // 2, float(p["strefa"]), ODEJSCIE, OKNO, p["odbicia"])
    return a, w, f


def _strefy(s: Swiece, w: np.ndarray, poziom: np.ndarray, pol: np.ndarray) -> Zdarzenia:
    znany, pierwszy, i, k = w.T
    # A level nobody has tested for as long as we look for bounces is forgotten.
    koniec = np.r_[s.znane, np.full(OKNO, NIGDY)][i + OKNO]
    return zdarzenia(
        s.znane[znany], k,
        strefa_od=poziom - pol, strefa_do=poziom + pol,
        niewazne=np.minimum(koniec, pierwsze_zamkniecie_za(s.c, s.znane, znany + 1, poziom - k * pol, k)),
        punkty={
            "pierwsze odbicie": (s.t[pierwszy], np.where(k > 0, s.l[pierwszy], s.h[pierwszy])),
            "ostatnie odbicie": (s.t[i], np.where(k > 0, s.l[i], s.h[i])),
        },
    )  # fmt: skip


def poziomy(s: Swiece, m1: DaneM1 | None, p: dict) -> Zdarzenia:
    _, w, f = _znajdz(s, p)
    return _strefy(s, w, *f.T)


def losowe_poziomy(s: Swiece, m1: DaneM1, p: dict, los: int) -> Zdarzenia:
    a, w, f = _znajdz(s, p)
    znany, k = w[:, 0], w[:, 3]
    poziom, pol = f.T
    # Counted in ATR, so that a level from a calm year is not too close in a nervous one. The sign stays:
    # price that has already gone a bit behind a level is behind the random one as well.
    odleglosc = k * (s.c[znany] - poziom) / a[znany]
    skad = wczesniejsze(los, s.znane[znany], k)
    # The first levels of each side have nothing to draw from, and later ones would be knowledge of the future.
    jest = skad >= 0
    nowy = poziom + k * (odleglosc - odleglosc[skad]) * a[znany]
    return _strefy(s, w[jest], nowy[jest], pol[jest])


@njit(cache=True)
def _cel(znane, kier, cena, e_znane, e_niewazne, e_kier, e_od, e_do):
    """Nearer edge of the nearest opposite level ahead of price, or NaN."""
    w = np.full(len(znane), np.nan)
    for a in range(len(znane)):
        for e in range(np.searchsorted(e_znane, znane[a], side="right")):
            if e_kier[e] == kier[a] or e_niewazne[e] <= znane[a]:
                continue
            brzeg = e_od[e] if kier[a] > 0 else e_do[e]
            if kier[a] * (brzeg - cena[a]) > 0 and not kier[a] * (brzeg - w[a]) >= 0:
                w[a] = brzeg
    return w


def _ze_swiecy(
    s: Swiece, i: np.ndarray, k: np.ndarray, od: np.ndarray, do: np.ndarray, nazwa: str
) -> Zdarzenia:
    """Common part of candle signals: SL behind the wick, target at the nearest opposite level or 2R."""
    a = atr(s.h, s.l, s.c, 14)[i]
    knot = np.where(k > 0, s.l[i], s.h[i])
    poz = poziomy(s, None, dict(strefa=STREFA, odbicia=2, swing=5))
    cel = _cel(s.znane[i], k, s.c[i], poz.znane, poz.niewazne, poz.kier, poz.strefa_od, poz.strefa_do)
    brak = np.isnan(cel)
    return zdarzenia(
        s.znane[i], k, strefa_od=od, strefa_do=do,
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, i + 1, knot, k),
        sl=knot - k * BUFOR * a, tp_typ=np.where(brak, R, CENA), tp1=np.where(brak, 2.0, cel),
        punkty={nazwa: (s.t[i], knot)},
    )  # fmt: skip


def pin_bar(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    zakres, udzial = s.h - s.l, p["knot"] / 100
    dolny, gorny = np.minimum(s.o, s.c) - s.l, s.h - np.maximum(s.o, s.c)
    prog = udzial * zakres - 1e-9
    k = np.where(zakres > 0, (dolny >= prog).astype(int) - (gorny >= prog).astype(int), 0)
    i = np.flatnonzero(k)
    return _ze_swiecy(s, i, k[i], s.l[i], s.h[i], "pin bar")


def objecie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    if len(s) < 2:
        i = np.empty(0, np.int64)
        return _ze_swiecy(s, i, i, i, i, "objęcie")
    o, c = s.o[1:], s.c[1:]
    po, pc = s.o[:-1], s.c[:-1]
    # FX candles open almost exactly at the previous close, so equality needs a small tolerance.
    tol = np.nan_to_num(0.05 * atr(s.h, s.l, s.c, 14)[1:])
    byk = (pc < po) & (c > o) & (o <= pc + tol) & (o < po) & (c >= po)
    niedz = (pc > po) & (c < o) & (o >= pc - tol) & (o > po) & (c <= po)
    k = byk.astype(int) - niedz.astype(int)
    i = np.flatnonzero(k) + 1
    return _ze_swiecy(
        s, i, k[i - 1], np.minimum(s.l[i], s.l[i - 1]), np.maximum(s.h[i], s.h[i - 1]), "objęcie"
    )  # fmt: skip


zarejestruj(Klocek(
    "poziom", NURT, "Cena na wsparciu lub oporze", ("kontekst",),
    (
        Parametr("odbicia", "Ile odbić tworzy poziom", 2, 2, 6),
        Parametr("strefa", "Strefa wokół poziomu: ±", STREFA, 0.05, 2, 0.05, jednostka="× ATR(14)"),
        SWING,
    ),
    poziomy, lambda p: f"cena jest na wsparciu (co najmniej {p['odbicia']} {odmien(p['odbicia'], 'odbicie', 'odbicia', 'odbić')}, strefa ±{p['strefa']:g} × ATR(14)); dla short na oporze",
    losowy=losowe_poziomy,
))  # fmt: skip
SL_TP: dict[str, Any] = {
    "opis_sl": "za knotem świecy sygnału",
    "opis_tp": "najbliższy przeciwny poziom, a gdy go nie ma, 2 × ryzyko",
}
zarejestruj(Klocek(
    "pin_bar", NURT, "Pin bar", ("sygnal", "potwierdzenie"),
    (Parametr("knot", "Knot co najmniej", 200 / 3, 50, 95, 0.1, jednostka="% świecy"),),
    pin_bar, lambda p: f"pin bar w stronę transakcji (knot co najmniej {p['knot']:.0f}% świecy)", **SL_TP,
))  # fmt: skip
zarejestruj(Klocek(
    "objecie", NURT, "Objęcie", ("sygnal", "potwierdzenie"), (),
    objecie, lambda p: "objęcie w stronę transakcji (korpus obejmuje poprzedni korpus)", **SL_TP,
))  # fmt: skip
