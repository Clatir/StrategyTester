"""The future guard: honest strategies pass, cheating ones are stopped."""

import json
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie

from tester import czas
from tester.czas import z_ny
from tester.klocki.baza import zdarzenia
from tester.przebieg import policz_pare
from tester.przyszlosc import CzytaPrzyszlosc, sprawdz
from tester.silnik import Koszty, Wyjscia, Zlecenia
from tester.strategia import Plan, Rynek, budowniczy, wczytaj, zbuduj
from tester.swiece import DaneM1, zloz

STRATEGIE = sorted((Path(__file__).parent.parent / "strategie").glob("*.json"))
OD = z_ny("2020-01-05 17:00")


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 700, 5, krok=0.0002)


def strategia(plik=STRATEGIE[0]):
    return wczytaj(json.loads(plik.read_text(encoding="utf-8")))


@pytest.mark.parametrize("plik", STRATEGIE, ids=lambda p: p.stem)
def test_obciecie_nie_zmienia_wyniku_do_dnia_t(dane, plik):
    s = strategia(plik)
    pelny = policz_pare(s, dane, Koszty()).transakcje
    for dzien in (380, 520, 655):
        t = OD + dzien * 86400 + 4567 * 60
        uciety = policz_pare(s, dane.do(t), Koszty()).transakcje
        zamkniete = pelny.wyjscie_t + 60 <= t
        assert len(uciety) == zamkniete.sum()
        for k, v in uciety.kolumny().items():
            if k != "zlecenie":  # numbering may shift, trades may not
                assert np.array_equal(v, pelny.kolumny()[k][zamkniete], equal_nan=v.dtype.kind == "f"), k


@pytest.mark.parametrize("plik", STRATEGIE, ids=lambda p: p.stem)
def test_uczciwa_strategia_przechodzi_gesta_kontrole(dane, plik):
    s = strategia(plik)
    sprawdz(budowniczy(s), dane, zbuduj(s, Rynek(dane)), ile=45, ziarno=1)


def plan(d: DaneM1, znane, kier, limit=None, wyjscia=None) -> Plan:
    n = len(znane)
    nan = np.full(n, np.nan)
    j = np.ones(n)
    z = Zlecenia(
        znane if limit is None else znane - 60, znane if limit is None else znane - 60, znane + 3600,
        np.full(n, 2**62), kier, nan if limit is None else limit, j, j * 0.002, j * 2, j, nan, j,
    )  # fmt: skip
    pusto = np.empty((n, 0), np.int64)
    return Plan(z, wyjscia or Wyjscia.brak(), zdarzenia(znane, kier), (), (), np.arange(n), pusto, pusto)


def _h4_bez_pytania(d: DaneM1):
    """H4 candles including the last, still open one."""
    start = czas.poczatek_swiecy(d.t, 14400)
    poz = np.flatnonzero(np.r_[True, start[1:] != start[:-1]])
    return start[poz], d.o[poz], d.c[np.r_[poz[1:], len(start)] - 1]


def oszust_h4(d):
    """At the end of every first hour of H4 it already knows how the candle closes."""
    t, o, c = _h4_bez_pytania(d)
    ok = t + 3600 <= d.wiedza_do
    return plan(d, t[ok] + 3600, np.where(c > o, 1, -1)[ok])


def oszust_swing(d):
    """Uses a swing at its own candle, two candles before it is confirmed."""
    s = zloz(d, "H1")
    h = np.r_[s.h, [-1.0, -1.0]]
    i = np.array([i for i in range(2, len(s)) if h[i] > max(h[i - 2], h[i - 1], h[i + 1], h[i + 2])])
    return plan(d, s.znane[i], np.full(len(i), -1))


def oszust_wyjscia(d):
    s = zloz(d, "H4")
    return plan(
        d,
        s.znane[::20],
        np.ones(len(s.znane[::20])),
        wyjscia=Wyjscia.stany(s.znane, s.c > np.r_[s.c[1:], 0], s.c < 0),
    )


def oszust_limit(d):
    """Pretends that an order was waiting exactly at the low of the coming hour's first minute."""
    s = zloz(d, "H1")
    i = np.searchsorted(d.t, s.znane)
    i = i[i < len(d)]
    return plan(d, d.t[i] + 60, np.ones(len(i)), limit=d.l[i])


@pytest.mark.parametrize("oszust", [oszust_h4, oszust_swing, oszust_wyjscia, oszust_limit])
def test_oszust_zostaje_zatrzymany(dane, oszust):
    for ziarno in range(8):  # the default, sparse check is enough
        with pytest.raises(CzytaPrzyszlosc, match=r"przyszłości|nie był wcześniej znany"):
            policz_pare(strategia(), dane, Koszty(), buduj=oszust, ziarno=ziarno)


def test_ta_sama_strategia_bez_oszustwa_przechodzi(dane):
    def uczciwa(d):
        s = zloz(d, "H4")
        return plan(d, s.znane, np.where(s.c > s.o, 1, -1))

    assert len(policz_pare(strategia(), dane, Koszty(), buduj=uczciwa).transakcje) > 100
