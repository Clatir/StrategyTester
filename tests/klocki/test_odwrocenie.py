import json
import math
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen, plasko, sciezka, ze_swiec
from test_harmoniczne import OD
from test_price_action import zdarzenia

from tester import czas
from tester.badanie import rozwin
from tester.czas import tekst_ny, z_ny
from tester.klocki import REJESTR, odwrocenie
from tester.klocki.narzedzia import atr, sma
from tester.przyszlosc import sprawdz
from tester.silnik.stale import CENA, DYSTANS, NIGDY, R
from tester.strategia import Rynek, budowniczy, opisz, wczytaj, zbuduj
from tester.swiece import zloz

P = 0.0001
STRATEGIE = Path(__file__).parent.parent.parent / "strategie"


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 150, 11, krok=0.0002)


def swiece_z(zamkniecia, knot=0.0):
    """H1 candles with the given closes; each opens at the previous close."""
    c = [zamkniecia[0], *zamkniecia]
    return ze_swiec(OD, [(a, max(a, b) + knot, min(a, b) - knot, b) for a, b in pairwise(c)])


def lustro(m1, os=2.4, odwrotnosc=False):
    """The same market seen from the other side: every rise is a fall."""
    o, h, l, c = ((1 / x if odwrotnosc else os - x) for x in (m1.o, m1.l, m1.h, m1.c))
    return replace(m1, o=o, h=h, l=l, c=c)


def aktywne(z, t):
    """Directions in which the context is active at `t`."""
    return {int(k) for k in z.kier[(z.znane <= t) & (z.niewazne > t)]}


def chwile(z):
    return {(int(t), int(k)) for t, k in zip(z.znane, z.kier, strict=True)}


@pytest.mark.parametrize(
    ("klocek", "p", "odwrotnosc"),
    [
        ("bollinger", {}, False), ("bollinger", {"wejscie": "od_razu"}, False),
        ("przesada", {}, True), ("trend_phi", {"horyzont": 10}, True), ("sila_trendu", {}, False),
        ("okragle", {"siatka": 50}, False), ("okragle", {"siatka": 50, "tryb": "odbicie"}, False),
        ("cofniecie", {"adx": 15, "seria": 5}, False), ("cofniecie", {"adx": 15, "seria": 5, "wejscie": "zamkniecie"}, False),
    ],
)  # fmt: skip
def test_short_jest_lustrem_longa(losowe, klocek, p, odwrotnosc):
    # Prices with five decimals, so that a mirrored price is still the same whole number of points.
    m1 = losowe if odwrotnosc else replace(losowe, **{k: getattr(losowe, k).round(5) for k in "ohlc"})
    a, b = zdarzenia(klocek, m1, **p), zdarzenia(klocek, lustro(m1, odwrotnosc=odwrotnosc), **p)
    assert len(a) > 3 and {1, -1} == set(a.kier)
    assert sorted(zip(a.znane, a.kier, a.niewazne, strict=True)) == sorted(
        zip(b.znane, -b.kier, b.niewazne, strict=True)
    )
    if not odwrotnosc and klocek != "sila_trendu":
        w = np.where(a.sl_typ == CENA, 2.4 - a.sl, a.sl)
        assert np.allclose(np.sort(w), np.sort(b.sl))


# --- bollinger ---------------------------------------------------------------------------------------


def _z(c, n):
    w = np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        o = [float(x) for x in c[i - n + 1 : i + 1]]
        m = math.fsum(o) / n
        w[i] = (c[i] - m) / math.sqrt(math.fsum((x - m) ** 2 for x in o) / n)
    return w


