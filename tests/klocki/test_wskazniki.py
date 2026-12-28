"""Popular indicators: formulas on small examples counted by hand, then every rule on made-up candles."""

import itertools
import json
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen, plasko, ze_swiec
from test_harmoniczne import OD
from test_price_action import zdarzenia

from tester.badanie import rozwin
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki import wskazniki as w
from tester.klocki.narzedzia import atr, rsi, sma
from tester.silnik.stale import CENA, DYSTANS, NIGDY
from tester.strategia import Rynek, opisz, wczytaj, zbuduj
from tester.swiece import zloz
from tester.syntetyczne import swiece

NAN = np.nan
SYGNALY = (
    "macd", "supertrend", "keltner", "ichimoku", "stochastic", "cci", "sar", "rsi2", "ibs", "serie",
)  # fmt: skip
KONTEKSTY = ("supertrend_kierunek", "chmura", "heikin", "kama")
# Calm candles: close 1.1000, true range always 20 pips, so every ATR is 20 pips.
SPOKOJ = [(1.1, 1.101, 1.099, 1.1)] * 20


def rowne(a, b):
    assert np.allclose(a, b, rtol=0, atol=1e-6, equal_nan=True), a


def rynek(lista, kier=1):
    """Hourly candles after a calm start; for -1 prices are mirrored around 1.1000."""
    sw = [*SPOKOJ, *lista]
    if kier < 0:
        sw = [(2.2 - o, 2.2 - l, 2.2 - h, 2.2 - c) for o, h, l, c in sw]
    m1 = ze_swiec(OD, sw)
    return m1, zloz(m1, "H1")


def lustro(x, kier):
    return x if kier > 0 else 2.2 - x


def lustro_k(x, kier):
    return x if kier > 0 else 100 - x


def wyjscia(klocek, s, **p):
    k = REJESTR[klocek]
    return k.wyjscia(s, k.ustawienia(p))


def pary(z):
    return [(int(t), int(k)) for t, k in zip(z.znane, z.kier, strict=True)]


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 150, 11, krok=0.0002)


@pytest.fixture(scope="module")
def h1(losowe):
    return zloz(losowe, "H1")


# --- formulas


def test_ema():
    # Seed: mean of 1, 2, 3. Then half of the way to the new value every time.
    rowne(w.ema(np.array([1.0, 2, 3, 5, 4]), 3), [NAN, NAN, 2, 3.5, 3.75])
    assert np.isnan(w.ema(np.array([1.0, 2]), 3)).all()


def test_macd_wzor():
    macd, linia = w.linie_macd(np.array([1.0, 2, 4, 3, 5, 8, 6]), 2, 3, 2)
    rowne(macd, [NAN, NAN, 0.833333, 0.388889, 0.518519, 0.867284, 0.302984])
    rowne(linia, [NAN, NAN, NAN, 0.611111, 0.549383, 0.761317, 0.455761])


def test_supertrend_wzor():
    """ATR given by hand (1), multiplier 2: bands stand 2 from the middle and never move back."""
    h = np.array([11.0, 12, 15, 15, 14, 12, 11])
    l = h - 2
    c = np.array([10.0, 11, 14.5, 14, 13, 10.4, 10])
    kier, dol, gora = w.linie_supertrend(h, l, c, np.ones(7), 2.0)
    # Middle: 10, 11, 14, 14, 13, 11, 10.
    rowne(dol, [8, 9, 12, 12, 12, 12, 8])  # 12 stays until a close below it, then starts again
    rowne(gora, [12, 12, 12, 16, 15, 13, 12])
    assert list(kier) == [0, 0, 1, 1, 1, -1, -1]


def test_supertrend_porownuje_zamkniecie_z_linia_tej_samej_swiecy():
    # Candle 1 turns the direction up. Candle 2 is so wide that its own lower band (12.5) is above its
    # close, though the close is still above the band of the candle before (11.5).
    h, l, c = np.array([10.5, 12.5, 16]), np.array([9.5, 11.5, 10]), np.array([10, 12.6, 12])
    kier, dol, _ = w.linie_supertrend(h, l, c, np.ones(3), 0.5)
    rowne(dol, [9.5, 11.5, 12.5])
    assert list(kier) == [0, 1, -1]


def test_ichimoku_wzor():
    h = np.array([10.0, 11, 12, 13, 12, 11, 14, 15])
    t, k, a, b = w.linie_ichimoku(h, h - 2, 2, 3, 4, 3)
    rowne(t, [NAN, 9.5, 10.5, 11.5, 11.5, 10.5, 11.5, 13.5])
    rowne(k, [NAN, NAN, 10, 11, 11.5, 11, 11.5, 12])
    # The cloud of a candle was drawn 3 candles earlier.
    rowne(a, [NAN, NAN, NAN, NAN, NAN, 10.25, 11.25, 11.5])
    rowne(b, [NAN, NAN, NAN, NAN, NAN, NAN, 10.5, 11])


