"""Corrections measured by waves: equal legs, and two Fibonacci levels in one place. Rules: docs/runda-1.md."""

from __future__ import annotations

import numpy as np
from numba import njit

from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import EPS, odcinki, pierwsze_zamkniecie_za, pierwszy_dotyk, swingi

NURT = "Geometria korekt"
PEDZACA, PROSTA, ZLOTY = range(3)
UKLADY = (
    ("pedzaca", "korekta pędząca 1:1 (C dalej niż A)"),
    ("prosta", "korekta prosta AB=CD (C bliżej niż A)"),
    ("zloty_srodek", "złoty środek (61,8% impulsu i 161,8% fali BC w jednym miejscu)"),
)
NAZWY = tuple(k for k, _ in UKLADY)


@njit(cache=True)
def _sekwencja(h, l, c, sw, p):
    """+1 when the last two highs and the last two lows both rise, -1 when both fall, at every close."""
    w = np.zeros(len(c), np.int64)
    g1, g2, d1, d2 = np.nan, np.nan, np.nan, np.nan  # highs and lows: the one before the last, the last
    q, zlamany_g, zlamany_d = 0, False, False
    for i in range(len(c)):
        while q < len(sw) and sw[q, 0] + p == i:
            if sw[q, 1] > 0:
                g1, g2 = g2, h[sw[q, 0]]
            else:
                d1, d2 = d2, l[sw[q, 0]]
            zlamany_g = zlamany_d = False
            q += 1
        zlamany_g = zlamany_g or c[i] < d2 - EPS
        zlamany_d = zlamany_d or c[i] > g2 + EPS
        if g2 > g1 + EPS and d2 > d1 + EPS and not zlamany_g:
            w[i] = 1
        elif g2 < g1 - EPS and d2 < d1 - EPS and not zlamany_d:
            w[i] = -1
    return w


