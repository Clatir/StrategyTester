import numpy as np
import pytest
from pomoc import bladzenie, sciezka, ze_swiec
from test_harmoniczne import OD

from tester.klocki import REJESTR
from tester.klocki.narzedzia import atr, swingi
from tester.swiece import zloz

P = 0.0001


def zdarzenia(klocek, m1, interwal="H1", **p):
    k = REJESTR[klocek]
    return k.zdarzenia(zloz(m1, interwal), m1, k.ustawienia(p))


def lustro(punkty):
    return [(g, 2.2 - c) for g, c in punkty]


# Two bounces from 1.1000, then price comes back for the third time and finally breaks the level.
POZIOM = [
    (0, 1.106),
    (6, 1.1),
    (14, 1.107),
    (22, 1.1001),
    (30, 1.107),
    (38, 1.1002),
    (44, 1.106),
    (54, 1.0960),
    (60, 1.0965),
]


@pytest.mark.parametrize("kier", [1, -1])
def test_poziom_powstaje_po_drugim_odbiciu_i_ginie_po_zamknieciu_za_nim(kier):
    m1 = sciezka(OD, POZIOM if kier > 0 else lustro(POZIOM))
    s = zloz(m1, "H1")
    z = zdarzenia("poziom", m1)
    z = z.wybierz(z.kier == kier)
    # Second bounce in candle 22 (or 21), known two candles later.
    assert len(z) == 2 and z.znane[0] in (s.znane[23], s.znane[24])
    srodek = (z.strefa_od + z.strefa_do) / 2
    oczekiwany = 1.10005 if kier > 0 else 2.2 - 1.10005
    assert srodek[0] == pytest.approx(oczekiwany, abs=1e-5)
    i = np.searchsorted(s.znane, z.znane[0])
    assert z.strefa_do[0] - z.strefa_od[0] == pytest.approx(0.5 * atr(s.h, s.l, s.c, 14)[i])
    dalej = z.strefa_od[0] if kier > 0 else z.strefa_do[0]
    za = np.flatnonzero((kier * (s.c - dalej) < 0) & (s.znane > z.znane[0]))
    assert z.niewazne[0] == s.znane[za[0]]


def test_przebicie_konczy_stary_poziom_ale_nie_nowy():
    # A bounce, a close far below it, then two clean bounces from the same price as the first.
    nowe = [(30, 1.107), (38, 1.1), (46, 1.107), (54, 1.1001), (60, 1.106)]
    m1 = sciezka(OD, [(0, 1.106), (6, 1.1), (14, 1.107), (22, 1.0950), *nowe])
    z = zdarzenia("poziom", m1)
    wsparcia = z.wybierz((z.kier == 1) & (z.strefa_do > 1.0990))
    assert len(wsparcia) == 1
    srodek = (wsparcia.strefa_od + wsparcia.strefa_do) / 2
    assert srodek[0] == pytest.approx(1.10005, abs=1e-5)  # without the oldest bounce
    s = zloz(m1, "H1")
    assert wsparcia.pkt_t[0, 0] in s.t[[37, 38]]


def test_srodkowe_odbicie_nie_zaslania_starszego():
    """Four lows: 0, 2 pips above, 4 pips below with a close beyond the zone of the second, then 0 again."""

    def wsparcia(srodkowe):
        t = (18, 23, 13, 18)

        def odbicie(dno, c):
            return [(18, 20, 8, 10), (10, 12, dno, c), (c, 20, min(c, 8), 18)]

        x = [t] * 20 + odbicie(0, 9) + [t] * 4 + (odbicie(2, 9) if srodkowe else [t] * 3) + [t] * 4
        x += odbicie(-4, -2) + [t] * 4 + odbicie(0, 9) + [t] * 4
        m1 = ze_swiec(OD, [tuple(1.1 + v * 1e-4 for v in y) for y in x])
        s, z = zloz(m1, "H1"), zdarzenia("poziom", m1)
        ostatnie = int(np.flatnonzero(np.isclose(s.l, 1.1))[-1])
        return int(((z.znane == s.znane[ostatnie + 2]) & (z.kier == 1)).sum())

    assert wsparcia(False) == 1 and wsparcia(True) == 1


def test_poziom_nietestowany_przez_250_swiec_przestaje_dzialac():
    m1 = sciezka(
        OD,
        [
            (0, 1.106),
            (6, 1.1),
            (14, 1.107),
            (22, 1.1001),
            (30, 1.107),
            *((30 + 10 * i, 1.108 + 0.001 * (i % 2)) for i in range(1, 30)),
        ],
    )
    z = zdarzenia("poziom", m1)
    s = zloz(m1, "H1")
    z = z.wybierz((z.kier == 1) & (z.strefa_do < 1.105))
    odbicie = int(np.searchsorted(s.t, z.pkt_t[0, 1]))
    assert len(z) == 1 and z.niewazne[0] == s.znane[odbicie + 250]