def test_stochastic_wzor():
    h, l = np.array([10.0, 11, 12, 11, 10, 12]), np.array([8.0, 9, 10, 9, 8, 9])
    c = np.array([9, 10, 11, 9.5, 8.5, 11.5])
    k, d = w.linie_stochastic(h, l, c, 3, 2, 2)  # raw %K: 75, 16.67, 12.5, 87.5
    rowne(k, [NAN, NAN, NAN, 45.833333, 14.583333, 50])
    rowne(d, [NAN, NAN, NAN, NAN, 30.208333, 32.291667])
    k, d = w.linie_stochastic(np.ones(9), np.ones(9), np.ones(9), 3, 2, 2)
    assert (k[3:] == 50).all() and (d[4:] == 50).all()


def test_cci_wzor():
    x = np.array([1.0, 2, 3, 6, 2])
    rowne(w.cci(x, x, x, 4), [NAN, NAN, NAN, 133.333333, -60.606061])
    assert (w.cci(np.ones(6), np.ones(6), np.ones(6), 4)[3:] == 0).all()


SAR_H = np.array([10, 11, 12, 13, 12.5, 10])
SAR_L = np.array([9, 9.5, 10.5, 11.5, 9.2, 9])


def test_sar_wzor():
    kier, nast = w.linia_sar(SAR_H, SAR_L, 0.02, 0.2)
    assert list(kier) == [0, 1, 1, 1, -1, -1]
    # The value for the next candle. Candle 1: 9.04 is above the low of candle 0, so 9 stays.
    # Candle 4 falls below 9.3528: the point jumps to the highest high, 13.
    rowne(nast, [NAN, 9, 9.12, 9.3528, 13, 12.84])


def test_sar_przyspiesza_najwyzej_do_limitu():
    h = 10.0 + np.arange(30)
    kier, nast = w.linia_sar(h, h - 0.5, 0.02, 0.2)
    assert (kier[1:] == 1).all()
    # After the tenth new high the step stays at 0.2 of the distance.
    for i in range(12, 30):
        assert nast[i] == pytest.approx(nast[i - 1] + 0.2 * (h[i] - nast[i - 1]), abs=1e-8)


def test_sar_dotkniecie_to_jeszcze_nie_przebicie():
    l = SAR_L.copy()
    l[4] = 9.3528
    assert w.linia_sar(SAR_H, l, 0.02, 0.2)[0][4] == 1
    l[4] = 9.3527
    assert w.linia_sar(SAR_H, l, 0.02, 0.2)[0][4] == -1


def test_heikin_ashi_wzor():
    o, h, l, c = np.array([[10.0, 12, 9, 11], [11, 13, 10, 12], [12, 12, 8, 9]]).T
    ho, hc = w.swiece_ha(o, h, l, c)
    rowne(ho, [10.5, 10.5, 11])
    rowne(hc, [10.5, 11.5, 10.25])


def test_kama_wzor():
    # Candle 2: the way is straight, so the fast constant (2/3)^2. Candle 3: efficiency 1/3.
    rowne(w.srednia_kaufmana(np.array([1.0, 2, 4, 3]), 2), [NAN, NAN, 2.888889, 2.896705])
    assert (w.srednia_kaufmana(np.ones(20), 5)[5:] == 1).all()


def test_ibs_wzor():
    rowne(
        w.pozycja_zamkniecia(np.array([2.0, 2, 2, 1]), np.array([1.0, 1, 1, 1]), np.array([1, 1.2, 2, 1])),
        [0, 20, 100, NAN],
    )


# --- rules on candles built by hand


