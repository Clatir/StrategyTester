"""Fibonacci geometry as described by one Polish educator: equal waves, overbalance, clusters of levels.

Sources, and every number that the recordings leave open, are listed in badania/fijolek/docs/protokol.md.
All layouts are read from one zigzag. The newest pivot is called C; price then has to come to a level D
on the other side of it. Prices are multiplied by the direction, so one formula serves long and short.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numba import njit

from ..silnik.stale import R
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import BUFOR, EPS, atr, odcinki, pierwsze_zamkniecie_za, pierwszy_dotyk, swingi

NURT = "Geometria Fibonacciego"
ILE_PUNKTOW = 12  # how far back the largest correction of a trend is looked for
ODBICIE = 0.5  # the second test counts after a close this part of ATR(14) away from the level
WEWNETRZNE = (0.5, 0.618)
ZEWNETRZNE = (1.272, 1.618)
BLISKO_POZIOMU = 8.0  # pips between the turn and the level that a missed signal stood at
KLASTRY = ((0.618, 0.382), (0.618, 0.5), (0.5, 0.382))  # small move, large move; strongest first


@njit(cache=True)
def _zygzak(h, l, h_t, l_t, a, sw, p, min_atr, ile):
    """Alternating pivots as they were known at the confirmation of each new one.

    Rows: confirming candle, +1 when the newest pivot is a high, then candles of the pivots, newest first
    (-1: none). A wave shorter than `min_atr` x ATR is no wave. A further swing of the same kind moves the
    newest pivot, which gives a new row. A candle that is both a high and a low is read in the order of its
    minutes; when both fall in one minute, only the high counts.
    """
    w = np.full((len(sw), ile + 2), -1, np.int64)
    n = 0
    pkt = np.empty(len(sw), np.int64)
    m, typ = 0, 0
    prog = 0.0  # furthest swing against the newest pivot, too short so far to be a pivot itself
    for q in range(len(sw)):
        i, s = sw[q, 0], sw[q, 1]
        druga = q > 0 and sw[q - 1, 0] == i
        if druga or (q + 1 < len(sw) and sw[q + 1, 0] == i):
            if h_t[i] == l_t[i] and druga:
                continue
            if l_t[i] < h_t[i]:
                s = -s  # rows hold the high first
        if i + p >= len(h) or np.isnan(a[i + p]):
            continue
        cena = h[i] if s > 0 else l[i]
        if m:
            ost = h[pkt[m - 1]] if typ > 0 else l[pkt[m - 1]]
            if s == typ:
                if s * (cena - ost) <= 0:
                    continue
                m -= 1
            else:
                if s * (cena - prog) <= 0:
                    continue
                prog = cena
                # Beyond the pivot before the newest one it counts whatever its length: ATR has only grown.
                przebity = m > 1 and s * (cena - (h[pkt[m - 2]] if s > 0 else l[pkt[m - 2]])) > 0
                if not przebity and s * (cena - ost) < min_atr * a[i + p]:
                    continue
        pkt[m] = i
        m, typ, prog = m + 1, s, cena
        w[n, 0], w[n, 1] = i + p, s
        for j in range(min(ile, m)):
            w[n, 2 + j] = pkt[m - 1 - j]
        n += 1
    return w[:n]


@dataclass(frozen=True)
class _Punkty:
    """`v[:, j]`: price of the j-th newest pivot times the direction, NaN when there is none."""

    znany: np.ndarray  # candle that confirms the newest pivot
    k: np.ndarray
    i: np.ndarray
    v: np.ndarray

    def wybierz(self, m: np.ndarray) -> _Punkty:
        return _Punkty(self.znany[m], self.k[m], self.i[m], self.v[m])


def _punkty(s: Swiece, a: np.ndarray, p: dict) -> _Punkty:
    w = _zygzak(
        s.h,
        s.l,
        s.h_t,
        s.l_t,
        a,
        swingi(s.h, s.l, p["swing"]),
        p["swing"] // 2,
        float(p["fala"]),
        ILE_PUNKTOW,
    )
    k, i = w[:, 1], w[:, 2:]
    if not len(s):
        return _Punkty(w[:, 0], k, i, np.empty(i.shape))
    gora = k[:, None] * np.where(np.arange(ILE_PUNKTOW) % 2, -1, 1) > 0
    v = np.where(i < 0, np.nan, k[:, None] * np.where(gora, s.h[i], s.l[i]))
    return _Punkty(w[:, 0], k, i, v)


@dataclass(frozen=True)
class _Uklad:
    """Levels of one layout, times the direction. Price comes from C down to `blizej`."""

    pkt: _Punkty
    blizej: np.ndarray  # the order waits here
    dalej: np.ndarray  # a close beyond ends the layout; the stop stands `bufor` pips behind
    tp1: np.ndarray
    tp2: np.ndarray
    cel: np.ndarray  # where the least reward to risk is measured
    udzial1: float = 1.0
    rodzaj: np.ndarray | None = None
    rodzaje: tuple[str, ...] = ("",)
    maks_czas: np.ndarray | None = None  # longest time from C to D, in seconds


@njit(cache=True)
def _pierwsze_odejscie(c, znane, od, poziom, kier, ile):
    """Close of the first candle from `od` that ends at least `ile` away from the level, on its side."""
    w = np.full(len(od), -1)
    for e in range(len(od)):
        for i in range(od[e], len(c)):
            if kier[e] * (c[i] - poziom[e]) >= ile[e]:
                w[e] = znane[i]
                break
    return w


def _wejscia(s: Swiece, m1: DaneM1, a: np.ndarray, u: _Uklad, p: dict) -> Zdarzenia:
    """From levels to events: when price comes there, in the way chosen by `wejscie`."""
    q, k = u.pkt, u.pkt.k
    blizej, dalej, c = k * u.blizej, k * u.dalej, k * q.v[:, 0]
    od = s.znane[q.znany]
    minuta_c = np.where(k > 0, s.h_t[q.i[:, 0]], s.l_t[q.i[:, 0]])
    # Reached before C was confirmed: nobody could have had an order there.
    przed = pierwszy_dotyk(m1.t, m1.h, m1.l, minuta_c + 60, od, blizej, k, c) != -1
    koniec = np.r_[s.znane, np.full(p["maks_swiec"], m1.wiedza_do)][q.znany + p["maks_swiec"]]
    dotyk = pierwszy_dotyk(m1.t, m1.h, m1.l, od, koniec, blizej, k, c)
    ok = ~przed & (dotyk >= 0)
    t = m1.t[np.maximum(dotyk, 0)] if len(m1) else dotyk
    swieca = np.searchsorted(s.znane, t, side="right")  # the candle that touches the level
    niewazne = pierwsze_zamkniecie_za(s.c, s.znane, np.where(ok, swieca, len(s)), dalej, k)
    if p["wejscie"] == "drugi_test":
        odeszla = _pierwsze_odejscie(
            s.c, s.znane, np.where(ok, swieca, len(s)), blizej, k, ODBICIE * a[q.znany]
        )
        ok &= (odeszla > 0) & (odeszla < niewazne)
        dotyk = pierwszy_dotyk(
            m1.t, m1.h, m1.l, np.where(ok, odeszla, 0), np.where(ok, koniec, 0), blizej, k, c
        )
        ok &= dotyk >= 0
        t = m1.t[np.maximum(dotyk, 0)] if len(m1) else dotyk
        ok &= t < niewazne
    if u.maks_czas is not None:
        ok &= t - minuta_c < u.maks_czas
    znane, cena, limit = t + 60, blizej, blizej
    if p["wejscie"] == "zamkniecie":
        ok &= swieca < len(s)
        i = np.minimum(swieca, max(len(s) - 1, 0))
        if len(s):
            znane, cena = s.znane[i], s.c[i]
            # Beyond the far edge the level has failed; back at C there is nothing left to earn.
            ok &= (k * (cena - dalej) >= -EPS) & (k * (cena - c) < 0)
        limit = np.full(len(k), np.nan)
        niewazne = pierwsze_zamkniecie_za(s.c, s.znane, np.where(ok, i + 1, len(s)), dalej, k)
    sl = dalej - k * p["bufor"] * m1.pip
    tp1, tp2 = k * u.tp1, k * u.tp2
    if p.get("tp_pips"):
        tp1 = cena + k * p["tp_pips"] * m1.pip
    if p.get("min_zr"):
        ok &= k * (k * u.cel - cena) >= p["min_zr"] * k * (cena - sl) - EPS
    ok &= k * (tp1 - cena) > EPS
    m = np.flatnonzero(ok)
    # The same touch read from two versions of one zigzag is one signal: the later version stays.
    kolej = m[np.lexsort((-q.znany[m], np.round(blizej[m], 9), k[m], znane[m]))]
    if len(kolej) > 1:
        ten_sam = (
            (np.diff(znane[kolej]) == 0) & (np.diff(k[kolej]) == 0) & (np.abs(np.diff(blizej[kolej])) < EPS)
        )
        kolej = kolej[np.r_[True, ~ten_sam]]
    m = kolej
    nazwy = ("C", "B", "A", "X")
    punkty = {
        n: (s.t[np.maximum(q.i[m, j], 0)], np.where(q.i[m, j] >= 0, k[m] * q.v[m, j], np.nan))
        for j, n in reversed(list(enumerate(nazwy)))
    }
    return zdarzenia(
        znane[m], k[m],
        strefa_od=np.minimum(blizej, dalej)[m], strefa_do=np.maximum(blizej, dalej)[m], niewazne=niewazne[m],
        sl=sl[m], tp1=tp1[m], tp2=tp2[m], udzial1=u.udzial1, limit=limit[m],
        rodzaj=u.rodzaj[m] if u.rodzaj is not None else 0, rodzaje=u.rodzaje,
        punkty={**punkty, "D": (t[m], blizej[m])},
        pominiete={"poziom dotknięty przed potwierdzeniem C": int(przed.sum())},
    )  # fmt: skip


def _klocek(uklad: Callable[[_Punkty, dict, float], _Uklad]) -> Callable[[Swiece, DaneM1, dict], Zdarzenia]:
    def policz(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
        a = atr(s.h, s.l, s.c, 14)
        return _wejscia(s, m1, a, uklad(_punkty(s, a, p), p, m1.pip), p)

    return policz


def _blisko(poziomy: list[np.ndarray], cel: np.ndarray, ile: np.ndarray | float) -> np.ndarray:
    return np.any([np.abs(x - cel) <= ile + EPS for x in poziomy], axis=0)


# --- equal waves ---


def _rowne_fale(q: _Punkty, p: dict, _pip: float) -> _Uklad:
    c, b, a, x = q.v[:, :4].T
    ab = a - b
    d, tol = c - ab, p["tolerancja"] / 100 * ab
    if p["korekta"] == "pedzaca":
        m = (c > a) & (b > x)
        fibo = [c - r * (c - b) for r in WEWNETRZNE]
    else:
        m = (c < a) & (b > x) & (d > x)
        fibo = [a - r * (a - x) for r in WEWNETRZNE]
    if p["fibo"] == "tak":
        m &= _blisko(fibo, d, tol)
    pusto = np.full(len(d), np.nan)
    return _wytnij(_Uklad(q, d, d - tol, c, pusto, c), m)


def _wytnij(u: _Uklad, m: np.ndarray) -> _Uklad:
    m = np.flatnonzero(m)
    return _Uklad(
        u.pkt.wybierz(m), u.blizej[m], u.dalej[m], u.tp1[m], u.tp2[m], u.cel[m], u.udzial1,
        None if u.rodzaj is None else u.rodzaj[m], u.rodzaje, None if u.maks_czas is None else u.maks_czas[m],
    )  # fmt: skip


# --- overbalance ---


def _najwieksza_korekta(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Largest correction of the trend that ends in C and how many there were.

    The trend reaches back as long as both the highs and the lows were rising.
    """
    najw, ile = np.zeros(len(v)), np.zeros(len(v), np.int64)
    trwa = np.ones(len(v), bool)
    for j in range(1, ILE_PUNKTOW - 2, 2):
        with np.errstate(invalid="ignore"):
            trwa = trwa & (v[:, j - 1] > v[:, j + 1]) & (v[:, j] > v[:, j + 2])
        najw = np.where(trwa, np.fmax(najw, v[:, j + 1] - v[:, j]), najw)
        ile += trwa
    return najw, ile