def test_dwa_dolki_bez_odejscia_to_nie_dwa_odbicia():
    # Between the lows price rises only 2 pips, far less than ATR.
    m1 = sciezka(OD, [(0, 1.106), (10, 1.1), (13, 1.1002), (16, 1.1), (24, 1.107)])
    z = zdarzenia("poziom", m1)
    assert not (z.kier == 1).any()


def test_trzecie_odbicie_wymagane_na_zyczenie():
    m1 = sciezka(OD, POZIOM)
    z = zdarzenia("poziom", m1, odbicia=3)
    assert (z.kier == 1).sum() == 1


def swiece(*x, przed=30):
    """Quiet candles first, so that ATR exists; prices in pips from 1.1."""
    tlo = [(0, 5, -5, 1 if i % 2 else -1) for i in range(przed)]
    return ze_swiec(OD, [tuple(1.1 + v * P for v in y) for y in (*tlo, *x, (0, 5, -5, 1))]), przed


@pytest.mark.parametrize(
    ("swieca", "kier"),
    [
        ((10, 12, -12, 11), 1),  # lower wick 22 of 24
        ((-10, 12, -12, -11), -1),
        ((4, 6, -6, 2), 1),  # exactly two thirds: 8 of 12
        ((4, 6, -6, 1.8), 0),
        ((0, 10, -10, 1), 0),
    ],
)
def test_pin_bar(swieca, kier):
    m1, i = swiece(swieca)
    z = zdarzenia("pin_bar", m1)
    s = zloz(m1, "H1")
    z = z.wybierz(z.znane == s.znane[i])
    assert list(z.kier) == ([kier] if kier else [])
    if kier:
        knot = 1.1 + (swieca[2] if kier > 0 else swieca[1]) * P
        a = atr(s.h, s.l, s.c, 14)[i]
        assert z.sl[0] == pytest.approx(knot - kier * 0.1 * a)


@pytest.mark.parametrize(
    ("a", "b", "kier"),
    [
        ((3, 4, -4, -3), (-3, 6, -4, 4), 1),
        ((-3, 4, -4, 3), (3, 4, -6, -4), -1),
        ((3, 4, -4, -3), (-2.8, 6, -4, 4), 1),  # opens 0.2 pip above the previous close: still engulfing
        ((3, 4, -4, -3), (-2.8, 6, -4, 3.1), 1),  # so is a body a bit smaller than the previous one
        ((3, 4, -4, -3), (-3, 6, -4, 3), 1),
        ((3, 4, -4, -3), (-1, 6, -4, 4), 0),
        ((0.1, 4, -4, 0), (0.2, 6, -4, 4), 0),  # opens beyond the whole previous body
        ((3, 4, -4, -3), (-3, 6, -4, 2.9), 0),
        ((-3, 4, -4, 3), (3, 8, 2, 7), 0),  # same direction
    ],
)
def test_objecie(a, b, kier):
    m1, i = swiece(a, b)
    z = zdarzenia("objecie", m1)
    z = z.wybierz(z.znane == zloz(m1, "H1").znane[i + 1])
    assert list(z.kier) == ([kier] if kier else [])


def test_cel_swiecy_to_najblizszy_przeciwny_poziom_albo_2r():
    m1 = bladzenie(OD, 200, 3, krok=0.0002)
    z = zdarzenia("pin_bar", m1)
    s = zloz(m1, "H1")
    poz = zdarzenia("poziom", m1)
    i = np.searchsorted(s.znane, z.znane)
    z_celem = z.tp_typ == 0
    assert 20 < z_celem.sum() < len(z) - 20 and (z.tp1[~z_celem] == 2).all()
    for e in np.flatnonzero(z_celem)[::7]:
        k, t, c = z.kier[e], z.znane[e], s.c[i[e]]
        aktywne = (poz.znane <= t) & (poz.niewazne > t) & (poz.kier == -k)
        brzegi = (poz.strefa_od if k > 0 else poz.strefa_do)[aktywne]
        przed = brzegi[k * (brzegi - c) > 0]
        assert z.tp1[e] == (przed.min() if k > 0 else przed.max())


def test_swingi_z_piatki_i_plaskie_szczyty():
    h = np.array([1, 2, 5, 3, 2, 2, 4, 4, 1, 1, 0.5, 3, 3.0])
    l = -np.ones(13)
    # Of two equal tops in 6 and 7 only the later one counts.
    assert [tuple(x) for x in swingi(h, l, 5)] == [(2, 1), (7, 1)]
    assert [tuple(x) for x in swingi(-l, -h, 5)] == [(2, -1), (7, -1)]
    assert len(swingi(h[:9], l[:9], 5)) == 1 and len(swingi(h[:4], l[:4], 5)) == 0