@pytest.mark.parametrize("kier", [1, -1])
def test_supertrend_zmienia_kierunek_na_zamknieciu(kier):
    p = {"okres": 10, "razy": 2}
    # Up through 1.1040 (first direction), a calm candle, then a close below the line at 1.10128.
    gora, dalej = (1.1, 1.106, 1.1, 1.106), (1.106, 1.107, 1.105, 1.106)
    m1, s = rynek([gora, dalej, (1.106, 1.106, 1.1, 1.1005), (1.1005, 1.1015, 1.0995, 1.1005)], kier)
    kon = zdarzenia("supertrend_kierunek", m1, **p)
    assert pary(kon) == [(s.znane[20], kier), (s.znane[22], -kier)] and list(kon.niewazne) == [
        s.znane[22], NIGDY,
    ]  # fmt: skip
    z = zdarzenia("supertrend", m1, **p)
    # The first direction is not a change of direction. Only the later one is a signal.
    assert pary(z) == [(s.znane[22], -kier)]
    assert z.sl_typ[0] == CENA and z.sl[0] == pytest.approx(lustro(1.108448, kier)) and np.isnan(z.tp1[0])
    y = wyjscia("supertrend", s, **p)
    zly, dobry = (y.long, y.short) if kier > 0 else (y.short, y.long)
    assert list(zly[19:]) == [False, False, False, True, True]
    assert list(dobry[19:]) == [False, True, True, False, False]
    sl_przed, sl_po = (y.sl_long, y.sl_short) if kier > 0 else (y.sl_short, y.sl_long)
    rowne(sl_przed[19:], [NAN, lustro(1.0982, kier), lustro(1.10128, kier), NAN, NAN])
    rowne(sl_po[19:], [NAN, NAN, NAN, lustro(1.108448, kier), lustro(1.1058032, kier)])
    # A wick through the line with a close back above it changes nothing.
    m1, _ = rynek([gora, dalej, (1.106, 1.106, 1.1, 1.102)], kier)
    assert len(zdarzenia("supertrend", m1, **p)) == 0


def test_za_bliski_sl_jest_pominiety_i_policzony():
    p = {"okres": 10, "razy": 2}
    m1, _ = rynek([(1.1, 1.106, 1.1, 1.106), (1.106, 1.107, 1.105, 1.106), (1.106, 1.106, 1.1, 1.1005)])
    # SL 79.48 pips from the close.
    assert len(zdarzenia("supertrend", m1, **p, min_sl=79)) == 1
    z = zdarzenia("supertrend", m1, **p, min_sl=80)
    assert len(z) == 0 and z.pominiete == {"za bliski SL": 1}


@pytest.mark.parametrize("kier", [1, -1])
def test_sar_sygnal_i_kroczacy_sl(kier):
    sw = [
        ((h + l) / 2, h, l, (h + l) / 2) for h, l in zip(1.1 + SAR_H / 1000, 1.1 + SAR_L / 1000, strict=True)
    ]
    if kier < 0:
        sw = [(2.2 - o, 2.2 - l, 2.2 - h, 2.2 - c) for o, h, l, c in sw]
    m1 = ze_swiec(OD, sw)
    s = zloz(m1, "H1")
    z = zdarzenia("sar", m1)
    assert pary(z) == [(s.znane[4], -kier)]
    assert z.sl_typ[0] == CENA and z.sl[0] == pytest.approx(lustro(1.113, kier)) and np.isnan(z.tp1[0])
    y = wyjscia("sar", s)
    przed, po = (y.sl_long, y.sl_short) if kier > 0 else (y.sl_short, y.sl_long)
    rowne(przed, [NAN, *(lustro(1.1 + x / 1000, kier) for x in (9, 9.12, 9.3528)), NAN, NAN])
    rowne(po, [NAN] * 4 + [lustro(1.113, kier), lustro(1.11284, kier)])
    assert list(y.long if kier > 0 else y.short) == [False] * 4 + [True] * 2


KELTNER = {"srednia": 5, "atr": 10, "razy": 1.0}


@pytest.mark.parametrize("kier", [1, -1])
def test_keltner(kier):
    # EMA(5) 1.1020, ATR(10) 0.0024: the upper line is at 1.1044. Then 1.1023 + 0.0028.
    wybicie, powrot = (1.1, 1.106, 1.1, 1.106), (1.106, 1.106, 1.1, 1.103)
    m1, s = rynek([wybicie, powrot, (1.103, 1.103, 1.1, 1.1)], kier)
    z = zdarzenia("keltner", m1, **KELTNER, tryb="wybicie")
    assert pary(z) == [(s.znane[20], kier)] and z.niewazne[0] == s.znane[21]
    assert z.sl_typ[0] == DYSTANS and z.sl[0] == pytest.approx(2 * (0.002 * 13 + 0.006) / 14)
    y = wyjscia("keltner", s, **KELTNER, tryb="wybicie")
    assert list((y.long if kier > 0 else y.short)[20:]) == [False, False, True]
    z = zdarzenia("keltner", m1, **KELTNER, tryb="powrot")
    assert pary(z) == [(s.znane[21], -kier)] and z.niewazne[0] == NIGDY
    y = wyjscia("keltner", s, **KELTNER, tryb="powrot")
    assert list((y.short if kier > 0 else y.long)[20:]) == [False, False, True]
    # From above the channel straight to below it: not a return, but a new breakout.
    m1, s = rynek([wybicie, (1.106, 1.106, 1.09, 1.09)], kier)
    assert len(zdarzenia("keltner", m1, **KELTNER, tryb="powrot")) == 0
    assert pary(zdarzenia("keltner", m1, **KELTNER, tryb="wybicie"))[1] == (s.znane[21], -kier)
    # Closes that stay outside do not repeat the signal.
    m1, _ = rynek([wybicie, (1.106, 1.113, 1.106, 1.113)], kier)
    assert len(zdarzenia("keltner", m1, **KELTNER, tryb="wybicie")) == 1


