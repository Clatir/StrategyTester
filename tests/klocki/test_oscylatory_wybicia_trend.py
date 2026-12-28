import itertools

import numpy as np
import pytest
from pomoc import bladzenie, godzina, plasko, sciezka, ze_swiec
from test_harmoniczne import OD
from test_price_action import zdarzenia

from tester import czas
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.narzedzia import atr, rsi, sma, swingi
from tester.swiece import zloz


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 150, 11, krok=0.0002)


def test_rsi_zgodny_z_definicja_wildera():
    # Classic worked example: 14 changes, then smoothing. Values computed by hand from the definition.
    c = np.array(
        [
            44.34,
            44.09,
            44.15,
            43.61,
            44.33,
            44.83,
            45.10,
            45.42,
            45.84,
            46.08,
            45.89,
            46.03,
            45.61,
            46.28,
            46.28,
            46.00,
        ]
    )
    r = rsi(c, 14)
    assert (
        np.isnan(r[:14]).all()
        and r[14] == pytest.approx(70.46, abs=0.01)
        and r[15] == pytest.approx(66.25, abs=0.01)
    )
    assert (rsi(np.arange(30.0), 14)[14:] == 100).all() and (rsi(np.ones(30), 14)[14:] == 50).all()


def test_atr_i_sma():
    h, l, c = np.array([2.0, 3, 5, 5]), np.array([1.0, 2, 4, 3]), np.array([1.5, 2.5, 4.5, 3.5])
    # True ranges: 1, 1.5, 2.5, 2.
    assert np.allclose(atr(h, l, c, 2)[1:], [1.25, 1.875, 1.9375])
    assert np.allclose(sma(np.arange(5.0), 3)[2:], [1, 2, 3]) and np.isnan(sma(np.arange(2.0), 3)).all()


def test_powrot_rsi(losowe):
    s = zloz(losowe, "H1")
    r = rsi(s.c, 14)
    z = zdarzenia("rsi", losowe)
    oczekiwane = {(int(s.znane[i]), 1) for i in range(15, len(s)) if r[i - 1] < 30 <= r[i] <= 70}
    oczekiwane |= {(int(s.znane[i]), -1) for i in range(15, len(s)) if r[i - 1] > 70 >= r[i] >= 30}
    assert (
        len(oczekiwane) > 20
        and {(int(t), int(k)) for t, k in zip(z.znane, z.kier, strict=True)} == oczekiwane
    )
    for e in range(len(z)):
        i = int(np.searchsorted(s.znane, z.znane[e]))
        j = i - 1
        while j > 0 and (r[j - 1] < 30 if z.kier[e] > 0 else r[j - 1] > 70):
            j -= 1
        j = min(j, i - 13)  # the whole stay beyond the threshold, at least 14 candles
        x = s.l[j : i + 1].min() if z.kier[e] > 0 else s.h[j : i + 1].max()
        assert z.sl[e] == pytest.approx(x - z.kier[e] * 0.1 * atr(s.h, s.l, s.c, 14)[i])
    w = REJESTR["rsi"].wyjscia(s, REJESTR["rsi"].ustawienia())
    assert ((r >= 50) == w.long).all() and ((r <= 50) == w.short).all()


def test_skok_rsi_z_jednego_skraju_na_drugi_to_nie_powrot():
    # 30 closes rising by 2 pips each, then one 90 pips lower: RSI goes from 100 straight below 30.
    c = [1.1 + 0.0002 * i for i in range(31)]
    c += [c[-1] - 0.0090, c[-1] - 0.0091]
    m1 = ze_swiec(OD, [(a, max(a, b), min(a, b), b) for a, b in itertools.pairwise(c)])
    r = rsi(zloz(m1, "H1").c, 14)
    assert r[29] == 100 and r[30] < 30
    assert len(zdarzenia("rsi", m1)) == 0


def test_rowne_wartosci_sa_rowne():
    """Repeating a close must not change RSI, and a constant price must equal its own average."""
    g = np.random.default_rng(1)
    for _ in range(50):
        c = 1.1 + np.round(np.cumsum(g.normal(0, 0.001, 60)), 5)
        r = rsi(np.r_[c, c[-1]], 14)
        assert r[-1] == r[-2]
        stale = np.round(np.full(80, c[-1]), 5)
        assert (sma(stale, 50)[49:] == stale[49:]).all()