@pytest.mark.parametrize("kier", [1, -1])
def test_bollinger_powrot_do_wstegi(kier):
    # Closes swing by 2 pips, one falls 20 pips below, the next comes back half of the way.
    x = [0, 2] * 12 + [-20, -9, -9, -30, -30]
    m1 = swiece_z([1.1 + kier * v * P for v in x], knot=P)
    s = zloz(m1, "H1")
    z = zdarzenia("bollinger", m1)
    ze = kier * _z(s.c, 20)
    assert ze[23] > -2 and ze[24] <= -2 < ze[25] < 0 and ze[26] > -2 >= ze[27]
    assert z.znane[0] == s.znane[25] and z.kier[0] == kier
    assert z.sl_typ[0] == DYSTANS and z.sl[0] == pytest.approx(2 * atr(s.h, s.l, s.c, 14)[25])
    assert np.isnan(z.tp1[0]) and z.niewazne[0] == s.znane[27]  # beyond the band again
    od_razu = zdarzenia("bollinger", m1, wejscie="od_razu")
    assert list(od_razu.znane) == [s.znane[24], s.znane[27]] and set(od_razu.kier) == {kier}
    # Out at the average, not later: close on the other side of it.
    w = REJESTR["bollinger"].wyjscia(s, REJESTR["bollinger"].ustawienia())
    m = sma(s.c, 20)
    assert np.array_equal(w.long[19:], s.c[19:] >= m[19:]) and np.array_equal(
        w.short[19:], s.c[19:] <= m[19:]
    )


def test_bollinger_zgodny_z_definicja(losowe):
    s = zloz(losowe, "H1")
    for p, n, k in (({}, 20, 2.0), ({"okres": 5, "odchylenia": 1.0}, 5, 1.0)):
        ze, a = _z(s.c, n), atr(s.h, s.l, s.c, 14)
        z = zdarzenia("bollinger", losowe, **p)
        ozn = {
            (int(s.znane[i]), kier)
            for i in range(max(n, 13), len(s))
            for kier in (1, -1)
            if kier * ze[i - 1] <= -k < kier * ze[i] < 0
        }
        assert len(ozn) > 40 and chwile(z) == ozn
        assert np.allclose(z.sl, 2 * a[np.searchsorted(s.znane, z.znane)])


def test_bollinger_skok_przez_srednia_to_nie_powrot():
    m1 = swiece_z([1.1 + v * P for v in [0, 2] * 12 + [-20, 5, 5]], knot=P)
    z = zdarzenia("bollinger", m1)
    assert len(z) == 0 and z.pominiete == {"powrót od razu za średnią": 1}


# --- konsolidacja ------------------------------------------------------------------------------------


def test_konsolidacja_na_progu_i_w_obie_strony():
    # Ten steps of one pip, six up and four down: efficiency is exactly 0.2.
    kroki = [1, 1, -1, 1, -1, 1, -1, 1, -1, 1]
    c = 1.1 + P * np.r_[0, np.cumsum(kroki)]
    m1 = swiece_z(list(c.round(5)))
    s = zloz(m1, "H1")
    assert len(zdarzenia("konsolidacja", m1, prog=0.2)) == 0
    z = zdarzenia("konsolidacja", m1, prog=0.21)
    assert list(z.kier) == [1, -1] and set(z.znane) == {s.znane[10]} and set(z.niewazne) == {NIGDY}
    assert np.isinf(z.strefa_od).all() and np.isinf(z.strefa_do).all()


def test_konsolidacja_zgodna_z_definicja(losowe):
    s = zloz(losowe, "H1")
    z = zdarzenia("konsolidacja", losowe)
    for i in range(0, len(s), 7):
        jest = i >= 10 and abs(s.c[i] - s.c[i - 10]) / np.abs(np.diff(s.c[i - 10 : i + 1])).sum() < 0.3
        assert aktywne(z, s.znane[i]) == ({1, -1} if jest else set())


# --- przesada, trend_phi -----------------------------------------------------------------------------


def _phi(c, T, okno=250):
    """Straight from the definition, value by value."""
    q = math.exp(-4 / T)
    M = math.sqrt((1 - q) ** 3 / (q * (1 + q)))
    r = [math.nan] + [math.log(b / a) for a, b in pairwise(c)]
    x = [math.nan] * len(c)
    for t in range(okno, len(c)):
        x[t] = r[t] / math.sqrt(math.fsum(v * v for v in r[t - okno + 1 : t + 1]) / okno)
    w = [M * n * math.exp(-2 * n / T) for n in range(1, 6 * T + 1)]
    f = np.full(len(c), np.nan)
    for t in range(okno + 6 * T - 1, len(c)):
        f[t] = min(2.5, max(-2.5, math.fsum(a * x[t - n] for n, a in enumerate(w))))
    return f