def _overbalance(q: _Punkty, p: dict, _pip: float) -> _Uklad:
    c = q.v[:, 0]
    najw, ile = _najwieksza_korekta(q.v)
    d = c - najw
    m = ile >= p["korekty"]
    if p["fibo"] == "tak":
        b = q.v[:, 1]
        m &= _blisko([c - r * (c - b) for r in WEWNETRZNE], d, 0.1 * najw)
    return _wytnij(_Uklad(q, d, d, c, np.full(len(d), np.nan), c), m)


# --- clusters ---


def _zlotego_srodka(q: _Punkty, p: dict, pip: float) -> _Uklad:
    c, b, a, x = q.v[:, :4].T
    zniesienie, rozszerzenie = a - 0.618 * (a - x), c - 1.618 * (c - b)
    m = (c < a) & (b > x) & (np.abs(zniesienie - rozszerzenie) <= p["klaster"] * pip + EPS)
    blizej, dalej = np.maximum(zniesienie, rozszerzenie), np.minimum(zniesienie, rozszerzenie)
    return _wytnij(
        _Uklad(q, blizej, dalej, blizej + 0.382 * (a - blizej), blizej + 1.618 * (a - blizej), a, 0.5), m
    )


def _ostatniej_korekty(q: _Punkty, p: dict, pip: float) -> _Uklad:
    """A falling trend whose last two rises, or the last and the largest, point to one price below."""
    v = q.v
    c, b = v[:, 0], v[:, 1]
    m = (b < v[:, 3]) & (c < v[:, 2])
    miary = ZEWNETRZNE if p["miary"] == "obie" else ZEWNETRZNE[1:]
    najlepsza = np.full(len(c), np.inf)
    blizej, dalej = np.full(len(c), np.nan), np.full(len(c), np.nan)
    trwa = m.copy()
    for j in range(2, ILE_PUNKTOW - 1, 2):
        # Previous correction always; an earlier one only when it is the largest so far in this trend.
        with np.errstate(invalid="ignore"):
            if j > 2:
                trwa = trwa & (v[:, j - 2] < v[:, j]) & (v[:, j - 1] < v[:, j + 1])
            fala = v[:, j] - v[:, j + 1]
            wieksza = fala > np.nanmax(
                np.stack([v[:, i] - v[:, i + 1] for i in range(0, j, 2)] + [np.zeros(len(c))]), axis=0
            )
            for r1 in miary:
                for r2 in miary:
                    x, y = c - r1 * (c - b), v[:, j] - r2 * fala
                    odleglosc = np.abs(x - y)
                    slabsza = (2 - (r1 > 1.5) - (r2 > 1.5)) * 1000  # 161.8 with 161.8 comes first
                    ranga = slabsza + odleglosc / pip
                    dobra = trwa & (wieksza | (j == 2)) & (odleglosc <= p["klaster"] * pip + EPS)
                    dobra &= (np.maximum(x, y) < b) & (ranga < najlepsza)
                    najlepsza = np.where(dobra, ranga, najlepsza)
                    blizej = np.where(dobra, np.maximum(x, y), blizej)
                    dalej = np.where(dobra, np.minimum(x, y), dalej)
    return _wytnij(_Uklad(q, blizej, dalej, c, np.full(len(c), np.nan), c), np.isfinite(najlepsza))


