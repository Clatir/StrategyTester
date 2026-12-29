"""Liquidity and structure: sweeps, fair value gaps, breaks of structure, order blocks.

Popular libraries write such an event at the candle it is about and later delete the ones that failed.
Here an event stands at the moment it became known and nothing that comes later can move or remove it.
Prices are bid, so between 16:45 and 18:00 New York a wider spread looks like a drop. Highs and lows
from these minutes make no level, no sweep and no touch.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from numba import njit

from .. import czas
from ..silnik.stale import BLOK, CENA, NIGDY, R
from ..swiece import INTERWALY, DaneM1, Swiece, po_minutach, po_swiecach, zloz
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import BUFOR, EPS, ZA_BLISKO, atr, odcinki, odmien, swingi, wczesniejsze

NURT = "Płynność i struktura (ICT)"
SPREAD_OD, SPREAD_DO = 1425, 60  # 16:45 and 18:00 in minutes after 17:00 New York
PRZERWA = 1800  # a longer pause between two minutes is a gap in trading, not a move
DOBA = 86400  # compiled code may not take constants from modules that are not compiled
SESJE = 4  # the low of the last n days has to be at least this many sessions old
ZAPAS_POWROTU = 5  # pips beyond the level at which a return on price counts
AZJA_OD, AZJA_DO, AZJA_MIN = 180, 420, 120  # 20:00, 00:00 and the fewest minutes that make a range
LONDYN_OD, LONDYN_DO = 540, 720  # 02:00 and 05:00
DNI_TYGODNIA = 3  # the fewest days that make the range of a week
OKNA_SB = (3, 10, 14)  # hours of Silver Bullet, by the clock of New York
NOWE_LUKI = 2  # candles after a break in which its gap can still appear
LUKA_WYSOKOSC = 0.25
WSTECZ_DO_BLOKU = 5
MAKS_BLOK = 1.0  # tallest block, in ATR(14)
CEL_DNI = 28  # targets known longer ago than this are left out
DLUGO, KROTKO = 120, 24  # candles for which a break of structure and the way back to its gap matter
ZE_STREFY = ("luka", "blok", "breaker")  # chart points that lie on the edge of a zone and move with it


@dataclass(frozen=True)
class Czyste:
    """Candles with highs and lows that skip the minutes of a wide spread; NaN when nothing is left."""

    h: np.ndarray
    l: np.ndarray
    h_t: np.ndarray
    l_t: np.ndarray
    a: np.ndarray  # ATR(14) of the ordinary candles

    @property
    def jest(self) -> np.ndarray:
        return ~np.isnan(self.h)

    def skraj(self, k: int) -> tuple[np.ndarray, np.ndarray]:
        """Highs for k = 1, lows for k = -1, with their minutes."""
        return (self.h, self.h_t) if k > 0 else (self.l, self.l_t)

    def wybrany(self, i: np.ndarray, k: np.ndarray) -> np.ndarray:
        """High of candle `i` where k = 1, low where k = -1."""
        return np.where(k > 0, self.h[i], self.l[i])


@njit(cache=True)
def _bez_spreadu(t, h, l, spokojna, od, do):
    wh, wl = np.full(len(od), np.nan), np.full(len(od), np.nan)
    ht, lt = np.zeros(len(od), np.int64), np.zeros(len(od), np.int64)
    for e in range(len(od)):
        for i in range(np.searchsorted(t, od[e]), len(t)):
            if t[i] >= do[e]:
                break
            if not spokojna[i]:
                continue
            if not h[i] < wh[e]:
                wh[e], ht[e] = h[i], t[i]
            if not l[i] > wl[e]:
                wl[e], lt[e] = l[i], t[i]
    return wh, wl, ht, lt


def zegar_m1(m1: DaneM1) -> tuple[np.ndarray, ...]:
    """Minutes after 17:00 New York, the FX day and is the spread usual, for every M1."""
    return po_minutach(m1, "zegar", _czytaj_zegar)


def _czytaj_zegar(m1: DaneM1) -> tuple[np.ndarray, ...]:
    """The clock is read once per hour."""
    godzina = m1.t // czas.GODZINA
    poz = np.flatnonzero(np.diff(godzina, prepend=-1))
    lokalny = czas.lokalny(godzina[poz] * czas.GODZINA) + czas.PRZESUNIECIE_DOBY
    ile = np.diff(np.r_[poz, len(godzina)])
    minuta = np.repeat(lokalny % czas.DOBA // czas.MINUTA, ile) + m1.t % czas.GODZINA // czas.MINUTA
    return minuta, np.repeat(lokalny // czas.DOBA, ile), (minuta >= SPREAD_DO) & (minuta < SPREAD_OD)


def spokojne(m1: DaneM1) -> np.ndarray:
    return zegar_m1(m1)[2]


def czyste(s: Swiece, m1: DaneM1, spokojna: np.ndarray) -> Czyste:
    def skraje(s: Swiece, d: DaneM1) -> tuple[np.ndarray, ...]:
        return _bez_spreadu(d.t, d.h, d.l, spokojna if d is m1 else spokojne(d), s.t, s.znane)

    h, l, h_t, l_t = po_swiecach(s, m1, "bez spreadu", skraje)
    return Czyste(h, l, h_t, l_t, atr(s.h, s.l, s.c, 14))


def bez_spreadu(s: Swiece, m1: DaneM1) -> Czyste:
    return czyste(s, m1, spokojne(m1))


@njit(cache=True)
def _skraje_blokow(h, l, spokojna):
    n = len(h) // BLOK
    wh, wl = np.full(n, -np.inf), np.full(n, np.inf)
    for b in range(n):
        for i in range(b * BLOK, (b + 1) * BLOK):
            if spokojna[i]:
                wh[b], wl[b] = max(wh[b], h[i]), min(wl[b], l[i])
    return wh, wl


def _bloki(m1: DaneM1, spokojna: np.ndarray) -> tuple[np.ndarray, ...]:
    """Highest high and lowest low in the calm minutes of every full BLOK minutes, to skip most of them."""
    if not m1.skrot:
        return _skraje_blokow(m1.h, m1.l, spokojna)
    w = m1.skrot.calosc.wez("bloki bez spreadu", lambda d: _skraje_blokow(d.h, d.l, spokojne(d)))
    return tuple(x[: m1.skrot.minut // BLOK] for x in w)


def cale_swingi(x: Czyste, n: int, k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Swing highs (k = 1) or lows: the first of the `n` candles, the extreme one and the last, which confirms it."""
    i = np.flatnonzero(x.jest)
    w = swingi(x.h[i], x.l[i], n)
    j = w[w[:, 1] == k, 0]
    return i[j - n // 2], i[j], i[j + n // 2]


def _swingi(x: Czyste, n: int, k: int) -> tuple[np.ndarray, np.ndarray]:
    return cale_swingi(x, n, k)[1:]


@njit(cache=True)
def _zamkniecie_za(c, znane, od, do, poziom, kier):
    """First candle from index `od`, closed by `do`, that closes beyond `poziom` against `kier`; or -1."""
    w = np.full(len(od), -1)
    for e in range(len(od)):
        for i in range(od[e], len(c)):
            if znane[i] > do[e]:
                break
            if kier[e] * (c[i] - poziom[e]) < -EPS:
                w[e] = i
                break
    return w


def niewazne_od(s: Swiece, od: np.ndarray, do: np.ndarray, poziom: np.ndarray, k: np.ndarray) -> np.ndarray:
    """The first close beyond `poziom`, at the latest `do`."""
    i = _zamkniecie_za(s.c, s.znane, od, do, poziom, k)
    return np.where(i >= 0, s.znane[i], do) if len(s) else do


def koniec_waznosci(s: Swiece, i: np.ndarray, ile: int) -> np.ndarray:
    """`ile` candles of open market after the close of candle `i`."""
    return czas.dodaj_minuty_rynku(s.znane[i], ile * INTERWALY[s.interwal] // 60)


def z_dosc_dalekim_sl(z: Zdarzenia, cena: np.ndarray, m1: DaneM1, p: dict) -> Zdarzenia:
    """Drops events with a stop closer than `min_sl` pips to the expected entry, and counts them."""
    # Events are sorted when they are made, so `cena` has to come in the same order.
    odleglosc = z.kier * (cena - z.sl)
    blisko = odleglosc < p["min_sl"] * m1.pip - EPS
    z.pominiete[ZA_BLISKO] = int(blisko.sum())
    return z.wybierz(~np.isnan(z.sl) & ~blisko)


# --- sweeps ---


@dataclass(frozen=True)
class _Poziomy:
    """Levels of one side. A break counts in [od, do), a return from `powrot_od` to `powrot_do`."""

    cena: np.ndarray
    kiedy: np.ndarray  # minute in which the level was made
    od: np.ndarray
    do: np.ndarray
    powrot_od: np.ndarray
    powrot_do: np.ndarray
    maks: np.ndarray  # deepest sweep; NaN: the level is not used


@njit(cache=True)
def zakres_sesji(minuta, doba, h, l, od=AZJA_OD, do=AZJA_DO, najmniej=AZJA_MIN):
    """Range between two minutes of every day, when it has at least `najmniej` minutes with data.

    Rows: last minute read in the range, minute of the high, of the low.
    """
    w = np.empty((doba[-1] - doba[0] + 1 if len(doba) else 0, 3), np.int64)
    ile, n, g, d = 0, 0, 0, 0
    for i in range(len(doba)):
        if not od <= minuta[i] < do:
            continue
        nowa = n == 0 or doba[i] != doba[g]
        if nowa:
            n, g, d = 0, i, i
        n += 1
        g, d = i if h[i] >= h[g] else g, i if l[i] <= l[d] else d
        if n >= najmniej:
            ile += n == najmniej
            w[ile - 1] = i, g, d
    return w[:ile]


@njit(cache=True)
def _skrajny_z_dni(x, n, k):
    """Candle with the highest (k = 1) or lowest value of the last n; of equal ones the last. -1: too few.

    A day without a value of its own, NaN, is skipped.
    """
    w = np.full(len(x), -1)
    for i in range(n - 1, len(x)):
        e = -1
        for q in range(i - n + 1, i + 1):
            if not np.isnan(x[q]) and (e < 0 or k * (x[q] - x[e]) >= 0):
                e = q
        w[i] = e
    return w


def _poziomy(m1: DaneM1, minuta: np.ndarray, doba: np.ndarray, p: dict) -> dict[int, _Poziomy]:
    """Levels per direction of the trade: lows for a long, highs for a short."""
    zrodlo, spokojna = p["zrodlo"], spokojne(m1)
    d = zloz(m1, "D")
    atr_d = np.r_[np.nan, atr(d.h, d.l, d.c, 14)]

    def zloz_poziomy(cena, kiedy, od, do, powrot_od=0, powrot_do=None, uzyj=True) -> _Poziomy:
        maks = np.where(uzyj, p["maks_gl"] * atr_d[np.searchsorted(d.znane, od, side="right")], np.nan)
        powrot_do = do if powrot_do is None else powrot_do
        return _Poziomy(
            cena, kiedy, od, do, np.broadcast_to(powrot_od, len(od)), np.broadcast_to(powrot_do, len(od)), maks
        )  # fmt: skip

    w = {}
    if zrodlo in ("asia", "londyn"):
        poczatek, koniec = (AZJA_OD, AZJA_DO) if zrodlo == "asia" else (LONDYN_OD, LONDYN_DO)
        ost, ig, il = zakres_sesji(minuta, doba, m1.h, m1.l, poczatek, koniec, AZJA_MIN).T
        od = m1.t[ost] + (koniec - minuta[ost]) * 60
        do = od + (1440 - koniec) * 60
        return {
            1: zloz_poziomy(m1.l[il], m1.t[il], od, do), -1: zloz_poziomy(m1.h[ig], m1.t[ig], od, do),
        }  # fmt: skip
    if zrodlo == "tydzien":
        x = czyste(d, m1, spokojna)
        i = np.flatnonzero(x.jest)
        tydzien = czas.numer_tygodnia_fx(d.t[i])
        ost, ig, il = zakres_sesji(np.zeros_like(i), tydzien, x.h[i], x.l[i], 0, 1, DNI_TYGODNIA).T
        # Both moments come from the calendar. The last day with data would be another one after a cut.
        niedziela = (tydzien[ost] + 1) * czas.TYDZIEN - 3 * czas.DOBA - czas.PRZESUNIECIE_DOBY
        od, do = czas.z_lokalnego(niedziela), czas.z_lokalnego(niedziela + 5 * czas.DOBA)
        ig, il = i[ig], i[il]
        return {1: zloz_poziomy(x.l[il], x.l_t[il], od, do), -1: zloz_poziomy(x.h[ig], x.h_t[ig], od, do)}
    s = d if zrodlo in ("dzien", "n_dni") else zloz(m1, p["poziom_z"])
    x = czyste(s, m1, spokojna)
    for k in (1, -1):
        cena, kiedy = x.skraj(-k)
        if zrodlo == "swing":
            i, potwierdza = _swingi(x, 5, -k)
            od = s.znane[potwierdza]
            w[k] = zloz_poziomy(cena[i], kiedy[i], od, np.r_[od[1:], NIGDY] if len(od) else od, 0, NIGDY)
            continue
        i, uzyj = np.arange(len(s)), np.ones(len(s), bool)
        od, do = s.znane, koniec_waznosci(s, i, 1)
        if zrodlo == "n_dni":
            i = _skrajny_z_dni(cena, p["dni"], -k)
            uzyj = (i >= 0) & (np.arange(len(s)) + 1 - i >= SESJE)
        if p["wczoraj"] == "80_20":
            # Opened at the far end of its range and closed at the level.
            otwarcie, zamkniecie = k * (s.o - cena), k * (s.c - cena)
            zakres = x.h - x.l
            uzyj = (otwarcie >= 0.8 * zakres - EPS) & (zamkniecie <= 0.2 * zakres + EPS)
        cena, kiedy = cena[i], kiedy[i]
        if p["powrot"] != "nastepny_dzien":
            w[k] = zloz_poziomy(cena, kiedy, od, do, uzyj=uzyj)
            continue
        # The day of the break has to close beyond the level. Its close is read only by the next day.
        nast = np.arange(len(s)) + 1
        c, konczy = np.r_[s.c, np.nan][nast], np.r_[s.znane, 0][nast]
        uzyj = uzyj & (konczy == do) & (k * (c - cena) <= EPS)
        w[k] = zloz_poziomy(cena, kiedy, od, do, do, czas.dodaj_minuty_rynku(do, 1440), uzyj)
    return w


@njit(cache=True)
def _przebicie(t, o, x, spokojna, i, poprzednia, do, poziom, k):
    """First minute from `i` beyond the level. -1: none, or trading resumed when price was already there."""
    while i < len(t) and t[i] < do:
        if spokojna[i]:
            if k * (x[i] - poziom) < -EPS:
                po_przerwie = poprzednia < 0 or t[i] - t[poprzednia] > PRZERWA
                return -1 if po_przerwie and k * (o[i] - poziom) < -EPS else i
            poprzednia = i
        i += 1
    return -1


@njit(cache=True)
def _powrot_swiecy(t, x, spokojna, znane, c, jest, a, do, poziom, maks, min_gl, k, swiec):
    """The first candle that closes back within `swiec` candles from the break.

    Returns: 1 a sweep, 0 too shallow to count, -1 no return; the candle; the next minute; the extreme.
    """
    e, i = a, a
    q0 = np.searchsorted(znane, t[a], side="right")
    for q in range(q0, min(q0 + swiec, len(znane))):
        while i < len(t) and t[i] < znane[q]:
            if spokojna[i] and k * (x[i] - x[e]) <= 0:
                e = i
            i += 1
        gleboko = k * (poziom - x[e])
        if gleboko > maks + EPS or znane[q] > do:
            break
        if jest[q] and k * (c[q] - poziom) > EPS:
            return (1 if gleboko >= min_gl - EPS else 0), q, i, e
    return -1, -1, i, e


@njit(cache=True)
def _powrot_ceny(t, x, y, spokojna, a, od, do, poziom, maks, min_gl, k, zapas):
    """The first minute after the break that comes back past the level by more than `zapas`.

    What came first inside one minute is unknown, so the minute of the break never counts as a return.
    A level that lives longer than a day still wants the return within a day of the break. `od` > 0: the
    return has a day of its own.
    """
    e = a
    for i in range(a, len(t)):
        if t[i] >= do or (od == 0 and t[i] - t[a] >= DOBA):
            break
        if not spokojna[i]:
            continue
        if k * (x[i] - x[e]) <= 0:
            e = i
        gleboko = k * (poziom - x[e])
        if gleboko > maks + EPS:
            break
        if i > a and t[i] >= od and k * (y[i] - poziom) > zapas + EPS:
            return (1 if gleboko >= min_gl - EPS else 0), i, i + 1, e
    return -1, -1, a, e


@njit(cache=True)
def _wymiecenia(
    t, o, x, y, spokojna, znane, c, jest, od, do, powrot_od, powrot_do, cena, maks, k, min_gl, swiec, zapas, na_cene
):  # fmt: skip
    """At most one sweep per level. Rows: level, minute of the extreme, candle or minute of the return."""
    w, ile = np.empty((len(od), 3), np.int64), 0
    for e in range(len(od)):
        if np.isnan(cena[e]) or np.isnan(maks[e]):
            continue
        i, poprzednia = np.searchsorted(t, od[e]), -1
        while True:
            a = _przebicie(t, o, x, spokojna, i, poprzednia, do[e], cena[e], k)
            if a < 0:
                break
            if na_cene:
                kod, gdzie, i, m = _powrot_ceny(
                    t, x, y, spokojna, a, powrot_od[e], powrot_do[e], cena[e], maks[e], min_gl, k, zapas
                )
            else:
                kod, gdzie, i, m = _powrot_swiecy(
                    t, x, spokojna, znane, c, jest, a, powrot_do[e], cena[e], maks[e], min_gl, k, swiec
                )
            if kod > 0:
                w[ile, 0], w[ile, 1], w[ile, 2] = e, m, gdzie
                ile += 1
            if kod != 0:
                break
            poprzednia = i - 1
            while poprzednia >= 0 and not spokojna[poprzednia]:
                poprzednia -= 1
    return w[:ile]


def _druga_strona(
    m1: DaneM1, spokojna: np.ndarray, bloki: tuple[np.ndarray, ...], od: np.ndarray, poziom: np.ndarray,
    druga: np.ndarray, znane: np.ndarray, k: int, odch: float,
) -> np.ndarray:  # fmt: skip
    """TP at the other side of the range, moved by `odch` of its height. NaN: price has been beyond that side."""
    x, skraj = (m1.h, bloki[0]) if k > 0 else (m1.l, bloki[1])
    najdalej = int(np.max(znane - od, initial=0))
    zebrana = _koniec_poziomu(m1.t, x, spokojna, skraj, od, druga, k, najdalej) <= znane
    return np.where(zebrana, np.nan, druga + odch * (druga - poziom))


def _z_dosc_dalekim_celem(z: Zdarzenia, cena: np.ndarray, min_rr: float) -> Zdarzenia:
    blisko = z.kier * (z.tp1 - cena) < min_rr * z.kier * (cena - z.sl) - EPS
    z.pominiete["druga strona zakresu już zebrana"] = int(np.isnan(z.tp1).sum())
    z.pominiete["cel w zakresie za blisko"] = int(blisko.sum())
    return z.wybierz(~np.isnan(z.tp1) & ~blisko)


def wymiatanie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    minuta, doba, spokojna = zegar_m1(m1)
    x, poziomy = czyste(s, m1, spokojna), _poziomy(m1, minuta, doba, p)
    na_cene, w_zakresie = p["powrot"] != "zamkniecie", p["cel"] == "zakres"
    bloki = _bloki(m1, spokojna) if w_zakresie else ()
    czesci, obie = [], 0
    for k in (1, -1):
        z, inne = poziomy[k], poziomy[-k]
        w = _wymiecenia(
            m1.t, m1.o, *((m1.l, m1.h) if k > 0 else (m1.h, m1.l)), spokojna, s.znane, s.c, x.jest, z.od, z.do,
            z.powrot_od, z.powrot_do, z.cena, z.maks, k, p["min_gl"] * m1.pip, p["swiec"], ZAPAS_POWROTU * m1.pip, na_cene,
        )  # fmt: skip
        e, m, q = w.T
        ekstremum = (m1.l if k > 0 else m1.h)[m]
        if na_cene:
            znane, t_powrotu, powrot = m1.t[q] + 60, m1.t[q], m1.c[q]
        else:
            znane, t_powrotu, powrot = s.znane[q], s.t[q], s.c[q]
            # A candle that went beyond the levels of both sides says nothing about the direction.
            j = np.searchsorted(inne.od, s.t[q], side="right") - 1
            drugi = np.r_[inne.cena, np.nan][j]
            zle = (k * (x.skraj(-k)[0][q] - z.cena[e]) < -EPS) & (k * (x.skraj(k)[0][q] - drugi) > EPS)
            obie += int(zle.sum())
            e, m, ekstremum, znane, t_powrotu, powrot = (
                v[~zle] for v in (e, m, ekstremum, znane, t_powrotu, powrot)
            )
        cel = np.full(len(e), 2.0)
        if w_zakresie:  # without swings both sides are made together, so they share their numbers
            cel = _druga_strona(m1, spokojna, bloki, z.od[e], z.cena[e], inne.cena[e], znane, k, p["odch"])
        kol = (znane, np.full(len(e), k), z.kiedy[e], z.cena[e], m1.t[m], ekstremum, t_powrotu, powrot, cel)
        czesci.append(kol)
    znane, kier, t_poziomu, poziom, t_ekstremum, ekstremum, t_powrotu, powrot, cel = (
        np.concatenate(v) for v in zip(*czesci, strict=True)
    )
    ost = np.searchsorted(s.znane, znane, side="right") - 1  # last candle closed by then
    do = czas.dodaj_minuty_rynku(znane, p["aktywne"] * 60)
    w = zdarzenia(
        znane, kier, strefa_od=np.minimum(poziom, ekstremum), strefa_do=np.maximum(poziom, ekstremum),
        niewazne=niewazne_od(s, ost + 1, do, ekstremum, kier),
        sl=ekstremum - kier * BUFOR * np.r_[x.a, np.nan][ost], tp_typ=CENA if w_zakresie else R, tp1=cel,
        punkty={"poziom": (t_poziomu, poziom), "ekstremum": (t_ekstremum, ekstremum), "powrót": (t_powrotu, powrot)},
        pominiete={"obie strony naraz": obie},
    )  # fmt: skip
    w = z_dosc_dalekim_sl(w, w.pkt_c[:, 2], m1, p)
    return _z_dosc_dalekim_celem(w, w.pkt_c[:, 2], p["min_rr"]) if w_zakresie else w


# --- returns to a zone: gaps and blocks ---


@njit(cache=True)
def _dotyk(t, h, l, spokojna, bloki, od, do, poziom, kier):
    """First minute in [od, do) that comes to the level; -1: none."""
    w = np.full(len(od), -1)
    for e in range(len(od)):
        x, skraj = (l, bloki[1]) if kier[e] > 0 else (h, bloki[0])
        i = np.searchsorted(t, od[e])
        while i < len(t) and t[i] < do[e]:
            b = i // BLOK
            if i % BLOK == 0 and b < len(skraj) and kier[e] * (skraj[b] - poziom[e]) > EPS:
                i += BLOK
                continue
            if spokojna[i] and kier[e] * (x[i] - poziom[e]) <= EPS:
                w[e] = i
                break
            i += 1
    return w


@njit(cache=True)
def _odbicie(c, h, l, znane, od, do, poziom, kier):
    """First candle from index `od`, closed before `do`, that touches the level and closes above it."""
    w = np.full(len(od), -1)
    for e in range(len(od)):
        for i in range(od[e], len(c)):
            if znane[i] >= do[e]:
                break
            x = l[i] if kier[e] > 0 else h[i]
            if kier[e] * (x - poziom[e]) <= EPS and kier[e] * (c[i] - poziom[e]) > EPS:
                w[e] = i
                break
    return w


def losowe_miejsca(
    s: Swiece, x: Czyste, i: np.ndarray, k: np.ndarray, blisko: np.ndarray, los: int
) -> tuple[np.ndarray, np.ndarray]:
    """Zones with enough earlier ones, and how far each has to move to lie as far from price as one of them.

    The distance counts in ATR from the close of candle `i`, at which the zone becomes known.
    """
    odleglosc = k * (s.c[i] - blisko) / x.a[i]
    j = wczesniejsze(los, s.znane[i], k)
    m = np.flatnonzero(j >= 0)
    i, k, blisko = i[m], k[m], blisko[m]
    return m, s.c[i] - k * odleglosc[j[m]] * x.a[i] - blisko


def powroty(
    s: Swiece, m1: DaneM1, x: Czyste, spokojna: np.ndarray, i: np.ndarray, k: np.ndarray, blisko: np.ndarray,
    daleko: np.ndarray, za: np.ndarray, p: dict, punkty: dict[str, tuple[np.ndarray, np.ndarray]], los: int | None = None,
) -> Zdarzenia:  # fmt: skip
    """The first return to each zone known at the close of candle `i`. `za`: the stop goes behind it.

    Everything but the touch is fixed before the touch, so an order could really wait there.
    With `wejscie` "przebicie" there is no return: the close of candle `i`, the last of `punkty`, is the
    event itself.
    With `los` the zones first go to random places, so price touches them at other moments. The stop goes
    along, because a trade with another risk would differ in more than its level.
    """
    if los is not None:
        # Zones with a stop too close give no events, and they often lie at other distances than the rest, so
        # none is drawn from them. An entry on a close comes at a price that is not known yet: all stay.
        wejscie = (blisko + daleko) / 2 if p["wejscie"] == "srodek" else blisko
        dosc = k * (wejscie - za) + BUFOR * x.a[i] >= p["min_sl"] * m1.pip - EPS
        nr = np.flatnonzero(dosc | (p["wejscie"] == "zamkniecie"))
        m, o_ile = losowe_miejsca(s, x, i[nr], k[nr], blisko[nr], los)
        m = nr[m]
        i, k, blisko, daleko, za = i[m], k[m], blisko[m] + o_ile, daleko[m] + o_ile, za[m] + o_ile
        punkty = {n: (t[m], c[m] + o_ile * (n in ZE_STREFY)) for n, (t, c) in punkty.items()}
    do = niewazne_od(s, i + 1, koniec_waznosci(s, i, p["waznosc"]), daleko, k)
    if p["wejscie"] == "przebicie":
        m, znane, limit = np.arange(len(i)), s.znane[i], np.full(len(i), np.nan)
    elif p["wejscie"] == "zamkniecie":
        q = _odbicie(s.c, x.h, x.l, s.znane, i + 1, do, blisko, k)
        m = np.flatnonzero(q >= 0)
        q = q[m]
        znane, limit, cena, t_powrotu = s.znane[q], np.full(len(q), np.nan), s.c[q], s.t[q]
    else:
        poziom = blisko if p["wejscie"] == "krawedz" else (blisko + daleko) / 2
        q = _dotyk(m1.t, m1.h, m1.l, spokojna, _bloki(m1, spokojna), s.znane[i], do, poziom, k)
        m = np.flatnonzero(q >= 0)
        znane, limit, cena, t_powrotu = m1.t[q[m]] + 60, poziom[m], poziom[m], m1.t[q[m]]
    i, k, blisko, daleko, za = i[m], k[m], blisko[m], daleko[m], za[m]
    pkt = {n: (t[m], c[m]) for n, (t, c) in punkty.items()}
    if p["wejscie"] != "przebicie":
        pkt["powrót"] = (t_powrotu, cena)
    w = zdarzenia(
        znane, k, strefa_od=np.minimum(blisko, daleko), strefa_do=np.maximum(blisko, daleko), niewazne=do[m],
        sl=za - k * BUFOR * x.a[i], tp_typ=R, tp1=2.0, limit=limit, punkty=pkt, pominiete={},
    )  # fmt: skip
    return z_dosc_dalekim_sl(w, w.pkt_c[:, -1], m1, p)


def luki(s: Swiece, x: Czyste, korpus: float, wysokosc: float) -> tuple[np.ndarray, ...]:
    """Third candle, direction, nearer and farther edge of every gap. Known at the close of the third.

    Three candles in a row: neither a weekend nor a missing candle in between makes a gap.
    """
    if len(s) < 3:
        pusto = np.empty(0)
        return np.empty(0, np.int64), np.empty(0, np.int64), pusto, pusto
    a, jest = x.a[:-2], x.jest
    ciagle = (s.t[2:] - s.t[:-2] == 2 * INTERWALY[s.interwal]) & jest[2:] & jest[1:-1] & jest[:-2]
    cialo = s.c[1:-1] - s.o[1:-1]
    k = np.sign(cialo).astype(np.int64)
    blisko = np.where(k > 0, x.l[2:], x.h[2:])
    daleko = np.where(k > 0, x.h[:-2], x.l[:-2])
    with np.errstate(invalid="ignore"):
        ok = ciagle & (np.abs(cialo) >= korpus * a - EPS) & (k * (blisko - daleko) >= wysokosc * a - EPS)
        ok &= k * (blisko - daleko) > EPS
    i = np.flatnonzero(ok)
    return i + 2, k[i], blisko[i], daleko[i]


def _w_godzinie_sb(s: Swiece, i: np.ndarray, k: np.ndarray, tylko_pierwsza: bool) -> np.ndarray:
    """Which gaps have their second and third candle inside one hour of Silver Bullet."""
    srodkowa = czas.lokalny(s.t[i - 1])
    godzina, reszta = srodkowa // czas.GODZINA, srodkowa % czas.GODZINA
    w = np.flatnonzero(np.isin(godzina % 24, OKNA_SB) & (reszta + 2 * INTERWALY[s.interwal] <= czas.GODZINA))
    if tylko_pierwsza:  # gaps come in the order in which they become known
        w = w[np.sort(np.unique(2 * godzina[w] + (k[w] > 0), return_index=True)[1])]
    return w


def luka(s: Swiece, m1: DaneM1, p: dict, los: int | None = None) -> Zdarzenia:
    spokojna = spokojne(m1)
    x = czyste(s, m1, spokojna)
    i, k, blisko, daleko = luki(s, x, p["korpus"], p["wysokosc"])
    if p["powstanie"] != "zawsze":
        m = _w_godzinie_sb(s, i, k, p["powstanie"] == "sb_pierwsza")
        i, k, blisko, daleko = i[m], k[m], blisko[m], daleko[m]
    if los is not None and p["wejscie"] == "przebicie":
        # The break itself is the entry, so the gap has to stand elsewhere before price breaks it.
        m, o_ile = losowe_miejsca(s, x, i, k, blisko, los)
        i, k, blisko, daleko, los = i[m], k[m], blisko[m] + o_ile, daleko[m] + o_ile, None
    punkty = {"luka": (s.t[i - 1], daleko)}
    if p["rodzaj"] == "odwrocona":
        q = _zamkniecie_za(s.c, s.znane, i + 1, koniec_waznosci(s, i, p["waznosc"]), daleko, k)
        m = q >= 0
        if p["wejscie"] == "przebicie":
            # Like the body of every other candle here, against the ATR before it, and not on spread alone.
            m &= x.jest[q] & (-k * (s.c[q] - s.o[q]) >= p["korpus"] * x.a[q - 1] - EPS)
        i, k, blisko, daleko = q[m], -k[m], daleko[m], blisko[m]
        punkty = {n: (t[m], c[m]) for n, (t, c) in punkty.items()} | {"przebicie luki": (s.t[i], s.c[i])}
    pierwsza = i - 1 if p["rodzaj"] == "odwrocona" else i - 2
    za = daleko
    if p["sl"] == "swiece":
        za = k * np.fmin(k * x.wybrany(pierwsza, -k), k * x.wybrany(pierwsza + 1, -k))
    w = powroty(s, m1, x, spokojna, i, k, blisko, daleko, za, p, punkty, los)
    return z_celem(w, w.pkt_c[:, -1], m1, spokojna, p["min_rr"]) if p["cel"] == "plynnosc" else w


# --- breaks of structure ---


@njit(cache=True)
def _przelamania(o, c, dobry, zly, dobry_t, zly_t, a, znane, sw, potw, k, korpus, okno):
    """First closes beyond a swing, with a strong body. Rows: candle, swing, start of the move.

    `okno` = 0: the last swing confirmed before the candle. Otherwise the last swing confirmed before
    the lowest low of the last `okno` candles, which must also be the lowest since that swing.
    """
    w, ile, ost = np.empty((len(c), 3), np.int64), 0, -1
    for i in range(1, len(c)):
        while ost + 1 < len(potw) and potw[ost + 1] < i:
            ost += 1
        if np.isnan(dobry[i]) or not k * (c[i] - o[i]) >= korpus * a[i - 1] - EPS:
            continue
        n, e = ost, -1
        if okno:
            for q in range(max(0, i - okno), i + 1):
                if not np.isnan(zly[q]) and (e < 0 or k * (zly[q] - zly[e]) <= 0):
                    e = q
            while n >= 0 and znane[potw[n]] > zly_t[e]:
                n -= 1
        if n < 0:
            continue
        j = sw[n]
        if k * (c[i] - dobry[j]) <= EPS:
            continue
        pierwsze = True
        for q in range(j + 1, i):
            if k * (c[q] - dobry[j]) > EPS:
                pierwsze = False
                break
        if not pierwsze:
            continue
        d = -1
        for q in range(j, i + 1):
            if np.isnan(zly[q]) or (q == j and zly_t[q] <= dobry_t[q]):
                continue
            if d < 0 or k * (zly[q] - zly[d]) <= 0:
                d = q
        if okno and d != e:
            continue
        w[ile, 0], w[ile, 1], w[ile, 2] = i, j, d
        ile += 1
    return w[:ile]


def przelamania_rynku(s: Swiece, x: Czyste, p: dict, okno: int) -> tuple[np.ndarray, ...]:
    """Candle of the break, swing, start of the move and direction, both directions together."""
    czesci = []
    for k in (1, -1):
        (dobry, dobry_t), (zly, zly_t) = x.skraj(k), x.skraj(-k)
        w = _przelamania(
            s.o, s.c, dobry, zly, dobry_t, zly_t, x.a, s.znane, *_swingi(x, p["swing"], k), k, float(p["korpus"]), okno
        )  # fmt: skip
        czesci.append(np.column_stack([w, np.full(len(w), k)]))
    b, j, e, k = np.concatenate(czesci).T
    return b, j, e, k


@njit(cache=True)
def _powroty_do_luk(t, h, l, spokojna, c, znane, b, e, kier, do, gi, gk, gblisko, gdaleko, srodek):
    """First touch of the newest gap left by each break: rows of (minute, gap).

    A gap has to begin not before the start of the move and be known at most `NOWE_LUKI` candles after
    the break. The order moves to a newer gap only when that gap is known. -1: no touch, -2: no gap.
    """
    w = np.full((len(b), 2), -2)
    for x in range(len(b)):
        k = kier[x]
        for q in range(b[x], min(b[x] + NOWE_LUKI, len(c) - 1) + 1):
            g = np.searchsorted(gi, q, side="right") - 1
            while g >= 0 and gi[g] - 2 >= e[x]:
                zywa = gk[g] == k
                for y in range(gi[g] + 1, q + 1):
                    zywa = zywa and k * (c[y] - gdaleko[g]) >= -EPS
                if zywa:
                    break
                g -= 1
            if g < 0 or gi[g] - 2 < e[x]:
                continue
            w[x, 0] = -1
            koniec = do[x]
            if q < b[x] + NOWE_LUKI and q + 1 < len(c):
                koniec = min(koniec, znane[q + 1])
            poziom = (gblisko[g] + gdaleko[g]) / 2 if srodek else gblisko[g]
            for i in range(np.searchsorted(t, znane[q]), len(t)):
                if t[i] >= koniec:
                    break
                if spokojna[i] and k * ((l[i] if k > 0 else h[i]) - poziom) <= EPS:
                    w[x, 0], w[x, 1] = i, g
                    break
            if w[x, 0] >= 0:
                break
    return w


def struktura(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    spokojna = spokojne(m1)
    x = czyste(s, m1, spokojna)
    b, j, e, k = przelamania_rynku(s, x, p, p["okno"] if p["rodzaj"] == "mss" else 0)
    swing, start = x.wybrany(j, k), x.wybrany(e, -k)
    na_zamknieciu = p["wejscie"] == "zamkniecie"
    do = niewazne_od(s, b + 1, koniec_waznosci(s, b, DLUGO if na_zamknieciu else KROTKO), start, k)
    pominiete = {}
    if na_zamknieciu:
        m = np.arange(len(b))
        znane, limit, cena, blisko, daleko = s.znane[b], np.full(len(b), np.nan), s.c[b], swing, start
    else:
        gi, gk, gblisko, gdaleko = luki(s, x, p["korpus"], LUKA_WYSOKOSC)
        srodek = p["wejscie"] == "srodek"
        q, g = _powroty_do_luk(
            m1.t, m1.h, m1.l, spokojna, s.c, s.znane, b, e, k, do, gi, gk, gblisko, gdaleko, srodek
        ).T  # fmt: skip
        pominiete["bez luki"] = int((q == -2).sum())
        m = np.flatnonzero(q >= 0)
        blisko, daleko = gblisko[g[m]], gdaleko[g[m]]
        cena = (blisko + daleko) / 2 if srodek else blisko
        znane, limit = m1.t[q[m]] + 60, cena
    b, j, e, k, swing, start = b[m], j[m], e[m], k[m], swing[m], start[m]
    t_swingu, t_startu = np.where(k > 0, x.h_t[j], x.l_t[j]), np.where(k > 0, x.l_t[e], x.h_t[e])
    punkty = {
        "swing": (t_swingu, swing),
        "początek ruchu": (t_startu, start),
        "przełamanie": (s.t[b], s.c[b]),
    }
    if not na_zamknieciu:
        punkty["powrót do luki"] = (znane - 60, cena)
    w = zdarzenia(
        znane, k, strefa_od=np.minimum(blisko, daleko), strefa_do=np.maximum(blisko, daleko), niewazne=do[m],
        sl=start - k * BUFOR * x.a[b], tp_typ=R, tp1=2.0, limit=limit, punkty=punkty, pominiete=pominiete,
    )  # fmt: skip
    w = z_dosc_dalekim_sl(w, w.pkt_c[:, -1], m1, p)
    return z_celem(w, w.pkt_c[:, -1], m1, spokojna, p["min_rr"]) if p["cel"] == "plynnosc" else w


# --- targets where the other side has its stops ---


@njit(cache=True)
def _koniec_poziomu(t, x, spokojna, skraj, od, cena, k, najdalej):
    """Close of the first minute beyond each level (above for k = 1), or `NIGDY` within `najdalej` seconds."""
    w = np.full(len(od), NIGDY)
    for e in range(len(od)):
        i = np.searchsorted(t, od[e])
        while i < len(t) and t[i] <= od[e] + najdalej:
            b = i // BLOK
            if i % BLOK == 0 and b < len(skraj) and not k * (skraj[b] - cena[e]) > EPS:
                i += BLOK
                continue
            if spokojna[i] and k * (x[i] - cena[e]) > EPS:
                w[e] = t[i] + 60
                break
            i += 1
    return w


@njit(cache=True)
def _najblizszy_cel(chwila, od_ceny, poziom_od, poziom_do, cena, k, najdalej):
    """Nearest level at `od_ceny` or beyond that is known, not taken and not too old at `chwila`; -1: none."""
    w = np.full(len(chwila), -1)
    for e in range(len(chwila)):
        for i in range(np.searchsorted(poziom_od, chwila[e], side="right") - 1, -1, -1):
            if poziom_od[i] < chwila[e] - najdalej:
                break
            dobry = poziom_do[i] > chwila[e] and k * (cena[i] - od_ceny[e]) >= -EPS
            if dobry and (w[e] < 0 or k * (cena[i] - cena[w[e]]) < 0):
                w[e] = i
    return w


def z_celem(z: Zdarzenia, cena: np.ndarray, m1: DaneM1, spokojna: np.ndarray, min_rr: float) -> Zdarzenia:
    """TP at the nearest untouched high (low for a short) of a day or of an H4 swing; events without one go."""
    d, h4 = zloz(m1, "D"), zloz(m1, "H4")
    xd, xh = czyste(d, m1, spokojna), czyste(h4, m1, spokojna)
    # An order at a level knows only what was closed before the minute that filled it.
    chwila = np.where(np.isnan(z.limit), z.znane, z.znane - 60)
    cel, bloki = np.full(len(z), np.nan), _bloki(m1, spokojna)
    for k in (1, -1):
        dni = np.flatnonzero(xd.jest)
        i, potwierdza = _swingi(xh, 5, k)
        od, poziom = np.r_[d.znane[dni], h4.znane[potwierdza]], np.r_[xd.skraj(k)[0][dni], xh.skraj(k)[0][i]]
        kolej = np.argsort(od, kind="stable")
        od, poziom = od[kolej], poziom[kolej]
        x, skraj = (m1.h, bloki[0]) if k > 0 else (m1.l, bloki[1])
        do = _koniec_poziomu(m1.t, x, spokojna, skraj, od, poziom, k, CEL_DNI * DOBA)
        m = np.flatnonzero(z.kier == k)
        od_ceny = cena[m] + min_rr * (cena[m] - z.sl[m])
        cel[m] = np.r_[poziom, np.nan][_najblizszy_cel(chwila[m], od_ceny, od, do, poziom, k, CEL_DNI * DOBA)]
    z = replace(z, tp_typ=np.full(len(z), CENA), tp1=cel)
    z.pominiete["bez celu na płynności"] = int(np.isnan(cel).sum())
    return z.wybierz(~np.isnan(cel))


# --- direction of the day ---


@njit(cache=True)
def _kierunek_dnia(h, l, c):
    """Direction known at the close of every day, from that day and the one before. NaN: a day to skip."""
    w, stan, p = np.zeros(len(c), np.int64), 0, -1
    for i in range(len(c)):
        if not np.isnan(h[i]):
            if p >= 0:
                nad, pod = h[i] > h[p] + EPS, l[i] < l[p] - EPS
                if c[i] > h[p] + EPS:
                    stan = 1
                elif c[i] < l[p] - EPS:
                    stan = -1
                elif nad or pod:
                    stan = int(pod) - int(nad)
            p = i
        w[i] = stan
    return w


def kierunek_dnia(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    x = bez_spreadu(s, m1)
    stan = _kierunek_dnia(x.h, x.l, s.c)
    gora, dol = odcinki(stan > 0, s.znane), odcinki(stan < 0, s.znane)
    w = np.r_[gora, dol]
    return zdarzenia(
        w[:, 1], np.r_[np.ones(len(gora)), -np.ones(len(dol))], niewazne=w[:, 2],
        punkty={"zmiana kierunku": (s.t[w[:, 0]], s.c[w[:, 0]])},
    )  # fmt: skip


# --- order blocks ---


def blok(s: Swiece, m1: DaneM1, p: dict, los: int | None = None) -> Zdarzenia:
    spokojna = spokojne(m1)
    x = czyste(s, m1, spokojna)
    b, _, e, k = przelamania_rynku(s, x, p, 0)
    nr = e.copy()
    if p["wybor"] == "przeciwna":
        nr = np.full(len(e), -1)
        for q in range(WSTECZ_DO_BLOKU, -1, -1):  # the candle nearest to the low is written last
            i = np.maximum(e - q, 0)
            nr = np.where(x.jest[i] & (k * (s.c[i] - s.o[i]) < -EPS), i, nr)
    blisko, daleko = x.wybrany(nr, k), x.wybrany(nr, -k)
    ok = (nr >= 0) & (k * (blisko - daleko) <= MAKS_BLOK * x.a[b] + EPS) & (k * (s.c[b] - blisko) > EPS)
    znany = b.copy()
    if p["luka"] == "tak":
        gi, gk, _, _ = luki(s, x, p["korpus"], LUKA_WYSOKOSC)
        for kier in (1, -1):
            swoje = np.r_[gi[gk == kier], NIGDY]
            m = k == kier
            pierwsza = swoje[np.searchsorted(swoje, nr[m] + 2)]
            ok[m] &= pierwsza <= b[m] + 1
            znany[m] = np.where(pierwsza <= b[m] + 1, np.maximum(b[m], pierwsza), b[m])
        # Price came back in the very candle that completed the gap: the first touch is gone.
        ok &= (znany == b) | (k * (x.wybrany(znany, -k) - blisko) > EPS)
    b, e, k, nr, znany, blisko, daleko = (v[ok] for v in (b, e, k, nr, znany, blisko, daleko))
    za = k * np.minimum(k * daleko, k * x.wybrany(e, -k))
    punkty = {"blok": (s.t[nr], daleko), "przełamanie": (s.t[b], s.c[b])}
    if p["rodzaj"] == "przelamany":
        q = _zamkniecie_za(s.c, s.znane, znany + 1, koniec_waznosci(s, znany, p["waznosc"]), daleko, k)
        m = q >= 0
        znany, k, blisko, daleko = q[m], -k[m], daleko[m], blisko[m]
        za = daleko
        punkty = {n: (t[m], c[m]) for n, (t, c) in punkty.items()} | {
            "przebicie bloku": (s.t[znany], s.c[znany])
        }
    return powroty(s, m1, x, spokojna, znany, k, blisko, daleko, za, p, punkty, los)


# --- registration ---

ZRODLA = (
    ("dzien", "szczyt i dołek poprzedniego dnia"),
    ("asia", "zakres Asia, 20:00–00:00 NY"),
    ("swing", "ostatni swing"),
    ("swieca", "poprzednia świeca"),
    ("n_dni", "szczyt i dołek z kilku dni"),
    ("londyn", "zakres Londyn, 02:00–05:00 NY"),
    ("tydzien", "szczyt i dołek poprzedniego tygodnia"),
)
POWROTY = (
    ("zamkniecie", "świeca zamyka się po właściwej stronie"),
    ("cena", f"tego samego dnia cena wraca o ponad {ZAPAS_POWROTU} pipsów za poziom"),
    ("nastepny_dzien", f"dzień zamyka się za poziomem, a następnego cena wraca o ponad {ZAPAS_POWROTU} pipsów"),
)  # fmt: skip
MIN_SL = Parametr(
    "min_sl", "Najbliższy dozwolony SL", 10, 0, 200, jednostka="pipsów",
    podpowiedz="Pomija układy z bliższym SL, także gdy klocek jest kontekstem. Większa wartość to mniej transakcji i mniejszy udział kosztów.",
)  # fmt: skip
KORPUS = Parametr(
    "korpus", "Korpus silnej świecy co najmniej", 1.0, 0, 5, 0.1, jednostka="× ATR(14)",
    podpowiedz="Większa wartość zostawia tylko mocniejsze ruchy, więc sygnałów jest mniej.",
)  # fmt: skip
BRZEGI = (("krawedz", "zlecenie na bliższej krawędzi"), ("srodek", "zlecenie w połowie strefy"))
TP: dict[str, Any] = {"opis_tp": "2 × ryzyko"}
CEL = Parametr(
    "cel", "Cel (TP)", "ryzyko", dodany=True,
    opcje=(("ryzyko", "2 × ryzyko"), ("plynnosc", "najbliższy nietknięty szczyt dnia albo swingu H4 (dla short dołek)")),
    podpowiedz="Płynność: bez takiego szczytu w rozsądnej odległości nie ma transakcji.",
)  # fmt: skip
MIN_RR = Parametr(
    "min_rr", "Cel na płynności co najmniej", 2.0, 0.5, 20, 0.5, jednostka="× ryzyko", dodany=True,
    podpowiedz="Większa wartość pomija bliskie szczyty i dołki. Bez znaczenia przy celu 2 × ryzyko.",
)  # fmt: skip


def opis_celu(p: dict) -> str:
    if p["cel"] == "ryzyko":
        return TP["opis_tp"]
    return f"najbliższy nietknięty szczyt dnia albo swingu H4 z ostatnich {CEL_DNI} dni, co najmniej {p['min_rr']:g} × ryzyko od wejścia"


def _sprawdz_wymiatanie(p: dict) -> None:
    if p["wczoraj"] == "80_20" and p["zrodlo"] != "dzien":
        raise ValueError(
            "Filtr 80–20 opisuje poprzedni dzień, więc działa tylko z poziomem z poprzedniego dnia."
        )
    if p["powrot"] == "nastepny_dzien" and p["zrodlo"] not in ("dzien", "n_dni"):
        raise ValueError(
            "Powrót następnego dnia działa tylko z poziomem z poprzedniego dnia albo z kilku dni."
        )
    if p["cel"] == "zakres" and p["zrodlo"] == "swing":
        raise ValueError("Cel po drugiej stronie zakresu nie działa ze swingiem, bo jeden swing nie ma drugiej strony.")  # fmt: skip


def _opis_celu_wymiatania(p: dict) -> str:
    if p["cel"] == "ryzyko":
        return TP["opis_tp"]
    o = p["odch"]
    gdzie = {0: "drugi koniec tego samego zakresu", -0.5: "połowa tego samego zakresu"}.get(
        o, f"{abs(o):g} × wysokość zakresu {'za' if o > 0 else 'przed'} jego drugim końcem"
    )
    # What has to be untouched is the other side, also when the target stands elsewhere.
    czysto = "cena jeszcze za niego nie wyszła" if o == 0 else "cena jeszcze nie wyszła za jego drugi koniec"
    return f"{gdzie}, o ile {czysto} i jest to co najmniej {p['min_rr']:g} × ryzyko"


def _sprawdz_luke(p: dict) -> None:
    if p["wejscie"] == "przebicie" and p["rodzaj"] != "odwrocona":
        raise ValueError("Wejście od razu na przebiciu działa tylko z luką odwróconą.")
    if p["powstanie"] != "zawsze" and p["rodzaj"] != "zwykla":
        raise ValueError("Godzina powstania działa tylko ze zwykłą luką.")


def _ile(n: int, jeden: str, kilka: str, wiele: str) -> str:
    return f"{n} {odmien(n, jeden, kilka, wiele)}"


def _opis_wymiatania(p: dict) -> str:
    poziom = {
        "dzien": "dołek poprzedniego dnia", "asia": "dołek zakresu z godzin 20:00–00:00 NY",
        "swing": f"ostatni potwierdzony dołek {p['poziom_z']}", "swieca": f"dołek poprzedniej świecy {p['poziom_z']}",
        "n_dni": f"dołek z {p['dni']} dni, sprzed co najmniej {SESJE} sesji,",
        "londyn": "dołek zakresu z godzin 02:00–05:00 NY", "tydzien": "dołek poprzedniego tygodnia",
    }[p["zrodlo"]]  # fmt: skip
    powrot = {
        "zamkniecie": f" i najpóźniej w {p['swiec']}. świecy zamyka się z powrotem nad nim",
        "cena": f" i tego samego dnia wraca ponad {ZAPAS_POWROTU} pipsów nad niego",
        "nastepny_dzien": f", dzień zamyka się pod nim, a następnego cena wraca ponad {ZAPAS_POWROTU} pipsów nad niego",
    }[p["powrot"]]
    od = f"{p['min_gl']:g} {odmien(int(p['min_gl']), 'pips', 'pipsy', 'pipsów')}"
    filtr = ", a wczoraj szła prosto od szczytu do dołka dnia (80–20)" if p["wczoraj"] == "80_20" else ""
    dawno = f", nie dawniej niż {_ile(p['aktywne'], 'godzinę', 'godziny', 'godzin')} temu"
    return (
        f"cena schodzi pod {poziom} o co najmniej {od} i najwyżej {p['maks_gl']:g} × ATR(14) z D{powrot}"
        f"{filtr}{'' if p['aktywne'] == 24 else dawno} (dla short szczyt)"
    )


def _opis_luki(p: dict) -> str:
    waznosc = _ile(p["waznosc"], "świecę", "świece", "świec")
    if p["wejscie"] == "przebicie":
        return (
            f"świeca z korpusem co najmniej {p['korpus']:g} × ATR(14) zamyka się w stronę transakcji za luką z trzech "
            f"świec, która miała działać w drugą stronę (FVG; korpus środkowej też co najmniej {p['korpus']:g} × ATR(14), "
            f"luka co najmniej {p['wysokosc']:g} × ATR(14)), najpóźniej {waznosc} po powstaniu tej luki"
        )
    przed, po = {
        "krawedz": ("cena wraca do bliższej krawędzi", ""), "srodek": ("cena wraca do połowy", ""),
        "zamkniecie": ("świeca dotyka", " i zamyka się z powrotem przed nią"),
    }[p["wejscie"]]  # fmt: skip
    od_kiedy = "zamknięciu, które przebiło ją" if p["rodzaj"] == "odwrocona" else "jej powstaniu"
    godziny = f"; druga i trzecia świeca w tej samej godzinie: {', '.join(f'{g}–{g + 1}' for g in OKNA_SB[:-1])} albo {OKNA_SB[-1]}–{OKNA_SB[-1] + 1} NY"
    pora = {"zawsze": "", "sb": godziny, "sb_pierwsza": f"{godziny}; tylko pierwsza taka luka w tę stronę w każdej z tych godzin"}  # fmt: skip
    return (
        f"{przed} luki z trzech świec (FVG; korpus środkowej co najmniej {p['korpus']:g} × ATR(14), luka co najmniej "
        f"{p['wysokosc']:g} × ATR(14){pora[p['powstanie']]}){po}, najpóźniej {waznosc} po {od_kiedy} "
        "w stronę transakcji"
    )


def _opis_struktury(p: dict) -> str:
    ktory = (
        f"szczytem sprzed dołka ruchu, najpóźniej {_ile(p['okno'], 'świecę', 'świece', 'świec')} po dołku (zmiana struktury, MSS)"
        if p["rodzaj"] == "mss"
        else "potwierdzonym szczytem (przełamanie struktury, BOS)"
    )
    luka = {"zamkniecie": "", "luka": "luki", "srodek": "połowy luki"}[p["wejscie"]]
    return (
        f"świeca z korpusem co najmniej {p['korpus']:g} × ATR(14) zamyka się nad ostatnim {ktory}"
        + (
            f", a potem cena wraca do {luka}, którą zostawił ten ruch (luka co najmniej {LUKA_WYSOKOSC:g} × ATR(14), "
            f"najdalej {_ile(NOWE_LUKI, 'świecę', 'świece', 'świec')} po przełamaniu; powrót najpóźniej "
            f"{_ile(KROTKO, 'świecę', 'świece', 'świec')} po przełamaniu)"
            if luka
            else ""
        )
        + " (dla short odwrotnie)"
    )


def _opis_bloku(p: dict) -> str:
    ktora = (
        f"ostatniej przeciwnej świecy przed ruchem (do {WSTECZ_DO_BLOKU} świec przed jego początkiem)"
        if p["wybor"] == "przeciwna"
        else "świecy z początkiem ruchu"
    )
    z_luka = " i zostawił lukę" if p["luka"] == "tak" else ""
    przebity = (
        ", po zamknięciu za tym blokiem, które odwróciło jego kierunek" if p["rodzaj"] == "przelamany" else ""
    )
    return (
        f"cena wraca do {'połowy ' if p['wejscie'] == 'srodek' else ''}bloku zleceń, czyli {ktora}, który przełamał "
        f"strukturę{z_luka} (korpus przełamania co najmniej {p['korpus']:g}, a wysokość bloku najwyżej {MAKS_BLOK:g} × ATR(14)){przebity}, najpóźniej "
        f"{_ile(p['waznosc'], 'świecę', 'świece', 'świec')} później"
    )


zarejestruj(Klocek(
    "wymiatanie", NURT, "Wymiatanie płynności z powrotem", ("kontekst", "sygnal", "potwierdzenie"),
    (
        Parametr("zrodlo", "Poziom", "dzien", opcje=ZRODLA, podpowiedz="Skąd bierze się szczyt lub dołek, za którym leżą cudze SL."),
        Parametr("poziom_z", "Interwał swingu i świecy", "H4", opcje=(("H1", "H1"), ("H4", "H4")), podpowiedz="Działa tylko przy poziomie ze swingu albo z poprzedniej świecy. Wyższy interwał daje rzadsze i ważniejsze poziomy."),
        Parametr("dni", "Z ilu dni szczyt i dołek", 20, 5, 250, jednostka="dni", podpowiedz="Działa tylko przy poziomie z kilku dni. Więcej dni to rzadsze sygnały."),
        Parametr("powrot", "Kiedy liczy się powrót", "zamkniecie", opcje=POWROTY, podpowiedz="Powrót ceny daje wejście wcześniej, zamknięcie świecy jest pewniejsze i późniejsze."),
        Parametr("swiec", "Zamknięcie z powrotem najpóźniej w świecy nr", 4, 1, 50, podpowiedz="Liczone od świecy przebicia. Większa wartość dopuszcza dłuższy pobyt za poziomem."),
        Parametr("min_gl", "Najpłytsze przebicie", 2.0, 0, 100, 0.5, jednostka="pipsów", podpowiedz="Płytsze dotknięcie nie liczy się i nie zużywa poziomu. Większa wartość odrzuca więcej szumu."),
        Parametr("maks_gl", "Najgłębsze przebicie", 0.5, 0.05, 5, 0.05, jednostka="× ATR(14) z D", podpowiedz="Głębsze przebicie to wybicie, a nie wymiecenie. Większa wartość dopuszcza więcej sygnałów i dalszy SL."),
        Parametr("wczoraj", "Poprzedni dzień", "dowolny", opcje=(("dowolny", "dowolny"), ("80_20", "80–20: szedł prosto do tego poziomu")), podpowiedz="80–20: otwarcie w skrajnych 20% zakresu dnia, zamknięcie w przeciwnych 20%, przy poziomie."),
        Parametr("aktywne", "Jak długo działa jako kontekst", 24, 1, 120, jednostka="godzin", podpowiedz="W godzinach otwartego rynku. Większa wartość pozwala dłużej czekać na sygnał."),
        MIN_SL,
        Parametr("cel", "Cel (TP)", "ryzyko", opcje=(("ryzyko", "2 × ryzyko"), ("zakres", "druga strona tego samego zakresu")), dodany=True, podpowiedz="Druga strona tego samego dnia, tygodnia, sesji albo świecy. Gdy cena już za nią była, nie ma sygnału, także gdy klocek jest kontekstem."),
        Parametr("odch", "Cel przesunięty za drugą stronę o", 0.0, -0.5, 4, 0.5, jednostka="× wysokość zakresu", dodany=True, podpowiedz="−0,5 to połowa zakresu, 0 jego drugi koniec, 1 cała wysokość zakresu dalej. Bez znaczenia przy celu 2 × ryzyko."),
        Parametr("min_rr", "Cel w zakresie co najmniej", 1.0, 0.5, 20, 0.5, jednostka="× ryzyko", dodany=True, podpowiedz="Większa wartość pomija układy z bliskim celem. Bez znaczenia przy celu 2 × ryzyko."),
    ),
    wymiatanie, _opis_wymiatania, sprawdz=_sprawdz_wymiatanie, kontekst_bez_strefy=True,
    opis_sl="za najdalszym punktem przebicia", opis_tp=_opis_celu_wymiatania,
))  # fmt: skip
zarejestruj(Klocek(
    "luka", NURT, "Powrót do luki (FVG)", ("kontekst", "sygnal", "potwierdzenie"),
    (
        Parametr("rodzaj", "Rodzaj luki", "zwykla", opcje=(("zwykla", "zwykła"), ("odwrocona", "odwrócona (iFVG): przebita zamknięciem działa w drugą stronę")), podpowiedz="Zwykła gra w stronę ruchu, który zostawił lukę, odwrócona przeciw niemu."),
        KORPUS,
        Parametr("wysokosc", "Wysokość luki co najmniej", LUKA_WYSOKOSC, 0, 5, 0.05, jednostka="× ATR(14)", podpowiedz="Większa wartość zostawia tylko szersze luki."),
        Parametr("wejscie", "Wejście", "krawedz", opcje=(*BRZEGI, ("zamkniecie", "na zamknięciu świecy, która dotknęła luki i wróciła"), ("przebicie", "od razu na zamknięciu, które przebiło lukę (tylko odwrócona)")), podpowiedz="Połowa strefy daje lepszą cenę i mniej wejść, zamknięcie świecy gorszą cenę i potwierdzenie. Wejście na przebiciu nie czeka na powrót ceny."),
        Parametr("sl", "SL", "swiece", opcje=(("swiece", "za świecami ruchu"), ("strefa", "za dalszą krawędzią luki")), podpowiedz="Za krawędzią luki SL jest bliżej, więc koszty ważą więcej."),
        Parametr("waznosc", "Luka działa przez", 24, 1, 500, jednostka="świec", podpowiedz="Większa wartość dopuszcza późniejsze powroty."),
        MIN_SL,
        Parametr("powstanie", "Kiedy powstała luka", "zawsze", opcje=(("zawsze", "o dowolnej porze"), ("sb", "w godzinie Silver Bullet: 3–4, 10–11 albo 14–15 NY"), ("sb_pierwsza", "tylko pierwsza w każdej takiej godzinie, osobno na stronę")), dodany=True, podpowiedz="Działa na świecach do M30, bo druga i trzecia świeca luki muszą się zmieścić w tej godzinie. Wejście może przyjść później."),
        CEL,
        MIN_RR,
    ),
    luka, _opis_luki, sprawdz=_sprawdz_luke, losowy=luka, opis_tp=opis_celu,
    opis_sl=lambda p: "za dalszą krawędzią luki" if p["sl"] == "strefa" else "za świecami ruchu, który zostawił lukę" if p["rodzaj"] == "zwykla" else "za świecami, które przebiły lukę",
))  # fmt: skip
zarejestruj(Klocek(
    "struktura", NURT, "Przełamanie struktury (MSS, BOS)", ("sygnal", "potwierdzenie", "kontekst"),
    (
        Parametr("rodzaj", "Rodzaj", "mss", opcje=(("mss", "zmiana struktury (MSS): szczyt sprzed dołka ruchu"), ("bos", "przełamanie ostatniego swingu (BOS)")), podpowiedz="BOS patrzy na najnowszy swing, więc sygnałów jest więcej i są wcześniej."),
        Parametr("okno", "MSS najpóźniej po dołku", 24, 2, 200, jednostka="świec", podpowiedz="Większa wartość dopuszcza wolniejsze odwrócenia. Bez znaczenia dla BOS."),
        KORPUS,
        SWING,
        Parametr("wejscie", "Wejście", "zamkniecie", opcje=(("zamkniecie", "na zamknięciu świecy przełamania"), ("luka", "na powrocie do luki"), ("srodek", "na powrocie do połowy luki")), podpowiedz="Powrót do luki daje lepszą cenę, ale część ruchów odjeżdża bez wejścia."),
        MIN_SL,
        CEL,
        MIN_RR,
    ),
    struktura, _opis_struktury, kontekst_bez_strefy=True, opis_sl="za początkiem ruchu, który przełamał strukturę",
    opis_tp=opis_celu,
))  # fmt: skip
zarejestruj(Klocek(
    "blok", NURT, "Blok zleceń", ("sygnal", "kontekst"),
    (
        Parametr("rodzaj", "Rodzaj bloku", "zwykly", opcje=(("zwykly", "zwykły"), ("przelamany", "przełamany (breaker): po zamknięciu za nim działa w drugą stronę")), podpowiedz="Zwykły gra w stronę przełamania struktury, przełamany przeciw niemu."),
        Parametr("wybor", "Która świeca jest blokiem", "przeciwna", opcje=(("przeciwna", "ostatnia przeciwna przed ruchem"), ("skrajna", "ta z początkiem ruchu")), podpowiedz="Obie definicje są w użyciu; druga leży zwykle dalej od ceny."),
        Parametr("luka", "Ruch musi zostawić lukę (FVG)", "nie", opcje=(("nie", "nie"), ("tak", "tak")), podpowiedz="„Tak” zostawia mniej bloków, tylko po najszybszych ruchach."),
        KORPUS,
        SWING,
        Parametr("wejscie", "Wejście", "krawedz", opcje=BRZEGI, podpowiedz="Połowa bloku daje lepszą cenę i mniej wejść."),
        Parametr("waznosc", "Blok działa przez", 120, 1, 500, jednostka="świec", podpowiedz="Większa wartość dopuszcza późniejsze powroty."),
        MIN_SL,
    ),
    blok, _opis_bloku, losowy=blok, opis_sl=lambda p: "za blokiem i początkiem ruchu" if p["rodzaj"] == "zwykly" else "za blokiem", **TP,
))  # fmt: skip
zarejestruj(Klocek(
    "kierunek_dnia", NURT, "Kierunek dnia", ("kontekst",), (), kierunek_dnia,
    lambda p: "ostatnia świeca zamknęła się nad szczytem poprzedniej albo zeszła pod jej dołek i wróciła (po świecy wewnątrz poprzedniej kierunek zostaje)",
))  # fmt: skip
