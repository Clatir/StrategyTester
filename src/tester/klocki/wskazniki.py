"""Popular indicators for the owner's own tests. They stay outside the study.

Every value belongs to a closed candle and is known at its close. Values that depend on the previous
one (EMA, Supertrend, Parabolic SAR, Heikin-Ashi, KAMA) only go forward from the start of the data.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable

import numpy as np
from numba import njit

from ..silnik.stale import DYSTANS, NIGDY
from ..silnik.zlecenia import Wyjscia
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import BUFOR, EPS, MIEJSCA, ZA_BLISKO, atr, odcinki, odmien, pierwsze_zamkniecie_za, rsi, sma
from .trend import _przeciecia as przeciecia
from .wybicia import _kanal as najdalej

NURT = "Popularne wskaźniki"
ZMIAN_KAMA = 20  # Kaufman measures the usual change of his average on this many candles


# --- values


@njit(cache=True)
def _ema(x, n, od):
    w = np.full(len(x), np.nan)
    if len(x) < od + n:
        return w
    w[od + n - 1] = x[od : od + n].mean()
    for i in range(od + n, len(x)):
        w[i] = w[i - 1] + 2 / (n + 1) * (x[i] - w[i - 1])
    return w


def ema(x: np.ndarray, n: int, od: int = 0) -> np.ndarray:
    """Exponential average that starts from the mean of the first `n` values. `od`: first known value."""
    return _ema(x, n, od).round(MIEJSCA)


def linie_macd(c: np.ndarray, szybka: int, wolna: int, linia: int) -> tuple[np.ndarray, np.ndarray]:
    m = _ema(c, szybka, 0) - _ema(c, wolna, 0)
    return m.round(MIEJSCA), ema(m, linia, wolna - 1)


@njit(cache=True)
def _supertrend(c, gora, dol):
    """Bands turned into steps, in place. Each may only come closer until a candle closes beyond it."""
    kier = np.zeros(len(c), np.int64)
    for i in range(1, len(c)):
        if np.isnan(gora[i]):
            continue
        # Comparisons with a missing band of the first candle are false.
        if gora[i] > gora[i - 1] and c[i - 1] <= gora[i - 1] + EPS:
            gora[i] = gora[i - 1]
        if dol[i] < dol[i - 1] and c[i - 1] >= dol[i - 1] - EPS:
            dol[i] = dol[i - 1]
        kier[i] = kier[i - 1]
        if kier[i] <= 0 and c[i] > gora[i] + EPS:
            kier[i] = 1
        elif kier[i] >= 0 and c[i] < dol[i] - EPS:
            kier[i] = -1
    return kier


def linie_supertrend(
    h: np.ndarray, l: np.ndarray, c: np.ndarray, a: np.ndarray, razy: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Direction (0 until the first close beyond a band), lower and upper line. `a`: ATR."""
    srodek = (h + l) / 2
    dol, gora = (srodek - razy * a).round(MIEJSCA), (srodek + razy * a).round(MIEJSCA)
    return _supertrend(c, gora, dol), dol, gora