def test_wagi_phi_maja_jednostkowa_sume_kwadratow():
    for T in (4, 12, 64):
        w = odwrocenie._wagi(T)
        assert len(w) == 6 * T and (w**2).sum() == pytest.approx(1, abs=1e-5)
        assert np.argmax(w) + 1 == T // 2


def test_phi_z_definicji_i_bez_przyszlosci(losowe):
    c = zloz(losowe, "H1").c
    f, wzor = odwrocenie._phi(c, 12), _phi(c, 12)
    # No value before the whole window is known, and clipping does not hide it.
    assert np.isnan(f[: 250 + 71]).all() and not np.isnan(f[250 + 71 :]).any()
    assert np.allclose(f, wzor, atol=1e-8, equal_nan=True) and np.abs(f[321:]).max() <= 2.5
    # Ten times larger moves later on may not touch what came before them.
    pozniej = np.r_[c[:600], c[600] * np.exp(10 * np.log(c[600:] / c[600]))]
    assert np.array_equal(odwrocenie._phi(pozniej, 12)[:600], f[:600], equal_nan=True)


def test_przesada_przejscie_progu(losowe):
    s = zloz(losowe, "H1")
    f, a = _phi(s.c, 12), atr(s.h, s.l, s.c, 14)
    z = zdarzenia("przesada", losowe, prog=1.5)
    ozn = {
        (int(s.znane[i]), k) for i in range(322, len(s)) for k in (1, -1) if k * f[i] < -1.5 <= k * f[i - 1]
    }
    assert len(ozn) > 20 and chwile(z) == ozn
    for e in range(len(z)):
        i = int(np.searchsorted(s.znane, z.znane[e]))
        po = np.flatnonzero(z.kier[e] * f[i + 1 :] >= 0)
        assert z.niewazne[e] == (s.znane[i + 1 + po[0]] if len(po) else NIGDY)
        assert z.sl_typ[e] == DYSTANS and z.sl[e] == pytest.approx(2.5 * a[i])
    w = REJESTR["przesada"].wyjscia(s, REJESTR["przesada"].ustawienia())
    assert np.array_equal(w.long, f >= 0) and np.array_equal(w.short, f <= 0)


def test_trend_phi_jako_kontekst(losowe):
    s = zloz(losowe, "H1")
    f = _phi(s.c, 16)
    zgodny, spokoj, bez_granicy = (
        zdarzenia("trend_phi", losowe, horyzont=16, **p) for p in ({}, {"tryb": "spokoj"}, {"prog": 2.5})
    )
    for i in range(300, len(s), 11):
        t = s.znane[i]
        znak = set() if np.isnan(f[i]) else {int(np.sign(f[i]))}
        assert aktywne(zgodny, t) == (znak if abs(f[i]) <= 1.9 else set())
        assert aktywne(spokoj, t) == ({1, -1} if abs(f[i]) <= 1.9 else set())
        assert aktywne(bez_granicy, t) == znak


# --- okragle -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("kier", [1, -1])
def test_za_okraglym_poziomem(kier):
    # 30 hours of swings by 15 pips under 1.1000, then in the last quarter of an hour up to 1.1007.
    pkt = [(g, 1.0970 + 0.0015 * (g % 2)) for g in range(31)]
    pkt += [(30.75, 1.0980), (31, 1.1007), (33, 1.1010), (34, 1.0990), (35, 1.0990)]
    m1 = sciezka(OD, [(g, c if kier > 0 else 2.2 - c) for g, c in pkt])
    s, h1 = zloz(m1, "M15"), zloz(m1, "H1")
    z = zdarzenia("okragle", m1, "M15")
    # That candle closes together with an H1 candle, which must not spoil the freshness of the level.
    assert list(z.kier) == [kier] and z.znane[0] == s.znane[123] == h1.znane[30]
    a = atr(h1.h, h1.l, h1.c, 14)[29]
    assert 0.5 * a < 10 * P and z.sl[0] == pytest.approx(1.1 - kier * 10 * P)
    assert (z.sl_typ[0], z.tp_typ[0], z.tp1[0]) == (CENA, R, 1.5) and np.isnan(z.limit[0])
    i = np.flatnonzero((kier * (s.c - 1.1) < -1e-9) & (s.znane > z.znane[0]))[0]
    assert z.niewazne[0] == s.znane[i]
    # A wide market moves the stop further than the smallest distance.
    szerzej = zdarzenia("okragle", m1, "M15", sl_atr=2)
    assert szerzej.sl[0] == pytest.approx(1.1 - kier * 2 * a) and 2 * a > 10 * P
    dalej = zdarzenia("okragle", m1, "M15", cel="poziom")
    assert dalej.tp_typ[0] == CENA and dalej.tp1[0] == pytest.approx(1.1 + kier * 98 * P)