ICHI = {"tenkan": 3, "kijun": 6, "senkou": 12, "przesuniecie": 6}


@pytest.mark.parametrize("kier", [1, -1])
def test_ichimoku(kier):
    # A dip puts Tenkan below Kijun, the rise puts it back above. The cloud still comes from the calm
    # part, so both of its edges are at 1.1000.
    dol = (1.1, 1.1, 1.096, 1.097)
    gora = (1.097, 1.105, 1.097, 1.105)
    m1, s = rynek([dol, gora, (1.105, 1.109, 1.104, 1.109), (1.109, 1.112, 1.108, 1.111)], kier)
    t, k, a, b = w.linie_ichimoku(s.h, s.l, *ICHI.values())
    # Candle 23: Tenkan (1.112 + 1.097) / 2, Kijun (1.112 + 1.096) / 2. Candle 20: 1.0985 and 1.0985.
    rowne([t[23], k[23], a[23], b[23]], [lustro(x, kier) for x in (1.1045, 1.104, 1.1, 1.1)])
    z = zdarzenia("ichimoku", m1, **ICHI)
    assert pary(z) == [], "Tenkan only met Kijun before: there was no side to cross from"
    # With a second candle after the dip Tenkan forgets the calm highs first.
    nizej = (1.097, 1.098, 1.095, 1.096)
    m1, s = rynek([dol, nizej, nizej, (1.096, 1.106, 1.096, 1.106)], kier)
    z = zdarzenia("ichimoku", m1, **ICHI)
    t, k, a, b = w.linie_ichimoku(s.h, s.l, *ICHI.values())
    rowne([t[22], k[22]], [lustro(1.0975, kier), lustro(1.098, kier)])
    rowne([t[23], k[23]], [lustro(1.1005, kier), lustro(1.1005, kier)])
    assert len(z) == 0  # equal again: the side has not changed yet
    m1, s = rynek([dol, nizej, nizej, (1.096, 1.106, 1.096, 1.106), (1.106, 1.112, 1.105, 1.112),
                   (1.112, 1.113, 1.111, 1.112)], kier)  # fmt: skip
    z = zdarzenia("ichimoku", m1, **ICHI)
    # Candle 25: Tenkan (1.113 + 1.096) / 2 = 1.1045, Kijun (1.113 + 1.095) / 2 = 1.1040.
    t, k, a, b = w.linie_ichimoku(s.h, s.l, *ICHI.values())
    i = int(np.searchsorted(s.znane, z.znane[0]))
    assert pary(z) == [(s.znane[i], kier)] and kier * (t[i] - k[i]) > 0 >= kier * (t[i - 1] - k[i - 1])
    chmura = min(a[i], b[i]) if kier > 0 else max(a[i], b[i])
    assert z.sl_typ[0] == CENA and z.sl[0] == pytest.approx(chmura - kier * 0.1 * atr(s.h, s.l, s.c, 14)[i])
    assert kier * (s.c[i] - max(a[i] * kier, b[i] * kier) * kier) > 0
    y = wyjscia("ichimoku", s, **ICHI)
    assert (y.long == (t < k)).all() and (y.short == (t > k)).all()


def test_chmura_pochodzi_sprzed_26_swiec(h1):
    """Changing the last 26 candles must not move the cloud of the last one."""
    *_, a, b = w.linie_ichimoku(h1.h, h1.l, 9, 26, 52, 26)
    h, l = h1.h.copy(), h1.l.copy()
    h[-26:] += 1
    l[-26:] -= 1
    *_, a2, b2 = w.linie_ichimoku(h, l, 9, 26, 52, 26)
    assert np.array_equal(a, a2, equal_nan=True) and np.array_equal(b, b2, equal_nan=True)
    n = len(h1) - 1
    h, l = h1.h[: n - 25], h1.l[: n - 25]  # up to candle n - 26
    assert b[n] == pytest.approx((h[-52:].max() + l[-52:].min()) / 2)
    srodek = ((h[-9:].max() + l[-9:].min()) / 2 + (h[-26:].max() + l[-26:].min()) / 2) / 2
    assert a[n] == pytest.approx(srodek)


