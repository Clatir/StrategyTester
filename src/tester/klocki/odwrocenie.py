"""Return after a move that went too far, round numbers, the first pullback, and quiet or strong markets."""

from __future__ import annotations

import numpy as np
from numba import njit

from .. import czas
from ..silnik.stale import CENA, DYSTANS, NIGDY, R
from ..silnik.zlecenia import Wyjscia
from ..swiece import INTERWALY, DaneM1, Swiece, zloz
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import (
    BUFOR,
    EPS,
    MIEJSCA,
    NA_MIEJSCU,
    ZA_BLISKO,
    _wilder,
    atr,
    odcinki,
    pierwsze_zamkniecie_za,
    sma,
    ulamki,
)  # fmt: skip
from .wybicia import _kanal

NURT = "Powrót do średniej"


def _nastepna(stan: np.ndarray, od: np.ndarray, znane: np.ndarray) -> np.ndarray:
    """Close time of the first candle from index `od` in which `stan` is true."""
    n = len(stan)
    ktora = np.minimum.accumulate(np.where(stan, np.arange(n), n)[::-1])[::-1]
    return np.r_[znane, NIGDY][np.r_[ktora, n][od]]


def _stany(s: Swiece, long: np.ndarray, short: np.ndarray) -> Zdarzenia:
    """A context that lasts as long as its condition is true at every close."""
    a, b = odcinki(long, s.znane), odcinki(short, s.znane)
    w = np.r_[a, b]
    i = w[:, 0]
    return zdarzenia(
        w[:, 1], np.r_[np.ones(len(a)), -np.ones(len(b))], niewazne=w[:, 2],
        punkty={"początek": (s.t[i], s.c[i])},
    )  # fmt: skip


# --- Bollinger bands and the efficiency ratio ----------------------------------------------------------


@njit(cache=True)
def _odchylenie(c, n):
    w = np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        m = 0.0
        for j in range(i - n + 1, i + 1):
            m += c[j]
        m /= n
        k = 0.0
        for j in range(i - n + 1, i + 1):
            k += (c[j] - m) ** 2
        w[i] = np.sqrt(k / n)
    return w


@njit(cache=True)
def _sprawnosc(c, n):
    """Kaufman's efficiency ratio: distance covered by the path walked in `n` steps."""
    w = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        droga = 0.0
        for j in range(i - n + 1, i + 1):
            droga += abs(c[j] - c[j - 1])
        if droga > EPS:
            w[i] = abs(c[i] - c[i - n]) / droga
    return w