def _kwadranse(ceny, przed=1.0980, ile=30 * 4, para="EURUSD"):
    """A quiet market, then the given closes of M15 candles."""
    minuty = []
    for a, b in pairwise([przed] * (ile + 1) + ceny):
        minuty += [*plasko(a, 14), (a, max(a, b), min(a, b), b)]
    return m1_z_cen(OD, minuty, para)


def test_granice_strefy_za_poziomem():
    for cena, jest in ((1.10049, 0), (1.1005, 1), (1.1020, 1), (1.10201, 0)):
        assert len(zdarzenia("okragle", _kwadranse([cena, cena]), "M15")) == jest, cena
    # A close beyond the far edge was the first one, so coming back closer is not a signal either.
    assert len(zdarzenia("okragle", _kwadranse([1.1025, 1.1010, 1.1010]), "M15")) == 0


def test_z_dwoch_minietych_poziomow_liczy_sie_ostatni():
    z = zdarzenia("okragle", _kwadranse([1.1058, 1.1058]), "M15", siatka=50)
    assert len(z) == 1 and z.pkt_c[0, 0] == 1.105


def test_swiezosc_poziomu():
    # Out for a quarter and back before the hour ends: no H1 close beyond, but it is no longer the first.
    m1 = _kwadranse([1.1006, 1.0990, 1.0990, 1.0990, 1.1006, 1.1006])
    assert list(zdarzenia("okragle", m1, "M15").znane) == [zloz(m1, "M15").znane[120]]
    # An H1 close at the level itself counts as beyond it. 24 candles later the level is fresh again.
    for ile, jest in ((23, 0), (24, 1)):
        m1 = _kwadranse([*[1.0990] * 3, 1.1000, *[1.0990] * 4 * ile, 1.1006, 1.1006])
        assert len(zdarzenia("okragle", m1, "M15")) == jest, ile


def test_okragle_poziomy_sa_liczbami_calkowitymi():
    """1.15 * 100000 is 114999.99999999999: every level has to work, whatever its binary form."""
    for setka in range(60, 190, 7):
        for pipsy, jest in ((4.9, False), (5.0, True), (20.0, True), (20.1, False)):
            for kier in (1, -1):
                cena, przed = (round(setka / 100 + kier * x * P, 5) for x in (pipsy, -20))
                z = zdarzenia("okragle", _kwadranse([cena, cena], przed, 25 * 4), "M15")
                assert list(z.kier) == ([kier] if jest else []), (cena, kier)


def test_na_parze_z_jenem_poziomy_sa_co_jeden_jen():
    z = zdarzenia("okragle", _kwadranse([150.06, 150.06], 149.80, para="USDJPY"), "M15")
    assert list(z.pkt_c[:, 0]) == [150.0] and z.sl[0] == pytest.approx(149.90)


