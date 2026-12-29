"""Blocks that look at more than one pair: strength of both currencies and divergence between pairs."""

from __future__ import annotations

import numpy as np
from numba import njit

from ..silnik.stale import NIGDY, R
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .kalendarz import OKNA_ZMIAN, zgodne_okna
from .narzedzia import EPS, odcinki, pierwsze_zamkniecie_za
from .plynnosc import MIN_SL, SWING, bez_spreadu, cale_swingi, z_dosc_dalekim_sl

NURT = "Porównanie par"
ZAPAS = 2  # pips between the farther swing and the stop
# From these four pairs come the levels of the euro, dollar, Aussie, franc and pound.
KOSZYK = ("AUDUSD", "EURGBP", "EURUSD", "USDCHF")
# The pair that shares a currency and usually goes the same way (1) or the opposite way (-1). Written
# down before any result.
PARTNER = {
    "AUDUSD": ("EURUSD", 1), "EURAUD": ("AUDUSD", -1), "EURGBP": ("EURUSD", 1), "EURUSD": ("USDCHF", -1),
    "USDCHF": ("EURUSD", -1), "USDCAD": ("AUDUSD", -1), "USDJPY": ("USDCHF", 1), "XAUUSD": ("EURUSD", 1),
}  # fmt: skip


def _w_chwilach(s: Swiece, x: Swiece) -> np.ndarray:
    """For every candle of `s` the last candle of `x` known when it closes; -1: none."""
    return np.searchsorted(x.znane, s.znane, side="right") - 1


def poziomy(s: Swiece, obok: dict[str, Swiece]) -> dict[str, np.ndarray]:
    """Logarithm of every currency's price in dollars at the closes of `s`."""

    def log(para: str) -> np.ndarray:
        if para == s.para:
            return np.log(s.c)
        x = obok[para]
        i = _w_chwilach(s, x)
        return np.where(i >= 0, np.log(x.c)[np.maximum(i, 0)], np.nan) if len(x) else np.full(len(s), np.nan)

    eur = log("EURUSD")
    w = {
        "USD": np.zeros(len(s)),
        "EUR": eur,
        "AUD": log("AUDUSD"),
        "CHF": -log("USDCHF"),
        "GBP": eur - log("EURGBP"),
    }
    baza, kwotowana = s.para[:3], s.para[3:]
    if kwotowana not in w:
        w[kwotowana] = w[baza] - np.log(s.c)
    elif baza not in w:
        w[baza] = w[kwotowana] + np.log(s.c)
    return w


def sila(s: Swiece, m1: DaneM1 | None, p: dict, obok: dict[str, Swiece]) -> Zdarzenia:
    w = poziomy(s, obok)
    baza, kwotowana = s.para[:3], s.para[3:]
    inne = np.mean([x for k, x in w.items() if k not in (baza, kwotowana)], axis=0)

    def znak(n: int) -> np.ndarray:
        a, b = (np.full(len(s), np.nan) for _ in range(2))
        a[n:], b[n:] = (np.subtract(x[n:], x[:-n]) for x in (w[baza] - inne, w[kwotowana] - inne))
        # Both sides have to pull: the base stronger than the rest and the quoted currency weaker, or the reverse.
        z = np.where((a > EPS) & (b < -EPS), 1.0, np.where((a < -EPS) & (b > EPS), -1.0, 0.0))
        return np.where(np.isnan(a) | np.isnan(b), np.nan, z)

    g, prog = zgodne_okna(znak, p)
    gora, dol = odcinki(g >= prog, s.znane), odcinki(g <= -prog, s.znane)
    x = np.r_[gora, dol]
    return zdarzenia(
        x[:, 1], np.r_[np.ones(len(gora)), -np.ones(len(dol))], niewazne=x[:, 2],
        punkty={"siła walut": (s.t[x[:, 0]], s.c[x[:, 0]])},
    )  # fmt: skip


@njit(cache=True)
def _skrajne(x, a, b, strona):
    w = np.full(len(a), np.nan)
    for e in range(len(a)):
        for i in range(a[e], b[e]):
            if np.isnan(w[e]) or strona * (x[i] - w[e]) > 0:
                w[e] = x[i]
    return w


