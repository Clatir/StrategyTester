"""Harmonic formations XABCD. The signal is a touch of zone D, computed from X, A, B and C."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit

from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import BUFOR, EPS, atr, pierwsze_zamkniecie_za, pierwszy_dotyk, swingi


@dataclass(frozen=True)
class Formacja:
    b: tuple[float, float]  # retracement of XA
    c: tuple[float, float]  # retracement of AB
    cd: tuple[float, float]  # extension of BC
    d: float  # relative to XA
    sl_za_x: bool


C = (0.382, 0.886)
FORMACJE = {
    "Gartley": Formacja((0.618, 0.618), C, (1.272, 1.618), 0.786, True),
    "Bat": Formacja((0.382, 0.500), C, (1.618, 2.618), 0.886, True),
    "Butterfly": Formacja((0.786, 0.786), C, (1.618, 2.240), 1.272, False),
    "Crab": Formacja((0.382, 0.618), C, (2.618, 3.618), 1.618, False),
    "Deep Crab": Formacja((0.886, 0.886), C, (2.240, 3.618), 1.618, False),
}
NAZWY = tuple(FORMACJE)


@njit(cache=True)
def _poza(x, od, do):
    return max(od - x, x - do, 0.0)


@njit(cache=True)
def _w_swiecy(h, l, poz, konce, h_i, l_i):
    """Inside each candle: highest before and after its low, lowest before and after its high."""
    w = np.empty((4, len(poz)))
    for e in range(len(poz)):
        w[0, e] = w[1, e] = -np.inf
        w[2, e] = w[3, e] = np.inf
        for i in range(poz[e], konce[e]):
            if i < l_i[e]:
                w[0, e] = max(w[0, e], h[i])
            elif i > l_i[e]:
                w[1, e] = max(w[1, e], h[i])
            if i < h_i[e]:
                w[2, e] = min(w[2, e], l[i])
            elif i > h_i[e]:
                w[3, e] = min(w[3, e], l[i])
    return w


@njit(cache=True)
def _szukaj(h, l, gora, dol, swieca, wzory, tol, maks):
    """All X, A, B, C with every point an extreme of its neighbourhood, for each allowed formation.

    From one point to the next price does not go beyond either of them, also inside their own
    candles (`swieca`, see `_w_swiecy`). Rows: X, A, B, C, direction, formation; and: near and far edge
    of zone D, total deviation.
    """
    pkt, str_ = [], []
    for c in range(len(h)):
        for k in (1, -1):  # 1: bullish, C is a high
            if not (gora[c] if k > 0 else dol[c]):
                continue
            # Mirrored prices let one loop serve both directions.
            g, d = (h, l) if k > 0 else (-l, -h)
            sg, sd = (gora, dol) if k > 0 else (dol, gora)
            if k > 0:
                g_przed, g_po, d_przed, d_po = swieca[0], swieca[1], swieca[2], swieca[3]
            else:
                g_przed, g_po, d_przed, d_po = -swieca[2], -swieca[3], -swieca[0], -swieca[1]
            pc, od = g[c], max(0, c - maks)
            min_b = np.inf
            for b in range(c - 1, od - 1, -1):
                pb = d[b]
                if sd[b] and pb < min_b and g_po[b] <= pc and d_przed[c] >= pb:
                    maks_a = -np.inf
                    for a in range(b - 1, od - 1, -1):
                        pa = g[a]
                        if sg[a] and pa > maks_a and pa > pc and d_po[a] >= pb and g_przed[b] <= pa:
                            min_x = np.inf
                            rc = (pc - pb) / (pa - pb)
                            if _poza(rc, 0.382, 0.886) <= tol + EPS:
                                for x in range(a - 1, od - 1, -1):
                                    px = d[x]
                                    if (
                                        sd[x]
                                        and px < min_x
                                        and px < pb
                                        and g_po[x] <= pa
                                        and d_przed[a] >= px
                                    ):
                                        rb = (pa - pb) / (pa - px)
                                        for f in range(len(wzory)):
                                            b1, b2, e1, e2, rd = wzory[f]
                                            ob = _poza(rb, b1, b2)
                                            if b1 < 0 or ob > tol + EPS:
                                                continue
                                            xa, bc = pa - px, pc - pb
                                            blizej = min(pa - (rd - tol) * xa, pc - e1 * (1 - tol) * bc)
                                            dalej = max(pa - (rd + tol) * xa, pc - e2 * (1 + tol) * bc)
                                            if dalej > blizej:
                                                continue
                                            oe = _poza((pc - (pa - rd * xa)) / bc, e1, e2)
                                            pkt.append((x, a, b, c, k, f))
                                            str_.append(
                                                (k * blizej, k * dalej, ob + _poza(rc, 0.382, 0.886) + oe)
                                            )
                                    min_x = min(min_x, px)
                                    if g[x] > pa:
                                        break
                        maks_a = max(maks_a, pa)
                        if d[a] < pb:
                            break
                min_b = min(min_b, pb)
                if g[b] > pc:
                    break
    return pkt, str_


@njit(cache=True)
def _najlepsze(pkt, st):
    """Which formations stay, best first: one per set of points and one per price zone after the same C.

    Equal deviations from the pattern cannot be told apart by the points alone, so then two formations
    with separate zones both stay and price decides. In one zone the shorter one stays.
    """
    zostaje = np.ones(len(pkt), np.bool_)
    od = 0
    while od < len(pkt):
        do = od
        while do < len(pkt) and pkt[do, 3] == pkt[od, 3]:
            do += 1
        kolej = sorted([(st[i, 2], -pkt[i, 0], i) for i in range(od, do)])
        for a in range(len(kolej)):
            i = kolej[a][2]
            for b in range(a):
                j = kolej[b][2]
                k = pkt[i, 4]
                if not zostaje[j] or pkt[j, 4] != k:
                    continue
                zachodza = k * st[i, 1] <= k * st[j, 0] and k * st[j, 1] <= k * st[i, 0]
                te_same = (pkt[i, :3] == pkt[j, :3]).all() and st[i, 2] > st[j, 2] + EPS
                if zachodza or te_same:
                    zostaje[i] = False
        od = do
    return zostaje


@njit(cache=True)
def _dotyk_strefy(t, h, l, od, do, poziom, kier, c):
    """First minute from `od` in which price comes to `poziom`. -1: not before `do`; -2: beyond `c` earlier.

    The minute of the touch may go beyond `c` as well: the waiting order fills before anyone knows it.
    """
    w = np.full(len(od), -1)
    for e in range(len(od)):
        for i in range(np.searchsorted(t, od[e]), len(t)):
            if t[i] >= do[e]:
                break
            przeciw, z_nim = (l[i], h[i]) if kier[e] > 0 else (h[i], l[i])
            if kier[e] * (przeciw - poziom[e]) <= EPS:
                w[e] = i
                break
            if kier[e] * (z_nim - c[e]) > EPS:
                w[e] = -2
                break
    return w


def formacje(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    polowa, maks = p["swing"] // 2, p["maks_swiec"]
    sw = swingi(s.h, s.l, p["swing"])
    gora, dol = np.zeros(len(s), bool), np.zeros(len(s), bool)
    gora[sw[sw[:, 1] > 0, 0]] = True
    dol[sw[sw[:, 1] < 0, 0]] = True
    # A switched-off formation keeps its row, so that indexes stay the same.
    wzory = np.array([(*f.b, *f.cd, f.d) if n in p["formacje"] else (-1.0,) * 5 for n, f in FORMACJE.items()])
    gdzie = [np.searchsorted(m1.t, x) for x in (s.t, s.znane, s.h_t, s.l_t)]
    a, b = _szukaj(s.h, s.l, gora, dol, _w_swiecy(m1.h, m1.l, *gdzie), wzory, p["tolerancja"] / 100, maks)
    pkt, st = np.array(a, np.int64).reshape(-1, 6), np.array(b, float).reshape(-1, 3)
    # Without rounding the last bit decides between equal formations, differently for long and short.
    st[:, 2] = np.round(st[:, 2], 9)
    m = _najlepsze(pkt, st)
    pominiete = {"inna formacja z tych samych punktów": int((~m).sum())}
    pkt, st = pkt[m], st[m]
    ic, k, f = pkt[:, 3], pkt[:, 4], pkt[:, 5]
    znany = ic + polowa  # candle that confirms C
    pc = np.where(k > 0, s.h[ic], s.l[ic])
    # Zone D reached before C was confirmed: nobody could have traded it. Counted from the minute of C.
    minuta_c = np.where(k > 0, s.h_t[ic], s.l_t[ic])
    przed = pierwszy_dotyk(m1.t, m1.h, m1.l, minuta_c + 60, s.znane[znany], st[:, 0], k, pc) != -1
    # The whole formation from X to D has to fit in the longest allowed one, counted in candles.
    koniec = np.r_[s.znane, np.full(maks, m1.wiedza_do)][pkt[:, 0] + maks]
    dotyk = _dotyk_strefy(m1.t, m1.h, m1.l, s.znane[znany], koniec, st[:, 0], k, pc)
    pominiete["strefa D dotknięta przed potwierdzeniem C"] = int(przed.sum())
    pominiete["cena przebiła C przed strefą D"] = int((~przed & (dotyk == -2)).sum())
    pominiete["cena nie doszła do strefy D"] = int((~przed & (dotyk == -1)).sum())
    m = ~przed & (dotyk >= 0)
    # Two equal tops can both be C of the same formation: the same touch is one signal.
    kolej = np.lexsort((-pkt[:, 0], st[:, 2], np.round(st[:, 0], 9), k, dotyk))
    ten_sam = np.zeros(len(pkt), bool)
    widziane = set()
    for e in kolej[m[kolej]].tolist():
        klucz = (int(dotyk[e]), int(k[e]), round(float(st[e, 0]), 9))
        ten_sam[e] = klucz in widziane
        widziane.add(klucz)
    pominiete["inna formacja z tych samych punktów"] += int(ten_sam.sum())
    m &= ~ten_sam
    pkt, st, dotyk, znany = pkt[m], st[m], dotyk[m], znany[m]
    ix, ia, ib, ic, k, f = pkt.T
    td = m1.t[dotyk]
    x, a_ = np.where(k > 0, s.l[ix], s.h[ix]), np.where(k > 0, s.h[ia], s.l[ia])
    b_, c_ = np.where(k > 0, s.l[ib], s.h[ib]), np.where(k > 0, s.h[ic], s.l[ic])
    d = st[:, 0]
    bufor = BUFOR * atr(s.h, s.l, s.c, 14)[znany]
    za_x = np.array([w.sl_za_x for w in FORMACJE.values()])[f]
    return zdarzenia(
        td + 60, k,
        strefa_od=np.minimum(d, st[:, 1]), strefa_do=np.maximum(d, st[:, 1]),
        niewazne=pierwsze_zamkniecie_za(s.c, s.znane, np.searchsorted(s.znane, td, side="right"), st[:, 1], k),
        sl=np.where(za_x, x, st[:, 1]) - k * bufor,
        tp1=d + 0.382 * (a_ - d), tp2=d + 0.618 * (a_ - d), udzial1=0.5, limit=d, rodzaj=f,
        rodzaje=NAZWY, pominiete=pominiete,
        punkty={"X": (s.t[ix], x), "A": (s.t[ia], a_), "B": (s.t[ib], b_), "C": (s.t[ic], c_), "D": (td, d)},
    )  # fmt: skip


zarejestruj(Klocek(
    "harmoniczne", "Harmoniczne", "Formacja harmoniczna", ("sygnal",),
    (
        Parametr("formacje", "Formacje", ["Gartley", "Bat", "Butterfly", "Crab"], opcje=tuple((n, n) for n in NAZWY)),
        Parametr("tolerancja", "Tolerancja proporcji", 3.0, 0.5, 10, 0.5, jednostka="p.p."),
        SWING,
        Parametr("maks_swiec", "Najdłuższa formacja", 200, 20, 1000, 10, jednostka="świec"),
    ),
    formacje,
    lambda p: f"dotknięcie strefy D formacji {', '.join(n for n in NAZWY if n in p['formacje'])} (tolerancja {p['tolerancja']:g} p.p.)",
    opis_sl="za X (Gartley, Bat) albo za strefą D (Butterfly, Crab)", opis_tp="połowa na 38,2% i połowa na 61,8% ruchu od A do D",
))  # fmt: skip