@pytest.mark.parametrize("kier", [1, -1])
def test_stochastic(kier):
    p = {"okres": 5, "wygladzenie": 1, "linia_d": 3, "prog": 20}
    spadek = [(1.1, 1.1, 1.096, 1.0965), (1.0965, 1.097, 1.0935, 1.094), (1.094, 1.0941, 1.091, 1.0915)]
    odbicie = (1.0915, 1.0935, 1.0912, 1.0932)
    m1, s = rynek([*spadek, odbicie], kier)
    k, d = w.linie_stochastic(s.h, s.l, s.c, 5, 1, 3)
    rowne(k[20:], [lustro_k(x, kier) for x in (10, 6.666667, 5, 22)])
    rowne(d[22:], [lustro_k(x, kier) for x in (7.222222, 11.222222)])
    z = zdarzenia("stochastic", m1, **p)
    assert pary(z) == [(s.znane[23], kier)]
    a = atr(s.h, s.l, s.c, 14)[23]
    assert z.sl_typ[0] == CENA and z.sl[0] == pytest.approx(lustro(1.091, kier) - kier * 0.1 * a)
    assert z.pkt_t[0, 0] == s.t[22]
    y = wyjscia("stochastic", s, **p)
    assert not (y.long if kier > 0 else y.short)[20:].any()
    # The same crossing above the threshold is not a signal.
    assert len(zdarzenia("stochastic", m1, **{**p, "prog": 10})) == 0


@pytest.mark.parametrize("kier", [1, -1])
def test_serie(kier):
    c = [1.1, 1.099, 1.098, 1.097, 1.096, 1.0965, 1.0975]
    sw = [(a, max(a, b) + 0.0005, min(a, b) - 0.0005, b) for a, b in itertools.pairwise(c)]
    m1, s = rynek(sw, kier)
    z = zdarzenia("serie", m1, ile=3, tryb="przeciw")
    assert pary(z) == [(s.znane[22], kier)]  # the fourth fall does not repeat the signal
    assert z.sl_typ[0] == DYSTANS and z.sl[0] == pytest.approx(2 * atr(s.h, s.l, s.c, 14)[22])
    # SMA(5) is 1.0973 at the close of 1.0965 and 1.0970 at the close of 1.0975.
    assert z.niewazne[0] == s.znane[25]
    assert pary(zdarzenia("serie", m1, ile=3, tryb="za")) == [(s.znane[22], -kier)]
    # An equal close breaks the series.
    m1, _ = rynek([sw[0], sw[1], (1.098, 1.0985, 1.0975, 1.098), sw[2]], kier)
    assert len(zdarzenia("serie", m1, ile=3, tryb="przeciw")) == 0


@pytest.mark.parametrize("kier", [1, -1])
def test_ibs(kier):
    m1, s = rynek([(1.1, 1.101, 1.099, 1.0994), (1.0994, 1.101, 1.099, 1.10061), (1.1, 1.101, 1.099, 1.1007)], kier)  # fmt: skip
    z = zdarzenia("ibs", m1, prog=20)
    # Exactly 20% of the range counts. 80.5% and 85% are the mirror signal and the exit.
    assert pary(z) == [(s.znane[20], kier), (s.znane[21], -kier), (s.znane[22], -kier)]
    assert z.niewazne[0] == s.znane[21] and z.niewazne[1] == NIGDY
    assert z.sl_typ[0] == DYSTANS and z.sl[0] == pytest.approx(0.004)
    y = wyjscia("ibs", s, prog=20)
    assert list((y.long if kier > 0 else y.short)[19:]) == [False, False, True, True]


@pytest.mark.parametrize("kier", [1, -1])
def test_heikin_kolor_z_przeliczonych_swiec_ale_cena_prawdziwa(kier):
    c = [1.1, 1.103, 1.106, 1.109, 1.1085, 1.1]
    sw = [(a, max(a, b), min(a, b), b) for a, b in itertools.pairwise(c)]
    m1, s = rynek(sw, kier)
    z = zdarzenia("heikin", m1, ile=3)
    # The fourth candle falls a little, but its Heikin-Ashi colour is still up.
    assert pary(z) == [(s.znane[22], kier)] and z.niewazne[0] == s.znane[24]
    assert z.pkt_c[0, 0] == s.c[22] and np.isinf(z.strefa_od[0]) and np.isinf(z.strefa_do[0])
    assert pary(zdarzenia("heikin", m1, ile=4)) == [(s.znane[23], kier)]


@pytest.mark.parametrize("kier", [1, -1])
def test_kama_kierunek(kier):
    c = [1.1, 1.103, 1.106, 1.106, 1.1, 1.094]
    sw = [(a, max(a, b), min(a, b), b) for a, b in itertools.pairwise(c)]
    m1, s = rynek([*SPOKOJ, *sw], kier)
    # Candle 43 closes back at 1.1000: no way at all in ten candles, so the average hardly moves.
    rowne(
        np.diff(w.srednia_kaufmana(s.c, 10)[39:44]),
        [kier * x for x in (0.001333, 0.002074, 0.001152, -0.000019)],
    )
    z = zdarzenia("kama", m1, filtr=0)
    assert pary(z) == [(s.znane[40], kier), (s.znane[43], -kier)] and list(z.niewazne) == [s.znane[43], NIGDY]
    # Such a small change is less than 0.1 of the usual one. The next candle really turns the average.
    assert pary(zdarzenia("kama", m1, filtr=0.1)) == [(s.znane[40], kier), (s.znane[44], -kier)]