def linie_ichimoku(
    h: np.ndarray, l: np.ndarray, tenkan: int, kijun: int, senkou: int, przesuniecie: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Tenkan, Kijun and both edges of the cloud over the same candle, counted `przesuniecie` earlier."""

    def srodek(n: int) -> np.ndarray:
        return (najdalej(h, n, True) + najdalej(l, n, False)) / 2

    def przesun(x: np.ndarray) -> np.ndarray:
        return np.r_[np.full(przesuniecie, np.nan), x][: len(x)].round(MIEJSCA)

    t, k = srodek(tenkan), srodek(kijun)
    return t.round(MIEJSCA), k.round(MIEJSCA), przesun((t + k) / 2), przesun(srodek(senkou))


def _udzial(x: np.ndarray, od: np.ndarray, do: np.ndarray, gdy_brak: float) -> np.ndarray:
    """Place of `x` between two prices, 0-100. `gdy_brak`: when they are equal."""
    r = do - od
    with np.errstate(invalid="ignore", divide="ignore"):
        w = np.where(r > EPS, 100 * (x - od) / r, np.where(np.isnan(r), np.nan, gdy_brak))
    return w.round(MIEJSCA)


def linie_stochastic(
    h: np.ndarray, l: np.ndarray, c: np.ndarray, okres: int, wygladzenie: int, linia_d: int
) -> tuple[np.ndarray, np.ndarray]:
    """%K (already smoothed) and %D."""
    k = sma(_udzial(c, najdalej(l, okres, False), najdalej(h, okres, True), 50.0), wygladzenie)
    return k, sma(k, linia_d)


@njit(cache=True)
def _cci(x, n):
    w = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        o = x[i - n + 1 : i + 1]
        srednia = o.mean()
        odchylenie = np.abs(o - srednia).mean()
        w[i] = (x[i] - srednia) / (0.015 * odchylenie) if odchylenie > EPS else 0.0
    return w


def cci(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int) -> np.ndarray:
    return _cci((h + l + c) / 3, n).round(MIEJSCA)


@njit(cache=True)
def _sar(h, l, krok, maks):
    n = len(h)
    kier, nast = np.zeros(n, np.int64), np.full(n, np.nan)
    if n < 2:
        return kier, nast
    k = 1 if h[1] - h[0] >= l[0] - l[1] else -1
    sar = l[0] if k > 0 else h[0]
    skrajny = max(h[0], h[1]) if k > 0 else min(l[0], l[1])
    ile = 1
    for i in range(1, n):
        dobry, zly = (h[i], l[i]) if k > 0 else (l[i], h[i])
        if k * (zly - sar) < -EPS:
            k, sar, skrajny, ile = -k, skrajny, zly, 1
        elif k * (dobry - skrajny) > EPS:
            skrajny, ile = dobry, ile + 1
        sar += min(maks, krok * ile) * (skrajny - sar)
        # Never inside the last two candles.
        sar = min(sar, l[i], l[i - 1]) if k > 0 else max(sar, h[i], h[i - 1])
        sar = round(sar, MIEJSCA)
        kier[i], nast[i] = k, sar
    return kier, nast


def linia_sar(h: np.ndarray, l: np.ndarray, krok: float, maks: float) -> tuple[np.ndarray, np.ndarray]:
    """Direction after each candle and the point for the next one, known when this one closes."""
    return _sar(h, l, krok, maks)


@njit(cache=True)
def _otwarcia_ha(o, c, hc):
    w = np.empty(len(o))
    for i in range(len(o)):
        w[i] = (w[i - 1] + hc[i - 1]) / 2 if i else (o[0] + c[0]) / 2
    return w


def swiece_ha(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Open and close of Heikin-Ashi candles. Only their colour is used: nobody trades at these prices."""
    hc = (o + h + l + c) / 4
    return _otwarcia_ha(o, c, hc).round(MIEJSCA), hc.round(MIEJSCA)


@njit(cache=True)
def _kama(c, n, szybka, wolna):
    w = np.full(len(c), np.nan)
    poprz = c[n - 1] if len(c) >= n else np.nan
    for i in range(n, len(c)):
        droga = np.abs(np.diff(c[i - n : i + 1])).sum()
        sprawnosc = abs(c[i] - c[i - n]) / droga if droga > EPS else 0.0
        s = (sprawnosc * (szybka - wolna) + wolna) ** 2
        poprz += s * (c[i] - poprz)
        w[i] = poprz
    return w


def srednia_kaufmana(c: np.ndarray, n: int) -> np.ndarray:
    """KAMA between the speeds of EMA(2) and EMA(30)."""
    return _kama(c, n, 2 / 3, 2 / 31).round(MIEJSCA)


@njit(cache=True)
def _kierunek_kama(zmiana, filtr, n):
    """Direction of the average. It turns only after a change bigger than `filtr` x usual change."""
    kier = np.zeros(len(zmiana), np.int64)
    for i in range(1, len(zmiana)):
        prog = filtr * np.std(zmiana[i - n + 1 : i + 1]) if filtr > 0 and i >= n else 0.0
        kier[i] = kier[i - 1]
        # A missing value makes the comparison false.
        if (filtr == 0 or i >= n) and abs(zmiana[i]) > prog + EPS:
            kier[i] = 1 if zmiana[i] > 0 else -1
    return kier


def pozycja_zamkniecia(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Internal bar strength: 0 for a close at the low, 100 at the high. A flat candle has none."""
    return _udzial(c, l, h, np.nan)


# --- shared by the rules


def _pierwsze_po(maska: np.ndarray, znane: np.ndarray) -> np.ndarray:
    """For every candle: close of the first later one where `maska` holds."""
    n = len(maska)
    if not n:
        return np.empty(0, np.int64)
    j = np.minimum.accumulate(np.where(maska, np.arange(n), n)[::-1])[::-1]
    return np.r_[znane, NIGDY][np.r_[j[1:], n]]


def _koniec(s: Swiece, k: np.ndarray, long: np.ndarray, short: np.ndarray) -> np.ndarray:
    """When a signal stops being valid; `long` and `short` say in which candles it does."""
    return np.where(k > 0, _pierwsze_po(long, s.znane), _pierwsze_po(short, s.znane))


def _z_atr(s: Swiece, x: np.ndarray, p: dict, niewazne: np.ndarray) -> Zdarzenia:
    """Signals at the candles where `x` is not zero, SL as a part of ATR(14)."""
    a = atr(s.h, s.l, s.c, 14)
    i = np.flatnonzero((x != 0) & ~np.isnan(a))
    return zdarzenia(
        s.znane[i], x[i], strefa_od=s.l[i], strefa_do=s.h[i], niewazne=niewazne[i],
        sl_typ=DYSTANS, sl=p["sl_atr"] * a[i], punkty={"sygnał": (s.t[i], s.c[i])},
    )  # fmt: skip


def _z_poziomem(
    s: Swiece, i: np.ndarray, k: np.ndarray, sl: np.ndarray, niewazne: np.ndarray, min_sl: float,
    punkty: dict[str, tuple[np.ndarray, np.ndarray]],
) -> Zdarzenia:  # fmt: skip
    """Signals with SL at a price. Those with SL nearer than `min_sl` pips are left out and counted."""
    jest = ~np.isnan(sl)
    odleglosc = k * (s.c[i] - sl)
    dosc = (odleglosc >= min_sl * s.pip - EPS) & (odleglosc > EPS)
    z = zdarzenia(
        s.znane[i], k, strefa_od=s.l[i], strefa_do=s.h[i], niewazne=niewazne, sl=sl, punkty=punkty,
        pominiete={ZA_BLISKO: int((jest & ~dosc).sum())},
    )  # fmt: skip
    return z.wybierz(jest & dosc)


def _kontekst(s: Swiece, gora: np.ndarray, dol: np.ndarray) -> Zdarzenia:
    a, b = odcinki(gora, s.znane), odcinki(dol, s.znane)
    w = np.r_[a, b]
    i = w[:, 0]
    return zdarzenia(
        w[:, 1], np.r_[np.ones(len(a)), -np.ones(len(b))], niewazne=w[:, 2],
        punkty={"początek": (s.t[i], s.c[i])},
    )  # fmt: skip


def _zmiany(kier: np.ndarray) -> np.ndarray:
    """Candles where the direction becomes the opposite one. The first direction ever is not a change."""
    return np.flatnonzero(np.r_[False, kier[1:] * kier[:-1] < 0]) if len(kier) else np.empty(0, np.int64)


def _nastepne(s: Swiece, i: np.ndarray) -> np.ndarray:
    """Close times of the following events; signals of these blocks end with the next one."""
    return np.r_[s.znane[i[1:]], NIGDY] if len(i) else i


# --- MACD


def macd(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    m, linia = linie_macd(s.c, p["szybka"], p["wolna"], p["linia"])
    x = przeciecia(m, linia)
    koniec = _pierwsze_po(x != 0, s.znane)
    if p["zero"] == "przed":
        x = np.where(x * m < 0, x, 0)
    return _z_atr(s, x, p, koniec)


def macd_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    m, linia = linie_macd(s.c, p["szybka"], p["wolna"], p["linia"])
    return Wyjscia.stany(s.znane, m < linia, m > linia)


# --- Supertrend


def _linie_supertrend(s: Swiece, p: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return linie_supertrend(s.h, s.l, s.c, atr(s.h, s.l, s.c, p["okres"]), p["razy"])


def supertrend(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    kier, dol, gora = _linie_supertrend(s, p)
    i = _zmiany(kier)
    k = kier[i]
    linia = np.where(k > 0, dol[i], gora[i])
    return _z_poziomem(s, i, k, linia, _nastepne(s, i), p["min_sl"], {"zmiana kierunku": (s.t[i], s.c[i])})


def supertrend_kierunek(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    kier = _linie_supertrend(s, p)[0]
    return _kontekst(s, kier > 0, kier < 0)


def supertrend_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    kier, dol, gora = _linie_supertrend(s, p)
    return _za_linia(s, kier, np.where(kier > 0, dol, gora))


def _za_linia(s: Swiece, kier: np.ndarray, linia: np.ndarray) -> Wyjscia:
    """Trailing SL on the line, and an exit when a candle turned the direction without touching it."""
    nan = np.nan
    return Wyjscia(
        s.znane, kier < 0, kier > 0, np.where(kier > 0, linia, nan), np.where(kier < 0, linia, nan)
    )


# --- Keltner


def _kanal_keltnera(s: Swiece, p: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    srodek = ema(s.c, p["srednia"])
    a = p["razy"] * atr(s.h, s.l, s.c, p["atr"])
    return srodek, (srodek - a).round(MIEJSCA), (srodek + a).round(MIEJSCA)


def keltner(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    _, dol, gora = _kanal_keltnera(s, p)
    znany = ~np.isnan(dol)
    poza = (s.c > gora + EPS).astype(np.int64) - (s.c < dol - EPS)
    przed = np.r_[0, poza[:-1]] if len(poza) else poza
    if p["tryb"] == "wybicie":
        # Before the first full channel nobody knows whether price was already outside.
        nowe = (poza != przed) & np.r_[False, znany[:-1]][: len(poza)]
        return _z_atr(s, np.where(nowe, poza, 0), p, _koniec(s, poza, poza <= 0, poza >= 0))
    x = np.where(poza == 0, -przed, 0)
    return _z_atr(s, x, p, _koniec(s, x, poza < 0, poza > 0))


def keltner_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    return _do_sredniej(s, _kanal_keltnera(s, p)[0], p["tryb"] == "powrot")


def _do_sredniej(s: Swiece, srednia: np.ndarray, przeciw: bool) -> Wyjscia:
    """Exit when the close gets to the other side of the average. `przeciw`: a long waits below it."""
    nad, pod = s.c > srednia + EPS, s.c < srednia - EPS
    return Wyjscia.stany(s.znane, nad, pod) if przeciw else Wyjscia.stany(s.znane, pod, nad)


# --- Ichimoku


def _ichimoku(s: Swiece, p: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Tenkan, Kijun, cloud edges and the side of the cloud on which the candle closed."""
    t, k, a, b = linie_ichimoku(s.h, s.l, p["tenkan"], p["kijun"], p["senkou"], p["przesuniecie"])
    dol, gora = np.minimum(a, b), np.maximum(a, b)
    return t, k, dol, gora, (s.c > gora + EPS).astype(np.int64) - (s.c < dol - EPS)


def ichimoku(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    t, kij, dol, gora, strona = _ichimoku(s, p)
    x = przeciecia(t, kij)
    koniec = _pierwsze_po(x != 0, s.znane)
    x = np.where(x == strona, x, 0)
    if p["chikou"] == "tak":
        # Chikou is today's close drawn back, so today it is compared with a candle that is long closed.
        n = p["przesuniecie"]
        puste = np.full(n, np.nan)
        h, l = (np.r_[puste, v][: len(v)] for v in (s.h, s.l))
        x = np.where(np.where(x > 0, s.c > h + EPS, s.c < l - EPS), x, 0)
    i = np.flatnonzero(x)
    k = x[i]
    sl = np.where(k > 0, dol[i], gora[i]) - k * BUFOR * atr(s.h, s.l, s.c, 14)[i]
    return _z_poziomem(s, i, k, sl, koniec[i], p["min_sl"], {"Tenkan przecina Kijun": (s.t[i], s.c[i])})


def ichimoku_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    t, k, *_ = _ichimoku(s, p)
    return Wyjscia.stany(s.znane, t < k, t > k)


def chmura(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    strona = _ichimoku(s, p)[-1]
    return _kontekst(s, strona > 0, strona < 0)


# --- Stochastic and CCI


def stochastic(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    kk, d = linie_stochastic(s.h, s.l, s.c, p["okres"], p["wygladzenie"], p["linia_d"])
    x = przeciecia(kk, d)
    i = np.flatnonzero(((x > 0) & (d < p["prog"])) | ((x < 0) & (d > 100 - p["prog"])))
    k, n = x[i], p["okres"]
    okna = i[:, None] + np.arange(1 - n, 1)
    ix = i - n + 1 + np.where(k > 0, s.l[okna].argmin(1), s.h[okna].argmax(1))
    skrajny = np.where(k > 0, s.l[ix], s.h[ix])
    return _z_poziomem(
        s, i, k, skrajny - k * BUFOR * atr(s.h, s.l, s.c, 14)[i],
        pierwsze_zamkniecie_za(s.c, s.znane, i + 1, skrajny, k), p["min_sl"],
        {"ekstremum": (s.t[ix], skrajny), "%K przecina %D": (s.t[i], s.c[i])},
    )  # fmt: skip


def stochastic_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    k, _ = linie_stochastic(s.h, s.l, s.c, p["okres"], p["wygladzenie"], p["linia_d"])
    return Wyjscia.stany(s.znane, k >= 100 - p["prog"], k <= p["prog"])


def sygnal_cci(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    v, prog = cci(s.h, s.l, s.c, p["okres"]), p["prog"]
    przed = np.r_[np.nan, v[:-1]] if len(v) else v
    if p["tryb"] == "wybicie":
        long, short = (przed <= prog) & (v > prog), (przed >= -prog) & (v < -prog)
        koniec = (v <= prog, v >= -prog)
    else:
        wewnatrz = np.abs(v) <= prog  # a jump to the other extreme is not a return
        long, short = (przed < -prog) & wewnatrz, (przed > prog) & wewnatrz
        koniec = (v < -prog, v > prog)
    x = long.astype(np.int64) - short
    return _z_atr(s, x, p, _koniec(s, x, *koniec))


def cci_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    v = cci(s.h, s.l, s.c, p["okres"])
    return Wyjscia.stany(s.znane, *((v <= 0, v >= 0) if p["tryb"] == "wybicie" else (v >= 0, v <= 0)))


# --- Parabolic SAR


def sar(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    kier, nast = linia_sar(s.h, s.l, p["krok"], p["maks"])
    i = _zmiany(kier)
    return _z_poziomem(
        s, i, kier[i], nast[i], _nastepne(s, i), p["min_sl"], {"zmiana kierunku": (s.t[i], s.c[i])}
    )


def sar_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    return _za_linia(s, *linia_sar(s.h, s.l, p["krok"], p["maks"]))


# --- Heikin-Ashi and KAMA as context


def _z_rzedu(znak: np.ndarray) -> np.ndarray:
    """Length of the run of equal signs that ends at each candle; 0 where the sign is 0."""
    if not len(znak):
        return np.empty(0, np.int64)
    n = np.arange(len(znak))
    start = np.maximum.accumulate(np.where(np.r_[True, znak[1:] != znak[:-1]], n, 0))
    return np.where(znak != 0, n - start + 1, 0)


def _znak(x: np.ndarray) -> np.ndarray:
    return (x > EPS).astype(np.int64) - (x < -EPS)


def heikin(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    ho, hc = swiece_ha(s.o, s.h, s.l, s.c)
    kolor = _znak(hc - ho)
    dosc = _z_rzedu(kolor) >= p["ile"]
    return _kontekst(s, dosc & (kolor > 0), dosc & (kolor < 0))


def kama(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    zmiana = np.diff(srednia_kaufmana(s.c, p["okres"]), prepend=np.nan)
    kier = _kierunek_kama(zmiana, float(p["filtr"]), ZMIAN_KAMA)
    return _kontekst(s, kier > 0, kier < 0)


# --- short returns: RSI(2), IBS, a series of closes


def rsi2(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    r = rsi(s.c, p["okres"])
    przed = np.r_[np.nan, r[:-1]] if len(r) else r
    prog = p["prog"]
    x = ((r < prog) & (przed >= prog)).astype(np.int64) - ((r > 100 - prog) & (przed <= 100 - prog))
    y = rsi2_wyjscia(s, p)
    return _z_atr(s, x, p, _koniec(s, x, y.long, y.short))


def rsi2_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    return _do_sredniej(s, sma(s.c, p["srednia"]), True)


def ibs(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    v = pozycja_zamkniecia(s.h, s.l, s.c)
    dol, gora = v <= p["prog"], v >= 100 - p["prog"]
    x = dol.astype(np.int64) - gora
    return _z_atr(s, x, p, _koniec(s, x, gora, dol))


def ibs_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    v = pozycja_zamkniecia(s.h, s.l, s.c)
    return Wyjscia.stany(s.znane, v >= 100 - p["prog"], v <= p["prog"])


def serie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    znak = _znak(np.diff(s.c, prepend=s.c[:1]))
    # Only the candle that completes the series: a longer one is still the same series.
    x = np.where(_z_rzedu(znak) == p["ile"], -znak if p["tryb"] == "przeciw" else znak, 0)
    y = serie_wyjscia(s, p)
    return _z_atr(s, x, p, _koniec(s, x, y.long, y.short))


def serie_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    return _do_sredniej(s, sma(s.c, p["srednia"]), p["tryb"] == "przeciw")


# --- register

DLUGIE = "Większa wartość daje rzadsze i późniejsze sygnały."
SL_ATR = Parametr(
    "sl_atr", "SL: ile razy ATR(14) od wejścia", 2.0, 0.5, 10, 0.5,
    podpowiedz="Większa wartość odsuwa SL: rzadziej trafiany, ale każda strata jest większa.",
)  # fmt: skip
MIN_SL = Parametr(
    "min_sl", "Najmniejszy SL", 10, 0, 200, jednostka="pipsów",
    podpowiedz="Sygnały z bliższym SL są pomijane, bo zjada je koszt transakcji.",
)  # fmt: skip
SUPERTREND = (
    Parametr("okres", "Okres ATR", 10, 2, 100, jednostka="świec", podpowiedz="Większa wartość wolniej dostosowuje linię do zmian zmienności."),
    Parametr("razy", "Odległość linii: ile razy ATR", 3.0, 0.5, 10, 0.5, podpowiedz="Większa wartość odsuwa linię od ceny, więc kierunek zmienia się rzadziej."),
)  # fmt: skip
ICHIMOKU = (
    Parametr("tenkan", "Tenkan", 9, 2, 100, jednostka="świec", podpowiedz=DLUGIE),
    Parametr("kijun", "Kijun", 26, 3, 200, jednostka="świec", podpowiedz=DLUGIE),
    Parametr("senkou", "Senkou B, wolna krawędź chmury", 52, 4, 400, jednostka="świec", podpowiedz="Większa wartość daje chmurę, która wolniej podąża za ceną."),
    Parametr("przesuniecie", "Przesunięcie chmury w przód", 26, 1, 100, jednostka="świec", podpowiedz="Większa wartość porównuje cenę ze starszą chmurą."),
)  # fmt: skip


def _rosnace(*klucze: str) -> Callable[[dict], None]:
    def sprawdz(p: dict) -> None:
        if any(p[a] >= p[b] for a, b in itertools.pairwise(klucze)):
            raise ValueError("Szybsza linia musi mieć mniej świec niż wolniejsza.")

    return sprawdz


def _krok_sar(p: dict) -> None:
    if p["krok"] > p["maks"]:
        raise ValueError("Krok przyspieszenia SAR nie może być większy niż największe przyspieszenie.")


def _opis_keltner(p: dict) -> str:
    kanal = f"kanału Keltnera (EMA {p['srednia']} ± {p['razy']:g} × ATR({p['atr']}))"
    if p["tryb"] == "wybicie":
        return f"świeca zamyka się nad górną linią {kanal}, a dla short pod dolną"
    return f"świeca zamyka się z powrotem wewnątrz {kanal} po zamknięciu pod nim (dla short nad nim)"


def _opis_cci(p: dict) -> str:
    if p["tryb"] == "wybicie":
        return f"CCI({p['okres']}) zamyka się nad {p['prog']} (dla short pod −{p['prog']})"
    return f"CCI({p['okres']}) zamyka się z powrotem nad −{p['prog']} (dla short pod {p['prog']})"


def _opis_ichimoku(p: dict) -> str:
    chikou = f", a zamknięcie jest wyżej niż szczyt świecy sprzed {p['przesuniecie']} świec" if p["chikou"] == "tak" else ""  # fmt: skip
    linie = f"Ichimoku({p['tenkan']}, {p['kijun']}, {p['senkou']}, {p['przesuniecie']})"
    return f"{linie}: Tenkan przecina Kijun w górę nad chmurą{chikou} (dla short odwrotnie)"


def _opis_serii(p: dict) -> str:
    w_dol = p["tryb"] == "przeciw"
    ile = f"{p['ile']} {odmien(p['ile'], 'zamknięcie', 'zamknięcia', 'zamknięć')} z rzędu"
    return f"{ile} w {'dół' if w_dol else 'górę'} (dla short w {'górę' if w_dol else 'dół'})"


SYGNAL = ("sygnal", "potwierdzenie")
OPIS_SL_ATR = "{sl_atr:g} × ATR(14) od wejścia"
# The stop follows the line only while the block decides about the exit, so it belongs to this sentence.
OPIS_TP_LINII = "brak, SL idzie za wskaźnikiem, a gdy wskaźnik zmieni kierunek, wychodzę"
SREDNIA_WYJSCIA = Parametr(
    "srednia", "Wyjście: średnia z ilu świec", 5, 2, 200, jednostka="świec",
    podpowiedz="Większa wartość dłużej trzyma pozycję.",
)  # fmt: skip

zarejestruj(Klocek(
    "macd", NURT, "MACD przecina linię sygnału", SYGNAL,
    (
        Parametr("szybka", "Szybka średnia EMA", 12, 2, 200, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("wolna", "Wolna średnia EMA", 26, 3, 400, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("linia", "Linia sygnału EMA", 9, 2, 100, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("zero", "Położenie względem zera", "dowolnie",
                 opcje=(("dowolnie", "po obu stronach zera"), ("przed", "long pod zerem, short nad zerem")),
                 podpowiedz="Warunek zostawia tylko przecięcia po ruchu przeciwnym do transakcji."),
        SL_ATR,
    ), macd,
    lambda p: f"MACD({p['szybka']}, {p['wolna']}, {p['linia']}) przecina linię sygnału w górę"
    + (" pod zerem" if p["zero"] == "przed" else "") + " (dla short odwrotnie)",
    macd_wyjscia, sprawdz=_rosnace("szybka", "wolna"), opis_sl=OPIS_SL_ATR,
    opis_tp="brak, wychodzę przy przeciwnym przecięciu MACD",
))  # fmt: skip
zarejestruj(Klocek(
    "supertrend", NURT, "Supertrend zmienia kierunek", SYGNAL, (*SUPERTREND, MIN_SL), supertrend,
    lambda p: f"świeca zamyka się nad linią Supertrend({p['okres']}, {p['razy']:g}) i zmienia jej kierunek na wzrostowy (dla short odwrotnie)",
    supertrend_wyjscia, kroczacy=lambda _: True, opis_sl="na linii Supertrend", opis_tp=OPIS_TP_LINII,
))  # fmt: skip
zarejestruj(Klocek(
    "supertrend_kierunek", NURT, "Kierunek Supertrend", ("kontekst",), SUPERTREND, supertrend_kierunek,
    lambda p: f"Supertrend({p['okres']}, {p['razy']:g}) jest wzrostowy (dla short spadkowy)",
))  # fmt: skip
zarejestruj(Klocek(
    "keltner", NURT, "Kanał Keltnera", SYGNAL,
    (
        Parametr("tryb", "Sygnał", "wybicie", opcje=(("wybicie", "zamknięcie poza kanałem"), ("powrot", "powrót do kanału")),
                 podpowiedz="Wybicie gra w stronę ruchu, a powrót przeciw niemu."),
        Parametr("srednia", "Środek: średnia EMA", 20, 2, 200, jednostka="świec", podpowiedz="Większa wartość daje kanał, który wolniej podąża za ceną."),
        Parametr("atr", "Okres ATR", 10, 2, 100, jednostka="świec", podpowiedz="Większa wartość wolniej zmienia szerokość kanału."),
        Parametr("razy", "Szerokość: ile razy ATR", 2.0, 0.5, 10, 0.25, podpowiedz="Większa wartość daje szerszy kanał i rzadsze sygnały."),
        SL_ATR,
    ), keltner, _opis_keltner, keltner_wyjscia, opis_sl=OPIS_SL_ATR,
    opis_tp="brak, wychodzę, gdy świeca zamknie się po drugiej stronie środka kanału",
))  # fmt: skip
zarejestruj(Klocek(
    "ichimoku", NURT, "Ichimoku: Tenkan przecina Kijun", SYGNAL,
    (
        *ICHIMOKU,
        Parametr("chikou", "Potwierdzenie linią Chikou", "nie", opcje=(("nie", "nie"), ("tak", "tak")),
                 podpowiedz="Warunek wymaga ceny wyższej niż szczyt świecy, nad którą rysuje się Chikou."),
        MIN_SL,
    ), ichimoku, _opis_ichimoku, ichimoku_wyjscia, sprawdz=_rosnace("tenkan", "kijun", "senkou"),
    opis_sl="za dalszą krawędzią chmury", opis_tp="brak, wychodzę przy przeciwnym przecięciu Tenkan i Kijun",
))  # fmt: skip
zarejestruj(Klocek(
    "chmura", NURT, "Cena nad chmurą Ichimoku", ("kontekst",), ICHIMOKU, chmura,
    lambda p: f"zamknięcie jest nad chmurą Ichimoku({p['tenkan']}, {p['kijun']}, {p['senkou']}, {p['przesuniecie']}) (dla short pod nią)",
    sprawdz=_rosnace("tenkan", "kijun", "senkou"),
))  # fmt: skip
zarejestruj(Klocek(
    "stochastic", NURT, "Stochastic zawraca ze strefy skrajnej", SYGNAL,
    (
        Parametr("okres", "Okres %K", 14, 3, 200, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("wygladzenie", "Wygładzenie %K", 3, 1, 50, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("linia_d", "Linia %D", 3, 2, 50, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("prog", "Próg wyprzedania (wykupienie = 100 − próg)", 20, 5, 45, podpowiedz="Większa wartość daje więcej sygnałów, ale po mniejszym cofnięciu."),
        MIN_SL,
    ), stochastic,
    lambda p: f"Stochastic({p['okres']}, {p['wygladzenie']}, {p['linia_d']}): %K przecina %D w górę, gdy %D jest pod {p['prog']} (dla short w dół nad {100 - p['prog']})",
    stochastic_wyjscia, opis_sl="za ostatnim ekstremum ceny", opis_tp="brak, wychodzę, gdy %K dojdzie do przeciwnej strefy",
))  # fmt: skip
zarejestruj(Klocek(
    "cci", NURT, "CCI przechodzi przez próg", SYGNAL,
    (
        Parametr("tryb", "Sygnał", "powrot", opcje=(("powrot", "powrót zza progu"), ("wybicie", "wyjście za próg")),
                 podpowiedz="Powrót gra przeciw ostatniemu ruchowi, a wyjście za próg w jego stronę."),
        Parametr("okres", "Okres CCI", 20, 3, 200, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("prog", "Próg", 100, 20, 400, podpowiedz="Większa wartość daje rzadsze sygnały po silniejszym ruchu."),
        SL_ATR,
    ), sygnal_cci, _opis_cci, cci_wyjscia, opis_sl=OPIS_SL_ATR, opis_tp="brak, wychodzę, gdy CCI dojdzie do zera",
))  # fmt: skip
zarejestruj(Klocek(
    "sar", NURT, "Parabolic SAR zmienia stronę", SYGNAL,
    (
        Parametr("krok", "Krok przyspieszenia", 0.02, 0.005, 0.2, 0.005, podpowiedz="Większa wartość szybciej przysuwa punkty do ceny, więc zmiany są częstsze."),
        Parametr("maks", "Największe przyspieszenie", 0.2, 0.02, 1, 0.01, podpowiedz="Większa wartość mocniej ściska SL w długim ruchu."),
        MIN_SL,
    ), sar,
    lambda p: f"punkty Parabolic SAR({p['krok']:g}, {p['maks']:g}) przechodzą pod cenę (dla short nad nią)",
    sar_wyjscia, kroczacy=lambda _: True, sprawdz=_krok_sar, opis_sl="na punkcie SAR", opis_tp=OPIS_TP_LINII,
))  # fmt: skip
zarejestruj(Klocek(
    "heikin", NURT, "Kolor świec Heikin-Ashi", ("kontekst",),
    (Parametr("ile", "Świece jednego koloru z rzędu", 3, 1, 50, podpowiedz="Większa wartość wymaga dłuższego ruchu bez cofnięcia."),), heikin,
    lambda p: f"kolejne świece Heikin-Ashi są wzrostowe, co najmniej {p['ile']} z rzędu (dla short spadkowe)",
))  # fmt: skip
zarejestruj(Klocek(
    "kama", NURT, "Kierunek średniej Kaufmana", ("kontekst",),
    (
        Parametr("okres", "Okres sprawności ruchu", 10, 2, 200, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("filtr", "Filtr: część zwykłej zmiany średniej", 0.1, 0, 5, 0.1, podpowiedz="Większa wartość rzadziej zmienia kierunek; 0 wyłącza filtr."),
    ), kama,
    lambda p: f"średnia Kaufmana KAMA({p['okres']}) rośnie (dla short spada)"
    + (f", bez zmian mniejszych niż {p['filtr']:g} zwykłej" if p["filtr"] else ""),
))  # fmt: skip
zarejestruj(Klocek(
    "rsi2", NURT, "RSI(2) Connorsa", SYGNAL,
    (
        Parametr("okres", "Okres RSI", 2, 2, 20, jednostka="świec", podpowiedz=DLUGIE),
        Parametr("prog", "Próg wyprzedania (wykupienie = 100 − próg)", 10, 1, 45, podpowiedz="Większa wartość daje więcej sygnałów, ale po mniejszym cofnięciu."),
        SREDNIA_WYJSCIA, SL_ATR,
    ), rsi2,
    lambda p: f"RSI({p['okres']}) zamyka się pod {p['prog']} (dla short nad {100 - p['prog']})",
    rsi2_wyjscia, opis_sl=OPIS_SL_ATR, opis_tp="brak, wychodzę po zamknięciu nad SMA {srednia} (dla short pod nią)",
))  # fmt: skip
zarejestruj(Klocek(
    "ibs", NURT, "IBS: zamknięcie na skraju świecy", SYGNAL,
    (Parametr("prog", "Skrajna część zakresu świecy", 20, 1, 45, jednostka="%", podpowiedz="Większa wartość daje więcej sygnałów po słabszym zamknięciu."), SL_ATR), ibs,
    lambda p: f"świeca zamyka się w dolnych {p['prog']}% swojego zakresu (dla short w górnych)",
    ibs_wyjscia, opis_sl=OPIS_SL_ATR, opis_tp="brak, wychodzę, gdy świeca zamknie się na przeciwnym skraju swojego zakresu",
))  # fmt: skip
zarejestruj(Klocek(
    "serie", NURT, "Kilka zamknięć z rzędu", SYGNAL,
    (
        Parametr("tryb", "Kierunek", "przeciw", opcje=(("przeciw", "przeciw serii"), ("za", "w stronę serii")),
                 podpowiedz="Przeciw serii liczy na odbicie, w stronę serii na dalszy ruch."),
        Parametr("ile", "Zamknięcia z rzędu", 3, 2, 15, podpowiedz="Większa wartość daje rzadsze sygnały po dłuższym ruchu."),
        SREDNIA_WYJSCIA, SL_ATR,
    ), serie, _opis_serii, serie_wyjscia, opis_sl=OPIS_SL_ATR,
    opis_tp="brak, wychodzę, gdy świeca zamknie się po drugiej stronie SMA {srednia}",
))  # fmt: skip