@pytest.mark.parametrize("kier", [1, -1])
def test_odbicie_od_okraglego_poziomu(kier):
    """Price comes down to 1.1000: buy 2 pips above it, stop behind the orders on the other side."""
    pkt = [(0, 1.1040), (30, 1.1020), (31, 1.1001), (32, 1.1020), (33, 1.1000), (34, 1.0980), (35, 1.0980)]
    m1 = sciezka(OD, [(g, c if kier > 0 else 2.2 - c) for g, c in pkt])
    z = zdarzenia("okragle", m1, "M15", tryb="odbicie", sl_pipsy=15)
    limit = 1.1 + kier * 2 * P
    j = np.flatnonzero((m1.l if kier > 0 else -m1.h) <= kier * limit + 1e-9)[0]
    # Only the first touch; the second one, two hours later, is not fresh.
    assert list(z.kier) == [kier] and z.znane[0] == m1.t[j] + 60
    assert z.limit[0] == pytest.approx(limit, abs=1e-12) and z.sl[0] == pytest.approx(1.1 - kier * 15 * P)
    s = zloz(m1, "M15")
    i = np.flatnonzero((kier * (s.c - 1.1) < -1e-9) & (s.znane >= z.znane[0]))[0]
    assert z.niewazne[0] == s.znane[i]


