"""Fibonacci retracement of a confirmed move, as a signal or as a confirmation."""

from __future__ import annotations

import numpy as np
from numba import njit

from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import BUFOR, EPS, NA_MIEJSCU, atr, pierwsze_zamkniecie_za, ruchy, swingi, ulamki

NURT = "Fibonacci"
MAKS_SWIEC = 200  # a move older than this no longer matters
ROZSZERZENIA = (1.272, 1.618)
NAJPLYCEJ, NAJGLEBIEJ = 10, 99  # where a zone may lie, % of the move


@njit(cache=True)
def _reakcje(o, h, l, c, h_t, l_t, r, plytko, gleboko):
    """For each move: candle of the first reaction in its own zone, or -1.

    The move dies when a candle closes beyond the zone or price passes either end of the move.
    """
    w = np.full(len(r), -1)
    for e in range(len(r)):
        a, b, znany, k = r[e]
        start, koniec = (l[a], h[b]) if k > 0 else (h[a], l[b])
        blizej, dalej = koniec - plytko[e] * (koniec - start), koniec - gleboko[e] * (koniec - start)
        po_koncu = k * (l_t[b] - h_t[b]) >= 0  # the opposite extreme of the last candle came after the end
        if k * (c[b] - dalej) < -EPS or (po_koncu and k * ((l[b] if k > 0 else h[b]) - start) < -EPS):
            continue
        for i in range(b + 1, min(len(c), b + MAKS_SWIEC + 1)):
            przeciw, z_nim = (l[i], h[i]) if k > 0 else (h[i], l[i])
            if k * (z_nim - koniec) > EPS or k * (przeciw - start) < -EPS or k * (c[i] - dalej) < -EPS:
                break
            # Before the end of the move is confirmed nobody could have drawn it.
            if i >= znany and k * (przeciw - blizej) <= EPS and k * (c[i] - o[i]) > EPS:
                w[e] = i
                break
    return w


def _ruchy(s: Swiece, p: dict) -> tuple[np.ndarray, np.ndarray]:
    a = atr(s.h, s.l, s.c, 14)
    sw = swingi(s.h, s.l, p["swing"])
    return a, ruchy(s.h, s.l, s.h_t, s.l_t, a, sw, p["swing"] // 2, float(p["min_atr"]))


def _ze_stref(s: Swiece, a: np.ndarray, r: np.ndarray, plytko: np.ndarray, gleboko: np.ndarray) -> Zdarzenia:
    i = _reakcje(s.o, s.h, s.l, s.c, s.h_t, s.l_t, r, plytko, gleboko)
    jest = i >= 0
    r, i, plytko, gleboko = r[jest], i[jest], plytko[jest], gleboko[jest]
    k = r[:, 3]
    start = np.where(k > 0, s.l[r[:, 0]], s.h[r[:, 0]])
    koniec = np.where(k > 0, s.h[r[:, 1]], s.l[r[:, 1]])
    ruch = koniec - start
    blizej, dalej = koniec - plytko * ruch, koniec - gleboko * ruch
    return zdarzenia(
        s.znane[i], k,
        strefa_od=np.minimum(blizej, dalej), strefa_do=np.maximum(blizej, dalej),
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, i + 1, dalej, k),
        sl=start - k * BUFOR * a[i], tp1=koniec, tp2=koniec + 0.272 * ruch, udzial1=0.5,
        start_t=s.znane[r[:, 0]], start_c=start,
        punkty={
            "początek ruchu": (s.t[r[:, 0]], start), "koniec ruchu": (s.t[r[:, 1]], koniec), "reakcja": (s.t[i], s.c[i]),
        },
    )  # fmt: skip


def zniesienie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    a, r = _ruchy(s, p)
    return _ze_stref(s, a, r, *(np.full(len(r), p[x] / 100) for x in ("strefa_od", "strefa_do")))


def losowe_zniesienie(s: Swiece, m1: DaneM1, p: dict, los: int) -> Zdarzenia:
    if los == NA_MIEJSCU:
        return zniesienie(s, m1, p)
    a, r = _ruchy(s, p)
    szerokosc = p["strefa_do"] - p["strefa_od"]
    # Drawn when the move becomes known, because the reaction already depends on where the zone is.
    od = NAJPLYCEJ + ulamki(los, s.znane[r[:, 2]], r[:, 3]) * (NAJGLEBIEJ - szerokosc - NAJPLYCEJ)
    return _ze_stref(s, a, r, od / 100, (od + szerokosc) / 100)


