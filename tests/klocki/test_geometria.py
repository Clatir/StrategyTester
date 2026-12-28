"""Every layout on a hand-drawn path, long and mirrored to short, with its levels computed on paper."""

import numpy as np
import pytest
from pomoc import bladzenie, sciezka, ze_swiec

from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.geometria import _zygzak
from tester.swiece import zloz

OD = z_ny("2024-03-04 17:00")
PIPS = 0.0001


def rynek(punkty, kier=1, noga=8):
    """Pips from 1.1000 at every turn, `noga` hours apart; mirrored for short. Starts with a run-up, so
    that ATR(14) exists before the first turn."""
    ceny = [1.1 + kier * x * PIPS for x in punkty]
    return sciezka(OD, [(i * noga + (12 if i else 0), y) for i, y in enumerate(ceny)])


def licz(m1, klocek, interwal="H1", **p):
    k = REJESTR[klocek]
    return k.zdarzenia(zloz(m1, interwal), m1, k.ustawienia({"fala": 0, **p}))


def cena(pips, kier=1):
    return pytest.approx(1.1 + kier * pips * PIPS, abs=1e-7)


def jedno(z, kier=1, poziom=None):
    """The only event in this direction at this level."""
    i = np.flatnonzero((z.kier == kier) & (np.abs(z.pkt_c[:, -1] - (1.1 + kier * poziom * PIPS)) < 1e-7))
    assert len(i) == 1, (z.kier, z.pkt_c[:, -1])
    return i[0]


@pytest.mark.parametrize("kier", [1, -1])
def test_onetoone(kier):
    # X 0, A 100, B 60, C 140: AB is 40, so D stands at 100, half of the way from B to C.
    m1 = rynek([30, 0, 100, 60, 140, 95, 130], kier)
    z = licz(m1, "rowne_fale")
    i = jedno(z, kier, 100)
    assert z.limit[i] == cena(100, kier) and z.tp1[i] == cena(140, kier) and np.isnan(z.tp2[i])
    assert z.sl[i] == cena(100 - 4 - 5, kier)  # the 10% zone and 5 pips
    assert [z.pkt_c[i, j] for j in range(4)] == [cena(x, kier) for x in (0, 100, 60, 140)]
    # Known one minute after the touch, not earlier.
    j = np.searchsorted(m1.t, z.znane[i] - 60)
    dotyk = m1.l[j] if kier > 0 else m1.h[j]
    assert kier * (dotyk - z.limit[i]) <= 1e-9 < kier * ((m1.l if kier > 0 else m1.h)[j - 1] - z.limit[i])


def test_onetoone_wymaga_zniesienia_i_wybicia_a():
    # C at 170: AB is 40 of 110, so neither 50% nor 61.8% stands at D.
    m1 = rynek([30, 0, 100, 60, 170, 125, 160])
    assert len(licz(m1, "rowne_fale")) == 0
    jedno(licz(m1, "rowne_fale", fibo="nie"), 1, 130)
    # C below A is another layout.
    m1 = rynek([30, 0, 100, 70, 88, 55, 95])
    assert not (licz(m1, "rowne_fale", fibo="nie").kier > 0).any()


@pytest.mark.parametrize("kier", [1, -1])
def test_ab_cd(kier):
    # A 100, B 65, C 84: D at 49 next to the 50% of the impulse.
    m1 = rynek([30, 0, 100, 65, 84, 47, 90], kier)
    z = licz(m1, "rowne_fale", korekta="prosta")
    i = jedno(z, kier, 49)
    assert z.sl[i] == cena(49 - 3.5 - 5, kier) and z.tp1[i] == cena(84, kier)
    # After the close of the candle: a market entry, known at that close.
    z = licz(m1, "rowne_fale", korekta="prosta", wejscie="zamkniecie")
    i = jedno(z, kier, 49)
    assert np.isnan(z.limit[i]) and z.znane[i] in zloz(m1, "H1").znane


def test_najmniejszy_zysk_do_ryzyka():
    m1 = rynek([30, 0, 100, 65, 84, 47, 90])
    # 35 pips to C and 8.5 to the stop: 4.1.
    assert (licz(m1, "rowne_fale", korekta="prosta", min_zr=4).kier > 0).sum() == 1
    assert (licz(m1, "rowne_fale", korekta="prosta", min_zr=4.5).kier > 0).sum() == 0