def smt(s: Swiece, m1: DaneM1, p: dict, obok: dict[str, Swiece]) -> Zdarzenia:
    if s.para not in PARTNER:
        return zdarzenia(np.empty(0, np.int64), np.empty(0, np.int64))
    partner, zgodnie = PARTNER[s.para]
    d = obok[partner]
    # Around 17:00 the bid falls away from the middle in every pair. A pair that goes the opposite way shows no
    # high to match such a low, so it would look like a divergence.
    x, y = bez_spreadu(s, m1), bez_spreadu(d, next(q for q in m1.obok if q.para == partner))
    czesci = []
    for strona in (1, -1):  # highs give shorts, lows give longs
        n = np.array(cale_swingi(x, p["swing"], strona))
        j, i = n[:, :-1], n[:, 1:]
        blisko = i[1] - j[1] <= p["okno"]
        j, i = j[:, blisko], i[:, blisko]
        wlasne, q = x.skraj(strona)[0], zgodnie * strona
        dalej = strona * (wlasne[i[1]] - wlasne[j[1]]) > EPS
        # Highs (1) or lows (-1) of the partner over the candles that made the swing; NaN when it has none.
        a, b = (
            _skrajne(y.skraj(q)[0], np.searchsorted(d.t, s.t[k[0]]), np.searchsorted(d.znane, s.znane[k[2]], side="right"), q)
            for k in (i, j)
        )  # fmt: skip
        # EPS is for prices near one; a yen pair only makes the tie narrower, never a false extreme.
        dalej_partner = q * (a - b) > EPS
        m = (
            ~np.isnan(a)
            & ~np.isnan(b)
            & (dalej & ~dalej_partner if p["kto"] == "ta" else dalej != dalej_partner)
        )
        czesci.append((i[1][m], i[2][m], j[1][m], np.full(m.sum(), -strona)))
    i, potwierdza, j, kier = (np.concatenate(v) for v in zip(*czesci, strict=True))
    nowy, dawny = (x.wybrany(k, -kier) for k in (i, j))
    skraj = np.where(kier < 0, np.maximum(nowy, dawny), np.minimum(nowy, dawny))
    koniec = np.r_[s.znane, NIGDY][np.minimum(potwierdza + p["aktywne"], len(s))]
    w = zdarzenia(
        s.znane[potwierdza], kier, strefa_od=np.minimum(nowy, dawny), strefa_do=np.maximum(nowy, dawny),
        niewazne=np.minimum(koniec, pierwsze_zamkniecie_za(s.c, s.znane, potwierdza + 1, skraj, kier)),
        sl=skraj - kier * ZAPAS * s.pip, tp_typ=R, tp1=2.0,
        punkty={"wcześniejszy swing": (s.t[j], dawny), "swing bez zgody drugiej pary": (s.t[i], nowy), "sygnał": (s.t[potwierdza], s.c[potwierdza])},
    )  # fmt: skip
    return z_dosc_dalekim_sl(w, w.pkt_c[:, 2], m1, p)


def _opis_sily(p: dict) -> str:
    trzy = f"{p['krotki']}, {p['sredni']} i {p['dlugi']} świec"
    okna = {
        "wiekszosc": f"; z okien {trzy} więcej musi być za niż przeciw", "wszystkie": f" we wszystkich oknach: {trzy}",
        "sredni": f" w ciągu {p['sredni']} świec", "dlugi": f" w ciągu {p['dlugi']} świec",
    }[p["zgodnosc"]]  # fmt: skip
    return f"pierwsza waluta pary zyskuje do reszty koszyka (EUR, USD, AUD, CHF, GBP), a druga traci{okna}"


def _opis_smt(p: dict) -> str:
    kto = "ta para robi" if p["kto"] == "ta" else "jedna z par robi"
    return f"{kto} niższy dołek niż poprzedni (najdalej {p['okno']} świec wcześniej), a druga, zwykle idąca razem z nią, nie"


zarejestruj(Klocek(
    "sila_walut", NURT, "Siła obu walut", ("kontekst",), OKNA_ZMIAN, sila, _opis_sily, obok=KOSZYK,
))  # fmt: skip
zarejestruj(Klocek(
    "smt", NURT, "Dywergencja między parami (SMT)", ("kontekst", "sygnal"),
    (
        SWING,
        Parametr("okno", "Najdalej do poprzedniego swingu", 60, 3, 500, jednostka="świec",
                 podpowiedz="Większa wartość porównuje też szczyty i dołki odległe w czasie."),
        Parametr("kto", "Która para robi nowy szczyt lub dołek", "obie", opcje=(("obie", "dowolna z dwóch"), ("ta", "tylko handlowana")),
                 podpowiedz="Tylko handlowana: sygnał powstaje wyłącznie na nowym szczycie albo dołku tej pary."),
        Parametr("aktywne", "Jak długo działa jako kontekst", 24, 1, 500, jednostka="świec",
                 podpowiedz="Większa wartość pozwala dłużej czekać na sygnał."),
        MIN_SL,
    ),
    smt, _opis_smt, kontekst_bez_strefy=True, obok=tuple(sorted({b for b, _ in PARTNER.values()})),
    opis_sl="2 pipsy za dalszym z dwóch swingów", opis_tp="2 × ryzyko",
))  # fmt: skip