@pytest.mark.parametrize("kier", [1, -1])
def test_dywergencja(kier):
    # A steep fall to 1.0900, a bounce, then a slower fall to a lower low.
    # Both lows come just before a close, so that price and RSI turn in the same candle.
    pkt = [(0, 1.11), (20, 1.1105), (29.9, 1.09), (40, 1.0960), (69.9, 1.0890), (80, 1.0930)]
    m1 = sciezka(OD, pkt if kier > 0 else [(g, 2.2 - c) for g, c in pkt])
    z, s = zdarzenia("dywergencja", m1), zloz(m1, "H1")
    r = rsi(s.c, 14)
    assert list(z.kier) == [kier]
    i, j = np.searchsorted(s.t, z.pkt_t[0])
    x = s.l if kier > 0 else s.h
    assert kier * (x[j] - x[i]) < 0 < kier * (r[j] - r[i])
    assert z.znane[0] == s.znane[j + 2]


def test_dywergencja_wymaga_swingu_rsi_w_tej_samej_swiecy(losowe):
    s = zloz(losowe, "H1")
    r = rsi(s.c, 14)
    z = zdarzenia("dywergencja", losowe)
    cena = {tuple(x) for x in swingi(s.h, s.l, 5)}
    osc = {tuple(x) for x in swingi(r, r, 5)}
    assert len(z) > 5
    for e in range(len(z)):
        for t in z.pkt_t[e]:
            i = int(np.searchsorted(s.t, t))
            assert (i, -z.kier[e]) in cena & osc


def test_dywergencja_miedzy_sasiednimi_wspolnymi_swingami(losowe):
    s = zloz(losowe, "H1")
    r = rsi(s.c, 14)
    cena, osc = swingi(s.h, s.l, 5), {tuple(x) for x in swingi(r, r, 5)}
    oczekiwane = set()
    for typ, x in ((1, s.h), (-1, s.l)):
        wspolne = [int(i) for i, t in cena if t == typ and (i, t) in osc]
        for j, i in itertools.pairwise(wspolne):
            skrajny = (typ * x[j:i]).max() <= typ * x[i]
            if i - j <= 60 and typ * (x[i] - x[j]) > 0 > typ * (r[i] - r[j]) and skrajny:
                oczekiwane.add((int(s.t[j]), int(s.t[i]), -typ))
    z = zdarzenia("dywergencja", losowe)
    assert {(int(a), int(b), int(k)) for (a, b), k in zip(z.pkt_t, z.kier, strict=True)} == oczekiwane
    # A price swing without a swing of RSI in between does not separate the pair.
    assert any(any(t == -k and a < s.t[i] < b for i, t in cena) for a, b, k in oczekiwane)


def test_donchian(losowe):
    s, m = zloz(losowe, "H1"), losowe
    z = zdarzenia("donchian", losowe)
    oczekiwane = set()
    for q in range(20, len(s)):
        g, d = s.h[q - 19 : q + 1].max(), s.l[q - 19 : q + 1].min()
        pg, pd = s.h[q - 20 : q].max(), s.l[q - 20 : q].min()
        a, b = np.searchsorted(m.t, [s.znane[q], s.znane[q + 1] if q + 1 < len(s) else 2**62])
        for k, zbite in ((1, m.h[a:b] > g), (-1, m.l[a:b] < d)):
            nowe = s.h[q] <= pg if k > 0 else s.l[q] >= pd
            if nowe and zbite.any():
                oczekiwane.add((int(m.t[a + np.argmax(zbite)]) + 60, k))
    assert (
        len(oczekiwane) > 30
        and {(int(t), int(k)) for t, k in zip(z.znane, z.kier, strict=True)} == oczekiwane
    )
    # Stop: 2 x ATR(20) of the last candle closed before the break.
    q = np.searchsorted(s.znane, z.znane - 60, side="right") - 1
    assert np.array_equal(z.sl, 2 * atr(s.h, s.l, s.c, 20)[q])
    w = REJESTR["donchian"].wyjscia(s, {})
    assert w.sl_long[50] == s.l[41:51].min() and w.sl_short[50] == s.h[41:51].max()