@pytest.mark.parametrize("kier", [1, -1])
def test_overbalance_bierze_najwieksza_korekte_i_drugi_test(kier):
    # Corrections of 40 and 25 in a rising trend; the boundary is 40 below C.
    punkty = [30, 0, 100, 60, 130, 105, 170, 129, 145, 128, 168]
    z = licz(rynek(punkty, kier), "overbalance", wejscie="dotyk")
    i = jedno(z, kier, 130)
    assert z.sl[i] == cena(125, kier) and z.tp1[i] == cena(170, kier)
    # The tests are wicks: both candles close on the right side of the boundary.
    droga = [(0, 30), (20, 0), (28, 100), (36, 60), (44, 130), (52, 105), (60, 170), (68.5, 129.5), (77, 145), (85.5, 129.5), (94, 168)]  # fmt: skip
    m1 = sciezka(OD, [(g, 1.1 + kier * x * PIPS) for g, x in droga])
    z, drugi = licz(m1, "overbalance", wejscie="dotyk"), licz(m1, "overbalance")
    i = jedno(z, kier, 130)
    j = jedno(drugi, kier, 130)
    assert drugi.znane[j] > z.znane[i] + 8 * 3600
    # One correction is not a trend yet.
    z = licz(rynek([30, 0, 100, 60, 130, 88, 128], kier), "overbalance", wejscie="dotyk")
    assert not (z.kier == kier).any()


def test_zamkniecie_za_granica_uniewaznia():
    # Closes far beyond the boundary before it comes back: no second test any more.
    z = licz(rynek([30, 0, 100, 60, 130, 105, 170, 112, 145, 128, 168]), "overbalance")
    assert not np.isclose(z.pkt_c[z.kier > 0, -1], 1.1 + 130 * PIPS).any()


@pytest.mark.parametrize("kier", [1, -1])
def test_zloty_srodek(kier):
    # X 0, A 200: 61.8% stands at 76.4. B 100, C 138: 161.8% of BC stands at 76.516.
    m1 = rynek([30, 0, 200, 100, 138, 76, 180], kier, noga=16)
    z = licz(m1, "zloty_srodek", wejscie="dotyk")
    d = 138 - 1.618 * 38
    i = jedno(z, kier, d)
    assert z.sl[i] == cena(200 - 0.618 * 200 - 10, kier) and z.udzial1[i] == 0.5
    assert z.tp1[i] == cena(d + 0.382 * (200 - d), kier) and z.tp2[i] == cena(d + 1.618 * (200 - d), kier)
    # C at 155 moves the other level 10 pips away.
    m1 = rynek([30, 0, 200, 100, 155, 60, 180], kier, noga=16)
    assert not (licz(m1, "zloty_srodek", wejscie="dotyk", min_zr=0).kier == kier).any()


@pytest.mark.parametrize("kier", [1, -1])
def test_pok_gra_przeciw_trendowi_na_dwoch_161(kier):
    # Falling trend, rises of 40 (100 -> 140) and 30 (70 -> 100): 140 - 64.72 = 75.28 is above the last
    # low, so only the larger rise before counts: 200 - 1.618 * 92 = 51.1 against 100 - 48.54 = 51.46.
    m1 = rynek([170, 108, 200, 70, 100, 50, 95], kier, noga=16)
    z = licz(m1, "pok")
    d = 100 - 1.618 * 30
    i = jedno(z, kier, d)
    assert z.sl[i] == cena(200 - 1.618 * 92 - 5, kier) and z.tp1[i] == cena(100, kier)


@pytest.mark.parametrize("kier", [1, -1])
def test_spoznione_wejscie(kier):
    # Rise 100 -> 150, then the turn at 69 (161.8% of it: 69.1), departure to 169, back to 61.8%.
    m1 = rynek([170, 100, 150, 69, 169, 105, 180], kier, noga=16)
    z = licz(m1, "spoznione")
    d = 169 - 61.8
    i = jedno(z, kier, d)
    assert z.sl[i] == cena(d - 5, kier) and z.tp1[i] == cena(69 + 161.8, kier)
    i = jedno(z50 := licz(m1, "spoznione", zniesienie=50), kier, 119)
    assert z50.sl[i] == cena(d - 5, kier)  # the stop stays behind 61.8%
    # The turn 15 pips away from any outer level was no signal to miss.
    assert not (licz(rynek([170, 100, 150, 54, 154, 90, 160], kier, noga=16), "spoznione").kier == kier).any()


@pytest.mark.parametrize("kier", [1, -1])
def test_reakcja_na_wspolnym_poziomie_dwoch_ruchow(kier):
    # Both moves end at 200. From 0: 38.2% at 123.6. From 76: 61.8% at 123.4.
    m1 = rynek([30, 0, 140, 76, 200, 122, 150], kier, noga=16)
    z = licz(m1, "reakcja")
    i = jedno(z, kier, 123.6)
    assert z.tp1[i] == cena(123.6 + 12, kier) and z.sl[i] == cena(200 - 0.618 * 124 - 5, kier)