def test_spread_o_17_nie_dotyka_poziomu():
    """Bid falls because the spread widens. The same dip an hour later is a real touch."""
    od, n = z_ny("2024-03-05 17:00"), 28 * 60

    def dotkniecia(*godziny):
        ceny = plasko(1.1010, n)
        for g in godziny:
            ceny[(z_ny(f"2024-03-06 {g}") - od) // 60] = (1.1010, 1.1010, 1.1001, 1.1010)
        z = zdarzenia("okragle", m1_z_cen(od, ceny), "M15", tryb="odbicie", swiezosc=20)
        return [tekst_ny(t)[-5:] for t in z.znane]

    assert dotkniecia("16:44") == ["16:45"] and dotkniecia("18:00") == ["18:01"]
    assert dotkniecia("16:45") == dotkniecia("17:59") == []
    # Such a dip does not use the level up either.
    assert dotkniecia("17:05", "18:00", "18:30") == ["18:01"]


def test_okragle_zamyka_pozycje_o_16(losowe):
    k = REJESTR["okragle"]
    for interwal in ("M15", "H4"):
        s = zloz(losowe, interwal)
        w = k.wyjscia(s, k.ustawienia())
        assert w.znane[0] == s.t[0] and np.array_equal(w.long, w.short)
        assert w.znane[-1] > s.znane[-1] + 29 * 86400  # known from the calendar, whatever the data
        for t in range(int(s.t[0]), int(s.znane[-1]), 60 * 97):
            g = int(czas.minuta_doby(np.array([t]))[0])
            stan = w.long[np.searchsorted(w.znane, t, side="right") - 1]
            assert stan == (960 <= g < 1080)
    assert len(k.wyjscia(s, k.ustawienia({"wyjscie": "brak"})).znane) == 0


# --- sila_trendu, cofniecie --------------------------------------------------------------------------


def _adx(h, l, c, n):
    """Wilder's definition, step by step."""
    N = len(c)
    tr, dp, dm = ([0.0] * N for _ in range(3))
    for i in range(1, N):
        gora, dol = h[i] - h[i - 1], l[i - 1] - l[i]
        dp[i] = gora if gora > dol and gora > 0 else 0.0
        dm[i] = dol if dol > gora and dol > 0 else 0.0
        tr[i] = max(h[i], c[i - 1]) - min(l[i], c[i - 1])

    def wilder(x, od):
        w = [math.nan] * N
        w[od + n - 1] = sum(x[od : od + n]) / n
        for i in range(od + n, N):
            w[i] = w[i - 1] + (x[i] - w[i - 1]) / n
        return w

    t, p, m = wilder(tr, 1), wilder(dp, 1), wilder(dm, 1)
    dip = np.array([100 * a / b for a, b in zip(p, t, strict=True)])
    dim = np.array([100 * a / b for a, b in zip(m, t, strict=True)])
    dx = 100 * np.abs(dip - dim) / (dip + dim)
    return np.array(wilder(list(dx), n)), dip, dim


def test_adx_z_definicji(losowe):
    # Worked by hand for n = 2. True ranges after the first candle: 2, 2.5, 3.5; +DM 1, 0, 2; -DM 0, 1, 0.
    h, l, c = (np.array(x, float) for x in ([10, 11, 10.5, 12.5], [8, 9, 8, 9.5], [9, 10, 9, 12]))
    a, dp, dm = odwrocenie._adx(h, l, c, 2)
    assert dp[2] == pytest.approx(100 * 0.5 / 2.25) and dm[2] == pytest.approx(100 * 0.5 / 2.25)
    # Then +DM (0.5 + 2) / 2, -DM 0.25, true range (2.25 + 3.5) / 2.
    assert dp[3] == pytest.approx(100 * 1.25 / 2.875) and dm[3] == pytest.approx(100 * 0.25 / 2.875)
    assert np.isnan(a[:3]).all() and a[3] == pytest.approx((0 + 100 * 1.0 / 1.5) / 2)
    s = zloz(losowe, "H1")
    wynik, wzor = odwrocenie._adx(s.h, s.l, s.c, 14), _adx(s.h, s.l, s.c, 14)
    assert np.isnan(wynik[0][:27]).all() and not np.isnan(wynik[0][27:]).any()
    for x, y in zip(wynik, wzor, strict=True):
        assert np.allclose(x, y, atol=1e-7, equal_nan=True)


def test_rowne_wyjscie_w_obie_strony_nie_ma_kierunku():
    """Both ends move by 1.5 pips, which in floats are not the same number. Wilder counts neither."""
    c = 1.2
    h, l = (np.array([c + k * x for x in (0.0010, 0.00115)]).round(5) for k in (1, -1))
    assert h[1] - h[0] != l[0] - l[1]
    assert [x[1] for x in odwrocenie._adx(h, l, np.array([c, c]), 1)[1:]] == [0, 0]


def test_sila_trendu(losowe):
    s = zloz(losowe, "H1")
    a, dp, dm = _adx(s.h, s.l, s.c, 14)
    silny, slaby = zdarzenia("sila_trendu", losowe), zdarzenia("sila_trendu", losowe, tryb="slaby", prog=20)
    for i in range(20, len(s), 9):
        assert aktywne(silny, s.znane[i]) == ({1 if dp[i] > dm[i] else -1} if a[i] > 25 else set())
        assert aktywne(slaby, s.znane[i]) == ({1, -1} if a[i] < 20 else set())


def test_bez_ruchu_adx_nie_istnieje():
    m1 = m1_z_cen(OD, plasko(1.1, 60 * 60))
    assert len(zdarzenia("sila_trendu", m1, tryb="slaby")) == 0


def _ema(c, n):
    w = np.full(len(c), np.nan)
    w[n - 1] = c[:n].mean()
    for i in range(n, len(c)):
        w[i] = w[i - 1] + 2 / (n + 1) * (c[i] - w[i - 1])
    return w


# Forty candles without direction, then a steady rise; pips, close of every candle.
WZROST = [*[0, 5, 10, 5] * 10, *(5 + 6 * i for i in range(1, 15))]


def _holy(kier, dalej, wzrost=WZROST):
    """The rise, one candle down to the average, then candles given as (open, high, low, close) in pips
    from the low of that candle."""
    sw = [(a, max(a, b) + 1, min(a, b) - 1, b) for a, b in pairwise([wzrost[0], *wzrost])]
    dno = round(_ema(np.array(wzrost, float), 20)[-1] - 2, 1)
    sw.append((wzrost[-1], wzrost[-1] + 1, dno, dno + 12))
    sw += [tuple(dno + v for v in x) for x in dalej]
    sw = [tuple(1.1 + kier * v * P for v in x) for x in sw]
    m1 = ze_swiec(OD, [(o, h, l, c) if kier > 0 else (o, l, h, c) for o, h, l, c in sw])
    return m1, len(wzrost), 1.1 + kier * dno * P


SPOKOJ = (12, 15, 5, 12)


@pytest.mark.parametrize("kier", [1, -1])
def test_pierwsze_cofniecie_do_sredniej(kier):
    # First a candle that goes 3 pips below the pullback but closes higher, then the break.
    m1, t, dno = _holy(kier, [(12, 15, -3, 10), (10, 70, 10, 68), (68, 69, 60, 66)])
    s = zloz(m1, "H1")
    a, dp, dm = _adx(s.h, s.l, s.c, 14)
    assert a[t] > 30 and a[t] > a[t - 3] and kier * (dp[t] - dm[t]) > 0
    zly, dobry = (s.l, s.h) if kier > 0 else (s.h, s.l)
    assert (kier * (zly[t - 10 : t] - _ema(s.c, 20)[t - 10 : t]) > 0).all() and zly[t] == pytest.approx(dno)
    z = zdarzenia("cofniecie", m1, ocena="cofniecie")
    assert z.rowne_do(zdarzenia("cofniecie", m1), m1.wiedza_do)  # the top one candle earlier agrees
    zapas = 0.1 * atr(s.h, s.l, s.c, 14)[t]
    poziom = dobry[t] + kier * zapas
    j = np.flatnonzero((m1.t >= s.znane[t]) & (kier * ((m1.h if kier > 0 else m1.l) - poziom) > 0))[0]
    assert list(z.kier) == [kier] and z.znane[0] == m1.t[j] + 60
    assert z.sl_typ[0] == CENA and z.sl[0] == pytest.approx(dno - kier * (3 * P + zapas))
    # The top before the pullback is closer than the risk, so the target is 2R.
    assert (z.tp_typ[0], z.tp1[0]) == (R, 2.0) and z.niewazne[0] == NIGDY


def test_cel_na_szczycie_sprzed_cofniecia():
    # The candle before the pullback falls from a top that is far above.
    wzrost = [*WZROST, 160, 100]
    m1, t, _ = _holy(1, [(12, 70, 10, 60), (60, 61, 50, 55)], wzrost)
    s = zloz(m1, "H1")
    z = zdarzenia("cofniecie", m1, adx=10, min_sl=1)
    assert len(z) == 1
    szczyt = s.h[40 : t + 1].max()
    wejscie = s.h[t] + 0.1 * atr(s.h, s.l, s.c, 14)[t]
    assert szczyt - wejscie >= wejscie - z.sl[0]
    assert z.tp_typ[0] == CENA and z.tp1[0] == pytest.approx(szczyt)


def test_adx_moze_byc_oceniony_na_szczycie():
    """A slow way down from the top lowers ADX before price is back at the average."""
    m1, t, _ = _holy(1, [(12, 70, 10, 60), (60, 61, 50, 55)], [*WZROST, 118, 116, 114, 112, 104, 96])
    s = zloz(m1, "H1")
    a, szczyt = _adx(s.h, s.l, s.c, 14)[0], 40 + int(np.argmax(s.h[40:t]))
    assert a[t] < a[t - 3] and 30 < a[szczyt] > a[szczyt - 3]
    assert len(zdarzenia("cofniecie", m1, ocena="cofniecie")) == 0 and len(zdarzenia("cofniecie", m1)) == 1


def test_cofniecie_przepada():
    dobre = [(12, 70, 10, 68), (68, 69, 60, 66)]
    assert len(zdarzenia("cofniecie", _holy(1, [SPOKOJ, SPOKOJ, *dobre])[0])) == 1
    # The break comes in the fourth candle.
    assert len(zdarzenia("cofniecie", _holy(1, [SPOKOJ, SPOKOJ, SPOKOJ, *dobre])[0])) == 0
    # A close below the low of the pullback comes before the break.
    assert len(zdarzenia("cofniecie", _holy(1, [(12, 13, -4, -1), (-1, 70, -1, 68)])[0])) == 0
    # The same close after the break cancels an order that has not been filled.
    m1, t, _ = _holy(1, [(12, 70, 10, 68), (68, 69, -4, -1), (-1, 0, -2, -1)])
    assert list(zdarzenia("cofniecie", m1).niewazne) == [zloz(m1, "H1").znane[t + 2]]
    # A stop that is too close is skipped and counted.
    z = zdarzenia("cofniecie", _holy(1, dobre)[0], min_sl=100)
    assert len(z) == 0 and z.pominiete == {"za bliski SL": 1}


@pytest.mark.parametrize("ocena", ["cofniecie", "szczyt"])
def test_cofniecie_zgodne_z_definicja(losowe, ocena):
    m, s = losowe, zloz(losowe, "H1")
    ema, (a, dp, dm), at = _ema(s.c, 20), _adx(s.h, s.l, s.c, 14), atr(s.h, s.l, s.c, 14)
    ozn, ozn_zamkniecie = {}, {}
    minuta = czas.minuta_doby(m.t)
    for k in (1, -1):
        zly, dobry, mz, md = (s.l, s.h, m.l, m.h) if k > 0 else (s.h, s.l, m.h, m.l)
        for t in range(30, len(s)):
            seria = (k * (zly[t - 3 : t] - ema[t - 3 : t]) > 0).all() and k * (zly[t] - ema[t]) <= 0
            if not seria:
                continue
            od = t
            while k * (zly[od - 1] - ema[od - 1]) > 0:
                od -= 1
            szczyt = k * max(k * dobry[od : t + 1])
            g = t if ocena == "cofniecie" else od + int(np.argmax(k * dobry[od : t + 1]))
            if not (a[g] > 12 and a[g] > a[g - 3] and k * (dp[g] - dm[g]) > 0):
                continue
            for q in range(t, min(t + 4, len(s))):
                if k * (s.c[q] - zly[t]) < 0:
                    break
                if k * (s.c[q] - ema[q]) > 0:
                    sl = k * min(k * zly[t : q + 1]) - k * 0.1 * at[t]
                    ozn_zamkniecie[int(s.znane[q]), k] = (sl, szczyt, s.c[q])
                    break
            poziom = dobry[t] + k * 0.1 * at[t]
            skraj = zly[t]
            i0, i1 = np.searchsorted(m.t, [s.znane[t], czas.dodaj_minuty_rynku(s.znane[t : t + 1], 180)[0]])
            for i in range(i0, i1):
                q = np.searchsorted(s.znane, m.t[i], side="right")
                if (k * (s.c[t + 1 : q] - zly[t]) < 0).any():
                    break
                skraj = k * min(k * skraj, k * mz[i])
                if k * (md[i] - poziom) > 0 and not 1005 <= minuta[i] < 1080:
                    ozn[int(m.t[i]) + 60, k] = (skraj - k * 0.1 * at[t], szczyt, poziom)
                    break
    for w, p in ((ozn, {}), (ozn_zamkniecie, {"wejscie": "zamkniecie"})):
        z = zdarzenia("cofniecie", losowe, adx=12, seria=3, min_sl=1, ocena=ocena, **p)
        assert len(w) > 10 and chwile(z) == set(w)
        for e in range(len(z)):
            sl, szczyt, cena = w[int(z.znane[e]), int(z.kier[e])]
            assert z.sl[e] == pytest.approx(sl, abs=1e-8)
            daleko = z.kier[e] * (szczyt - cena) >= z.kier[e] * (cena - sl)
            assert (z.tp_typ[e], z.tp1[e]) == ((CENA, pytest.approx(szczyt)) if daleko else (R, 2.0))


def test_kroczacy_sl_cofniecia(losowe):
    s, k = zloz(losowe, "H1"), REJESTR["cofniecie"]
    assert len(k.wyjscia(s, k.ustawienia()).znane) == 0
    w = k.wyjscia(s, k.ustawienia({"kroczacy": 10}))
    assert w.sl_long[50] == s.l[41:51].min() and w.sl_short[50] == s.h[41:51].max()


# --- strategie ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def lata():
    return bladzenie(z_ny("2020-01-05 17:00"), 1300, 7, krok=0.0002)


@pytest.mark.parametrize("nr", ["7.9", "7.10", "7.11", "7.12"])
def test_strategia_i_kazdy_wariant_maja_zlecenia(lata, nr):
    (plik,) = STRATEGIE.glob(f"{nr}-*.json")
    b = rozwin(json.loads(plik.read_text(encoding="utf-8")))
    assert 3 <= len(b.warianty) - 1 <= 6
    rynek = Rynek(lata)
    for d in b.warianty:
        s = wczytaj(d)
        assert "{" not in opisz(s)
        assert len(zbuduj(s, rynek).zlecenia) >= 1, d
    if nr == "7.10":  # test_przyszlosc.py checks the others; phi on D needs a longer sample than it has
        s = wczytaj(b.warianty[0])
        sprawdz(budowniczy(s), lata, zbuduj(s, rynek), szybko=lambda t: zbuduj(s, rynek.do(t)), kroki=s.kroki)
