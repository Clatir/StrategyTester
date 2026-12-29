"""Calm, usual and lively days: the state of the pair as known at the entry, against its own past."""

import numpy as np
import pytest
from pomoc import bladzenie, godzina

from tester import ocena
from tester.czas import z_ny
from tester.dane.zrodlo import SwieceSurowe
from tester.swiece import oczysc, zloz

SPOKOJNE, ZWYKLE, NERWOWE, BEZ = range(4)
OD = z_ny("2018-01-07 17:00")


def dni(zasiegi):
    """M1 with one candle at the start of every FX day; its range is the range of the whole day, in pips."""
    t = np.array([godzina(OD, 24 * k) for k in range(len(zasiegi))])
    c, pol = np.ones(len(t)), np.array(zasiegi) / 20_000
    return oczysc("EURUSD", SwieceSurowe(t, c, c + pol, c - pol, c), int(t[-1]) + 86400, prawdziwe=False)


@pytest.mark.parametrize(
    ("wczesniej", "nizszych", "stan"),
    [
        (100, 0, SPOKOJNE), (100, 33, SPOKOJNE), (100, 34, ZWYKLE), (100, 66, ZWYKLE), (100, 67, NERWOWE), (100, 100, NERWOWE),
        (150, 49, SPOKOJNE), (150, 50, ZWYKLE), (150, 100, ZWYKLE), (150, 101, NERWOWE),  # exactly a third is the middle
        (99, 0, BEZ), (99, 99, BEZ),
    ],
)  # fmt: skip
def test_granice_trzecich_czesci(wczesniej, nizszych, stan):
    g = np.random.default_rng(0)
    x = np.r_[np.full(13, np.nan), g.permutation(np.arange(1.0, wczesniej + 1)), nizszych + 0.5]
    assert ocena.trzecie_czesci(x)[-1] == stan


def test_rowne_wartosci_to_zwykle_dni():
    assert set(ocena.trzecie_czesci(np.full(101, 5.0))[100:]) == {ZWYKLE}
    # 40 lower and 60 equal: in the middle of the equal ones 70 of 100 are lower.
    assert ocena.trzecie_czesci(np.r_[np.full(40, 1.0), np.full(61, 2.0)])[-1] == NERWOWE


def test_liczy_sie_tylko_ostatnie_250_dni():
    """Two thirds of 250 are 166.7; one older value more or less would move either result."""
    for nizszych, dawne, stan in ((166, 1.0, ZWYKLE), (167, 9.0, NERWOWE)):
        x = np.r_[np.full(300, dawne), np.full(nizszych, 1.0), np.full(250 - nizszych, 9.0), 5.0]
        assert ocena.trzecie_czesci(x)[-1] == stan


@pytest.mark.parametrize(("ostatni", "stan"), [(20.0, NERWOWE), (10.0, ZWYKLE), (0.0, SPOKOJNE)])
def test_dzien_jest_znany_dopiero_po_zamknieciu_o_17(ostatni, stan):
    """113 days of 10 pips: ATR(14) is 10 from the 14th on, so there are 100 values before the last day.

    The last one gives ATR = (13 * 10 + range) / 14: 10.7, 10 or 9.3 pips.
    """
    m1 = dni([10.0] * 113 + [ostatni])
    zamkniecie = m1.wiedza_do
    assert zamkniecie == godzina(OD, 24 * 114) and z_ny("2018-06-14 17:00") == zamkniecie
    w = ocena.w_chwili(ocena.zmiennosc_dni(zloz(m1, "D")), np.array([OD, zamkniecie - 60, zamkniecie]))
    # A minute earlier the last day is still open, and the day before it has only 99 values behind it.
    assert w.tolist() == [BEZ, BEZ, stan]


def test_bez_swiec_nie_ma_historii():
    d = zloz(dni([10.0]).do(OD), "D")
    assert not len(d) and ocena.w_chwili(ocena.zmiennosc_dni(d), np.array([OD])).tolist() == [BEZ]


def test_pozniejsze_swiece_nie_zmieniaja_grupy():
    m1 = bladzenie(OD, 500, 3, krok=0.0002, w_minucie=1)
    wejscia = np.random.default_rng(1).choice(m1.t, 3000)
    calosc = ocena.w_chwili(ocena.zmiennosc_dni(zloz(m1, "D")), wejscia)
    assert set(calosc) == {SPOKOJNE, ZWYKLE, NERWOWE, BEZ}
    for ile in (0.3, 0.5, 0.8):
        chwila = int(m1.t[int(ile * len(m1))])
        wtedy = wejscia <= chwila
        uciete = ocena.w_chwili(ocena.zmiennosc_dni(zloz(m1.do(chwila), "D")), wejscia[wtedy])
        assert (uciete == calosc[wtedy]).all()


def test_trzy_liczby_i_osobno_wejscia_bez_historii():
    r = np.array([1.0, -1.0, 2.0, -1.0, 0.5])
    t = np.array([100, 101, 102, 103, 104])
    w = ocena.wedlug_zmiennosci(r, t, np.array([NERWOWE, SPOKOJNE, NERWOWE, BEZ, BEZ]), (100, 104))
    assert w == [
        {"grupa": "spokojne", "n": 1, "srednia": -1.0, "od": None, "do": None},
        {"grupa": "zwykłe", "n": 0, "srednia": None, "od": None, "do": None},
        {"grupa": "nerwowe", "n": 2, "srednia": 1.5, "od": None, "do": None},
        {"grupa": "bez historii", "n": 2, "srednia": -0.25, "od": None, "do": None},
    ]
    assert [x["grupa"] for x in ocena.wedlug_zmiennosci(r, t, np.zeros(5, int), (100, 104))] == [
        "spokojne", "zwykłe", "nerwowe",
    ]  # fmt: skip


def test_przedzial_jest_od_30_transakcji_i_liczy_cale_tygodnie():
    g = np.random.default_rng(2)
    r, t = g.normal(0.1, 1, 59), np.arange(59)
    grupy = np.repeat([SPOKOJNE, NERWOWE], [29, 30])
    a, _, b = ocena.wedlug_zmiennosci(r, t, grupy, (0, 58))
    assert a["n"] == 29 and a["od"] is None and b["n"] == 30 and b["od"] < b["srednia"] < b["do"]
    # The same trades all in one week and its copies: nothing is left to draw from.
    c = ocena.wedlug_zmiennosci(np.tile([1.0, -1, 3], 20), np.repeat(np.arange(20), 3), np.full(60, ZWYKLE), (0, 19))[1]  # fmt: skip
    assert c["od"] == c["do"] == c["srednia"] == 1.0


@pytest.mark.parametrize(("tygodni", "jest"), [(1, False), (2, False), (9, False), (10, True)])
def test_z_kilku_tygodni_nie_ma_przedzialu(tygodni, jest):
    """Whole weeks are drawn, so from one week every draw would be the same and the interval would have no width."""
    r = np.random.default_rng(3).normal(0.1, 1, 40)
    x = ocena.wedlug_zmiennosci(r, np.arange(40) % tygodni, np.full(40, NERWOWE), (0, 60))[2]
    assert x["n"] == 40 and x["srednia"] == pytest.approx(r.mean())
    assert (x["od"] is not None) is jest and (x["do"] is not None) is jest