def _spoznione(q: _Punkty, p: dict, pip: float) -> _Uklad:
    """The turn at an outer level has been missed; the first correction of the way back is taken."""
    c, b, a, x = q.v[:, :4].T
    m = (b < x) & _blisko([a - r * (a - x) for r in ZEWNETRZNE], b, BLISKO_POZIOMU * pip)
    fala = c - b
    d = c - p["zniesienie"] / 100 * fala
    dalej = np.minimum(d, c - 0.618 * fala)
    return _wytnij(_Uklad(q, d, dalej, b + 1.618 * fala, np.full(len(d), np.nan), c), m)


def _reakcja(q: _Punkty, p: dict, pip: float) -> _Uklad:
    """Two moves that end at the same C and started at different lows share a retracement level."""
    v = q.v
    c = v[:, 0]
    blizej, dalej = np.full(len(c), np.nan), np.full(len(c), np.nan)
    ranga = np.full(len(c), 99)
    trwa = np.ones(len(c), bool)
    for j in range(3, ILE_PUNKTOW, 2):
        with np.errstate(invalid="ignore"):
            trwa = trwa & (c > v[:, j - 1]) & (v[:, j] < v[:, j - 2])
            for nr, (maly, duzy) in enumerate(KLASTRY):
                x, y = c - maly * (c - v[:, 1]), c - duzy * (c - v[:, j])
                dobra = trwa & (np.abs(x - y) <= p["klaster"] * pip + EPS) & (nr < ranga)
                ranga = np.where(dobra, nr, ranga)
                blizej, dalej = (
                    np.where(dobra, f(x, y), z) for f, z in ((np.maximum, blizej), (np.minimum, dalej))
                )
    return _wytnij(_Uklad(q, blizej, dalej, c, np.full(len(c), np.nan), c), ranga < 99)