def wzgledem_harmonicznej(s: Swiece, p: dict, syg: Zdarzenia) -> np.ndarray | None:
    """The two measures judged at the touch of zone D, not after it."""
    if p["pomiar"] == "odbicie":
        return None
    from .harmoniczne import FORMACJE

    if p["pomiar"] == "xa":
        d = np.array([FORMACJE[n].d for n in syg.rodzaje])[syg.rodzaj] * 100
        return np.where((d >= p["strefa_od"] - 1e-9) & (d <= p["strefa_do"] + 1e-9), syg.znane, -1)
    _, r = _ruchy(s, p)
    w = np.full(len(syg), -1)
    znane = s.znane[r[:, 2]]
    for kier in (1, -1):
        w_strone_d = r[r[:, 3] == -kier]
        j = np.searchsorted(znane[r[:, 3] == -kier], syg.znane - 60, side="right") - 1
        e = np.flatnonzero((syg.kier == kier) & (j >= 0))
        x, y = w_strone_d[j[e], 0], w_strone_d[j[e], 1]
        a, b = (s.h[x], s.l[y]) if kier > 0 else (s.l[x], s.h[y])
        po_c = s.znane[x] > syg.pkt_t[e, 3]  # a move from before C is the leg A-B, not a part of C-D
        for q in ROZSZERZENIA:
            cel = a + q * (b - a)
            trafia = po_c & (cel >= syg.strefa_od[e] - EPS) & (cel <= syg.strefa_do[e] + EPS)
            w[e[trafia]] = syg.znane[e[trafia]]
    return w


def _strefa(p: dict) -> None:
    if p["strefa_od"] >= p["strefa_do"]:
        raise ValueError("Strefa zniesienia: „od” musi być mniejsze niż „do”.")


POMIARY = (
    ("odbicie", "od pierwszego odbicia ze strefy D"),
    ("rozszerzenie", "od ostatniego ruchu w stronę D (127,2% i 161,8%)"),
    ("xa", "od ruchu XA"),
)
SWING = Parametr("swing", "Swing", 5, 3, 21, 2, jednostka="świec")


def _opis(p: dict) -> str:
    if p["pomiar"] == "rozszerzenie":
        return "rozszerzenie 127,2% lub 161,8% ostatniego ruchu, które wypada w strefie D"
    if p["pomiar"] == "xa":
        return f"punkt D w zniesieniu {p['strefa_od']:g}–{p['strefa_do']:g}% ruchu XA"
    return f"reakcja w zniesieniu Fibo {p['strefa_od']:g}–{p['strefa_do']:g}% ruchu co najmniej {p['min_atr']:g} × ATR(14)"


zarejestruj(Klocek(
    "fibo", NURT, "Zniesienie Fibonacciego", ("sygnal", "potwierdzenie"),
    (
        Parametr("strefa_od", "Strefa zniesienia od", 61.8, NAJPLYCEJ, NAJGLEBIEJ, 0.1, jednostka="%"),
        Parametr("strefa_do", "Strefa zniesienia do", 78.6, NAJPLYCEJ, NAJGLEBIEJ, 0.1, jednostka="%"),
        Parametr("min_atr", "Najmniejszy ruch", 2.0, 0.5, 20, 0.5, jednostka="× ATR(14)"),
        SWING,
        Parametr("pomiar", "Od czego liczyć, gdy potwierdza harmoniczną", "odbicie", opcje=POMIARY),
    ),
    zniesienie, _opis, wzgledem_sygnalu=wzgledem_harmonicznej, sprawdz=_strefa,
    wymaga_sygnalu=lambda p: None if p["pomiar"] == "odbicie" else "harmoniczne",
    bez_sygnalu=lambda p: {**p, "pomiar": "odbicie"},
    losowy=losowe_zniesienie,
    opis_sl="za początkiem ruchu (100%)", opis_tp="połowa na końcu ruchu (0%), reszta na 127,2%",
))  # fmt: skip
