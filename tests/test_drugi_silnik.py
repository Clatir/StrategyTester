"""The main engine against a second one, written by someone who saw only the rules in words."""

from dataclasses import replace

import numpy as np
import pytest
from drugi_silnik import symuluj_wolno
from pomoc import bladzenie

from tester.czas import z_ny
from tester.silnik import Koszty, Tasma, Trzymanie, Wyjscia, Zlecenia, symuluj
from tester.silnik.stale import NIGDY
from tester.swiece import zloz

# Weeks with and without a clock change in New York.
STARTY = ["2024-03-06 11:00", "2024-07-15 08:00", "2024-10-31 20:00", "2021-11-04 03:00"]


def swiat(ziarno):
    """Random candles with gaps and bad minutes, and random orders of every kind."""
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
    return d, z, wyj, godziny, dni, trzymanie, Koszty(wykres="mid" if ziarno % 5 == 4 else "bid")


def brak(x):
    return None if np.isnan(x) else float(x)


def drugim(d, z, w, godziny, dni, k, trzymanie):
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
        d.para, swiece, zlecenia, wyj, godziny, koszty, (trzymanie.dni, trzymanie.weekend), d.wiedza_do, dni
    )


@pytest.mark.parametrize("ziarno", range(24))
def test_oba_silniki_daja_te_sama_liste_transakcji(ziarno):
    d, z, wyj, godziny, dni, trzymanie, k = swiat(ziarno)
    # Alone, every order gets its chance; together, the one-position rule is tested.
    for zl in (z, z.wybierz(np.arange(len(z)) % 20 == ziarno % 20)):
        a = symuluj(Tasma.z(d), zl, k, wyj, godziny, dni=dni, trzymanie=trzymanie)
        b, odrzucone, otwarta = drugim(d, zl, wyj, godziny, dni, k, trzymanie)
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
            for pole in ("wejscie", "sl", "wyjscie", "r", "koszt_spread", "koszt_poslizg", "koszt_swap"):
                assert getattr(a, pole)[i] == pytest.approx(x[pole], abs=1e-9), pole


def test_probka_obejmuje_wszystkie_przypadki():
    """Agreement means nothing if the sample never reached a rule."""
    powody, odrzucone, luki, czesciowe, ile, odwrocenia, na_zero = set(), {}, 0, 0, 0, 0, 0
    na_granicy = np.zeros(4, int)
    for ziarno in range(24):
        d, z, wyj, godziny, dni, trzymanie, k = swiat(ziarno)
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