# --- the same rules written the slow way, on random candles


def przeciecia_wolno(a, b):
    """+1/-1 where the first line gets to the other side of the second one; a tie keeps the side."""
    strona, wynik = 0, {}
    for i in range(len(a)):
        teraz = 0 if np.isnan(a[i]) or np.isnan(b[i]) or a[i] == b[i] else 1 if a[i] > b[i] else -1
        if teraz and strona and teraz != strona:
            wynik[i] = teraz
        strona = teraz or strona
    return wynik


def pierwsza_po(s, i, warunek):
    return next((int(s.znane[j]) for j in range(i + 1, len(s)) if warunek(j)), NIGDY)


def porownaj(z, s, oczekiwane, niewazne=None, sl=None, ile=20):
    """`oczekiwane`: {candle: direction}."""
    assert len(oczekiwane) >= ile
    assert pary(z) == [(int(s.znane[i]), k) for i, k in sorted(oczekiwane.items())]
    for e, (i, k) in enumerate(sorted(oczekiwane.items())):
        if niewazne:
            assert z.niewazne[e] == niewazne(i, k), (i, k)
        if sl:
            assert z.sl[e] == pytest.approx(sl(i, k), abs=1e-9)


@pytest.fixture(scope="module")
def atr14(h1):
    return atr(h1.h, h1.l, h1.c, 14)


@pytest.mark.parametrize("zero", ["dowolnie", "przed"])
def test_macd_na_losowych(losowe, h1, atr14, zero):
    s, c = h1, h1.c

    def ema(x, n):
        y = np.full(len(x), NAN)
        od = int(np.argmax(~np.isnan(x))) + n - 1
        y[od] = np.mean(x[od - n + 1 : od + 1])
        for i in range(od + 1, len(x)):
            y[i] = y[i - 1] + 2 / (n + 1) * (x[i] - y[i - 1])
        return y

    macd = ema(c, 12) - ema(c, 26)
    linia = ema(macd, 9)
    x = przeciecia_wolno(macd, linia)
    ocz = {i: k for i, k in x.items() if zero == "dowolnie" or k * macd[i] < 0}
    z = zdarzenia("macd", losowe, zero=zero)
    # The opposite crossing ends a signal, also when it is on the wrong side of zero itself.
    porownaj(z, s, ocz, lambda i, k: pierwsza_po(s, i, lambda j: j in x), lambda i, k: 2 * atr14[i])
    y = wyjscia("macd", s, zero=zero)
    assert np.array_equal(y.long, macd < linia) and np.array_equal(y.short, macd > linia)


@pytest.mark.parametrize("chikou", ["nie", "tak"])
def test_ichimoku_na_losowych(losowe, h1, atr14, chikou):
    s = h1

    def srodek(i, n):
        return (s.h[i - n + 1 : i + 1].max() + s.l[i - n + 1 : i + 1].min()) / 2 if i >= n - 1 else NAN

    t, k = ([srodek(i, n) for i in range(len(s))] for n in (9, 26))
    ocz, chmury = {}, {}
    for i, kier in przeciecia_wolno(np.round(t, 9), np.round(k, 9)).items():
        if i < 77:
            continue
        j = i - 26
        brzegi = ((t[j] + k[j]) / 2, srodek(j, 52))
        if min(kier * (s.c[i] - x) for x in brzegi) <= 0:
            continue
        if chikou == "tak" and kier * (s.c[i] - (s.h[j] if kier > 0 else s.l[j])) <= 0:
            continue
        ocz[i] = kier
        chmury[i] = min(brzegi) if kier > 0 else max(brzegi)
    z = zdarzenia("ichimoku", losowe, chikou=chikou, min_sl=0)
    porownaj(z, s, ocz, None, lambda i, kier: chmury[i] - kier * 0.1 * atr14[i], ile=10)
    z = zdarzenia("chmura", losowe)
    for i in range(77, len(s), 7):
        b = ((t[i - 26] + k[i - 26]) / 2, srodek(i - 26, 52))
        stan = {1} if s.c[i] > max(b) else {-1} if s.c[i] < min(b) else set()
        assert {int(q) for q in z.kier[(z.znane <= s.znane[i]) & (z.niewazne > s.znane[i])]} == stan
    assert not (z.znane < s.znane[77]).any()


