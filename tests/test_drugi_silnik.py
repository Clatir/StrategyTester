"""The main engine against a second one, written by someone who saw only the rules in words."""

from collections import Counter
from dataclasses import replace
from functools import cache

import numpy as np
import pytest
from drugi_silnik import (
    Z_KROCZACEGO,
    Z_NA_ZERO,
    Z_SWINGA,
    Z_WEJSCIA,
    Z_WYJSC,
    symuluj_wolno,
)
from pomoc import bladzenie

from tester.czas import z_ny
from tester.silnik import Koszty, Tasma, Trzymanie, Wyjscia, Zarzadzanie, Zlecenia, symuluj
from tester.silnik.stale import NIGDY
from tester.swiece import zloz

# Weeks with and without a clock change in New York.
STARTY = ["2024-03-06 11:00", "2024-07-15 08:00", "2024-10-31 20:00", "2021-11-04 03:00"]


def swiat(ziarno, rodzaj=None):
    """Random candles with gaps and bad minutes, and random orders of every kind.

    The last element is the management of the position; the other seven do not depend on `rodzaj`.
    """
    g = np.random.default_rng(ziarno)
    para = ["EURUSD", "EURAUD", "USDCHF"][ziarno % 3]
    d = bladzenie(z_ny(STARTY[ziarno % 4]), 12, ziarno, para, float(g.choice([0.00012, 0.0004])))
    jest = np.ones(len(d), bool)
    for _ in range(8):
        a = g.integers(0, len(d))
        jest[a : a + g.choice([3, 29, 30, 31, 200, 1500])] = False
    # A price jump after some gaps, so that stops are passed at the open.
    skok = np.cumsum(np.where(g.random(len(d)) < 0.001, g.normal(0, 0.002, len(d)), 0))
    ceny = {k: np.round(getattr(d, k) + skok, 5)[jest] for k in "ohlc"}
    zakaz = (g.random(len(d) // 500 + 1) < 0.1).repeat(500)[: len(d)][jest]
    d = replace(d, t=d.t[jest], zakaz=zakaz, **ceny)

    n = 400
    i = np.sort(g.integers(0, len(d), n))
    kier = g.choice([-1, 1], n)
    odl = g.choice([0.0004, 0.001, 0.003], n)
    limit = np.where(g.random(n) < 0.4, np.round(d.c[i] - kier * g.uniform(-0.0003, 0.001, n), 5), np.nan)
    baza = np.where(np.isnan(limit), d.c[i], limit)
    sygnal = d.t[i] + 60 * g.integers(0, 3, n)
    sl_typ, tp_typ = g.integers(0, 2, n), g.integers(0, 3, n)
    mnoz = g.choice([0.8, 1.5, 3.0], n)
    tp1 = np.select([tp_typ == 0, tp_typ == 1], [np.round(baza + kier * odl * mnoz, 5), odl * mnoz], mnoz)
    dalej = np.select(
        [tp_typ == 0, tp_typ == 1], [np.round(baza + kier * odl * mnoz * 1.7, 5), tp1 * 1.7], tp1 * 1.7
    )
    ma1, ma2 = g.random(n) < 0.9, g.random(n) < 0.5
    z = Zlecenia(
        sygnal, sygnal + 60 * g.choice([0, 0, 45, 300], n), sygnal + 60 * g.choice([10, 240, 1500], n),
        np.where(g.random(n) < 0.3, sygnal + 60 * g.integers(0, 600, n), NIGDY), kier, limit,
        sl_typ, np.where(sl_typ == 0, np.round(baza - kier * odl, 5), odl), tp_typ,
        np.where(ma1, tp1, np.nan), np.where(ma1 & ma2, dalej, np.nan), np.where(ma2, 0.5, 1.0), (g.random(n) < 0.5).astype(int),
    )  # fmt: skip
    if ziarno % 4:  # every fourth world stays without bounds
        dol, gora = (
            np.where(g.random((2, n)) < 0.4, g.choice([0.0006, 0.0012, 0.0025], (2, n)), 0),
            np.full((2, n), np.inf),
        )
        ma = g.random((2, n)) < 0.4
        gora[ma] = (np.maximum(dol, 0.0002) + g.choice([0, 0.0004, 0.002], (2, n)))[ma]
        pomin = (g.random((2, n)) < 0.3).astype(int)
        z = replace(
            z,
            sl_min=dol[0],
            sl_max=gora[0],
            tp_min=dol[1],
            tp_max=gora[1],
            sl_pomin=pomin[0],
            tp_pomin=pomin[1],
        )
    h1 = zloz(d, "H1")
    wyj = Wyjscia.brak()
    if ziarno % 3:
        szum = g.random((2, len(h1))) < 0.03
        krok = [np.where(g.random(len(h1)) < 0.5, np.nan, h1.c - s * 0.0015) for s in (1, -1)]
        wyj = Wyjscia(
            h1.znane, szum[0], szum[1], *(krok if ziarno % 3 == 2 else [np.full(len(h1), np.nan)] * 2)
        )
    trzymanie = [Trzymanie(), Trzymanie(1, True), Trzymanie(5, True), Trzymanie(2)][ziarno // 3 % 4]
    godziny = [[], [(120, 280), (420, 600)], [(1200, 90)]][ziarno % 3 if ziarno % 2 else 0]
    dni = [(), (), (0, 2), (6, 4), (1, 3, 4)][ziarno % 5]
    k = Koszty(wykres="mid" if ziarno % 5 == 4 else "bid")
    return d, z, wyj, godziny, dni, trzymanie, k, zarzad(d, ziarno, rodzaj)


RODZAJE = ("SL na wejście", "część", "kroczący", "za swingiem", "wszystko")


def zarzad(d, ziarno, rodzaj):
    """Random management of one kind, or all of them at once. Its own generator keeps older worlds as they were."""
    if rodzaj is None:
        return dict(zarzadzanie=Zarzadzanie(), za_swingiem=None)
    g = np.random.default_rng([ziarno, RODZAJE.index(rodzaj)])
    ma = {r: rodzaj in (r, "wszystko") for r in RODZAJE}
    pola, swingi = {}, None
    if ma["SL na wejście"]:
        # A margin larger than the threshold puts SL beyond the price, which the rules allow.
        pola |= dict(na_zero_po=float(g.choice([0.4, 0.8, 1.2])), zapas=float(g.choice([0, 0, 1, 6])))
    if ma["część"]:
        # The same multiples as those of TP, so that both can fall on one price.
        pola |= dict(czesc_po=float(g.choice([0.5, 0.8, 1.5])), czesc=float(g.choice([0.25, 0.5, 0.9])))
    if ma["kroczący"]:
        pola |= dict(kroczacy=float(g.choice([0.5, 1.0, 1.6])))
    if ma["za swingiem"]:
        # Moments independent of the candles: some fall in gaps, several in one, some on an entry.
        znane = d.t[0] + 60 * np.cumsum(g.integers(1, 40, 800))
        c = d.c[np.maximum(np.searchsorted(d.t, znane) - 1, 0)]
        poziomy = [np.round(c - s * g.uniform(-0.0002, 0.0015, len(c)), 5) for s in (1, -1)]
        swingi = Wyjscia.kroczacy(znane, *(np.where(g.random(len(c)) < 0.2, np.nan, x) for x in poziomy))
    return dict(zarzadzanie=Zarzadzanie(**pola), za_swingiem=swingi)


def brak(x):
    return None if np.isnan(x) else float(x)


def drugim(d, z, w, godziny, dni, k, trzymanie, **reszta):
    swiece = list(zip(*(x.tolist() for x in (d.t, d.o, d.h, d.l, d.c, d.zakaz)), strict=True))
    zlecenia = [
        dict(
            sygnal=int(z.sygnal[a]), gotowe=int(z.gotowe[a]), wazne_do=int(z.wazne_do[a]),
            niewazne_od=None if z.niewazne_od[a] == NIGDY else int(z.niewazne_od[a]), kier=int(z.kier[a]),
            limit=brak(z.limit[a]), sl_typ=("cena", "dystans")[z.sl_typ[a]], sl=float(z.sl[a]),
            tp_typ=("cena", "dystans", "r")[z.tp_typ[a]], tp1=brak(z.tp1[a]), tp2=brak(z.tp2[a]),
            udzial1=float(z.udzial1[a]), na_zero=bool(z.na_zero[a]),
            sl_min=float(z.sl_min[a]) or None, sl_max=None if np.isinf(z.sl_max[a]) else float(z.sl_max[a]),
            tp_min=float(z.tp_min[a]) or None, tp_max=None if np.isinf(z.tp_max[a]) else float(z.tp_max[a]),
            sl_pomin=bool(z.sl_pomin[a]), tp_pomin=bool(z.tp_pomin[a]),
        )
        for a in range(len(z))
    ]  # fmt: skip
    wyj = [
        dict(znane=int(w.znane[i]), long=bool(w.long[i]), short=bool(w.short[i]), sl_long=brak(w.sl_long[i]), sl_short=brak(w.sl_short[i]))
        for i in range(len(w.znane))
    ]  # fmt: skip
    koszty = dict(
        spread=k.spread[d.para], poslizg=k.poslizg, swap=k.swap, mnoznik_1700=k.mnoznik_1700, wykres=k.wykres
    )
    return symuluj_wolno(
        d.para, swiece, zlecenia, wyj, godziny, koszty, (trzymanie.dni, trzymanie.weekend), d.wiedza_do, dni,
        **reszta,
    )  # fmt: skip


def zgodne(a, b, odrzucone, otwarta):
    assert a.odrzucone == odrzucone and a.otwarta_od == otwarta
    assert len(a) == len(b)
    for i, x in enumerate(b):
        assert (a.zlecenie[i], a.wejscie_t[i], a.wyjscie_t[i]) == (
            x["zlecenie"],
            x["wejscie_t"],
            x["wyjscie_t"],
        )
        assert a.powod_tekst(i) == x["powod"] and a.przez_luke[i] == x["przez_luke"]
        assert a.wyjscie1_t[i] == (x["wyjscie1_t"] or 0)
        assert a.czesc_t[i] == (x["czesc_t"] or 0) and a.limitem[i] == x["limitem"]
        if x["czesc_t"]:
            assert a.czesc[i] == pytest.approx(x["czesc"], abs=1e-9)
        for pole in ("wejscie", "sl", "wyjscie", "r", "koszt_spread", "koszt_poslizg", "koszt_swap"):
            assert getattr(a, pole)[i] == pytest.approx(x[pole], abs=1e-9), pole


@pytest.mark.parametrize("ziarno", range(24))
def test_oba_silniki_daja_te_sama_liste_transakcji(ziarno):
    d, z, wyj, godziny, dni, trzymanie, k, _ = swiat(ziarno)
    # Alone, every order gets its chance; together, the one-position rule is tested.
    for zl in (z, z.wybierz(np.arange(len(z)) % 20 == ziarno % 20)):
        a = symuluj(Tasma.z(d), zl, k, wyj, godziny, dni=dni, trzymanie=trzymanie)
        zgodne(a, *drugim(d, zl, wyj, godziny, dni, k, trzymanie))


def test_probka_obejmuje_wszystkie_przypadki():
    """Agreement means nothing if the sample never reached a rule."""
    powody, odrzucone, luki, czesciowe, ile, odwrocenia, na_zero = set(), {}, 0, 0, 0, 0, 0
    na_granicy = np.zeros(4, int)
    for ziarno in range(24):
        d, z, wyj, godziny, dni, trzymanie, k, _ = swiat(ziarno)
        w = symuluj(Tasma.z(d), z, k, wyj, godziny, dni=dni, trzymanie=trzymanie)
        bez = symuluj(Tasma.z(d), replace(z, na_zero=None), k, wyj, godziny, dni=dni, trzymanie=trzymanie)
        na_zero += len(
            set(zip(w.zlecenie, w.wyjscie_t, strict=True))
            - set(zip(bez.zlecenie, bez.wyjscie_t, strict=True))
        )
        powody |= {w.powod_tekst(i) for i in range(len(w))}
        a, k_ = w.zlecenie, w.kier
        for i, (odleglosc, granica) in enumerate((
            (k_ * (w.wejscie - w.sl), z.sl_min[a]), (k_ * (w.wejscie - w.sl), z.sl_max[a]),
            (k_ * (w.tp1 - w.wejscie), z.tp_min[a]), (k_ * (w.tp1 - w.wejscie), z.tp_max[a]),
        )):  # fmt: skip
            na_granicy[i] += (np.isclose(odleglosc, granica, atol=1e-12) & (granica > 0)).sum()
        odrzucone = {p: odrzucone.get(p, 0) + n for p, n in w.odrzucone.items()}
        luki, czesciowe, ile = luki + w.przez_luke.sum(), czesciowe + (w.wyjscie1_t > 0).sum(), ile + len(w)
        odwrocenia += np.isin(w.wejscie_t[1:], w.wyjscie_t[:-1]).sum()
    assert powody == {"SL", "SL kroczący", "TP", "weekend", "czas", "sygnał wyjścia"} and na_zero > 20
    assert na_granicy.min() > 20, na_granicy
    assert min(odrzucone.values()) > 5 and luki > 5 and czesciowe > 20 and ile > 500 and odwrocenia > 2


# --- position management ---

ZIARNA = range(10)
WIECZOREM = 0  # which of every six orders comes shortly before 17:00


def swiat_zarzadzany(rodzaj, ziarno):
    """Small risk and fewer targets, so that management has a lot to do."""
    # A step prime to the periods of `swiat` gives every kind all pairs, costs, hours and exits.
    nr = 100 + 7 * ziarno + RODZAJE.index(rodzaj)
    d, z, wyj, _, _, *reszta = swiat(nr, rodzaj)
    # Long wicks: only a wide minute reaches a threshold and SL, or a part and TP, at once.
    g = np.random.default_rng([nr, len(RODZAJE)])
    dlugi = g.random((2, len(d))) < 0.07
    gora, dol = np.where(dlugi, np.round(g.uniform(0, 0.0015, (2, len(d))), 5), 0)
    d = replace(d, h=np.round(d.h + gora, 5), l=np.round(d.l - dol, 5))

    n = np.arange(len(z))
    bez_tp = n % 10 < 3
    sl_max = np.where(n % 7 < 5, np.minimum(z.sl_max, 0.0008), z.sl_max)
    # Few positions live until the swap and the triple spread, so some orders come just before them.
    wieczorem = n % 6 == WIECZOREM
    minuta = Tasma.z(d).minuta
    sygnal = np.where(wieczorem, g.choice(d.t[(minuta >= 980) & (minuta < 1004)], len(z)), z.sygnal)
    zmiany = dict(
        sygnal=sygnal, gotowe=sygnal, wazne_do=sygnal + 600, niewazne_od=NIGDY, limit=np.nan,
        sl_typ=1, sl=0.0015, tp_typ=2, tp1=np.where(n % 4, 0.3, 1.5), tp2=np.where(n % 5, 2.5, np.nan), udzial1=0.5,
        sl_min=0, sl_max=np.inf, tp_min=0, tp_max=np.inf,
    )  # fmt: skip
    z = replace(z, sl_min=np.minimum(z.sl_min, sl_max), sl_max=sl_max, sl_pomin=None)
    z = replace(z, **{pole: np.where(wieczorem, x, getattr(z, pole)) for pole, x in zmiany.items()})
    z = replace(z, tp1=np.where(bez_tp, np.nan, z.tp1), tp2=np.where(bez_tp, np.nan, z.tp2))
    # Hours and days only limit entries, which management does not touch; without them there are more trades.
    return d, z, wyj, [], (), *reszta


@cache
def przebiegi(rodzaj, ziarno):
    """Orders with the second engine's answer: for all of them, for a sparse part and for the evening ones."""
    d, z, wyj, godziny, dni, trzymanie, k, zarz = swiat_zarzadzany(rodzaj, ziarno)
    n = np.arange(len(z))
    return [
        (zl, drugim(d, zl, wyj, godziny, dni, k, trzymanie, **zarz))
        for zl in (z, z.wybierz(n % 20 == ziarno), z.wybierz(n % 6 == WIECZOREM))
    ]


@pytest.mark.parametrize("ziarno", ZIARNA)
@pytest.mark.parametrize("rodzaj", RODZAJE)
def test_oba_silniki_tak_samo_zarzadzaja_pozycja(rodzaj, ziarno):
    d, _, wyj, godziny, dni, trzymanie, k, zarz = swiat_zarzadzany(rodzaj, ziarno)
    for zl, wynik in przebiegi(rodzaj, ziarno):
        zgodne(symuluj(Tasma.z(d), zl, k, wyj, godziny, dni=dni, trzymanie=trzymanie, **zarz), *wynik)


def zdarzenia(rodzaj, ziarno):
    """How often each rule of management decided something, read from the trades and the candles."""
    d, _, _, _, _, _, k, zarz = swiat_zarzadzany(rodzaj, ziarno)
    zarz = zarz["zarzadzanie"]
    spread = k.spread[d.para] * d.pip * np.where(Tasma.z(d).rollover, k.mnoznik_1700, 1)
    ile = Counter()
    for zl, (transakcje, _, _) in przebiegi(rodzaj, ziarno):
        for x in transakcje:
            a = x["zlecenie"]
            kier, limitem, czesc_t = int(zl.kier[a]), x["limitem"], x["czesc_t"]
            od, do = np.searchsorted(d.t, [x["wejscie_t"], x["wyjscie_t"]])
            strona = (0 if kier > 0 else spread) if k.wykres == "bid" else -kier * spread / 2
            zysk = kier * ((d.h if kier > 0 else d.l) + strona - x["wejscie"])
            ryzyko = abs(x["wejscie"] - x["sl"])
            prog = min(zarz.na_zero_po, zarz.czesc_po, zarz.kroczacy) * ryzyko
            wczesniej = zysk[od + limitem : do].max(initial=-np.inf)
            nowy_sl = x["zrodlo_sl"] in (Z_WEJSCIA, Z_KROCZACEGO, Z_SWINGA)
            dziala = nowy_sl or czesc_t is not None
            tp_t = x["wyjscie1_t"] or (x["wyjscie_t"] if x["powod"] == "TP" else None)
            jest = {
                f"SL: {x['zrodlo_sl']}": x["zrodlo_sl"] is not None,
                "część": czesc_t,
                "otwarcie za nowym SL": x["na_otwarciu"] and nowy_sl and x["sl_przesuniety_t"] >= d.t[do - 1],
                "próg i SL w jednej minucie": x["zrodlo_sl"] and not x["na_otwarciu"]
                and do > od and wczesniej < prog <= zysk[do],
                "próg w minucie wejścia limitem": limitem and do > od and prog <= zysk[od],
                "część w minucie wejścia rynkowego": czesc_t == x["wejscie_t"],
                "część i TP w jednej minucie": czesc_t and czesc_t in (x["wyjscie1_t"], tp_t),
                "część dalej niż TP1, w jednej minucie": czesc_t and czesc_t == x["wyjscie1_t"]
                and kier * (x["czesc"] - x["tp1"]) > 1e-9,
                "część przed TP1": czesc_t and x["wyjscie1_t"] and czesc_t < x["wyjscie1_t"],
                "część po TP1": czesc_t and x["wyjscie1_t"] and czesc_t > x["wyjscie1_t"],
                "próg części za ostatnim TP": x["powod"] == "TP" and not czesc_t
                and np.isfinite(zarz.czesc_po) and zarz.czesc_po * ryzyko <= zysk[do],
                "część i swap": czesc_t and x["koszt_swap"] > 0,
                "część w potrójnym spreadzie": czesc_t and spread[np.searchsorted(d.t, czesc_t)] > 2 * spread.min(),
                "część i luka": czesc_t and x["przez_luke"],
                "część i na_zero zlecenia": czesc_t and x["wyjscie1_t"] and zl.na_zero[a],
                "zarządzany long": dziala and kier > 0,
                "zarządzany short": dziala and kier < 0,
                "zarządzany limit": dziala and limitem,
                "zarządzany rynek": dziala and not limitem,
                "zarządzany z dwoma TP": dziala and not np.isnan(zl.tp2[a]),
            }  # fmt: skip
            ile.update(nazwa for nazwa, tak in jest.items() if tak)
    return ile


def test_swiaty_z_zarzadzaniem_obejmuja_kazda_regule():
    osobno = {r: sum((zdarzenia(r, i) for i in ZIARNA), Counter()) for r in RODZAJE}
    for rodzaj, nazwa in {
        "SL na wejście": f"SL: {Z_WEJSCIA}",
        "część": "część",
        "kroczący": f"SL: {Z_KROCZACEGO}",
        "za swingiem": f"SL: {Z_SWINGA}",
    }.items():
        assert osobno[rodzaj][nazwa] > 150 and osobno["wszystko"][nazwa] > 70, nazwa
    razem = sum(osobno.values(), Counter())
    najmniej = {
        "otwarcie za nowym SL": 300, "próg i SL w jednej minucie": 30, "próg w minucie wejścia limitem": 100,
        "część i TP w jednej minucie": 60, "część w minucie wejścia rynkowego": 50, "część przed TP1": 15,
        "część po TP1": 5, "część dalej niż TP1, w jednej minucie": 10, "próg części za ostatnim TP": 10,
        "część i swap": 25, "część w potrójnym spreadzie": 10, "część i luka": 8, "część i na_zero zlecenia": 30,
        f"SL: {Z_WYJSC}": 70, f"SL: {Z_NA_ZERO}": 35, "zarządzany long": 400, "zarządzany short": 400,
        "zarządzany limit": 250, "zarządzany rynek": 500, "zarządzany z dwoma TP": 300,
    }  # fmt: skip
    assert not {n: razem[n] for n, ile in najmniej.items() if razem[n] < ile}


# Worked out on paper. Prices below are pips above 1.1000; spread 1 pip, slippage 0.5, swap 0.5, bid chart.
# A long at an open of 0 enters at 1.5, so with a stop of 10 pips SL is at -8.5 and 1 x risk is at 11.5.
POCZATEK = z_ny("2024-07-16 08:00")


def cena(pipsy):
    return 1.1 + pipsy / 10000


def na_kartce(minuty, zlecenie=None, wyjscia=(), swingi=(), start=POCZATEK, kiedy=None, **zarz):
    """One order through the second engine. `wyjscia`, `swingi`: (minute, level); returns the trade."""
    kiedy = kiedy or range(len(minuty))
    swiece = [(start + 60 * i, *(cena(x) for x in m[:4]), False) for i, m in zip(kiedy, minuty, strict=True)]
    pelne = dict(
        sygnal=start, gotowe=start, wazne_do=start, niewazne_od=None, kier=1, limit=None, sl_typ="dystans",
        sl=0.001, tp_typ="r", tp1=None, tp2=None, udzial1=0.5,
    )  # fmt: skip
    poziomy = [
        dict(znane=start + 60 * i, long=False, short=False, sl_long=cena(x), sl_short=None)
        for i, x in wyjscia
    ]
    ceny = np.array([cena(x) for _, x in swingi])
    za = Wyjscia.kroczacy(np.array([start + 60 * i for i, _ in swingi]), ceny, np.full(len(ceny), np.nan))
    koszty = dict(spread=1.0, poslizg=0.5, swap=0.5, mnoznik_1700=3.0, wykres="bid")
    transakcje, _, _ = symuluj_wolno(
        "EURUSD", swiece, [pelne | (zlecenie or {})], poziomy, [], koszty,
        zarzadzanie=Zarzadzanie(**zarz), za_swingiem=za,
    )  # fmt: skip
    (x,) = transakcje
    x["minuta"] = (x["wyjscie_t"] - start) // 60
    return x


def wynik(x):
    return x["powod"], x["minuta"], round((x["wyjscie"] - 1.1) * 10000, 6), round(x["r"], 6)


def test_kartka_czesc_a_potem_pierwszy_sl():
    # Half at +1, half at -9 - 1.5 = -10.5 pips: 0.5 - 0.525.
    x = na_kartce([(0, 2, -1, 0), (0, 11.5, 0, 5), (5, 5, -8.5, -8)], czesc_po=1, czesc=0.5)
    assert wynik(x) == ("SL", 2, -9, -0.025)
    assert x["czesc_t"] == POCZATEK + 60 and x["czesc"] == pytest.approx(cena(11.5))
    # Spread: half of a pip at entry, then half of it for either half. Slippage: entry and the second half.
    assert x["koszt_spread"] == pytest.approx(0.1) and x["koszt_poslizg"] == pytest.approx(0.075)


@pytest.mark.parametrize(
    "zapas, ostatnia, oczekiwane",
    [
        (2, (5, 5, 3.5, 4), ("SL na cenie wejścia", 2, 3, 0.15)),
        (2, (5, 40, 3.6, 4), None),
        (2, (2, 40, 2, 9), ("SL na cenie wejścia", 2, 1.5, 0)),  # opened beyond the new stop
        (15, (12, 40, 12, 20), ("SL na cenie wejścia", 2, 11.5, 1)),  # a margin larger than the threshold
        (15, (20, 20, 16.5, 18), ("SL na cenie wejścia", 2, 16, 1.45)),  # the price has passed that margin
    ],
)
def test_kartka_sl_na_cene_wejscia_od_nastepnej_minuty(zapas, ostatnia, oczekiwane):
    # The second minute touches both the threshold and the future stop; the stop is not there yet.
    minuty = [(0, 2, -1, 0), (0, 11.5, 0, 5), ostatnia, (-20, -20, -20, -20)]
    x = na_kartce(minuty, na_zero_po=1, zapas=zapas)
    assert wynik(x) == (oczekiwane or ("SL na cenie wejścia", 3, -20.5, -2.2))


def test_kartka_prog_i_sl_w_jednej_minucie_to_sam_sl():
    wszystko = dict(czesc_po=1, czesc=0.5, na_zero_po=1, kroczacy=1)
    x = na_kartce([(0, 2, -1, 0), (0, 40, -8.5, 0)], dict(tp1=2), **wszystko)
    assert wynik(x) == ("SL", 1, -9, -1.05) and x["czesc_t"] is None


def test_kartka_short_z_kroczacym():
    # Entry at -0.5, SL at 9.5 on ask. A low of -11 is ask -10: 9.5 pips of profit, still too little.
    # A low of -20 is ask -19, so SL goes to -9; the weaker minute after it does not loosen it.
    minuty = [
        (0, 1, 0, 0),
        (0, 0, -11, -10),
        (-10, -1, -11, -5),
        (-5, -5, -20, -12),
        (-12, -11, -13, -12),
        (-12, -10, -12, -11),
    ]
    x = na_kartce(minuty, dict(kier=-1), kroczacy=1)
    assert wynik(x) == ("SL kroczący", 5, -8.5, 0.8)


def test_kartka_minuta_wejscia_limitem_i_rynkiem():
    wszystko = dict(czesc_po=1, czesc=0.5, na_zero_po=1, kroczacy=1)
    minuty = [(0, 20, -3, 0), (0, 5, -5, 0), (0, 0, -12, -12)]
    # Limit at -2, SL at -12: the high of 20 may have come before the entry.
    x = na_kartce(minuty, dict(limit=cena(-2)), **wszystko)
    assert wynik(x) == ("SL", 2, -12.5, -1.05) and x["czesc_t"] is None and x["limitem"]
    # At market the same high counts: half at +1, SL at 20 - 10 = 10, and the next open is far below it.
    x = na_kartce(minuty, **wszystko)
    assert wynik(x) == ("SL kroczący", 1, -0.5, 0.4) and x["czesc_t"] == POCZATEK and not x["limitem"]


def test_kartka_czesc_i_dwa_tp():
    zysk = dict(tp1=0.5, tp2=2)
    # Closed 50%, 25% and 25%, whichever comes first.
    osobno = na_kartce(
        [(0, 1, 0, 0), (0, 7, 0, 7), (7, 12, 7, 12), (12, 22, 12, 22)], zysk, czesc_po=1, czesc=0.5
    )
    assert wynik(osobno) == ("TP", 3, 21.5, 0.5 * 0.5 + 0.25 * 1 + 0.25 * 2)
    assert (osobno["wyjscie1_t"], osobno["czesc_t"]) == (POCZATEK + 60, POCZATEK + 120)
    # In one minute the closer level comes first, so the result is the same as in separate ones.
    razem = na_kartce([(0, 1, 0, 0), (0, 22, 0, 22)], zysk, czesc_po=1, czesc=0.5)
    assert wynik(razem) == ("TP", 1, 21.5, 0.5 * 0.5 + 0.25 * 1 + 0.25 * 2)
    # A part closer than TP1, and one exactly at it: half at +0.5, a quarter at TP1.
    for tp1 in (1, 0.5):
        x = na_kartce([(0, 1, 0, 0), (0, 22, 0, 22)], dict(tp1=tp1, tp2=2), czesc_po=0.5, czesc=0.5)
        assert wynik(x) == ("TP", 1, 21.5, 0.5 * 0.5 + 0.25 * tp1 + 0.25 * 2)


@pytest.mark.parametrize("prog, minuta_czesci", [(1.1, None), (1.0, POCZATEK + 60)])
def test_kartka_czesc_za_ostatnim_tp(prog, minuta_czesci):
    x = na_kartce([(0, 1, 0, 0), (0, 40, 0, 40)], dict(tp1=1), czesc_po=prog, czesc=0.5)
    assert wynik(x) == ("TP", 1, 11.5, 1) and x["czesc_t"] == minuta_czesci and x["wyjscie1_t"] is None


def test_kartka_za_swingiem():
    minuty = [(0, 1, -3, 0), (0, 1, -4, 0), (0, 1, -4.5, 0), (1, 9, 0, 1)]
    # Known at the entry: ignored. -5 is taken, -7 is further away, 3 is already behind the open.
    x = na_kartce(minuty, swingi=[(0, -2), (1, -5), (2, -7), (3, 3)])
    assert wynik(x) == ("SL kroczący", 3, 0.5, -0.1)
    # Two levels in missing minutes: both were new, so the closer one stays.
    x = na_kartce([(0, 1, -3, 0), (0, 1, -4, 0), (0, 1, -2, 0)], swingi=[(2, -1), (4, -5)], kiedy=(0, 1, 9))
    assert wynik(x) == ("SL kroczący", 9, -1.5, -0.3)


@pytest.mark.parametrize(
    "dol, oczekiwane", [(6, ("SL kroczący", 2, 5.5, 0.4)), (7, ("SL na cenie wejścia", 3, 1, -0.05))]
)
def test_kartka_kroczacy_z_wyjsc_cofa_sie_do_naszego_sl(dol, oczekiwane):
    minuty = [(0, 2, -1, 0), (0, 12, 0, 8), (8, 9, dol, 8), (8, 8, 1.5, 2)]
    assert wynik(na_kartce(minuty, wyjscia=[(2, 6), (3, -6)], na_zero_po=1)) == oczekiwane


def test_kartka_swap_i_potrojny_spread_od_reszty():
    # Tuesday 16:40, half closed a minute later, 17:00 passes, SL at 17:02.
    minuty = [(0, 1, 0, 0), (0, 12, 0, 5), *[(5, 5, 5, 5)] * 20, (5, 5, -9, -9)]
    x = na_kartce(minuty, start=z_ny("2024-07-16 16:40"), czesc_po=1, czesc=0.5)
    assert wynik(x) == ("SL", 22, -9, -0.05) and x["koszt_swap"] == pytest.approx(0.025)
    # Half a pip at entry, a quarter for the part, three quarters for the rest in a minute of triple spread.
    assert x["koszt_spread"] == pytest.approx(0.15)


@pytest.mark.parametrize("prog, powod", [(1, "SL"), (0.5, "SL na cenie wejścia")])
def test_kartka_na_zero_zlecenia_i_nasz_sl_na_tej_samej_cenie(prog, powod):
    # The stop that got there first gives the reason; after TP1 that is the order's own one.
    minuty = [(0, 2, -1, 0), (0, 8, 0, 8), (8, 12, 8, 8), (5, 5, 1, 1)]
    x = na_kartce(minuty, dict(tp1=1, tp2=3, na_zero=True), na_zero_po=prog)
    assert wynik(x) == (powod, 3, 1, 0.475)


def test_kartka_kroczacy_na_tej_samej_cenie_co_sl_na_cenie_wejscia():
    # At exactly 1 x risk both lead to 1.5; the document names the entry price first.
    x = na_kartce([(0, 2, -1, 0), (0, 11.5, 0, 8), (5, 5, 1, 1)], na_zero_po=1, kroczacy=1)
    assert wynik(x) == ("SL na cenie wejścia", 2, 1, -0.05)
