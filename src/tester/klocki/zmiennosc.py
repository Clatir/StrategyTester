"""Volatility: its state, squeezes, breaks from the open of the day, abnormal days and weekend gaps.

Daily measures use only quotes from 18:00 to 16:45 New York time. In between the spread is several times
wider, which in bid prices looks like a fall that never happened.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit

from .. import czas
from ..silnik.stale import CENA, DYSTANS
from ..silnik.zlecenia import Wyjscia
from ..swiece import DaneM1, Swiece, zloz
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import EPS, MIEJSCA, atr, odcinki, odmien, sma

NURT = "Zmienność"
# Minutes of the FX day, which starts at 17:00.
OD_18, OD_19, DO_16, DO_1645 = 60, 120, 1380, 1425
PELNA = 20 / 24  # a candle with less of its minutes is a holiday: its range says nothing about the market
KALENDARZ_DNI = 31  # exit hours are known ahead, so the clock runs past the last candle


@dataclass(frozen=True)
class _Miary:
    """Prices of consecutive periods without the minutes around 17:00. The last period may still be open."""

    od: np.ndarray
    do: np.ndarray
    pierwsza: np.ndarray  # M1 index of the first and last quote counted; -1: none
    ostatnia: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    pelna: np.ndarray

    def przed(self, x: np.ndarray) -> np.ndarray:
        """Per period: the value of `x`, one per full period, from the last full period before it."""
        return np.r_[np.nan, x][np.cumsum(self.pelna) - self.pelna]


@njit(cache=True)
def _zbierz(t, h, l, a, b, doba):
    poz, w = np.full((len(a), 2), -1), np.full((len(a), 2), np.nan)
    for d in range(len(a)):
        for i in range(a[d], b[d]):
            if not OD_18 <= (t[i] - doba[d]) // 60 < DO_1645:
                continue
            if poz[d, 0] < 0:
                poz[d, 0], w[d, 0], w[d, 1] = i, h[i], l[i]
            poz[d, 1] = i
            w[d, 0], w[d, 1] = max(w[d, 0], h[i]), min(w[d, 1], l[i])
    return poz, w


def _miary(m1: DaneM1, od: np.ndarray, do: np.ndarray) -> _Miary:
    a, b = np.searchsorted(m1.t, od), np.searchsorted(m1.t, do)
    poz, w = _zbierz(m1.t, m1.h, m1.l, a, b, czas.poczatek_swiecy(od, czas.DOBA))
    i, j = poz.T
    jest = i >= 0
    pelna = jest & (b - a >= PELNA * (do - od) / 60) & (od >= m1.wiedza_od)
    o, c = np.full(len(od), np.nan), np.full(len(od), np.nan)
    o[jest], c[jest] = m1.o[i[jest]], m1.c[j[jest]]
    return _Miary(od, do, i, j, o, w[:, 0], w[:, 1], c, pelna)


def _doby(m1: DaneM1) -> _Miary:
    """FX days with any candle. Built from the calendar, because the clock of every minute is slow."""
    if not len(m1):
        od = np.empty(0, np.int64)
    else:
        a, b = czas.numer_doby_fx(m1.t[[0, -1]])
        od = czas.z_lokalnego(np.arange(a, b + 1) * czas.DOBA - czas.PRZESUNIECIE_DOBY)
        # In March a Saturday counted as 24 hours would reach into Sunday evening.
        od = od[czas.rynek_otwarty(od)]
        od = od[np.searchsorted(m1.t, od) < np.searchsorted(m1.t, od + czas.DOBA)]
    return _miary(m1, od, od + czas.DOBA)


def _okna(x: np.ndarray, n: int) -> np.ndarray:
    return np.lib.stride_tricks.sliding_window_view(x, n) if len(x) >= n else np.empty((0, n))


def _od_poczatku(x: np.ndarray, ile: int) -> np.ndarray:
    """Values of windows put at their last candle; NaN where there is no whole window."""
    return np.r_[np.full(ile - len(x), np.nan), x].round(MIEJSCA)


def _obie_strony(
    znane: np.ndarray,
    niewazne: np.ndarray,
    punkt: tuple[str, np.ndarray, np.ndarray],
    rodzaj: np.ndarray | int = 0,
    rodzaje: tuple[str, ...] = ("",),
) -> Zdarzenia:
    """A condition that says nothing about direction: one event for long and one for short."""
    nazwa, t, c = punkt
    n = len(znane)
    i = np.tile(np.arange(n), 2)
    return zdarzenia(
        znane[i], np.repeat([1, -1], n), niewazne=niewazne[i], punkty={nazwa: (t[i], c[i])},
        rodzaj=np.broadcast_to(rodzaj, n)[i], rodzaje=rodzaje,
    )  # fmt: skip


# --- state of volatility -------------------------------------------------------------------------

LAMBDA, ROZRUCH = 0.94, 22  # RiskMetrics weight; days before its average means anything


@njit(cache=True)
def _wygladz(x):
    w = x.copy()
    for i in range(1, len(x)):
        w[i] = LAMBDA * w[i - 1] + (1 - LAMBDA) * x[i]
    return w


@njit(cache=True)
def _z_m5(t, c, pierwsza, ostatnia):
    """Per day: sum of squared changes between M5 closes, in percent, without the change from the day before."""
    w = np.zeros(len(pierwsza))
    for d in range(len(w)):
        poprzedni = np.nan
        for i in range(max(0, pierwsza[d]), ostatnia[d] + 1):
            if i == ostatnia[d] or t[i + 1] // 300 != t[i] // 300:
                x = 100 * np.log(c[i])
                if not np.isnan(poprzedni):
                    w[d] += (x - poprzedni) ** 2
                poprzedni = x
    return w


def zmiennosc(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    d = _doby(m1)
    q = np.flatnonzero(d.pelna & (d.do <= m1.wiedza_do))
    if p["miara"] == "m5":
        rv = _z_m5(m1.t, m1.c, d.pierwsza, d.ostatnia)[q].round(MIEJSCA)
        prognoza = np.sqrt((rv + sma(rv, 5) + sma(rv, 22)) / 3).round(MIEJSCA)
    else:
        r = 100 * np.diff(np.log(d.c[q]))
        prognoza = np.r_[np.full(min(1, len(q)), np.nan), _wygladz(r**2)].round(MIEJSCA)
        prognoza[:ROZRUCH] = np.nan
    okna = _okna(prognoza, p["okno"])
    nizsze = (okna <= okna[:, -1:]).sum(axis=1).astype(float)
    nizsze[np.isnan(okna).any(axis=1)] = np.nan
    odsetek = _od_poczatku(100 * nizsze / p["okno"], len(q))
    with np.errstate(invalid="ignore"):
        stan = {
            "wysoka": odsetek >= p["prog"] - EPS,
            "nie_wysoka": odsetek < p["prog"] - EPS,
            "niska": odsetek <= 100 - p["prog"] + EPS,
        }[p["stan"]]
    w = odcinki(stan, d.do[q])
    i = q[w[:, 0]]
    return _obie_strony(w[:, 1], w[:, 2], ("zmiana stanu", m1.t[d.ostatnia[i]], d.c[i]))


STANY = (("wysoka", "wysoka"), ("nie_wysoka", "nie wysoka"), ("niska", "niska"))


def _opis_zmiennosci(p: dict) -> str:
    reszta = 100 - p["prog"]
    gdzie = {
        "wysoka": f"w najwyższych {reszta}%",
        "nie_wysoka": f"poza najwyższymi {reszta}%",
        "niska": f"w najniższych {reszta}%",
    }[p["stan"]]
    jaka = "niedawna dzienna zmienność" if p["miara"] == "m5" else "zmienność według RiskMetrics"
    jest = "nie jest wysoka" if p["stan"] == "nie_wysoka" else f"jest {p['stan']}"
    return f"{jaka} {jest} ({gdzie} z ostatnich {p['okno']} dni, znana po zamknięciu doby)"


# --- squeezes ------------------------------------------------------------------------------------

UKLADY = (
    ("nr7_id_nr4", "NR7 albo świeca wewnętrzna z NR4"), ("nr7", "NR7: najwęższa z 7"), ("nr4", "NR4: najwęższa z 4"),
    ("id", "świeca wewnętrzna"), ("id_nr4", "świeca wewnętrzna i zarazem NR4"),
)  # fmt: skip


def _najwezsza(z: np.ndarray, n: int) -> np.ndarray:
    """Narrower than each of the n - 1 candles before it. An equal range is not narrower."""
    w = np.zeros(len(z), bool)
    w[n - 1 :] = z[n - 1 :] < _okna(z, n)[:, :-1].min(axis=1) - EPS
    return w


def sciesnienie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    d = _miary(m1, s.t, s.znane)
    q = np.flatnonzero(d.pelna)
    h, l = d.h[q], d.l[q]
    nr7, nr4 = _najwezsza(h - l, 7), _najwezsza(h - l, 4)
    wewn = np.zeros(len(q), bool)
    wewn[1:] = (h[1:] < h[:-1] - EPS) & (l[1:] > l[:-1] + EPS)
    jest = {"nr7": nr7, "nr4": nr4, "id": wewn, "id_nr4": wewn & nr4, "nr7_id_nr4": nr7 | (wewn & nr4)}
    k = np.flatnonzero(jest[p["uklad"]])
    i = q[k]
    minuty = int(s.znane[0] - s.t[0]) // 60 * p["swiece"] if len(s) else 1
    return _obie_strony(
        s.znane[i], czas.dodaj_minuty_rynku(s.znane[i], minuty), ("układ", s.t[i], d.h[i]),
        np.select([nr7[k], wewn[k] & nr4[k], wewn[k]], [0, 3, 2], 1),
        ("NR7", "NR4", "świeca wewnętrzna", "świeca wewnętrzna i NR4"),
    )  # fmt: skip


def _opis_sciesnienia(p: dict) -> str:
    co = {
        "nr7": "najwęższa z 7 świec", "nr4": "najwęższa z 4 świec", "id": "świeca wewnętrzna",
        "id_nr4": "świeca wewnętrzna, zarazem najwęższa z 4",
        "nr7_id_nr4": "najwęższa z 7 świec albo świeca wewnętrzna, zarazem najwęższa z 4",
    }[p["uklad"]]  # fmt: skip
    n = p["swiece"]
    ile = "poprzednia świeca była ściśnięta" if n == 1 else f"jedna z {n} poprzednich świec była ściśnięta"
    return f"{ile} ({co})"


# --- breaks from the open of the day -------------------------------------------------------------

MIARY = (
    ("zakres", "wczorajszy zakres"), ("stretch", "stretch Crabela z 10 dni"), ("dual", "zakres Dual Thrust z 4 dni"),
)  # fmt: skip


def _odleglosc(d: _Miary, miara: str) -> np.ndarray:
    """Per day: distance from the open known before that day starts, from full days only."""
    o, h, l, c = (x[d.pelna] for x in (d.o, d.h, d.l, d.c))
    if miara == "zakres":
        w = h - l
    elif miara == "stretch":
        w = _okna(np.minimum(h - o, o - l), 10).mean(axis=1)
    else:
        w = np.maximum(
            _okna(h, 4).max(axis=1) - _okna(c, 4).min(axis=1), _okna(c, 4).max(axis=1) - _okna(l, 4).min(axis=1)
        )  # fmt: skip
    return d.przed(_od_poczatku(w, len(o)))


@njit(cache=True)
def _wybicia(t, h, l, doba, od, do, gora, dol):
    """Per day the first minute beyond either level before 16:00; both levels at once give nothing."""
    w, ile = np.empty((len(od), 3), np.int64), 0
    for d in range(len(od)):
        if np.isnan(gora[d]):
            continue
        for i in range(od[d], do[d]):
            if (t[i] - doba[d]) // 60 >= DO_16:
                break
            nad, pod = h[i] > gora[d] + EPS, l[i] < dol[d] - EPS
            if nad or pod:
                if nad != pod:
                    w[ile, 0], w[ile, 1], w[ile, 2] = i, d, 1 if nad else -1
                    ile += 1
                break
    return w[:ile]


def od_otwarcia(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    d = _doby(m1)
    x = p["k"] * _odleglosc(d, p["miara"])
    i, e, k = _wybicia(m1.t, m1.h, m1.l, d.od, d.pierwsza, d.ostatnia + 1, d.o + x, d.o - x).T
    poziom = d.o[e] + k * x[e]
    z = zdarzenia(
        m1.t[i] + 60, k, strefa_od=poziom, strefa_do=poziom, sl_typ=CENA, sl=d.o[e],
        punkty={"otwarcie": (m1.t[d.pierwsza[e]], d.o[e]), "przebicie": (m1.t[i], poziom)},
    )  # fmt: skip
    return _bez_bliskich(z, x[e], p, m1)


BLISKI_SL = "SL bliżej niż najmniejszy dozwolony"


def _bez_bliskich(z: Zdarzenia, odleglosc: np.ndarray, p: dict, m1: DaneM1) -> Zdarzenia:
    """`z` must come sorted, one event at a time, so that distances keep their places."""
    ok = odleglosc >= p["min_sl"] * m1.pip - EPS
    z.pominiete[BLISKI_SL] = int((~ok).sum())
    return z.wybierz(ok)


# --- abnormal days -------------------------------------------------------------------------------

TRYBY = (
    ("w_trakcie", "tego samego dnia, za ruchem"), ("po_dniu", "następnego dnia, przeciw ruchowi"),
    ("po_dniu_za", "następnego dnia, za ruchem"),
)  # fmt: skip


def _srednia_i_odchylenie(x: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    w = _okna(x, n)
    return _od_poczatku(w.mean(axis=1), len(x)), _od_poczatku(w.std(axis=1, ddof=1), len(x))


def _pierwsze_w_dobie(maska: np.ndarray, doba: np.ndarray) -> np.ndarray:
    i = np.flatnonzero(maska)
    return i[np.diff(doba[i], prepend=-1) != 0]


def dzien_nietypowy(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    d = _doby(m1)
    e = np.searchsorted(d.od, s.t, side="right") - 1
    koniec = (s.znane - d.od[e]) // 60  # minute of the day in which the candle closes
    if p["tryb"] == "w_trakcie":
        return _w_trakcie(s, m1, p, d, e, koniec)
    zamkniecia = d.c[d.pelna]
    zmiana = np.full(len(zamkniecia), np.nan)
    zmiana[1:] = 100 * (zamkniecia[1:] / zamkniecia[:-1] - 1)
    # Shifted by one: the judged day stays out of its own mean and deviation.
    sr, odch = (np.r_[np.nan, x][:-1] for x in _srednia_i_odchylenie(zmiana, p["n"]))
    ruch = (zmiana - sr > p["k"] * odch + EPS) * 1 - (zmiana - sr < -p["k"] * odch - EPS) * 1
    strona = np.zeros(len(d.od), np.int64)
    strona[d.pelna] = ruch if p["tryb"] == "po_dniu_za" else -ruch
    kier = np.r_[0, strona][e]  # of the day before
    j = _pierwsze_w_dobie((koniec >= OD_19) & (koniec < DO_16) & (kier * (s.c - s.o) > EPS), e)
    dni = zloz(m1, "D")
    a = np.r_[np.nan, atr(dni.h, dni.l, dni.c, 14)][np.searchsorted(dni.znane, s.znane[j], side="right")]
    w = e[j] - 1
    # The full day before the abnormal one, for the chart.
    pelne = np.flatnonzero(d.pelna)
    v = pelne[np.searchsorted(pelne, w) - 1] if len(w) else w
    z = zdarzenia(
        s.znane[j], kier[j], strefa_od=s.l[j], strefa_do=s.h[j], sl_typ=DYSTANS, sl=p["sl_atr"] * a,
        punkty={"zamknięcie przed": (m1.t[d.ostatnia[v]], d.c[v]), "zamknięcie po": (m1.t[d.ostatnia[w]], d.c[w])},
    )  # fmt: skip
    m = ~np.isnan(z.sl)
    return _bez_bliskich(z.wybierz(m), z.sl[m], p, m1)


def _w_trakcie(s: Swiece, m1: DaneM1, p: dict, d: _Miary, e: np.ndarray, koniec: np.ndarray) -> Zdarzenia:
    sr, odch = _srednia_i_odchylenie(100 * (d.c / d.o - 1)[d.pelna], p["n"])
    otwarta = np.where(d.pierwsza >= 0, m1.t[d.pierwsza], m1.wiedza_do) if len(m1) else d.od
    w_dobie = (koniec > OD_18) & (koniec < DO_16) & (otwarta[e] < s.znane)
    nr, strony, progi = [], [], []
    for strona in (1, -1):
        poziom = d.o * (1 + d.przed(sr + strona * p["k"] * odch) / 100)
        za = (strona * (s.c - poziom[e]) > EPS) & (strona * (poziom - d.o)[e] > EPS)
        i = _pierwsze_w_dobie(w_dobie & za, e)
        nr.append(i)
        strony.append(np.full(len(i), strona))
        progi.append(poziom[e[i]])
    j, k, prog = np.concatenate(nr), np.concatenate(strony), np.concatenate(progi)
    kolej = np.lexsort((-k, j))
    j, k, prog = j[kolej], k[kolej], prog[kolej]
    o = d.o[e[j]]
    z = zdarzenia(
        s.znane[j], k, strefa_od=prog, strefa_do=prog, sl_typ=CENA, sl=o + p["sl_czesc"] * (prog - o),
        punkty={"otwarcie": (otwarta[e[j]], o), "za progiem": (s.t[j], s.c[j])},
    )  # fmt: skip
    return _bez_bliskich(z, k * (s.c[j] - z.sl), p, m1)


def _opis_nietypowego(p: dict) -> str:
    ile = f"{p['k']:g} × odchylenie z {p['n']} {odmien(p['n'], 'dnia', 'dni', 'dni')}"
    if p["tryb"] == "w_trakcie":
        return f"świeca zamyka się w stronę transakcji dalej od otwarcia doby niż średnia i {ile}"
    ruch = "w stronę transakcji" if p["tryb"] == "po_dniu_za" else "przeciw transakcji"
    return (
        f"pierwsza świeca od 19:00 NY zamknięta w stronę transakcji po dniu, "
        f"który zmienił cenę {ruch} o więcej niż średnia i {ile}"
    )


def _sl_nietypowego(p: dict) -> str:
    if p["tryb"] != "w_trakcie":
        return f"{p['sl_atr']:g} × ATR(14) z D od wejścia"
    if p["sl_czesc"] == 0:
        return "na otwarciu doby"
    return f"{100 * p['sl_czesc']:g}% drogi od otwarcia doby do progu"


# --- weekend gaps --------------------------------------------------------------------------------

KWADRANS = 900
DNI_WYJSCIA = (("piatek", "piątek"), ("sroda", "środę"), ("poniedzialek", "poniedziałek"))
DZIEN_WYJSCIA = {"poniedzialek": 0, "sroda": 2, "piatek": 4}


def luka_weekendowa(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    if not len(m1):
        return zdarzenia(m1.t, m1.t)
    pierwszy, ostatni = czas.numer_tygodnia_fx(m1.t[[0, -1]])
    # Sunday 17:00 of every week on the New York clock.
    start = (np.arange(pierwszy, ostatni + 1) * 7 - 3) * czas.DOBA - czas.PRZESUNIECIE_DOBY
    piatek, niedziela = start + 4 * czas.DOBA, start + 7 * czas.DOBA
    a = np.searchsorted(m1.t, czas.z_lokalnego(piatek + DO_1645 * 60)) - 1
    b = np.searchsorted(m1.t, czas.z_lokalnego(niedziela + OD_18 * 60))
    # Both quotes have to come from the days next to the weekend, else a holiday hides in between.
    m = (a >= 0) & (b < len(m1))
    a, b, piatek, niedziela = a[m], b[m], piatek[m], niedziela[m]
    znane = (m1.t[b] // KWADRANS + 1) * KWADRANS
    m = (m1.t[a] >= czas.z_lokalnego(piatek)) & (m1.t[b] < czas.z_lokalnego(niedziela + czas.DOBA))
    m &= znane <= m1.wiedza_do
    a, znane = a[m], znane[m]
    b = np.searchsorted(m1.t, znane) - 1
    pt, nd = m1.c[a], m1.c[b]
    dni = zloz(m1, "D")
    sr = np.r_[np.nan, atr(dni.h, dni.l, dni.c, 14)][np.searchsorted(dni.znane, znane, side="right")]
    luka = (100 * np.log(nd / pt)).round(MIEJSCA)
    if p["prog"] == "atr":
        kier = -np.sign(nd - pt) * (np.abs(nd - pt) > p["prog_atr"] * sr + EPS)
    else:
        kier = np.zeros(len(luka))
        for i in range(p["min_weekendow"], len(luka)):
            dol, gora = np.quantile(luka[:i], [p["kwantyl"] / 100, 1 - p["kwantyl"] / 100])
            kier[i] = (luka[i] < dol - EPS) * 1 - (luka[i] > gora + EPS) * 1
    z = zdarzenia(
        znane, kier, strefa_od=np.minimum(pt, nd), strefa_do=np.maximum(pt, nd), sl_typ=DYSTANS, sl=p["sl_atr"] * sr,
        tp_typ=CENA, tp1=pt if p["cel"] == "piatek" else np.nan,
        punkty={"piątek 16:45": (m1.t[a], pt), "po weekendzie": (m1.t[b], nd)},
    )  # fmt: skip
    return z.wybierz((z.kier != 0) & ~np.isnan(z.sl))


def _opis_luki(p: dict) -> str:
    if p["prog"] == "atr":
        ile = f"większa niż {p['prog_atr']:g} × ATR(14) z D"
    else:
        ile = f"wśród {p['kwantyl']:g}% największych w tę stronę ze wszystkich wcześniejszych weekendów"
    return f"luka weekendowa przeciw transakcji ({ile}), mierzona od piątku 16:45 do niedzieli 18:15 NY"


# --- closing by the clock ------------------------------------------------------------------------


def _zegar(s: Swiece, wejscie: tuple[int, ...], wyjscie: tuple[int, ...]) -> Wyjscia:
    """No position from 16:00 on days `wyjscie` until 18:00 on days `wejscie` (Monday = 0), whatever the prices."""
    if not len(s):
        return Wyjscia.brak()
    pierwszy, ostatni = czas.lokalny(np.array([s.t[0], s.znane[-1]])) // czas.DOBA
    dni = np.arange(pierwszy, ostatni + KALENDARZ_DNI + 1)
    tydzien = (dni + 3) % 7
    a, b = dni[np.isin(tydzien, wejscie)], dni[np.isin(tydzien, wyjscie)]
    t = czas.z_lokalnego(np.r_[a * czas.DOBA + 18 * czas.GODZINA, b * czas.DOBA + 16 * czas.GODZINA])
    kolej = np.argsort(t)
    stan = (np.arange(len(t)) >= len(a))[kolej]
    return Wyjscia.stany(t[kolej], stan, stan)


def wyjscie_o_16(s: Swiece, p: dict) -> Wyjscia:
    return _zegar(s, (6, 0, 1, 2, 3), (0, 1, 2, 3, 4))


def wyjscie_z_luki(s: Swiece, p: dict) -> Wyjscia:
    return _zegar(s, (6,), (DZIEN_WYJSCIA[p["wyjscie"]],))


MIN_SL = Parametr(
    "min_sl", "Najbliższy dozwolony SL", 10, 0, 200, jednostka="pipsów",
    podpowiedz="Większa wartość pomija więcej sygnałów, w których koszty zjadają dużą część ryzyka.",
)  # fmt: skip
O_16 = "brak, wychodzę o 16:00 NY tego samego dnia"

zarejestruj(Klocek(
    "zmiennosc", NURT, "Stan zmienności", ("kontekst",),
    (
        Parametr("stan", "Zmienność ma być", "wysoka", opcje=STANY,
                 podpowiedz="Wysoka pasuje do wybić, spokojniejszy rynek do trendu i powrotów."),
        Parametr("prog", "Próg wysokiej", 70, 50, 99, jednostka="% dni",
                 podpowiedz="Większa wartość zostawia mniej dni wysokich i niskich, za to bardziej skrajnych."),
        Parametr("okno", "Porównanie z ostatnimi", 250, 20, 1000, jednostka="dni",
                 podpowiedz="Większa wartość porównuje z dłuższą historią, więc stan zmienia się rzadziej."),
        Parametr("miara", "Miara zmienności", "m5", opcje=(("m5", "ruchy M5 z dnia, tygodnia i miesiąca"), ("rm", "RiskMetrics z cen dziennych")),
                 podpowiedz="Ruchy M5 szybciej pokazują zmianę, RiskMetrics jest wolniejsza."),
    ),
    zmiennosc, _opis_zmiennosci,
))  # fmt: skip
zarejestruj(Klocek(
    "sciesnienie", NURT, "Ściśnięcie przed wybiciem", ("kontekst",),
    (
        Parametr("uklad", "Układ", "nr7_id_nr4", opcje=UKLADY,
                 podpowiedz="Najwęższa z 7 trafia się rzadziej niż najwęższa z 4."),
        Parametr("swiece", "Ważne przez następne", 1, 1, 20, jednostka="świec",
                 podpowiedz="Większa wartość daje wybiciu więcej czasu i więcej transakcji."),
    ),
    sciesnienie, _opis_sciesnienia,
))  # fmt: skip
zarejestruj(Klocek(
    "od_otwarcia", NURT, "Wybicie od otwarcia doby", ("sygnal",),
    (
        Parametr("miara", "Miara odległości", "zakres", opcje=MIARY,
                 podpowiedz="Stretch to mniejszy z ruchów od otwarcia, więc poziom leży bliżej niż przy zakresie."),
        Parametr("k", "Ile razy ta odległość", 0.5, 0.1, 3, 0.1,
                 podpowiedz="Większa wartość czeka na silniejszy ruch, więc sygnałów jest mniej, a SL jest dalej."),
        MIN_SL,
    ),
    od_otwarcia,
    lambda p: f"cena odchodzi od otwarcia doby (18:00 NY) w stronę transakcji o {p['k']:g} × {dict(MIARY)[p['miara']]}",
    wyjscie_o_16, opis_sl="na otwarciu doby", opis_tp=O_16,
))  # fmt: skip
zarejestruj(Klocek(
    "dzien_nietypowy", NURT, "Dzień nietypowy", ("sygnal",),
    (
        Parametr("tryb", "Kiedy i w którą stronę", "w_trakcie", opcje=TRYBY,
                 podpowiedz="Za ruchem w dniu, w którym trwa, albo dopiero następnego dnia."),
        Parametr("n", "Zwykły ruch liczony z", 30, 5, 250, jednostka="dni",
                 podpowiedz="Większa wartość wolniej dopasowuje próg do bieżącej zmienności."),
        Parametr("k", "Próg: ile odchyleń", 2.0, 0.5, 5, 0.1,
                 podpowiedz="Większa wartość zostawia tylko rzadsze i większe ruchy."),
        Parametr("sl_czesc", "SL w trakcie dnia: część drogi do progu", 0.5, 0, 0.9, 0.1,
                 podpowiedz="Zero stawia SL na otwarciu doby, większa wartość bliżej wejścia."),
        Parametr("sl_atr", "SL następnego dnia: ile razy ATR(14) z D", 1.0, 0.2, 5, 0.1,
                 podpowiedz="Większa wartość daje więcej miejsca, ale mniejszą pozycję."),
        MIN_SL,
    ),
    dzien_nietypowy, _opis_nietypowego, wyjscie_o_16, opis_sl=_sl_nietypowego, opis_tp=O_16,
))  # fmt: skip
zarejestruj(Klocek(
    "luka_weekendowa", NURT, "Luka weekendowa", ("sygnal",),
    (
        Parametr("prog", "Duża luka według", "kwantyl", opcje=(("kwantyl", "wcześniejszych weekendów"), ("atr", "ATR(14) z D")),
                 podpowiedz="Porównanie z wcześniejszymi weekendami albo z dziennym ruchem ceny."),
        Parametr("kwantyl", "Największe luki w każdą stronę", 5.0, 1, 40, 0.5, jednostka="%",
                 podpowiedz="Większa wartość dopuszcza mniejsze luki, więc transakcji jest więcej."),
        Parametr("min_weekendow", "Najmniej wcześniejszych weekendów", 104, 5, 500,
                 podpowiedz="Większa wartość daje pewniejszy próg, ale później zaczyna handel."),
        Parametr("prog_atr", "Próg z ATR: ile razy", 0.25, 0.05, 3, 0.05,
                 podpowiedz="Większa wartość zostawia tylko większe luki. Działa przy progu z ATR."),
        Parametr("sl_atr", "SL: ile razy ATR(14) z D", 1.5, 0.2, 5, 0.1,
                 podpowiedz="Większa wartość daje więcej miejsca, ale mniejszą pozycję."),
        Parametr("cel", "TP", "brak", opcje=(("brak", "brak"), ("piatek", "cena z piątku 16:45")),
                 podpowiedz="Cena z piątku kończy transakcję, gdy luka się domknie."),
        Parametr("wyjscie", "Wyjście o 16:00 NY w", "piatek", opcje=DNI_WYJSCIA,
                 podpowiedz="Wcześniejszy dzień to mniej swapu i mniej czasu na powrót."),
    ),
    luka_weekendowa, _opis_luki, wyjscie_z_luki, opis_sl="{sl_atr:g} × ATR(14) z D od wejścia",
    opis_tp=lambda p: ("brak" if p["cel"] == "brak" else "cena z piątku 16:45")
    + f", a najpóźniej wychodzę o 16:00 NY w {dict(DNI_WYJSCIA)[p['wyjscie']]}",
))  # fmt: skip