def sekwencja(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    stan = _sekwencja(s.h, s.l, s.c, swingi(s.h, s.l, p["swing"]), p["swing"] // 2)
    gora, dol = odcinki(stan > 0, s.znane), odcinki(stan < 0, s.znane)
    w = np.r_[gora, dol]
    return zdarzenia(
        w[:, 1], np.r_[np.ones(len(gora)), -np.ones(len(dol))], niewazne=w[:, 2],
        punkty={"sekwencja": (s.t[w[:, 0]], s.c[w[:, 0]])},
    )  # fmt: skip


@njit(cache=True)
def _punkty(h, l, h_t, l_t, sw, impuls):
    """Every time a new point ends an alternating series of swings: X, A, B, C candles and direction.

    X is the candle with the start of the impulse that ends at A.
    """
    w, ile = np.empty((len(sw), 5), np.int64), 0
    p1, p2, p3, typ = -1, -1, -1, 0  # the last three points, `typ`: kind of the last one
    q = 0
    while q < len(sw):
        i = sw[q, 0]
        para = q + 1 < len(sw) and sw[q + 1, 0] == i
        if para and h_t[i] == l_t[i]:
            q += 2
            continue
        for z in range(2 if para else 1):
            # Rows hold the high first.
            nowy = sw[q + z, 1] if not para or h_t[i] < l_t[i] else sw[q + 1 - z, 1]
            if nowy == typ:
                stary, cena = (h[p3], h[i]) if nowy > 0 else (l[p3], l[i])
                if nowy * (cena - stary) < -EPS:
                    continue
                p3 = i
            else:
                p1, p2, p3, typ = p2, p3, i, nowy
            if p1 < 0:
                continue
            a = h[p1] if nowy > 0 else l[p1]
            x = -1
            for y in range(p1 - 1, max(p1 - impuls, 0) - 1, -1):
                if nowy * ((h[y] if nowy > 0 else l[y]) - a) > EPS:
                    break
                if x < 0 or nowy * ((l[y] if nowy > 0 else h[y]) - (l[x] if nowy > 0 else h[x])) < 0:
                    x = y
            if x >= 0:
                w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3], w[ile, 4] = x, p1, p2, p3, nowy
                ile += 1
        q += 2 if para else 1
    return w[:ile]


@njit(cache=True)
def _na_zamknieciu(h, l, c, od, do, blisko, daleko, sl, pc, k):
    """First candle in [od, do] that comes to the zone, or -1 when the pattern is gone before it closes."""
    w = np.full(len(od), -1)
    for e in range(len(od)):
        for i in range(od[e], min(do[e], len(c) - 1) + 1):
            przeciw, z_nim = (l[i], h[i]) if k[e] > 0 else (h[i], l[i])
            if k[e] * (z_nim - pc[e]) > EPS:
                break
            if k[e] * (przeciw - blisko[e]) <= EPS:
                if k[e] * (przeciw - sl[e]) > EPS and k[e] * (c[i] - daleko[e]) >= -EPS:
                    w[e] = i
                break
    return w


def _poziomy(
    x: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray, k: np.ndarray, p: dict, pip: float
) -> tuple[np.ndarray, ...]:
    """Which patterns hold, and their D, near edge, far edge and target."""
    ab, bc, xa = k * (a - b), k * (c - b), k * (a - x)
    ok = (ab > EPS) & (bc > EPS) & (ab < xa - EPS)
    klaster = p["klaster"] * pip + EPS
    if p["uklad"] == "zloty_srodek":
        z_impulsu, z_bc = a - k * 0.618 * xa, c - k * 1.618 * bc
        d, daleko = k * np.maximum(k * z_impulsu, k * z_bc), k * np.minimum(k * z_impulsu, k * z_bc)
        ok &= (k * (c - a) < -EPS) & (k * (d - daleko) <= klaster) & (k * (b - d) > EPS)
        return ok, d, d, daleko, a
    pedzaca = p["uklad"] == "pedzaca"
    d = c - k * ab
    ok &= k * (c - a) > EPS if pedzaca else k * (c - a) < -EPS
    if p["poziomy"] == "tak":
        koniec, ruch = (c, bc) if pedzaca else (a, xa)
        ok &= np.minimum(*(np.abs(koniec - k * f * ruch - d) for f in (0.5, 0.618))) <= klaster
    tol = p["tolerancja"] / 100 * ab
    return ok, d, d + k * tol, d - k * tol, c


def korekta(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    polowa = p["swing"] // 2
    w = _punkty(s.h, s.l, s.h_t, s.l_t, swingi(s.h, s.l, p["swing"]), p["impuls"])
    ix, ia, ib, ic, k = w.T
    px, pb = (np.where(k > 0, s.l[i], s.h[i]) for i in (ix, ib))
    pa, pc = (np.where(k > 0, s.h[i], s.l[i]) for i in (ia, ic))
    ok, d, blisko, daleko, cel = _poziomy(px, pa, pb, pc, k, p, m1.pip)
    sl = daleko - k * p["sl"] * m1.pip
    uklady = (ix, ia, ib, ic, k, px, pa, pb, pc, d, blisko, daleko, cel, sl)
    ix, ia, ib, ic, k, px, pa, pb, pc, d, blisko, daleko, cel, sl = (v[ok] for v in uklady)
    na_dotyk = p["wejscie"] == "dotyk"
    poziom, znany = d if na_dotyk else blisko, ic + polowa
    minuta_c = np.where(k > 0, s.h_t[ic], s.l_t[ic])
    przed = pierwszy_dotyk(m1.t, m1.h, m1.l, minuta_c + 60, s.znane[znany], poziom, k, pc) != -1
    if na_dotyk:
        koniec = np.r_[s.znane, np.full(p["czekaj"], m1.wiedza_do)][ic + p["czekaj"]]
        i = pierwszy_dotyk(m1.t, m1.h, m1.l, s.znane[znany], koniec, poziom, k, k * np.inf)
        # A waiting order fills before anyone knows how far the minute of the touch will go beyond C.
        do = np.r_[m1.t, 0][i]
        za_c = pierwszy_dotyk(m1.t, m1.h, m1.l, s.znane[znany], do, poziom, k, pc) == -2
        i = np.where(za_c, -1, i)
        znane, t_wejscia, cena = np.r_[m1.t, 0][i] + 60, np.r_[m1.t, 0][i], d
        nastepna, limit = np.searchsorted(s.znane, t_wejscia, side="right"), d
    else:
        i = _na_zamknieciu(s.h, s.l, s.c, znany + 1, ic + p["czekaj"], blisko, daleko, sl, pc, k)
        znane, t_wejscia, cena = np.r_[s.znane, 0][i], np.r_[s.t, 0][i], np.r_[s.c, 0.0][i]
        nastepna, limit = i + 1, np.full(len(i), np.nan)
    jest = ~przed & (i >= 0)
    dobre = k * (cel - cena) >= p["min_rr"] * k * (cena - sl) - EPS
    pominiete = {
        "dotknięcie przed potwierdzeniem C": int(przed.sum()),
        "za mały zysk do ryzyka": int((jest & ~dobre).sum()),
    }
    m = np.flatnonzero(jest & dobre)
    znane, t_wejscia, cena, nastepna, limit = (v[m] for v in (znane, t_wejscia, cena, nastepna, limit))
    uklady = (ix, ia, ib, ic, k, px, pa, pb, pc, d, blisko, daleko, cel, sl)
    ix, ia, ib, ic, k, px, pa, pb, pc, d, blisko, daleko, cel, sl = (v[m] for v in uklady)
    dzielona = p["polowa"] > 0
    return zdarzenia(
        znane, k, strefa_od=np.minimum(blisko, daleko), strefa_do=np.maximum(blisko, daleko), sl=sl,
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, nastepna, daleko, k),
        tp1=cena + p["polowa"] / 100 * (cel - cena) if dzielona else cel, tp2=cel if dzielona else np.nan,
        udzial1=0.5 if dzielona else 1.0, na_zero=int(dzielona), limit=limit,
        rodzaj=NAZWY.index(p["uklad"]), rodzaje=NAZWY, pominiete=pominiete,
        punkty={
            "X": (s.t[ix], px), "A": (s.t[ia], pa), "B": (s.t[ib], pb), "C": (s.t[ic], pc), "D": (t_wejscia, d),
            "wejście": (t_wejscia, cena),
        },
    )  # fmt: skip


def _opis(p: dict) -> str:
    skala = f"tolerancja {p['tolerancja']:g}% długości AB"
    fibo = f", a 50% albo 61,8% {'fali BC' if p['uklad'] == 'pedzaca' else 'impulsu'} wypada najwyżej {p['klaster']:g} pipsów od D" if p["poziomy"] == "tak" else ""  # fmt: skip
    co = {
        "pedzaca": f"koniec korekty pędzącej 1:1: po nowym szczycie C cena cofa się o tyle, ile w poprzedniej korekcie AB ({skala}{fibo})",
        "prosta": f"koniec korekty prostej AB=CD: druga fala spadku jest równa pierwszej ({skala}{fibo})",
        "zloty_srodek": f"złoty środek: 61,8% impulsu i 161,8% fali BC najwyżej {p['klaster']:g} pipsów od siebie",
    }[p["uklad"]]
    jak = "zlecenie na poziomie D" if p["wejscie"] == "dotyk" else "wejście po zamknięciu świecy, która dotknęła strefy i nie zamknęła się za nią"  # fmt: skip
    return f"{co}; {jak}"


def _opis_tp(p: dict) -> str:
    cel = "szczyt impulsu A" if p["uklad"] == "zloty_srodek" else "szczyt C"
    if not p["polowa"]:
        return cel
    return f"połowa po {p['polowa']:g}% drogi od wejścia do celu, wtedy SL na zero, reszta: {cel}"


zarejestruj(Klocek(
    "sekwencja", NURT, "Sekwencja szczytów i dołków", ("kontekst",), (SWING,), sekwencja,
    lambda p: f"dwa ostatnie szczyty i dwa ostatnie dołki rosną, a cena nie zamknęła się pod ostatnim dołkiem (swing {p['swing']} świec)",
))  # fmt: skip
zarejestruj(Klocek(
    "korekta", NURT, "Koniec korekty w impulsie", ("sygnal", "potwierdzenie"),
    (
        Parametr("uklad", "Układ", "pedzaca", opcje=UKLADY, podpowiedz="Trzy sposoby wyznaczania miejsca, w którym korekta ma się skończyć."),
        Parametr("wejscie", "Wejście", "zamkniecie", opcje=(("zamkniecie", "po zamknięciu świecy, która dotknęła strefy"), ("dotyk", "zlecenie na poziomie D")), podpowiedz="Dotyk daje lepszą cenę, zamknięcie świecy odrzuca przebite strefy."),
        Parametr("poziomy", "Zniesienie 50% albo 61,8% przy D", "tak", opcje=(("tak", "wymagane"), ("nie", "bez znaczenia")), podpowiedz="Złoty środek ma własne poziomy, więc tego nie używa."),
        Parametr("klaster", "Poziomy najwyżej tak daleko od siebie", 8.0, 0.5, 100, 0.5, jednostka="pipsów", podpowiedz="Większa wartość dopuszcza mniej dokładne zbiegi, więc sygnałów jest więcej."),
        Parametr("tolerancja", "Tolerancja równości fal", 10.0, 1, 50, 1, jednostka="% AB", podpowiedz="Większa wartość to szersza strefa i dalszy SL."),
        Parametr("sl", "SL za strefą", 8.0, 1, 200, 1, jednostka="pipsów", podpowiedz="Liczone od dalszej krawędzi strefy. Większa wartość zmniejsza udział kosztów."),
        Parametr("min_rr", "Najmniejszy zysk do ryzyka", 2.0, 0.5, 20, 0.5, jednostka="× ryzyko", podpowiedz="Liczony od wejścia. Większa wartość zostawia tylko większe korekty."),
        Parametr("polowa", "Połowę zamknij po takiej części drogi", 0.0, 0, 90, 0.1, jednostka="% drogi do celu", podpowiedz="Zero: cała pozycja do celu. Po zamknięciu połowy SL reszty przechodzi na cenę wejścia."),
        SWING,
        Parametr("impuls", "Najdłuższy impuls przed korektą", 288, 10, 2000, 1, jednostka="świec", podpowiedz="288 świec M15 to trzy dni."),
        Parametr("czekaj", "Najdłużej czekaj na D", 96, 3, 1000, 1, jednostka="świec od C", podpowiedz="Większa wartość dopuszcza wolniejsze korekty."),
    ),
    korekta, _opis, opis_sl="{sl:g} pipsów za strefą D", opis_tp=_opis_tp,
))  # fmt: skip