def test_zakres_asia():
    # Range 20:00-00:00 NY: 1.0990-1.1010. Break up at 03:00, then down at 09:00, then up again.
    od = z_ny("2024-03-05 17:00")
    pkt = [
        (-24, 1.1),
        (0, 1.1),
        (1, 1.105),
        (3, 1.1),
        (4, 1.1010),
        (6, 1.0990),
        (7, 1.1),
        (10, 1.1010),
        (11, 1.1020),
        (16, 1.0990),
        (17, 1.0980),
        (20, 1.103),
        (23, 1.1),
    ]
    m1 = sciezka(od - 86400, [(g + 24, c) for g, c in pkt])
    z = zdarzenia("zakres", m1)
    z = z.wybierz(z.znane > od)
    assert list(z.kier) == [1, -1] and np.allclose(z.strefa_od, [1.1010, 1.0990])
    assert [czas.tekst_ny(t)[-5:-3] for t in z.znane] == ["03", "09"]
    # High of 1.105 at 18:00 is before the range and does not count.
    s = zloz(m1, "H1")
    q = np.searchsorted(s.znane, z.znane - 60, side="right") - 1
    assert (z.sl_typ == 1).all() and np.array_equal(z.sl, 2 * atr(s.h, s.l, s.c, 20)[q])


def test_zakres_z_dziura_w_danych_nie_powstaje():
    from dataclasses import replace

    od = z_ny("2024-03-05 17:00")
    m1 = sciezka(od - 86400, [(0, 1.1), (24, 1.1), (28, 1.101), (29, 1.099), (32, 1.1), (40, 1.11)])
    minuta = czas.minuta_doby(m1.t)
    zostaje = ~((minuta >= 20 * 60 + 60) & (minuta < 23 * 60 + 30) & (m1.t > od))
    dziurawe = replace(m1, **{k: getattr(m1, k)[zostaje] for k in ("t", "o", "h", "l", "c", "zakaz")})
    assert (zdarzenia("zakres", m1).znane > od).any() and not (zdarzenia("zakres", dziurawe).znane > od).any()


def test_trend_i_przeciecie(losowe):
    p = {"szybka": 5, "wolna": 20}
    s = zloz(losowe, "H1")
    a, b = sma(s.c, 5), sma(s.c, 20)
    z = zdarzenia("trend", losowe, **p)
    for i in range(0, len(s), 13):
        t = s.znane[i]
        aktywne = {int(k) for k in z.kier[(z.znane <= t) & (z.niewazne > t)]}
        oczekiwane = (
            {1} if a[i] > b[i] and s.c[i] > a[i] else {-1} if a[i] < b[i] and s.c[i] < a[i] else set()
        )
        assert aktywne == oczekiwane
    x = zdarzenia("przeciecie", losowe, **p)
    ozn = {
        (int(s.znane[i]), int(np.sign(a[i] - b[i])))
        for i in range(20, len(s))
        if (a[i] > b[i]) != (a[i - 1] > b[i - 1])
    }
    assert len(ozn) > 10 and {(int(t), int(k)) for t, k in zip(x.znane, x.kier, strict=True)} == ozn
    assert (x.niewazne[:-1] == x.znane[1:]).all() and (np.diff(x.kier) != 0).all()


def test_plaskie_ceny_nie_daja_sygnalow():
    from pomoc import m1_z_cen, z_makro, z_sasiadami, zdarzenia

    ceny = plasko(1.1, 60 * 90)
    m1 = z_sasiadami(m1_z_cen(godzina(OD, 0), ceny), lambda para, _: m1_z_cen(godzina(OD, 0), ceny, para))
    m1 = z_makro(m1)
    # A day of the calendar and yields are what they are whatever the price does.
    assert {k.id for k in REJESTR.values() if len(zdarzenia(k, zloz(m1, "H1"), m1, k.ustawienia()))} - {
        k.id for k in REJESTR.values() if k.makro
    } == {"dzien"}