def test_stochastic_na_losowych(losowe, h1, atr14):
    s = h1
    surowe = np.full(len(s), NAN)
    for i in range(13, len(s)):
        g, d = s.h[i - 13 : i + 1].max(), s.l[i - 13 : i + 1].min()
        surowe[i] = 100 * (s.c[i] - d) / (g - d)
    k = np.array([np.mean(surowe[max(0, i - 2) : i + 1]) for i in range(len(s))])
    k[:15] = NAN
    d = np.array([np.mean(k[max(0, i - 2) : i + 1]) for i in range(len(s))])
    ocz = {i: q for i, q in przeciecia_wolno(k, d).items() if (d[i] < 20 if q > 0 else d[i] > 80) and i >= 17}

    def skrajny(i, q):
        return s.l[i - 13 : i + 1].min() if q > 0 else s.h[i - 13 : i + 1].max()

    z = zdarzenia("stochastic", losowe, min_sl=0)
    porownaj(
        z, s, ocz,
        lambda i, q: pierwsza_po(s, i, lambda j: q * (s.c[j] - skrajny(i, q)) < -1e-9),
        lambda i, q: skrajny(i, q) - q * 0.1 * atr14[i],
    )  # fmt: skip
    y = wyjscia("stochastic", s)
    assert np.array_equal(y.long, np.round(k, 9) >= 80) and np.array_equal(y.short, np.round(k, 9) <= 20)


@pytest.mark.parametrize("tryb", ["powrot", "wybicie"])
def test_cci_na_losowych(losowe, h1, atr14, tryb):
    s = h1
    tp = (s.h + s.l + s.c) / 3
    x = np.full(len(s), NAN)
    for i in range(19, len(s)):
        o = tp[i - 19 : i + 1]
        x[i] = (tp[i] - o.mean()) / (0.015 * np.abs(o - o.mean()).mean())
    ocz = {}
    for i in range(20, len(s)):
        for k in (1, -1):
            a, b = k * x[i - 1], k * x[i]
            if (a <= 100 < b) if tryb == "wybicie" else (a < -100 <= b <= 100):
                ocz[i] = k

    def koniec(i, k):
        return pierwsza_po(s, i, lambda j: k * x[j] <= 100 if tryb == "wybicie" else k * x[j] < -100)

    z = zdarzenia("cci", losowe, tryb=tryb)
    porownaj(z, s, ocz, koniec, lambda i, k: 2 * atr14[i])
    y, znak = wyjscia("cci", s, tryb=tryb), 1 if tryb == "powrot" else -1
    assert np.array_equal(y.long, znak * x >= 0) and np.array_equal(y.short, znak * x <= 0)


def test_rsi2_na_losowych(losowe, h1, atr14):
    s = h1
    r, sr = rsi(s.c, 2), sma(s.c, 5)
    ocz = {i: 1 for i in range(14, len(s)) if r[i] < 10 <= r[i - 1]}
    ocz |= {i: -1 for i in range(14, len(s)) if r[i] > 90 >= r[i - 1]}
    z = zdarzenia("rsi2", losowe)
    porownaj(z, s, ocz, lambda i, k: pierwsza_po(s, i, lambda j: k * (s.c[j] - sr[j]) > 1e-9),
             lambda i, k: 2 * atr14[i])  # fmt: skip
    y = wyjscia("rsi2", s)
    assert np.array_equal(y.long, s.c > sr + 1e-9) and np.array_equal(y.short, s.c < sr - 1e-9)


def test_supertrend_i_sar_na_losowych_wychodza_najpozniej_przy_zmianie(losowe, h1):
    """The trailing SL is on the losing side of every close until the direction changes."""
    s = h1
    for klocek in ("supertrend", "sar"):
        y, z = wyjscia(klocek, s), zdarzenia(klocek, losowe, min_sl=0)
        assert len(z) > 15 and (np.diff(z.kier) != 0).all() and (z.niewazne[:-1] == z.znane[1:]).all()
        assert not (y.long & y.short).any()
        for sl, stan, k in ((y.sl_long, y.long, 1), (y.sl_short, y.short, -1)):
            jest = ~np.isnan(sl)
            assert not (jest & stan).any() and (jest | stan)[40:].all()
            assert (k * (s.c - sl)[jest] > -1e-9).all()
            razem = jest[1:] & jest[:-1]
            assert (k * np.diff(sl)[razem] >= -1e-9).all()  # it never moves away from price
        i = np.searchsorted(s.znane, z.znane)
        assert np.array_equal(z.sl, np.where(z.kier > 0, y.sl_long[i], y.sl_short[i]))


# --- common to all