def bollinger(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    m, sd = sma(s.c, p["okres"]), _odchylenie(s.c, p["okres"]).round(MIEJSCA)
    sd[sd == 0] = np.nan
    z = ((s.c - m) / sd).round(MIEJSCA)
    a = atr(s.h, s.l, s.c, 14)
    czesci, za_srednia = [], 0
    for k in (1, -1):
        za = k * z <= -p["odchylenia"]
        poprz = np.r_[False, za[:-1]]
        if p["wejscie"] == "powrot":
            wraca = poprz & ~za & ~np.isnan(z)
            # The target is the average, so a jump straight beyond it leaves nothing to play for.
            minal = wraca & (k * (s.c - m) >= 0)
            za_srednia += int(minal.sum())
            i = np.flatnonzero(wraca & ~minal & ~np.isnan(a))
            niewazne = _nastepna(za, i + 1, s.znane)
        else:
            i = np.flatnonzero(za & ~poprz & ~np.isnan(np.r_[np.nan, z[:-1]]) & ~np.isnan(a))
            niewazne = np.full(len(i), NIGDY)
        czesci.append((i, np.full(len(i), k), niewazne))
    i, kier, niewazne = (np.concatenate(x) for x in zip(*czesci, strict=True))
    return zdarzenia(
        s.znane[i], kier, strefa_od=s.l[i], strefa_do=s.h[i], niewazne=niewazne,
        sl_typ=DYSTANS, sl=p["sl_atr"] * a[i],
        punkty={"wstęga": (s.t[i], m[i] - kier * p["odchylenia"] * sd[i]), "średnia": (s.t[i], m[i])},
        pominiete={"powrót od razu za średnią": za_srednia} if za_srednia else None,
    )  # fmt: skip


def bollinger_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    m = sma(s.c, p["okres"])
    return Wyjscia.stany(s.znane, s.c >= m, s.c <= m)


def konsolidacja(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    stan = _sprawnosc(s.c, p["okres"]).round(MIEJSCA) < p["prog"]
    return _stany(s, stan, stan)


# --- strength of a move: phi ---------------------------------------------------------------------------

OKNO_PHI = 250  # returns in the deviation that phi is measured in
DLUGOSC_PHI = 6  # the weights end after this many horizons; the squares left out are below 1e-7 of the sum
MAKS_PHI = 2.5


def _wagi(horyzont: int) -> np.ndarray:
    """Weights n * exp(-2n / T) scaled so that phi of independent returns has a variance of 1."""
    q = np.exp(-4 / horyzont)
    n = np.arange(1, DLUGOSC_PHI * horyzont + 1)
    return np.sqrt((1 - q) ** 3 / (q * (1 + q))) * n * np.exp(-2 * n / horyzont)


@njit(cache=True)
def _splot(r, w, okno):
    """Both sums are taken from their windows directly and always in the same order, so a value does not
    depend on where the data end. The deviation uses only returns up to its own candle."""
    x, f = np.full(len(r), np.nan), np.full(len(r), np.nan)
    for i in range(okno, len(r)):
        k = 0.0
        for j in range(i - okno + 1, i + 1):
            k += r[j] * r[j]
        if k > 0:
            x[i] = r[i] / np.sqrt(k / okno)
    for i in range(okno + len(w) - 1, len(r)):
        k = 0.0
        for n in range(len(w)):
            k += w[n] * x[i - n]
        f[i] = k
    return f


def _phi(c: np.ndarray, horyzont: int) -> np.ndarray:
    # The first return does not exist and no window reaches it.
    r = np.diff(np.log(c), prepend=np.log(c[:1]))
    return np.clip(_splot(r, _wagi(horyzont), OKNO_PHI), -MAKS_PHI, MAKS_PHI).round(MIEJSCA)


def przesada(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    f, a = _phi(s.c, p["horyzont"]), atr(s.h, s.l, s.c, 14)
    czesci = []
    for k in (1, -1):
        za = k * f < -p["prog"]
        i = np.flatnonzero(za & (np.r_[np.nan, k * f[:-1]] >= -p["prog"]))
        czesci.append((i, np.full(len(i), k), _nastepna(k * f >= 0, i + 1, s.znane)))
    i, kier, niewazne = (np.concatenate(x) for x in zip(*czesci, strict=True))
    return zdarzenia(
        s.znane[i], kier, strefa_od=s.l[i], strefa_do=s.h[i], niewazne=niewazne,
        sl_typ=DYSTANS, sl=p["sl_atr"] * a[i], punkty={"φ za progiem": (s.t[i], s.c[i])},
    )  # fmt: skip


def przesada_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    f = _phi(s.c, p["horyzont"])
    return Wyjscia.stany(s.znane, f >= 0, f <= 0)


def trend_phi(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    f = _phi(s.c, p["horyzont"])
    bez_przesady = np.abs(f) <= p["prog"]
    if p["tryb"] == "spokoj":
        return _stany(s, bez_przesady, bez_przesady)
    return _stany(s, bez_przesady & (f > 0), bez_przesady & (f < 0))


# --- round numbers -------------------------------------------------------------------------------------

PUNKTY = 10  # points in a pip; prices have one digit more than pips
ODSTEP = 2 * PUNKTY  # a waiting order and a target stand this far before a level
SPREAD_OD, SPREAD_DO = 16 * 60 + 45, 18 * 60  # bid falls here because the spread widens
WYJSCIE, WEJSCIE = 16 * 60, 18 * 60
KALENDARZ = 31 * czas.DOBA


def _punkty(cena: np.ndarray, pip: float) -> np.ndarray:
    """Prices as whole points. In floats 1.1000 is sometimes above and sometimes below 1.1000."""
    return np.rint(cena * round(PUNKTY / pip)).astype(np.int64)


@njit(cache=True)
def _za_poziomem(x, t, znane, hx, h_t, h_znane, siatka, bufor, najdalej, swiezosc):
    """Closes just beyond a level. Rows: candle, direction, level, last H1 candle closed before it.

    `x`, `hx`: closes in points. The level is fresh when `swiezosc` H1 candles closed on the other side
    before the signal candle opened (one that closes together with it would spoil its own signal), and
    none of the signal candles since the first of them has closed beyond the level yet.
    """
    w = np.empty((2 * len(x), 4), np.int64)
    ile = 0
    for i in range(1, len(x)):
        for k in (1, -1):
            c = k * x[i]
            poziom = (c - bufor) // siatka * siatka
            if c - poziom > najdalej or k * x[i - 1] - poziom >= bufor:
                continue
            j = np.searchsorted(h_znane, t[i], side="right")
            if j < swiezosc:
                continue
            swiezy = True
            for q in range(j - swiezosc, j):
                swiezy = swiezy and k * hx[q] < poziom
            q = i - 1
            while swiezy and q >= 0 and znane[q] > h_t[j - swiezosc]:
                swiezy = k * x[q] - poziom < bufor
                q -= 1
            if swiezy:
                w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3] = i, k, k * poziom, j - 1
                ile += 1
    return w[:ile]


@njit(cache=True)
def _dotkniecia(x, t, pomin, h_t, h_znane, siatka, odstep, swiezosc):
    """First minutes in which price rising to a level comes within `odstep` of it.

    First: no minute since the start of the last `swiezosc` closed H1 candles has been there. Minutes in
    `pomin` neither touch a level nor use it up. Rows: minute, level, last closed H1 candle.
    """
    w = np.empty((len(x), 3), np.int64)
    kolejka = np.empty(len(x), np.int64)  # minutes with falling highs: the first one is the highest
    ile, a, b, j, od = 0, 0, 0, 0, 0
    for i in range(len(x)):
        while j < len(h_znane) and h_znane[j] <= t[i]:
            j += 1
        if pomin[i]:
            continue
        if j >= swiezosc:
            while t[od] < h_t[j - swiezosc]:
                od += 1
            while a < b and kolejka[a] < od:
                a += 1
            if a < b:
                poziom = ((x[kolejka[a]] + odstep) // siatka + 1) * siatka
                if x[i] >= poziom - odstep:
                    w[ile, 0], w[ile, 1], w[ile, 2] = i, poziom, j - 1
                    ile += 1
        while a < b and x[kolejka[b - 1]] <= x[i]:
            b -= 1
        kolejka[b] = i
        b += 1
    return w[:ile]


def _z_siatki(s: Swiece, m1: DaneM1, p: dict, obok: int) -> Zdarzenia:
    """`obok`: how many points above the round prices the levels lie."""
    h1 = zloz(m1, "H1")
    skala = round(PUNKTY / s.pip)
    siatka, bufor, najdalej = (round(p[k] * PUNKTY) for k in ("siatka", "bufor", "najdalej"))
    za = p["tryb"] == "za"
    if za:
        w = _za_poziomem(
            _punkty(s.c, s.pip) - obok, s.t, s.znane, _punkty(h1.c, s.pip) - obok, h1.t, h1.znane,
            siatka, bufor, najdalej, p["swiezosc"],
        )  # fmt: skip
        i, kier, poziom, j = w.T
        znane, od = s.znane[i], i + 1
    else:
        minuta = czas.minuta_doby(m1.t)
        pomin = (minuta >= SPREAD_OD) & (minuta < SPREAD_DO)
        gora, dol = (
            _dotkniecia(x, m1.t, pomin, h1.t, h1.znane, siatka, ODSTEP, p["swiezosc"])
            for x in (_punkty(m1.h, s.pip) - obok, obok - _punkty(m1.l, s.pip))
        )
        i, j = np.r_[gora[:, 0], dol[:, 0]], np.r_[gora[:, 2], dol[:, 2]]
        kier = np.r_[-np.ones(len(gora), np.int64), np.ones(len(dol), np.int64)]
        poziom = np.r_[gora[:, 1], -dol[:, 1]]
        znane = m1.t[i] + 60
        # The candle in which price came to the level may already close beyond it.
        od = np.searchsorted(s.znane, znane)
    poziom = poziom + obok
    cena = poziom / skala
    limit = np.full(len(i), np.nan) if za else (poziom + kier * ODSTEP) / skala
    blisko = s.c[i] if za else limit
    dystans = np.maximum(p["sl_pipsy"] * s.pip, p["sl_atr"] * atr(h1.h, h1.l, h1.c, 14)[j])
    do_poziomu = p["cel"] == "poziom"
    z = zdarzenia(
        znane, kier, strefa_od=np.minimum(cena, blisko), strefa_do=np.maximum(cena, blisko),
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, od, cena, kier),
        sl=cena - kier * dystans, limit=limit,
        tp_typ=CENA if do_poziomu else R,
        tp1=(poziom + kier * (siatka - ODSTEP)) / skala if do_poziomu else p["tp_r"],
        punkty={"poziom": (s.t[i] if za else m1.t[i], cena)},
    )  # fmt: skip
    return z.wybierz(~np.isnan(z.sl))


def okragle(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    return _z_siatki(s, m1, p, 0)


def losowe_okragle(s: Swiece, m1: DaneM1, p: dict, los: int) -> Zdarzenia:
    if los == NA_MIEJSCU:
        return okragle(s, m1, p)
    # One number for the whole history: levels that move from day to day would not be a grid. Never zero,
    # because then the strategy would be compared with itself.
    ulamek = float(ulamki(los, np.zeros(1, np.int64))[0])
    return _z_siatki(s, m1, p, 1 + int(ulamek * (round(p["siatka"] * PUNKTY) - 1)))


def okragle_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    """Closed from 16:00 to 18:00 New York time. Known from the calendar, so it reaches beyond the data."""
    if p["wyjscie"] == "brak" or not len(s):
        return Wyjscia.brak()
    a, b = int(s.t[0]), int(s.znane[-1]) + KALENDARZ
    dni = np.arange(*(czas.lokalny(np.array([a, b])) // czas.DOBA + (0, 1))) * czas.DOBA
    t = czas.z_lokalnego((dni[:, None] + np.array([WYJSCIE, WEJSCIE]) * czas.MINUTA).ravel())
    t = np.r_[a, t[(t > a) & (t <= b)]]
    minuta = czas.minuta_doby(t)
    stan = (minuta >= WYJSCIE) & (minuta < WEJSCIE)
    return Wyjscia.stany(t, stan, stan)


# --- strength of the trend and the first pullback ------------------------------------------------------


def _adx(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """ADX, +DI and -DI by Wilder. NaN before enough candles are known and when nothing has moved."""
    if not len(c):
        return np.empty(0), np.empty(0), np.empty(0)
    # Rounded, so that a candle that goes equally far both ways shows no direction.
    gora, dol = np.diff(h, prepend=h[:1]).round(MIEJSCA), -np.diff(l, prepend=l[:1]).round(MIEJSCA)
    pc = np.r_[c[:1], c[:-1]]
    tr = _wilder(np.maximum(h, pc) - np.minimum(l, pc), n, 1)
    tr[tr < EPS] = np.nan
    plus = 100 * _wilder(np.where((gora > dol) & (gora > 0), gora, 0.0), n, 1) / tr
    minus = 100 * _wilder(np.where((dol > gora) & (dol > 0), dol, 0.0), n, 1) / tr
    suma = plus + minus
    # A missing value would stay in the recursion for good, so it counts as no direction.
    dx = np.where(suma > EPS, 100 * np.abs(plus - minus) / np.where(suma > EPS, suma, 1), 0.0)
    adx = np.where(np.isnan(tr), np.nan, _wilder(dx, n, n))
    return adx.round(MIEJSCA), plus.round(MIEJSCA), minus.round(MIEJSCA)


@njit(cache=True)
def _ema_rek(x, n):
    w = np.full(len(x), np.nan)
    if len(x) >= n:
        w[n - 1] = x[:n].mean()
        for i in range(n, len(x)):
            w[i] = w[i - 1] + 2 / (n + 1) * (x[i] - w[i - 1])
    return w


def _ema(x: np.ndarray, n: int) -> np.ndarray:
    return _ema_rek(x, n).round(MIEJSCA)


def sila_trendu(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    a, plus, minus = _adx(s.h, s.l, s.c, p["okres"])
    if p["tryb"] == "slaby":
        return _stany(s, a < p["prog"], a < p["prog"])
    return _stany(s, (a > p["prog"]) & (plus > minus), (a > p["prog"]) & (minus > plus))


ROSNIE = 3  # ADX is compared with its value this many candles earlier


@njit(cache=True)
def _cofniecia(h, l, ema, adx, plus, minus, prog, seria, na_szczycie):
    """Candles that come back to the average after at least `seria` candles away from it.

    `na_szczycie`: the trend is judged at the furthest price of the series, because the pullback itself
    lowers ADX. That can be the pullback candle itself, when it made the furthest price before it came
    back. Otherwise at the candle of the pullback.
    Rows: candle, direction, candle of the furthest price since the series began.
    """
    w = np.empty((2 * len(h), 3), np.int64)
    ile = 0
    for k in (1, -1):
        zly, dobry = (l, h) if k > 0 else (h, l)
        n, szczyt = 0, -1
        for i in range(len(h)):
            if np.isnan(ema[i]):
                continue
            if szczyt < 0 or n == 0 or k * (dobry[i] - dobry[szczyt]) > 0:
                szczyt = i
            if k * (zly[i] - ema[i]) > EPS:
                n += 1
                continue
            g = szczyt if na_szczycie else i
            silny = (
                g >= ROSNIE and adx[g] > prog and adx[g] > adx[g - ROSNIE] and k * (plus[g] - minus[g]) > 0
            )
            if n >= seria and silny:
                w[ile, 0], w[ile, 1], w[ile, 2] = i, k, szczyt
                ile += 1
            n = 0
    return w[:ile]


@njit(cache=True)
def _wybicia_po(i, kier, poziom, do, c, znane, sh, sl, t, h, l, pomin):
    """First minute beyond `poziom` before `do`, unless a candle closes beyond the pullback first.

    Returns the minute (-1: none) and the furthest price against the trade from the pullback until then.
    """
    w, skraj = np.full(len(i), -1), np.empty(len(i))
    for a in range(len(i)):
        k = kier[a]
        zly, mz, md = (sl, l, h) if k > 0 else (sh, h, l)
        dno = zly[i[a]]
        x, q = dno, i[a] + 1
        for m in range(np.searchsorted(t, znane[i[a]]), len(t)):
            if t[m] >= do[a]:
                break
            zywy = True
            while q < len(znane) and znane[q] <= t[m]:
                zywy = zywy and k * (c[q] - dno) >= -EPS
                q += 1
            if not zywy:
                break
            if k * (mz[m] - x) < 0:
                x = mz[m]
            if not pomin[m] and k * (md[m] - poziom[a]) > EPS:
                w[a] = m
                break
        skraj[a] = x
    return w, skraj


@njit(cache=True)
def _zamkniecia_nad(i, kier, do, c, ema, znane, sh, sl):
    """First candle from the pullback on that closes back beyond the average, and the furthest price."""
    w, skraj = np.full(len(i), -1), np.empty(len(i))
    for a in range(len(i)):
        k = kier[a]
        zly = sl if k > 0 else sh
        dno = x = zly[i[a]]
        for q in range(i[a], len(c)):
            if znane[q] > do[a] or k * (c[q] - dno) < -EPS:
                break
            if k * (zly[q] - x) < 0:
                x = zly[q]
            if k * (c[q] - ema[q]) > EPS:
                w[a] = q
                break
        skraj[a] = x
    return w, skraj


def cofniecie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    ema = _ema(s.c, p["srednia"])
    i, k, szczyt = _cofniecia(
        s.h, s.l, ema, *_adx(s.h, s.l, s.c, 14), float(p["adx"]), p["seria"], p["ocena"] == "szczyt"
    ).T
    zapas = BUFOR * atr(s.h, s.l, s.c, 14)[i]
    do = czas.dodaj_minuty_rynku(s.znane[i], p["czekaj"] * INTERWALY[s.interwal] // 60)
    if p["wejscie"] == "wybicie":
        poziom = np.where(k > 0, s.h[i], s.l[i]) + k * zapas
        minuta = czas.minuta_doby(m1.t)
        pomin = (minuta >= SPREAD_OD) & (minuta < SPREAD_DO)
        m, skraj = _wybicia_po(i, k, poziom, do, s.c, s.znane, s.h, s.l, m1.t, m1.h, m1.l, pomin)
    else:
        m, skraj = _zamkniecia_nad(i, k, do, s.c, ema, s.znane, s.h, s.l)
        poziom = s.c[m]
    jest = m >= 0
    sl = skraj - k * zapas
    ryzyko = k * (poziom - sl)
    dobre = ryzyko >= p["min_sl"] * s.pip - EPS
    ile = int((jest & ~dobre).sum())
    m, i, k, szczyt, poziom, sl, ryzyko = (x[jest & dobre] for x in (m, i, k, szczyt, poziom, sl, ryzyko))
    kiedy, znane = (s.t[m], s.znane[m]) if p["wejscie"] == "zamkniecie" else (m1.t[m], m1.t[m] + 60)
    dno, cel = np.where(k > 0, s.l[i], s.h[i]), np.where(k > 0, s.h[szczyt], s.l[szczyt])
    daleko = k * (cel - poziom) >= ryzyko - EPS
    return zdarzenia(
        znane, k, strefa_od=np.minimum(dno, poziom), strefa_do=np.maximum(dno, poziom),
        # In the candle of the break also its own close counts.
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, np.searchsorted(s.znane, znane), dno, k),
        sl=sl, tp_typ=np.where(daleko, CENA, R), tp1=np.where(daleko, cel, p["tp_r"]),
        punkty={"szczyt": (s.t[szczyt], cel), "cofnięcie": (s.t[i], dno), "wejście": (kiedy, poziom)},
        pominiete={ZA_BLISKO: ile} if ile else None,
    )  # fmt: skip


def cofniecie_wyjscia(s: Swiece, p: dict) -> Wyjscia:
    n = int(p["kroczacy"])
    return Wyjscia.kroczacy(s.znane, _kanal(s.l, n, False), _kanal(s.h, n, True)) if n else Wyjscia.brak()


def _swiec(n: int) -> str:
    return f"{n} {'świecy' if n == 1 else 'świec'}"


SL_ATR = "{sl_atr:g} × ATR(14) od wejścia"
PRZY_SREDNIEJ = "brak, wychodzę, gdy świeca zamknie się po drugiej stronie średniej"


def _ile_atr(domyslna: float) -> Parametr:
    return Parametr("sl_atr", "SL: ile razy ATR(14) od wejścia", domyslna, 0.5, 10, 0.5,
                    podpowiedz="Większa wartość: SL dalej, rzadziej trafiany, ale strata obejmuje większy ruch.")  # fmt: skip


def _horyzont(domyslny: int) -> Parametr:
    return Parametr("horyzont", "Horyzont φ", domyslny, 4, 260, jednostka="świec",
                    podpowiedz="Większa wartość: φ mierzy dłuższy ruch, a pierwszych sygnałów trzeba dłużej czekać.")  # fmt: skip


zarejestruj(Klocek(
    "bollinger", NURT, "Wstęga Bollingera", ("sygnal", "potwierdzenie"),
    (
        Parametr("okres", "Długość średniej", 20, 3, 400, jednostka="świec",
                 podpowiedz="Większa wartość: wolniejsza średnia, mniej sygnałów i dalsza droga do wyjścia."),
        Parametr("odchylenia", "Szerokość wstęgi", 2.0, 0.5, 5, 0.1, jednostka="× odchylenie",
                 podpowiedz="Większa wartość: tylko bardziej skrajne ceny dają sygnał, więc jest ich mniej."),
        Parametr("wejscie", "Sygnał", "powrot", opcje=(("powrot", "po powrocie do wstęgi"), ("od_razu", "od razu po wyjściu za wstęgę")),
                 podpowiedz="Powrót czeka, aż ruch przygaśnie; sygnał od razu łapie lepszą cenę, ale częściej staje przeciw trendowi."),
        _ile_atr(2.0),
    ),
    bollinger,
    lambda p: (
        f"cena zamyka się z powrotem nad dolną wstęgą Bollingera ({p['okres']} świec, {p['odchylenia']:g} × odchylenie), ale jeszcze pod średnią (dla short pod górną i nad średnią)"
        if p["wejscie"] == "powrot"
        else f"cena zamyka się pod dolną wstęgą Bollingera ({p['okres']} świec, {p['odchylenia']:g} × odchylenie; dla short nad górną)"
    ),
    bollinger_wyjscia, opis_sl=SL_ATR, opis_tp=PRZY_SREDNIEJ,
))  # fmt: skip
zarejestruj(Klocek(
    "konsolidacja", NURT, "Konsolidacja (cena krąży w miejscu)", ("kontekst",),
    (
        Parametr("okres", "Z ilu świec", 10, 3, 200, jednostka="świec",
                 podpowiedz="Większa wartość: ocena z dłuższego czasu, zmienia się rzadziej."),
        Parametr("prog", "Największa sprawność ruchu", 0.3, 0.05, 0.95, 0.05,
                 podpowiedz="Większa wartość: łagodniejszy filtr; 1 to ruch prosto przed siebie, 0 to powrót do punktu wyjścia."),
    ),
    konsolidacja,
    lambda p: f"cena krąży w miejscu: po {p['okres']} świecach odeszła o mniej niż {p['prog'] * 100:g}% drogi, którą przeszła",
))  # fmt: skip
zarejestruj(Klocek(
    "przesada", NURT, "Powrót po zbyt silnym ruchu (φ)", ("sygnal", "potwierdzenie"),
    (
        _horyzont(12),
        Parametr("prog", "Próg przesady", 1.9, 0.5, 2.4, 0.1,
                 podpowiedz="Większa wartość: sygnał dopiero po silniejszym ruchu, więc rzadziej. φ mieści się między −2,5 a 2,5."),
        _ile_atr(2.5),
    ),
    przesada,
    lambda p: f"zbyt silny spadek: siła ruchu φ z horyzontu {p['horyzont']} świec schodzi poniżej −{p['prog']:g} (dla short zbyt silny wzrost: φ przekracza {p['prog']:g})",
    przesada_wyjscia, opis_sl=SL_ATR, opis_tp="brak, wychodzę, gdy φ wróci do zera",
))  # fmt: skip
zarejestruj(Klocek(
    "trend_phi", NURT, "Trend bez przesady (φ)", ("kontekst",),
    (
        _horyzont(64),
        Parametr("prog", "Granica przesady", 1.9, 0.5, 2.5, 0.1,
                 podpowiedz="Większa wartość: dopuszcza silniejszy trend; 2,5 wyłącza granicę."),
        Parametr("tryb", "Kierunek", "zgodny", opcje=(("zgodny", "tylko w stronę trendu"), ("spokoj", "w obie strony")),
                 podpowiedz="W obie strony: sprawdza tylko, czy trend nie jest zbyt silny."),
    ),
    trend_phi,
    lambda p: (
        f"trend jest wzrostowy, ale bez przesady: siła ruchu φ z horyzontu {p['horyzont']} świec jest dodatnia i nie większa niż {p['prog']:g} (dla short odwrotnie)"
        if p["tryb"] == "zgodny"
        else f"trend nie jest zbyt silny w żadną stronę: siła ruchu φ z horyzontu {p['horyzont']} świec leży między −{p['prog']:g} a {p['prog']:g}"
    ),
))  # fmt: skip


def _okragle_strefa(p: dict) -> None:
    if p["bufor"] >= p["najdalej"]:
        raise ValueError("Okrągłe poziomy: „od” musi być mniejsze niż „do”.")


def _okragle_opis(p: dict) -> str:
    poziom, swiezy = (
        f"okrągł{{}} poziom{{}} (co {p['siatka']} pipsów)",
        f"od co najmniej {p['swiezosc']} świec H1",
    )
    if p["tryb"] == "za":
        return (
            f"cena zamyka się {p['bufor']:g}–{p['najdalej']:g} pipsów nad {poziom.format('ym', 'em')}, "
            f"pod którym była {swiezy} (dla short pod poziomem)"
        )
    return (
        f"cena z góry dochodzi na 2 pipsy do {poziom.format('ego', 'u')}, którego nie dotknęła {swiezy}; "
        f"zlecenie czeka tam na odbicie (dla short cena dochodzi z dołu)"
    )


def _okragle_tp(p: dict) -> str:
    cel = "2 pipsy przed następnym okrągłym poziomem" if p["cel"] == "poziom" else f"{p['tp_r']:g} × ryzyko"
    return cel if p["wyjscie"] == "brak" else f"{cel}, a najpóźniej o 16:00 NY zamykam pozycję"


zarejestruj(Klocek(
    "okragle", "Poziomy", "Okrągłe poziomy", ("sygnal", "potwierdzenie"),
    (
        Parametr("tryb", "Gra", "za", opcje=(("za", "za ruchem, gdy cena minie poziom"), ("odbicie", "odbicie od poziomu")),
                 podpowiedz="Za ruchem liczy na zlecenia SL tuż za poziomem, odbicie na zlecenia TP na samym poziomie."),
        Parametr("siatka", "Odstęp poziomów", 100, 10, 1000, 10, jednostka="pipsów",
                 podpowiedz="Mniejsza wartość: więcej poziomów i sygnałów, ale mniej okrągłe liczby."),
        Parametr("swiezosc", "Poziom nieprzebity zamknięciem od", 24, 2, 500, jednostka="świec H1",
                 podpowiedz="Większa wartość: tylko poziomy, przy których ceny dawno nie było."),
        Parametr("bufor", "Zamknięcie za poziomem od", 5.0, 0, 100, 0.5, jednostka="pipsów",
                 podpowiedz="Większa wartość: mniej fałszywych przebić, ale gorsza cena wejścia. Działa tylko przy grze za ruchem."),
        Parametr("najdalej", "Zamknięcie za poziomem do", 20.0, 1, 200, 0.5, jednostka="pipsów",
                 podpowiedz="Większa wartość: dopuszcza wejście, gdy cena zdążyła odejść dalej. Działa tylko przy grze za ruchem."),
        Parametr("sl_pipsy", "SL: najmniej za poziomem", 10.0, 10, 200, 0.5, jednostka="pipsów",
                 podpowiedz="Większa wartość: SL dalej od poziomu. Mniej niż 10 pipsów zjadłyby koszty."),
        Parametr("sl_atr", "SL: ile razy ATR(14) z H1 za poziomem", 0.5, 0, 10, 0.1,
                 podpowiedz="Większa wartość: przy zmiennym rynku SL odsuwa się dalej; liczy się dalszy z dwóch."),
        Parametr("cel", "TP", "r", opcje=(("r", "wielokrotność ryzyka"), ("poziom", "2 pipsy przed następnym poziomem")),
                 podpowiedz="Następny poziom to miejsce, w którym inni zamykają zyskowne pozycje."),
        Parametr("tp_r", "TP: ile razy ryzyko", 1.5, 0.1, 20, 0.5,
                 podpowiedz="Większa wartość: większy zysk, ale rzadziej osiągany. Działa tylko przy TP z ryzyka."),
        Parametr("wyjscie", "Zamknięcie pozycji", "16", opcje=(("16", "o 16:00 NY"), ("brak", "bez stałej godziny")),
                 podpowiedz="Efekt zleceń przy poziomie trwa godziny, nie dni."),
    ),
    okragle, _okragle_opis, okragle_wyjscia, sprawdz=_okragle_strefa, losowy=losowe_okragle,
    opis_sl="za poziomem: {sl_pipsy:g} pipsów albo {sl_atr:g} × ATR(14) z H1, zależnie co dalej",
    opis_tp=_okragle_tp,
))  # fmt: skip
zarejestruj(Klocek(
    "sila_trendu", "Podążanie za trendem", "Siła trendu (ADX)", ("kontekst",),
    (
        Parametr("tryb", "Rynek", "silny", opcje=(("silny", "silny trend w stronę transakcji"), ("slaby", "brak trendu, w obie strony")),
                 podpowiedz="Silny pasuje do gry z trendem, słaby do gry na powrót."),
        Parametr("prog", "Próg ADX", 25.0, 5, 80, 1,
                 podpowiedz="Większa wartość: mniej rynków uznanych za silny trend, a więcej za słaby."),
        Parametr("okres", "Okres ADX", 14, 2, 100, jednostka="świec",
                 podpowiedz="Większa wartość: ADX reaguje wolniej i rzadziej zmienia zdanie."),
    ),
    sila_trendu,
    lambda p: (
        f"ADX({p['okres']}) jest wyższy niż {p['prog']:g} i trend idzie w stronę transakcji (+DI nad −DI, dla short odwrotnie)"
        if p["tryb"] == "silny"
        else f"nie ma wyraźnego trendu: ADX({p['okres']}) jest niższy niż {p['prog']:g}"
    ),
))  # fmt: skip


def _cofniecie_opis(p: dict) -> str:
    jak = (
        f"i w ciągu {_swiec(p['czekaj'])} przebija jej szczyt"
        if p["wejscie"] == "wybicie"
        else f"i w ciągu {_swiec(p['czekaj'])} zamyka się z powrotem nad średnią"
    )
    kiedy = "na szczycie ruchu" if p["ocena"] == "szczyt" else "także w świecy cofnięcia"
    return (
        f"w silnym trendzie wzrostowym ({kiedy} ADX(14) jest powyżej {p['adx']:g} i rośnie) cena pierwszy raz od co najmniej {p['seria']} świec "
        f"wraca do średniej EMA {p['srednia']} {jak} (dla short odwrotnie)"
    )


def _cofniecie_tp(p: dict) -> str:
    kroczacy = f"; SL przesuwam za dołek z ostatnich {_swiec(p['kroczacy'])}" if p["kroczacy"] else ""
    return f"szczyt sprzed cofnięcia, a gdy jest bliżej niż SL: {p['tp_r']:g} × ryzyko{kroczacy}"


zarejestruj(Klocek(
    "cofniecie", "Podążanie za trendem", "Pierwsze cofnięcie do średniej", ("sygnal", "potwierdzenie"),
    (
        Parametr("adx", "Najmniejszy ADX(14)", 30.0, 5, 80, 1,
                 podpowiedz="Większa wartość: tylko bardzo silne trendy, więc mniej sygnałów."),
        Parametr("ocena", "ADX oceniany", "szczyt", opcje=(("szczyt", "na szczycie ruchu"), ("cofniecie", "w świecy cofnięcia")),
                 podpowiedz="Samo cofnięcie obniża ADX, więc ocena w świecy cofnięcia daje kilka razy mniej sygnałów."),
        Parametr("srednia", "Średnia EMA", 20, 3, 400, jednostka="świec",
                 podpowiedz="Większa wartość: cofnięcie musi być głębsze."),
        Parametr("seria", "Ile świec bez dotknięcia średniej", 10, 1, 200, jednostka="świec",
                 podpowiedz="Większa wartość: ruch przed cofnięciem musi trwać dłużej."),
        Parametr("czekaj", "Ile świec czekać na wejście", 3, 1, 50, jednostka="świec",
                 podpowiedz="Większa wartość: więcej sygnałów, ale także spóźnione."),
        Parametr("wejscie", "Wejście", "wybicie", opcje=(("wybicie", "po przebiciu szczytu świecy cofnięcia"), ("zamkniecie", "po zamknięciu z powrotem nad średnią")),
                 podpowiedz="Zamknięcie nad średnią daje zwykle wcześniejsze wejście i bliższy SL."),
        Parametr("tp_r", "TP, gdy szczyt jest za blisko", 2.0, 0.5, 20, 0.5, jednostka="× ryzyko",
                 podpowiedz="Działa, gdy do szczytu sprzed cofnięcia jest mniej niż do SL."),
        Parametr("min_sl", "Najmniejszy SL", 10.0, 0, 200, 1, jednostka="pipsów",
                 podpowiedz="Układ z bliższym SL jest pomijany, bo zjadłyby go koszty."),
        Parametr("kroczacy", "Kroczący SL za dołkiem z ostatnich", 0, 0, 200, jednostka="świec",
                 podpowiedz="Większa wartość: SL podąża wolniej; 0 wyłącza."),
    ),
    cofniecie, _cofniecie_opis, cofniecie_wyjscia, kroczacy=lambda p: p["kroczacy"] > 0,
    opis_sl="za dołkiem cofnięcia (dla short za szczytem)",
    opis_tp=_cofniecie_tp,
))  # fmt: skip