# --- five-point formations ---

# Name: B as parts of XA, D as a part of XA, where the layout ends, cluster with 161.8% of BC required.
FORMACJE: dict[str, tuple[tuple[float, ...], float, float, bool]] = {
    "Gartley": ((0.618,), 0.786, 0.886, False),
    "Nietoperz": ((0.382, 0.5), 0.886, 0.886, False),
    "Leonardo": ((0.5,), 0.786, 0.886, False),
    "Krab": ((0.618,), 1.618, 1.618, False),
    "Motyl": ((0.786,), 1.272, 1.272, True),
}
NAZWY = tuple(FORMACJE)


def _piec_punktow(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    a14 = atr(s.h, s.l, s.c, 14)
    q = _punkty(s, a14, p)
    c, b, a, x = q.v[:, :4].T
    xa = a - x
    czesci = []
    with np.errstate(invalid="ignore", divide="ignore"):
        rb = (a - b) / xa
        for f, (bb, rd, koniec, klaster) in enumerate(FORMACJE.values()):
            d = a - rd * xa
            m = (
                (c <= a)
                & (b > x)
                & (d < b)
                & _blisko([np.full(len(rb), y) for y in bb], rb, p["tolerancja"] / 100)
            )
            if klaster:
                m &= np.abs(c - 1.618 * (c - b) - d) <= p["tolerancja"] / 100 * xa + EPS
            czesci.append((np.flatnonzero(m), f, d, a - koniec * xa))
    nr = np.concatenate([m for m, *_ in czesci])
    d = np.concatenate([y[m] for m, _, y, _ in czesci])
    dalej = np.concatenate([y[m] for m, _, _, y in czesci])
    rodzaj = np.concatenate([np.full(len(m), f) for m, f, *_ in czesci])
    q = q.wybierz(nr)
    minuta = [
        np.where((q.k > 0) == gora, s.h_t[q.i[:, j]], s.l_t[q.i[:, j]]) for j, gora in ((2, True), (1, False))
    ]
    u = _Uklad(
        q,
        d,
        dalej,
        b[nr],
        c[nr],
        b[nr],
        0.5,
        rodzaj,
        NAZWY,
        minuta[1] - minuta[0] if p["czas"] == "tak" else None,
    )
    return _wejscia(s, m1, a14, u, p)


# --- direction and the fast move ---


def _trend(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    q = _punkty(s, atr(s.h, s.l, s.c, 14), p)
    v = q.v
    n = p["szczyty"]
    with np.errstate(invalid="ignore"):
        gora = np.all([v[:, j] > v[:, j + 2] for j in range(2 * (n - 1))], axis=0)
        dol = np.all([v[:, j] < v[:, j + 2] for j in range(2 * (n - 1))], axis=0)
    stan = np.where(gora, q.k, np.where(dol, -q.k, 0))
    czesci = []
    for kier in (1, -1):
        w_swiecach = np.zeros(len(s), bool)
        if len(stan):
            j = np.searchsorted(q.znany, np.arange(len(s)), side="right") - 1
            w_swiecach = (j >= 0) & (stan[np.maximum(j, 0)] == kier)
        czesci.append((kier, odcinki(w_swiecach, s.znane)))
    znane = np.concatenate([o[:, 1] for _, o in czesci])
    return zdarzenia(
        znane, np.concatenate([np.full(len(o), k) for k, o in czesci]),
        niewazne=np.concatenate([o[:, 2] for _, o in czesci]),
    )  # fmt: skip


def _markowanie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    ruch, zakres = s.c - s.o, s.h - s.l
    m = (np.abs(ruch) >= p["ruch"] * m1.pip - EPS) & (np.abs(ruch) >= p["korpus"] / 100 * zakres - EPS)
    k = -np.sign(ruch[m]).astype(np.int64)
    skraj = np.where(k > 0, s.l[m], s.h[m])
    return zdarzenia(
        s.znane[m], k, niewazne=pierwsze_zamkniecie_za(s.c, s.znane, np.flatnonzero(m) + 1, skraj, k),
        sl=skraj - k * BUFOR * atr(s.h, s.l, s.c, 14)[m], tp_typ=R, tp1=2.0,
        punkty={"wyrzut": (s.t[m], s.c[m])},
    )  # fmt: skip


FALA = Parametr("fala", "Najmniejsza fala", 1.0, 0.0, 10, 0.5, jednostka="× ATR(14)",
                podpowiedz="Większa wartość pomija drobne fale i daje mniej układów.")  # fmt: skip
MAKS = Parametr("maks_swiec", "Ile świec czekać na poziom D", 100, 5, 500, 5, jednostka="świec")
TAK_NIE = (("tak", "tak"), ("nie", "nie"))
WEJSCIA = (
    ("dotyk", "zlecenie na poziomie, pierwszy test"),
    ("zamkniecie", "po zamknięciu świecy, która dotknęła poziomu i nie zamknęła się za nim"),
    ("drugi_test", "zlecenie na poziomie, drugi test"),
)
FIBO = Parametr("fibo", "Wymagane zniesienie 50% lub 61,8% w tym samym miejscu", "tak", opcje=TAK_NIE)


def _wspolne(wejscie: str, bufor: float, min_zr: float | None = 2.0) -> tuple[Parametr, ...]:
    zr = () if min_zr is None else (Parametr("min_zr", "Najmniejszy zysk do ryzyka", min_zr, 0, 10, 0.5),)
    return (
        Parametr("wejscie", "Wejście", wejscie, opcje=WEJSCIA),
        Parametr("bufor", "SL: ile pipsów za poziomem", bufor, 0, 100, 1, jednostka="pipsów"),
        *zr, SWING, FALA, MAKS,
    )  # fmt: skip


def _klaster(ile: float) -> Parametr:
    return Parametr("klaster", "Największa odległość poziomów", ile, 0.5, 50, 0.5, jednostka="pipsów")


def _koncowka(p: dict) -> str:
    zr = f"; zysk do ryzyka co najmniej {p['min_zr']:g}:1" if p.get("min_zr") else ""
    return f" (wejście: {dict(WEJSCIA)[p['wejscie']]}{zr})"


def _z_fibo(p: dict) -> str:
    return ", w tym samym miejscu co zniesienie 50% lub 61,8%" if p["fibo"] == "tak" else ""


def _opis_fal(p: dict) -> str:
    jaka = (
        "korekta pędząca OneToOne: C wybiło A"
        if p["korekta"] == "pedzaca"
        else "korekta prosta AB=CD: C nie wybiło A"
    )
    return f"{jaka}, a CD jest równe AB z dokładnością do {p['tolerancja']:g}%{_z_fibo(p)}{_koncowka(p)}"


ZA_POZIOMEM = "{bufor:g} pipsów za poziomem"
zarejestruj(Klocek(
    "rowne_fale", NURT, "Równe fale (OneToOne, AB=CD)", ("sygnal",),
    (
        Parametr("korekta", "Korekta", "pedzaca", opcje=(("pedzaca", "pędząca, OneToOne"), ("prosta", "prosta, AB=CD"))),
        Parametr("tolerancja", "Tolerancja długości fal", 10.0, 0, 50, 1, jednostka="%"), FIBO, *_wspolne("dotyk", 5.0),
    ),
    _klocek(_rowne_fale), _opis_fal, opis_sl="{bufor:g} pipsów za strefą D", opis_tp="punkt C, ostatni szczyt lub dołek",
))  # fmt: skip
zarejestruj(Klocek(
    "overbalance", NURT, "Overbalance", ("sygnal",),
    (
        Parametr("korekty", "Ile korekt w trendzie co najmniej", 2, 1, 5), Parametr("fibo", FIBO.nazwa, "nie", opcje=TAK_NIE),
        *_wspolne("drugi_test", 5.0),
    ),
    _klocek(_overbalance),
    lambda p: f"cofnięcie dochodzi do wielkości największej korekty trendu, w którym było ich co najmniej {p['korekty']}{_z_fibo(p)}{_koncowka(p)}",
    opis_sl=ZA_POZIOMEM, opis_tp="punkt C, ostatni szczyt lub dołek",
))  # fmt: skip
zarejestruj(Klocek(
    "zloty_srodek", NURT, "Złoty środek (FTS)", ("sygnal",),
    (_klaster(8.0), *_wspolne("zamkniecie", 10.0)),
    _klocek(_zlotego_srodka),
    lambda p: f"zniesienie 61,8% impulsu i 161,8% fali BC leżą najwyżej {p['klaster']:g} pipsów od siebie{_koncowka(p)}",
    opis_sl="{bufor:g} pipsów za dalszym poziomem", opis_tp="połowa na 38,2% korekty od A do D, reszta na 161,8%",
))  # fmt: skip
zarejestruj(Klocek(
    "pok", NURT, "Pomiar ostatniej korekty (POK)", ("sygnal",),
    (
        Parametr("miary", "Poziomy", "obie", opcje=(("obie", "127,2% i 161,8%"), ("161", "tylko 161,8%"))), _klaster(8.0),
        *_wspolne("dotyk", 5.0),
    ),
    _klocek(_ostatniej_korekty),
    lambda p: f"zniesienia zewnętrzne ({dict((('obie', '127,2% i 161,8%'), ('161', 'tylko 161,8%')))[p['miary']]}) ostatniej i poprzedniej lub większej korekty leżą najwyżej {p['klaster']:g} pipsów od siebie, gram odwrócenie{_koncowka(p)}",
    opis_sl="{bufor:g} pipsów za dalszym poziomem", opis_tp="koniec ostatniej korekty",
))  # fmt: skip
zarejestruj(Klocek(
    "spoznione", NURT, "Spóźnione wejście (SSW)", ("sygnal",),
    (
        Parametr("zniesienie", "Zniesienie fali odjazdu", 61.8, 10, 90, 0.1, jednostka="%"), *_wspolne("dotyk", 5.0),
    ),
    _klocek(_spoznione),
    lambda p: f"po zwrocie na zniesieniu zewnętrznym 127,2% lub 161,8% cena pierwszy raz cofa się do {p['zniesienie']:g}% fali odjazdu{_koncowka(p)}",
    opis_sl="{bufor:g} pipsów za zniesieniem 61,8% albo głębszym", opis_tp="161,8% fali odjazdu",
))  # fmt: skip
zarejestruj(Klocek(
    "reakcja", NURT, "Reakcja na klastrze Fibonacciego", ("sygnal",),
    (
        _klaster(5.0), Parametr("tp_pips", "TP", 12.0, 3, 100, 1, jednostka="pipsów"), *_wspolne("dotyk", 5.0, None),
    ),
    _klocek(_reakcja),
    lambda p: f"zniesienia wewnętrzne dwóch ruchów zakończonych w tym samym punkcie (38,2, 50 lub 61,8%) leżą najwyżej {p['klaster']:g} pipsów od siebie{_koncowka(p)}",
    opis_sl="{bufor:g} pipsów za dalszym poziomem", opis_tp="{tp_pips:g} pipsów",
))  # fmt: skip
zarejestruj(Klocek(
    "xabcd", NURT, "Układ XABCD (Gartley, Nietoperz, Leonardo, Krab, Motyl)", ("sygnal",),
    (
        Parametr("tolerancja", "Tolerancja punktu B", 3.0, 0.5, 10, 0.5, jednostka="p.p."),
        Parametr("czas", "Fala AB trwa dłużej niż CD", "tak", opcje=TAK_NIE), *_wspolne("dotyk", 5.0),
    ),
    _piec_punktow,
    lambda p: f"cena dochodzi do punktu D układu Gartley, Nietoperz, Leonardo, Krab lub Motyl (tolerancja punktu B {p['tolerancja']:g} p.p.{', AB trwa dłużej niż CD' if p['czas'] == 'tak' else ''}){_koncowka(p)}",
    opis_sl="{bufor:g} pipsów za D, a przy D na 78,6% za 88,6%", opis_tp="połowa w punkcie B, reszta w punkcie C",
))  # fmt: skip
zarejestruj(Klocek(
    "schody", NURT, "Trend ze szczytów i dołków", ("kontekst",),
    (Parametr("szczyty", "Ile szczytów i dołków", 2, 2, 5), SWING, FALA), _trend,
    lambda p: f"{p['szczyty']} ostatnie szczyty i dołki są coraz wyższe (dla short coraz niższe)",
))  # fmt: skip
zarejestruj(Klocek(
    "markowanie", NURT, "Markowanie ceny", ("sygnal", "potwierdzenie"),
    (
        Parametr("ruch", "Najmniejszy ruch świecy", 30.0, 3, 300, 1, jednostka="pipsów"),
        Parametr("korpus", "Korpus co najmniej", 70.0, 10, 100, 5, jednostka="% świecy"),
    ),
    _markowanie,
    lambda p: f"świeca o ruchu co najmniej {p['ruch']:g} pipsów przeciw transakcji, z korpusem co najmniej {p['korpus']:g}% (markowanie ceny)",
    opis_sl="za końcem wyrzutu", opis_tp="2 × ryzyko",
))  # fmt: skip