FORMACJE = {"Nietoperz": (0.5, 0.886, 0.886), "Leonardo": (0.5, 0.786, 0.886), "Gartley": (0.618, 0.786, 0.886), "Krab": (0.618, 1.618, 1.618)}  # fmt: skip


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize("nazwa", FORMACJE)
def test_piec_punktow(nazwa, kier):
    b, d, koniec = FORMACJE[nazwa]
    xa, c = 300, 0.6
    pb = 300 - b * xa
    pd = 300 - d * xa
    m1 = rynek([60, 0, 300, pb, pb + c * b * xa, pd - 2, pb], kier, noga=16)
    z = licz(m1, "xabcd", czas="nie", min_zr=0)
    i = jedno(z, kier, pd)
    assert z.rodzaje[z.rodzaj[i]] == nazwa
    assert z.sl[i] == cena(300 - koniec * xa - 5, kier)
    assert z.tp1[i] == cena(pb, kier) and z.tp2[i] == cena(pb + c * b * xa, kier) and z.udzial1[i] == 0.5


def test_gartley_nie_daje_dwoch_do_jednego_przy_sl_za_88_6():
    # 78.6 - 61.8 = 16.8 to B against 10 to the stop: two rules of the author exclude each other.
    m1 = rynek([60, 0, 3000, 1146, 2000, 640, 1200], noga=24)
    assert "Gartley" in {z.rodzaje[x] for z in [licz(m1, "xabcd", czas="nie", min_zr=1)] for x in z.rodzaj}
    assert "Gartley" not in {z.rodzaje[x] for z in [licz(m1, "xabcd", czas="nie")] for x in z.rodzaj}


def test_ab_musi_trwac_dluzej_niz_cd():
    # AB takes 16 hours; D comes a bit sooner than 16 hours after C, and later when the last leg is slow.
    szybko = [(0, 60), (28, 0), (44, 300), (60, 150), (76, 240), (90, 30), (100, 150)]
    wolno = [*szybko[:5], (110, 30), (120, 150)]
    for punkty, ile in ((szybko, 1), (wolno, 0)):
        m1 = sciezka(OD, [(g, 1.1 + x * PIPS) for g, x in punkty])
        z = licz(m1, "xabcd")
        assert (np.array([z.rodzaje[x] for x in z.rodzaj]) == "Nietoperz").sum() == ile


@pytest.mark.parametrize("kier", [1, -1])
def test_trend_ze_schodow(kier):
    m1 = rynek([30, 0, 100, 60, 140, 90, 120, 50, 110], kier)
    z = licz(m1, "schody")
    i = np.flatnonzero(z.kier == kier)
    assert len(i) == 1
    # From the confirmation of the high at 140 until the confirmation of the lower high at 120.
    g = lambda t: np.searchsorted(np.unique(m1.t // 3600), t // 3600)  # noqa: E731
    assert 44 < g(z.znane[i[0]]) < 48 and 60 < g(z.niewazne[i[0]]) < 64


def test_markowanie_liczy_ruch_i_korpus():
    o = 1.1
    s = [(o, o + 0.0033, o - 0.0002, o + 0.0031), (o, o + 0.0060, o, o + 0.0031), (o, o + 0.002, o, o + 0.002),
         (o, o + 0.0001, o - 0.0035, o - 0.0034)]  # fmt: skip
    z = licz_bez_fali(ze_swiec(OD, s, 30), "markowanie", "M30")
    assert z.kier.tolist() == [-1, 1]  # against the spike; the second has a long wick, the third is short


def licz_bez_fali(m1, klocek, interwal):
    k = REJESTR[klocek]
    return k.zdarzenia(zloz(m1, interwal), m1, k.ustawienia({}))


def test_zygzak_na_przemian_i_tylko_dluzsze_fale():
    from tester.klocki.narzedzia import atr, swingi

    s = zloz(bladzenie(OD, 60, 5, krok=0.0002), "H1")
    a = atr(s.h, s.l, s.c, 14)
    sw = swingi(s.h, s.l, 5)
    w = _zygzak(s.h, s.l, s.h_t, s.l_t, a, sw, 2, 1.5, 6)
    assert len(w) > 50
    for znany, k, *wiersz in w:
        pkt = [i for i in wiersz if i >= 0]
        assert pkt[0] == znany - 2 and pkt == sorted(pkt, reverse=True)
        ceny = [s.h[i] if k * (-1) ** j > 0 else s.l[i] for j, i in enumerate(pkt)]
        # Between neighbours no confirmed swing goes beyond either of them.
        for j in range(len(pkt) - 1):
            srodek = sw[(sw[:, 0] > pkt[j + 1]) & (sw[:, 0] < pkt[j])]
            for i, typ in srodek:
                assert (
                    min(ceny[j : j + 2]) - 1e-9
                    <= (s.h[i] if typ > 0 else s.l[i])
                    <= max(ceny[j : j + 2]) + 1e-9
                )