@pytest.mark.parametrize("klocek", SYGNALY)
def test_kazdy_sygnal_ma_sl_po_stronie_straty(losowe, h1, klocek):
    k = REJESTR[klocek]
    tryby = next((p for p in k.parametry if p.klucz == "tryb"), None)
    for tryb in [x[0] for x in tryby.opcje] if tryby else [None]:
        z = k.zdarzenia(h1, losowe, k.ustawienia({"tryb": tryb} if tryb else {}))
        i = np.searchsorted(h1.znane, z.znane)
        odl = np.where(z.sl_typ == DYSTANS, z.sl, z.kier * (h1.c[i] - z.sl))
        assert len(z) and (odl > 0).all() and np.isfinite(z.sl).all()
        if any(p.klucz == "min_sl" for p in k.parametry):
            assert (z.sl_typ == CENA).all() and (odl >= 0.001 - 1e-9).all()
        # The zone is the real candle of the signal, never a Heikin-Ashi one.
        assert np.array_equal(z.strefa_od, h1.l[i]) and np.array_equal(z.strefa_do, h1.h[i])


@pytest.mark.parametrize("klocek", [*SYGNALY, *KONTEKSTY])
def test_malo_swiec_i_plaska_cena(klocek):
    k = REJESTR[klocek]
    m1 = bladzenie(OD, 4, 3, krok=0.0002)
    s = zloz(m1, "H1")
    for n in (0, 1, 2, 3, 15):
        z = k.zdarzenia(s.pierwsze(n), m1, k.ustawienia())
        assert n > 2 or len(z) == 0
        if k.wyjscia:
            assert len(k.wyjscia(s.pierwsze(n), k.ustawienia()).znane) == n
    m1 = m1_z_cen(OD, plasko(1.1, 60 * 90))
    s = zloz(m1, "H1")
    for tryb in ({}, {"tryb": "powrot"}, {"tryb": "za"}):
        if not tryb or any(o[0] == tryb["tryb"] for p in k.parametry if p.klucz == "tryb" for o in p.opcje):
            assert len(k.zdarzenia(s, m1, k.ustawienia(tryb))) == 0


@pytest.mark.parametrize("klocek", KONTEKSTY)
def test_kontekst_nie_wskazuje_ceny_i_nie_dziala_w_obie_strony(losowe, h1, klocek):
    z = zdarzenia(klocek, losowe)
    assert len(z) > 10 and np.isinf(z.strefa_od).all() and np.isinf(z.strefa_do).all()
    assert (z.niewazne > z.znane).all() and (z.znane[1:] >= z.niewazne[:-1]).all()


def test_sprzeczne_ustawienia():
    for klocek, p in (
        ("macd", {"szybka": 26, "wolna": 26}), ("ichimoku", {"tenkan": 26, "kijun": 26}), ("chmura", {"kijun": 60}),
        ("sar", {"krok": 0.1, "maks": 0.05}),
    ):  # fmt: skip
        with pytest.raises(ValueError):
            REJESTR[klocek].ustawienia(p)


def test_opisy_i_podpowiedzi():
    for klocek in (*SYGNALY, *KONTEKSTY):
        k = REJESTR[klocek]
        opisy = set()
        for zmiana in ({}, *({x.klucz: o[0]} for x in k.parametry for o in x.opcje if o[0] != x.domyslna)):
            p = k.ustawienia(zmiana)
            opisy.add(k.opis(p))
            assert "{" not in k.opis(p) + k.opis_sl.format(**p) + k.opis_tp.format(**p)
        assert len(opisy) == 1 + sum(len(x.opcje) - 1 for x in k.parametry if x.opcje), klocek
        assert all(x.podpowiedz.endswith(".") for x in k.parametry), klocek
        assert bool(k.opis_sl and k.opis_tp and k.wyjscia) == ("sygnal" in k.role)


# --- ready strategies

PLIKI = sorted((Path(__file__).parents[2] / "strategie").glob("8.*.json"))


@pytest.fixture(scope="module")
def sztuczne():
    return Rynek(swiece(1, False, z_ny("2014-01-05 17:00"), z_ny("2017-01-08 17:00"), "EURUSD"))


def test_jest_osiem_gotowych_strategii():
    assert [p.name[:3] for p in PLIKI] == [f"8.{i}" for i in range(1, 9)]


@pytest.mark.parametrize("plik", PLIKI, ids=lambda p: p.stem)
def test_strategie_maja_zlecenia_w_kazdym_wariancie(sztuczne, plik):
    d = json.loads(plik.read_text(encoding="utf-8"))
    assert opisz(wczytaj(d)) and d["uzasadnienie"] and 1 <= len(d["warianty"]) <= 6
    b = rozwin(d)
    assert len(b.warianty) == len(d["warianty"]) + 1
    for wariant, opis in zip(b.warianty, b.opisy, strict=True):
        p = zbuduj(wczytaj(wariant), sztuczne)
        assert len(p.zlecenia) >= 10, (opis, p.lejek)
