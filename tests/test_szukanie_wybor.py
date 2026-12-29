"""Choice of finalists, luck of the best one and the verdict of a search. All results are made up."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tester import czas
from tester import statystyka as st
from tester.kalibracja import badane
from tester.szukanie import wybor
from tester.szukanie.umowa import Konfiguracja, Lata, Przesiew, podziel_lata

TYDZIEN = 7 * 86400
LATA = podziel_lata(czas.z_ny("2012-01-01 17:00"), czas.z_ny("2018-01-01 00:00"), TYDZIEN)
OD, DO = (int(x) for x in czas.numer_tygodnia_fx(np.array([LATA.przesiew[0], LATA.przesiew[1] - 1])))
TYGODNI = DO - OD + 1
PODSTAWA = badane()[0].warianty[0]
MIARA = {"n", "srednia", "dol", "gora", "trafnosc"}


def przesiew(wyniki):
    """`wyniki`: per configuration (R of every trade, number of its week from 0)."""
    return Przesiew(
        np.array([np.bincount(t, r, TYGODNI) for r, t in wyniki]).reshape(-1, TYGODNI),
        np.array([np.bincount(t, minlength=TYGODNI) for _, t in wyniki], np.int32).reshape(-1, TYGODNI),
        np.array([(r**2).sum() for r, _ in wyniki]), np.array([(r > 0).sum() for r, _ in wyniki]),
        OD, len(wyniki), {"EURUSD": "a"},
    )  # fmt: skip


def plan(ile, zmiany=None, **reszta):
    zmiany = zmiany or [{"sl": i} if i else {} for i in range(ile)]
    pola = {"podstawa": 0, "definicja": PODSTAWA, "pary": ("EURUSD",), **reszta}
    return tuple(Konfiguracja(nr=i, zmiany=z, opis=f"opis {i}", **pola) for i, z in enumerate(zmiany))


def szum(g, ile, n=150, wygrana=2.0, wspolne=0.0, przewaga=0.0):
    """Trades that win `wygrana` R or lose 1R and give nothing on average. `wspolne`: part shared by all of them."""
    t = np.sort(g.integers(0, TYGODNI, n))
    wspolny = g.random(n)
    wyniki = []
    for _ in range(ile):
        u = np.where(g.random(n) < wspolne, wspolny, g.random(n))
        wyniki.append((np.where(u < 1 / (1 + wygrana), wygrana, -1.0) + przewaga, t))
    return wyniki


def podsumuj(wyniki, p=None, lata=LATA, ile=3, **reszta):
    return wybor.podsumuj(przesiew(wyniki), p or plan(len(wyniki)), lata, ziarno=0, ile=ile, **reszta)


def nry(w):
    return [f["nr"] for f in w["finalisci"]]


# --- the interval of every configuration


@pytest.mark.parametrize("seria", [1, 6])
def test_przedzial_jest_taki_jak_w_zwyklym_tescie(seria):
    g = np.random.default_rng(1)
    wyniki = [*szum(g, 3), *szum(g, 1, n=3), *szum(g, 1, n=2)]
    dol, gora, blad = wybor.bledy(przesiew(wyniki), np.full(5, seria), ziarno=7)
    for i, (r, t) in enumerate(wyniki):
        n = st.bootstrap(r, t, 0, TYGODNI - 1, ziarno=7, probki=st.PROBKI_OBOK, seria=seria)
        assert (dol[i], gora[i]) == pytest.approx((n.od, n.do))
        assert blad[i] == pytest.approx((n.do - n.od) / 3.92, rel=1e-3)


def test_kazda_konfiguracja_ma_serie_swojego_trzymania():
    dlugie = {**PODSTAWA, "trzymanie": {"dni": 20, "weekend": True}}
    p = plan(2)
    assert list(wybor.serie((p[0], replace(p[1], definicja=dlugie)))) == [1, 6]


# --- luck of the best one


def alarmy(zestawy, seria=1):
    """How many sets of 40 worthless configurations have p <= 5% and how many p <= 50%."""
    x = przesiew([k for z in zestawy for k in z])
    blad = wybor.bledy(x, np.ones(x.policzone, int), probki=500)[2]
    p = [
        wybor.przypadek(x, blad, i, seria=seria, probki=1000)["p"]
        for i in np.arange(x.policzone).reshape(-1, 40)
    ]
    return np.mean(np.array(p) <= 0.05), np.mean(np.array(p) <= 0.5)


@pytest.mark.parametrize("wspolne", [0.0, 0.8])
def test_na_szumie_najlepszy_wynik_rzadko_wyglada_na_przewage(wspolne):
    """Small frequent wins are the hard case: with a fixed error of the mean a quarter of such sets look good."""
    g = np.random.default_rng(3)
    piec, pol = alarmy([
        szum(g, 30, wygrana=0.4, wspolne=wspolne) + szum(g, 10, wygrana=3.0, wspolne=wspolne) for _ in range(200)
    ])  # fmt: skip
    assert piec <= 0.08 and 0.35 <= pol <= 0.6  # 5% and two errors of a share of 200


@pytest.mark.parametrize("roznica", [0.0, 1e-5])
def test_same_male_wygrane_nie_wygladaja_na_przewage(roznica):
    """A sample without a single loss has no error of its own, which says that luck is easy and not that it is hard."""
    g = np.random.default_rng(0)
    tydzien, r = np.sort(g.integers(0, TYGODNI, 130)), 0.1 + roznica * g.standard_normal(130)
    r[g.choice(130, 2, replace=False)] = -1
    x = przesiew([(r, tydzien)])
    blad = wybor.bledy(x, np.ones(1, int))[2]
    assert wybor.przypadek(x, blad, np.array([0]))["p"] > 0.05


def test_dlugie_transakcje_z_sasiednich_tygodni_nie_licza_sie_osobno():
    """Trades of neighbouring weeks share the same move, so weeks drawn one by one would see an edge in noise."""
    g, t = np.random.default_rng(2), np.arange(TYGODNI)
    zestawy = [
        [(np.convolve(g.standard_normal(TYGODNI + 2), np.ones(3), "valid"), t) for _ in range(40)]
        for _ in range(60)
    ]
    assert alarmy(zestawy)[0] > 0.3 and alarmy(zestawy, seria=6)[0] <= 0.1


def test_bez_dosc_transakcji_nie_ma_o_czym_mowic():
    w = podsumuj(szum(np.random.default_rng(3), 4, n=30))
    assert w["przypadek"] is None and w["finalisci"] == []
    assert set(w["konfiguracje"]["powod"]) == {"za mało transakcji"}


def test_szansa_przypadku_nigdy_nie_jest_zerem():
    w = podsumuj(szum(np.random.default_rng(4), 6, przewaga=1.0))
    assert w["przypadek"] == {"p": pytest.approx(1 / (st.PROBKI_OBOK + 1)), "na_100": 1}


# --- finalists and the reasons of the rest


def test_wszczepiona_przewaga_jest_pierwszym_finalista():
    g = np.random.default_rng(5)
    wyniki = szum(g, 60)
    wyniki[41] = szum(g, 1, przewaga=0.6)[0]
    w = podsumuj(wyniki)
    assert nry(w)[0] == 41 and len(nry(w)) == 3 and w["przypadek"]["p"] < 0.05
    f = w["finalisci"][0]
    assert 0 < f["sciagnieta"] < f["przesiew"]["srednia"]


def test_kazda_odrzucona_ma_powod():
    g = np.random.default_rng(6)
    pusta = (np.array([]), np.array([], int))
    dobra = szum(g, 1, przewaga=1.5)[0]
    wyniki = [
        szum(g, 1, przewaga=-0.8)[0], dobra, pusta, szum(g, 1, n=119, przewaga=3.0)[0],
        (dobra[0] - 0.05, dobra[1]), szum(g, 1, przewaga=0.6)[0], szum(g, 1, przewaga=0.4)[0],
    ]  # fmt: skip
    w = podsumuj(wyniki, lata=Lata(LATA.przesiew, LATA.przesiew), ile=2)  # as many trades expected later
    assert w["konfiguracje"]["powod"] == [
        "strata po kosztach", None, "bez transakcji", "za mało transakcji", "prawie to samo co nr 1", None,
        "słabsza od finalistów",
    ]  # fmt: skip
    assert nry(w) == [1, 5]


def test_liczba_transakcji_jest_przeliczana_na_dlugosc_sprawdzianu():
    g = np.random.default_rng(7)
    wyniki, dlugosc = szum(g, 1, n=80, przewaga=1.0), LATA.przesiew[1] - LATA.przesiew[0]
    od = LATA.sprawdzian[0]
    for razy, ilu in ((1.49, 0), (1.5, 1)):
        assert len(nry(podsumuj(wyniki, lata=Lata(LATA.przesiew, (od, od + int(razy * dlugosc)))))) == ilu


def test_wynik_nie_zalezy_od_kolejnosci_a_przy_remisie_decyduje_numer():
    g = np.random.default_rng(8)
    wyniki = szum(g, 30, przewaga=0.2)
    r, t = szum(g, 1, przewaga=0.9)[0]
    wyniki[4], wyniki[20] = (r, t), (r.copy(), t)
    x, p = przesiew(wyniki), plan(30)
    w = wybor.podsumuj(x, p, LATA, ziarno=0, ile=5)
    assert nry(w)[0] == 4 and w["konfiguracje"]["powod"][20] == "prawie to samo co nr 4"
    k = g.permutation(30)
    y = replace(x, suma=x.suma[k], ile=x.ile[k], kwadraty=x.kwadraty[k], trafne=x.trafne[k])
    v = wybor.podsumuj(y, tuple(p[i] for i in k), LATA, ziarno=0, ile=5)
    assert nry(v) == nry(w) and v["przypadek"] == w["przypadek"]
    assert [v["konfiguracje"]["powod"][i] for i in np.argsort(k)] == w["konfiguracje"]["powod"]


def test_przerwane_przeszukiwanie_ocenia_poczatek_planu():
    wyniki = szum(np.random.default_rng(9), 8, przewaga=0.5)
    assert podsumuj(wyniki, plan(20)) == podsumuj(wyniki)


# --- what stands next to a finalist


def test_sasiad_rozni_sie_jedna_osia():
    p = plan(8, [
        {}, {"a": 1}, {"a": 2}, {"sl": {"min": 10}}, {"a": 1, "sl": {"min": 10}}, {"a": 2, "b": 2}, {"a": 1}, {"a": 1},
    ])  # fmt: skip
    p = (*p[:6], replace(p[6], pary=("AUDUSD",)), replace(p[7], podstawa=1))
    assert wybor.sasiedzi(p, 0) == [1, 2, 3]
    assert wybor.sasiedzi(p, 1) == [0, 2, 4]
    assert wybor.sasiedzi(p, 3) == [0, 4] and wybor.sasiedzi(p, 6) == []


def test_lata_na_plusie_licza_tylko_lata_z_transakcjami():
    """Week 52 begins on 31.12.2012, but most of it is already the year 2013, which here lost. No trades in 2014."""
    r = np.r_[np.tile([2.0, -0.5], 60), np.tile([-1.0, 0.5], 20)]
    t = np.r_[np.repeat(np.arange(40, 52), 10), np.full(40, 52)]
    f = podsumuj([(r, t)])["finalisci"][0]
    assert f["lata"] == {"na_plusie": 1, "wszystkich": 2}


def test_wynik_ma_ksztalt_z_umowy():
    wzor = json.loads((Path(__file__).parent / "szukanie_przyklad.json").read_text(encoding="utf-8"))
    pusta, jedna = (np.array([]), np.array([], int)), (np.ones(1), np.ones(1, int))
    wyniki, p = [*szum(np.random.default_rng(10), 5, przewaga=0.5), pusta, jedna], plan(7)
    przed = copy.deepcopy(p)
    w = json.loads(json.dumps(podsumuj(wyniki, p), allow_nan=False))
    assert p == przed and set(w) == {"przypadek", "konfiguracje", "finalisci"}
    k, f = w["konfiguracje"], w["finalisci"][0]
    assert set(k) == set(wzor["konfiguracje"]) and {len(v) for v in k.values()} == {7}
    assert set(f) == set(wzor["finalisci"][0]) - {"wynik_id", "wynik_nr", "sprawdzian", "werdykt"}
    assert set(f["przesiew"]) == MIARA and set(w["przypadek"]) == set(wzor["przypadek"])
    assert f["przesiew"] == {m: k[m][f["nr"]] for m in MIARA} and f["opis"] == f"opis {f['nr']}"
    assert f["przesiew"]["dol"] < f["przesiew"]["srednia"] < f["przesiew"]["gora"]
    assert [k[m][5] for m in ("n", "srednia", "dol", "gora", "trafnosc")] == [0, None, None, None, None]
    assert [k[m][6] for m in ("n", "srednia", "dol", "gora", "trafnosc")] == [1, 1.0, None, None, 1.0]


# --- the verdict of the search


PRAWDZIWE = podziel_lata(czas.z_ny("2009-09-25 00:00"), czas.z_ny("2021-01-08 00:00"), TYDZIEN)


@pytest.mark.parametrize(("werdykty", "tekst"), [
    (["Brak przewagi", "Obiecująca", "Za mało danych"],
     "Znaleziono: ocenę „Obiecująca” ma 1 z 3 finalistów. Wynik utrzymał się w latach 2015–2020, których program nie używał do wyboru. Ostatecznym sprawdzianem jest sejf."),
    (["Brak przewagi", "Za mało danych"],
     "Nic nie przeszło sprawdzianu. Najlepsze z 500 konfiguracji zarabiały w latach 2009–2014, ale nie wykazały przewagi w latach 2015–2020. Tak kończy się większość przeszukiwań."),
    ([],
     "Nie było czego sprawdzać. Żadna z 500 konfiguracji nie zarobiła po kosztach w latach 2009–2014 przy wystarczającej liczbie transakcji."),
])  # fmt: skip
def test_werdykt_ma_dokladny_tekst(werdykty, tekst):
    assert wybor.werdykt(werdykty, planowano=500, policzono=500, lata=PRAWDZIWE) == tekst


def test_werdykt_mowi_ze_minal_czas():
    w = wybor.werdykt([], planowano=2000, policzono=800, lata=LATA)
    assert "Żadna z 800 konfiguracji" in w and "w latach 2012–2014 " in w
    assert w.endswith("transakcji. Policzono 800 z 2000, bo minął czas.")
