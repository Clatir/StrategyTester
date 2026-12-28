"""Liquidity blocks: hand-made candles, then a slow plain reference on a random walk."""

from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie, godzina, m1_z_cen
from test_harmoniczne import OD
from test_price_action import zdarzenia

from tester import czas
from tester.klocki import REJESTR, plynnosc
from tester.klocki.narzedzia import BUFOR, EPS, NIGDY, atr
from tester.swiece import zloz

P = 1e-4
# Hours count from 17:00 New York, where every FX day starts: 10 is 3:00, 23.75 is 16:45.
ZWYKLY = [(10, 1.1), (16, 1.11), (24, 1.105)]


def minuty_rynku(ile):
    """Consecutive minutes of open market from `OD`, as offsets from it. Weekends are skipped."""
    tydzien, reszta = np.divmod(czas.minuty_rynku(np.array([OD]))[0] + np.arange(ile), 5 * 1440)
    lokalny = tydzien * czas.TYDZIEN + reszta * 60 - czas.PRZESUNIECIE_DOBY - 3 * czas.DOBA
    return (czas.z_lokalnego(lokalny) - OD) // 60


def dni(ile, kier=1, **inne):
    """Days between 1.1000 and 1.1100, except the given ones ("d15": points of day 15)."""
    pkt = [(0, 1.105)]
    for d in range(ile):
        pkt += [(24 * d + g, c) for g, c in inne.get(f"d{d}", ZWYKLY)]
    g, c = np.array(pkt).T
    x = np.interp(np.arange(ile * 1440 + 1), g * 60, c if kier > 0 else 2.2 - c)
    o, z = x[:-1], x[1:]
    ceny = np.column_stack([o, np.maximum(o, z), np.minimum(o, z), z])
    return m1_z_cen(OD, ceny, minuty=minuty_rynku(ile * 1440))


def w_dniu(z, d):
    return z.wybierz((z.znane > godzina(OD, 24 * d)) & (z.znane <= godzina(OD, 24 * d + 24)))


def a14(s, znane):
    """ATR of the last candle closed by then."""
    i = np.searchsorted(s.znane, znane, side="right") - 1
    return atr(s.h, s.l, s.c, 14)[i]


# Down through yesterday's low at 10:15, 10 pips deeper, back above it in the third M15 candle.
WYMIATA = [(10, 1.101), (10.5, 1.099), (11.2, 1.101), (16, 1.106), (24, 1.105)]


@pytest.mark.parametrize("kier", [1, -1])
def test_wymiatanie_poprzedniego_dnia(kier):
    m1 = dni(18, kier, d16=WYMIATA)
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)
    assert list(z.kier) == [kier] and list(z.znane) == [godzina(OD, 24 * 16 + 11)]
    e, l = (1.099, 1.1) if kier > 0 else (1.101, 1.1)
    assert z.sl[0] == pytest.approx(e - kier * 0.1 * a14(zloz(m1, "M15"), z.znane[0]))
    assert (z.tp_typ[0], z.tp1[0]) == (2, 2.0) and np.isnan(z.limit[0])
    assert sorted((e, l)) == pytest.approx([z.strefa_od[0], z.strefa_do[0]])
    # The level comes from yesterday, the extreme from half past ten.
    assert z.pkt_t[0, 0] in (godzina(OD, 24 * 15 + 10), godzina(OD, 24 * 15 + 10) - 60)
    assert z.pkt_t[0, 1] in (godzina(OD, 24 * 16 + 10.5), godzina(OD, 24 * 16 + 10.5) - 60)
    # Active for 24 hours of open market, because no candle closes beyond the extreme.
    assert z.niewazne[0] == godzina(OD, 24 * 17 + 11)
    krocej = w_dniu(zdarzenia("wymiatanie", m1, "M15", aktywne=4), 16)
    assert krocej.niewazne[0] == godzina(OD, 24 * 16 + 15)


def test_wymiatanie_ginie_po_zamknieciu_za_ekstremum():
    m1 = dni(18, d16=[*WYMIATA[:3], (14, 1.101), (14.5, 1.0985), (24, 1.105)])
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)
    assert len(z) == 1 and z.niewazne[0] == godzina(OD, 24 * 16 + 14.5)


def test_powrot_najpozniej_w_czwartej_swiecy():
    m1 = dni(18, d16=[(10, 1.101), (10.5, 1.099), (12.1, 1.101), (16, 1.106), (24, 1.105)])
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)) == 0
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15", swiec=5), 16)
    assert list(z.znane) == [godzina(OD, 24 * 16 + 11.5)]


def test_dotkniecie_o_jeden_pips_to_szum_i_nie_zuzywa_poziomu():
    szum = [(10, 1.101), (10.5, 1.0999), (11, 1.101), (12, 1.101), (12.5, 1.099), (13.2, 1.101)]
    m1 = dni(18, d16=[*szum, (16, 1.106), (24, 1.105)])
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)
    assert list(z.znane) == [godzina(OD, 24 * 16 + 13)]
    # With a lower threshold the first one counts, and then the level is used up.
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15", min_gl=0.5, min_sl=0), 16)
    assert list(z.znane) == [godzina(OD, 24 * 16 + 10.75)]


def test_zbyt_glebokie_przebicie_to_wybicie():
    m1 = dni(18, d16=[(10, 1.101), (10.5, 1.094), (11, 1.101), (16, 1.106), (24, 1.105)])
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)) == 0
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15", maks_gl=1), 16)) == 1


def test_za_bliski_sl_jest_pominiety_i_policzony():
    m1 = dni(18, d16=WYMIATA)
    z = zdarzenia("wymiatanie", m1, "M15", min_sl=20)
    assert len(w_dniu(z, 16)) == 0 and z.pominiete["za bliski SL"] == 1


def test_szpilka_z_rozszerzonego_spreadu_nie_istnieje():
    szpilka = [(0.3, 1.105), (0.5, 1.098), (0.7, 1.105)]  # 17:30 New York
    # It does not make a level: the low of the day stays at 1.1000.
    m1 = dni(18, d15=[*szpilka, *ZWYKLY], d16=WYMIATA)
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15"), 15)) == 0
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)
    assert z.strefa_do == pytest.approx([1.1])
    # It does not sweep one either, so the real sweep later that day still counts.
    m1 = dni(18, d16=[*szpilka, *WYMIATA])
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)
    assert list(z.znane) == [godzina(OD, 24 * 16 + 11)] and z.strefa_od == pytest.approx([1.099])


def test_otwarcie_za_poziomem_go_kasuje():
    # At 18:00, the first minute that counts, price is already below yesterday's low.
    m1 = dni(18, d16=[(0.2, 1.105), (0.5, 1.099), (1.1, 1.099), (1.4, 1.102), (16, 1.106), (24, 1.105)])
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15"), 16)) == 0


def test_poziom_daje_jeden_sygnal():
    drugi = [(12, 1.101), (12.5, 1.0985), (13.2, 1.101), (16, 1.106), (24, 1.105)]
    z = zdarzenia("wymiatanie", dni(18, d16=[*WYMIATA[:3], *drugi]), "M15")
    assert list(w_dniu(z, 16).znane) == [godzina(OD, 24 * 16 + 11)]


def test_swieca_ktora_wymiotla_obie_strony():
    def dzien(szczyt):
        return [(10, 1.105), (10.1, szczyt), (10.2, 1.099), (10.25, 1.105), (24, 1.105)]

    z = zdarzenia("wymiatanie", dni(18, d16=dzien(1.106)), "M15")
    assert list(w_dniu(z, 16).znane) == [godzina(OD, 24 * 16 + 10.25)]
    z = zdarzenia("wymiatanie", dni(18, d16=dzien(1.1105)), "M15")
    assert len(w_dniu(z, 16)) == 0 and z.pominiete["obie strony naraz"] == 2


def test_wymiatanie_zakresu_azji():
    # The low from 19:00 is outside 20:00-00:00, so the level is 1.1020 from 22:00.
    azja = [(2, 1.098), (2.9, 1.104), (3, 1.104), (5, 1.102), (6.9, 1.104)]
    m1 = dni(18, d16=[*azja, (8, 1.104), (8.5, 1.101), (9.2, 1.103), (16, 1.106), (24, 1.105)])
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15", zrodlo="asia"), 16)
    assert list(z.znane) == [godzina(OD, 24 * 16 + 9)] and z.strefa_do == pytest.approx([1.102])


@pytest.mark.parametrize(("minut", "jest"), [(120, 1), (119, 0)])
def test_dziurawy_zakres_azji_nie_daje_poziomu(minut, jest):
    azja = [(2.9, 1.104), (3, 1.104), (5, 1.102), (6.9, 1.104)]
    m1 = dni(18, d16=[*azja, (8, 1.104), (8.5, 1.101), (9.2, 1.103), (16, 1.106), (24, 1.105)])
    # Keep that many minutes of 20:00-00:00, counted around the low.
    od = godzina(OD, 24 * 16 + 5) - 60 * 60
    zakres = (m1.t >= godzina(OD, 24 * 16 + 3)) & (m1.t < godzina(OD, 24 * 16 + 7))
    zostaje = ~zakres | ((m1.t >= od) & (m1.t < od + minut * 60))
    m1 = replace(m1, **{n: getattr(m1, n)[zostaje] for n in "tohlc"})
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15", zrodlo="asia"), 16)) == jest


def test_wymiatanie_poprzedniej_swiecy_i_swingu():
    crt = [(4, 1.105), (6, 1.102), (8, 1.105), (9, 1.105), (9.5, 1.101), (10.2, 1.103), (24, 1.105)]
    z = zdarzenia("wymiatanie", dni(18, d16=crt), "M15", zrodlo="swieca", poziom_z="H4")
    z = z.wybierz((z.kier == 1) & (z.znane > godzina(OD, 24 * 16 + 8)))
    assert z.znane[0] == godzina(OD, 24 * 16 + 10) and z.strefa_do[0] == pytest.approx(1.102)
    # The swing low of candle 6 is known at 9:00, when candle 8 closes. A sweep after that counts.
    swing = [(6.5, 1.102), (12, 1.106), (13, 1.106), (13.5, 1.101), (14.2, 1.103), (24, 1.105)]
    z = zdarzenia("wymiatanie", dni(18, d16=swing), "M15", zrodlo="swing", poziom_z="H1")
    z = w_dniu(z.wybierz(z.kier == 1), 16)
    assert list(z.znane) == [godzina(OD, 24 * 16 + 14)] and z.strefa_do[0] == pytest.approx(1.102)


# Raschke's "Turtle Soup": a 20-day low, at least four sessions old, broken today.
ZUPA = [(10, 1.099), (10.5, 1.096), (11.5, 1.099), (16, 1.106), (24, 1.105)]


@pytest.mark.parametrize("kier", [1, -1])
def test_turtle_soup(kier):
    dolek = [(10, 1.098), (16, 1.11), (24, 1.105)]
    ust = dict(zrodlo="n_dni", dni=20, powrot="cena")
    m1 = dni(28, kier, d22=dolek, d26=ZUPA)
    z = w_dniu(zdarzenia("wymiatanie", m1, "H1", **ust), 26)
    # 1.0985 is passed in the minute that starts at 11:20; it is known a minute later.
    assert list(z.kier) == [kier] and list(z.znane) == [godzina(OD, 24 * 26 + 11 + 21 / 60)]
    e = 1.096 if kier > 0 else 1.104
    assert z.sl[0] == pytest.approx(e - kier * 0.1 * a14(zloz(m1, "H1"), z.znane[0]))
    # The same low made three sessions ago is too fresh.
    m1 = dni(28, kier, d23=dolek, d26=ZUPA)
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "H1", **ust), 26)) == 0
    # The other version waits for a candle close above the level.
    m1 = dni(28, kier, d22=dolek, d26=ZUPA)
    z = w_dniu(zdarzenia("wymiatanie", m1, "H1", **{**ust, "powrot": "zamkniecie"}), 26)
    assert list(z.znane) == [godzina(OD, 24 * 26 + 12)]


def test_turtle_soup_plus_one():
    ust = dict(zrodlo="n_dni", dni=20, powrot="nastepny_dzien")
    dolek = [(10, 1.098), (16, 1.11), (24, 1.105)]
    jutro = [(5, 1.095), (8, 1.099), (24, 1.105)]
    m1 = dni(29, d22=dolek, d26=[(10, 1.099), (12, 1.096), (24, 1.097)], d27=jutro)
    z = zdarzenia("wymiatanie", m1, "H1", **ust)
    z = z.wybierz(z.znane > godzina(OD, 24 * 26))
    assert list(z.znane) == [godzina(OD, 24 * 27 + 7 + 38 / 60)] and z.strefa_od == pytest.approx([1.095])
    # A day that closes back above the level is an ordinary Turtle Soup.
    m1 = dni(29, d22=dolek, d26=[(10, 1.099), (12, 1.096), (24, 1.0985)], d27=jutro)
    z = zdarzenia("wymiatanie", m1, "H1", **ust)
    assert len(z.wybierz(z.znane > godzina(OD, 24 * 26))) == 0


def test_doba_bez_spokojnych_minut_nie_skraca_okna():
    """A holiday with trading only around 17:00 has no low of its own; the days before it still count."""
    x = np.array([1.30, 1.10, 1.25, np.nan, 1.28, 1.27, 1.26])
    assert plynnosc._skrajny_z_dni(x, 6, -1).tolist() == [-1, -1, -1, -1, -1, 1, 1]
    assert plynnosc._skrajny_z_dni(-x, 6, 1).tolist() == [-1, -1, -1, -1, -1, 1, 1]
    assert plynnosc._skrajny_z_dni(np.full(3, np.nan), 2, 1).tolist() == [-1, -1, -1]


def test_opis_podaje_takze_stale_reguly():
    s = REJESTR["struktura"]
    z_luka = s.opis(s.ustawienia({"wejscie": "luka"}))
    assert (
        "0.25 × ATR(14)" in z_luka
        and "2 świece po przełamaniu" in z_luka
        and "24 świece po przełamaniu" in z_luka
    )
    assert "luki" not in s.opis(s.ustawienia({}))
    b = REJESTR["blok"]
    assert "najwyżej 1 × ATR(14)" in b.opis(b.ustawienia({}))
    assert "do 5 świec" in b.opis(b.ustawienia({})) and "do 5 świec" not in b.opis(
        b.ustawienia({"wybor": "skrajna"})
    )


def test_filtr_80_20():
    # Yesterday opened near its high and closed near its low.
    spadek = dict(d14=[(10, 1.1), (16, 1.11), (24, 1.1095)], d15=[(1, 1.11), (12, 1.1), (24, 1.101)])
    z = zdarzenia("wymiatanie", dni(18, **spadek, d16=WYMIATA), "M15", wczoraj="80_20")
    assert list(w_dniu(z, 16).znane) == [godzina(OD, 24 * 16 + 11)]
    assert len(w_dniu(zdarzenia("wymiatanie", dni(18, d16=WYMIATA), "M15", wczoraj="80_20"), 16)) == 0
    with pytest.raises(ValueError, match="80–20"):
        REJESTR["wymiatanie"].ustawienia({"wczoraj": "80_20", "zrodlo": "asia"})


# --- candles given one by one, in pips from 1.1 ---


def swiece(*x, przed=30, kier=1, minuty=60):
    """Quiet candles first, so that ATR exists. Weekends are skipped. In every candle the low (for a
    short: the high) comes in the second minute."""
    tlo = [(0, 5, -5, 1 if i % 2 else -1) for i in range(przed)]
    ceny = []
    for o, h, l, c in (*tlo, *x):
        ceny += [(o, o, o, o), (o, o, l, l), (l, h, l, h), (h, h, c, c), *[(c, c, c, c)] * (minuty - 4)]
    ceny = [(o, h, l, c) if kier > 0 else (-o, -l, -h, -c) for o, h, l, c in ceny]
    return m1_z_cen(OD, 1.1 + P * np.array(ceny, float), minuty=minuty_rynku(len(ceny)))


def cena(pipsy, kier=1):
    return pytest.approx(1.1 + kier * pipsy * P)


# Gap between 5 (high of the first) and 20 (low of the third); the way back touches 20 two candles later.
LUKA = [(0, 5, -5, 2), (2, 30, 0, 28), (28, 40, 20, 35)]
POWROT = [(35, 38, 25, 30), (30, 32, 10, 25), (25, 30, 22, 28)]


@pytest.mark.parametrize("kier", [1, -1])
def test_luka_jest_znana_po_trzeciej_swiecy_i_dziala_przy_pierwszym_powrocie(kier):
    m1 = swiece(*LUKA, *POWROT, kier=kier)
    s = zloz(m1, "H1")
    z = zdarzenia("luka", m1)
    assert list(z.kier) == [kier] and list(z.znane) == [godzina(OD, 34 + 2 / 60)]
    assert z.limit[0] == cena(20, kier)
    assert [z.strefa_od[0], z.strefa_do[0]] == [cena(v, kier) for v in ((5, 20) if kier > 0 else (20, 5))]
    a = atr(s.h, s.l, s.c, 14)[32]
    assert z.sl[0] == pytest.approx(1.1 + kier * (-5 * P - 0.1 * a)) and z.tp1[0] == 2
    # The gap lives for 24 candles from the third one.
    assert z.niewazne[0] == godzina(OD, 33 + 24)
    z = zdarzenia("luka", m1, sl="strefa")
    assert z.sl[0] == pytest.approx(1.1 + kier * (5 * P - 0.1 * a))
    z = zdarzenia("luka", m1, wejscie="srodek")
    assert list(z.znane) == [godzina(OD, 34 + 2 / 60)] and z.limit[0] == cena(12.5, kier)
    # Candle 33 stays above the zone, candle 34 touches it and closes above.
    z = zdarzenia("luka", m1, wejscie="zamkniecie")
    assert list(z.znane) == [s.znane[34]] and np.isnan(z.limit[0])


def test_wejscie_na_zamknieciu_czeka_na_swiece_ktora_zamknie_sie_nad_luka():
    m1 = swiece(*LUKA, (35, 36, 15, 18), (18, 26, 12, 24))
    z = zdarzenia("luka", m1, wejscie="zamkniecie")
    assert list(z.znane) == [zloz(m1, "H1").znane[34]]


@pytest.mark.parametrize(
    ("luka", "p"),
    [
        ([(0, 5, -5, 2), (2, 30, 0, 28), (28, 40, 5, 35)], {}),  # the wicks meet: no gap
        ([(0, 5, -5, 2), (2, 30, 0, 28), (28, 40, 7, 35)], {}),  # 2 pips, less than a quarter of ATR
        ([(0, 5, -5, 2), (12, 26, 8, 19), (20, 40, 20, 35)], {}),  # the body of the second is too small
        ([(0, 5, -5, 2), (24, 30, 0, 8), (28, 40, 20, 35)], {}),  # the second candle falls
        (LUKA, {"korpus": 3}),
        (LUKA, {"wysokosc": 2}),
    ],
)
def test_co_nie_jest_luka(luka, p):
    assert not (zdarzenia("luka", swiece(*luka, *POWROT), **p).kier == 1).any()
    assert (zdarzenia("luka", swiece(*LUKA, *POWROT)).kier == 1).sum() == 1


def test_luka_nie_powstaje_przez_weekend_ani_z_godziny_spreadu():
    # Candle 24 is 17:00-18:00 New York.
    for przed, jest in ((21, True), (22, False), (23, False), (24, False), (25, True)):
        z = zdarzenia("luka", swiece(*LUKA, *POWROT, przed=przed))
        assert len(z) == jest, przed
    # D candles from Tuesday (the first is a Tuesday): candle 18 is a Friday, candle 19 a Monday.
    for przed, jest in ((16, True), (17, False), (18, False), (19, True)):
        z = zdarzenia("luka", swiece(*LUKA, *POWROT, przed=przed, minuty=1440), "D")
        assert len(z) == jest, przed


def test_luka_wygasa_i_ginie_po_zamknieciu_za_nia():
    stoi = [(35, 38, 25, 35)] * 23
    assert len(zdarzenia("luka", swiece(*LUKA, *stoi, *POWROT[1:]))) == 1
    assert len(zdarzenia("luka", swiece(*LUKA, *stoi, *POWROT))) == 0
    m1 = swiece(*LUKA, *POWROT, (28, 29, 3, 4), (4, 6, 0, 2))
    z = zdarzenia("luka", m1)
    assert z.niewazne[0] == zloz(m1, "H1").znane[36]


@pytest.mark.parametrize("kier", [1, -1])
def test_luka_odwrocona(kier):
    # Closed through in candle 33, then price comes back up to its lower edge: a short.
    m1 = swiece(*LUKA, (35, 36, -3, -2), (-2, 8, -4, 0), (0, 3, -8, -5), kier=kier)
    a = atr(*(getattr(zloz(m1, "H1"), x) for x in "hlc"), 14)[33]
    z = zdarzenia("luka", m1, rodzaj="odwrocona", sl="strefa")
    assert list(z.kier) == [-kier] and list(z.znane) == [godzina(OD, 34 + 3 / 60)]
    assert z.limit[0] == cena(5, kier) and z.sl[0] == pytest.approx(1.1 + kier * (20 * P + 0.1 * a))
    # Otherwise the stop goes beyond the candle that broke the gap and the one before it.
    z = zdarzenia("luka", m1, rodzaj="odwrocona")
    assert z.sl[0] == pytest.approx(1.1 + kier * (40 * P + 0.1 * a))


# Swing high at -6 in candle 33 (known when 35 closes), low at -45 in 36, break in 39.
SPADEK = [(0, 3, -12, -10), (-10, -8, -22, -20), (-20, -10, -24, -12), (-12, -6, -14, -8), (-8, -8, -20, -18)]
MSS = [*SPADEK, (-18, -16, -30, -28), (-28, -26, -45, -40), (-40, -30, -42, -32), (-32, -20, -34, -22), (-22, 0, -23, -2)]  # fmt: skip


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize("rodzaj", ["mss", "bos"])
def test_przelamanie_struktury_na_zamknieciu(kier, rodzaj):
    m1 = swiece(*MSS, (-2, 6, -4, 4), (4, 5, -20, -18), (-18, -15, -50, -48), kier=kier)
    s = zloz(m1, "H1")
    z = zdarzenia("struktura", m1, rodzaj=rodzaj)
    z = z.wybierz((z.kier == kier) & (z.znane > s.znane[33]))
    assert list(z.znane) == [s.znane[39]]
    assert z.sl[0] == pytest.approx(1.1 + kier * (-45 * P - 0.1 * atr(s.h, s.l, s.c, 14)[39]))
    assert list(z.pkt_t[0]) == [godzina(OD, 33) + 180, godzina(OD, 36) + 120, s.t[39]]
    assert list(z.pkt_c[0, :2]) == [cena(-6, kier), cena(-45, kier)]
    assert z.niewazne[0] == s.znane[42]  # close beyond the low
    assert len(zdarzenia("struktura", m1, rodzaj=rodzaj, korpus=3)) == 0


def test_pierwsze_zamkniecie_za_swingiem_decyduje():
    # A weak close beyond the swing uses it up; a strong candle after it is not a break any more.
    slabe = [*MSS[:9], (-22, -4, -23, -20), (-7, -3, -9, -5), (-5, 20, -6, 18)]
    m1 = swiece(*slabe)
    z = zdarzenia("struktura", m1)
    s = zloz(m1, "H1")
    assert not ((z.kier == 1) & (z.znane >= s.znane[39]) & (z.pkt_t[:, 0] == godzina(OD, 33) + 180)).any()


def test_swing_dla_mss_musi_byc_znany_przed_dolkiem():
    # The low comes in candle 35, whose close confirms the swing: too late for this swing to count.
    wczesny = [*SPADEK, (-18, -16, -45, -28), (-28, -26, -40, -38), *MSS[7:]]
    s = zloz(swiece(*wczesny), "H1")
    z = zdarzenia("struktura", swiece(*wczesny))
    assert not ((z.kier == 1) & (z.znane == s.znane[39])).any()
    z = zdarzenia("struktura", swiece(*wczesny), rodzaj="bos")
    assert ((z.kier == 1) & (z.znane == s.znane[39])).any()


def test_mss_pomija_swing_powstaly_po_dolku_a_bos_nie():
    # A smaller swing at -25 forms after the low: BOS breaks it first, MSS waits for -6.
    x = [*MSS[:7], (-40, -30, -42, -32), (-32, -25, -34, -27), (-27, -26, -38, -36), (-36, -30, -40, -35)]
    x += [(-35, -10, -36, -12), (-12, 12, -13, 10), (10, 12, 5, 8)]
    s = zloz(swiece(*x), "H1")
    for rodzaj, i, dolek in (("bos", 41, -40), ("mss", 42, -45)):
        z = zdarzenia("struktura", swiece(*x), rodzaj=rodzaj)
        z = z.wybierz((z.kier == 1) & (z.znane > s.znane[36]))
        assert list(z.znane) == [s.znane[i]] and z.pkt_c[0, 1] == cena(dolek), rodzaj


def test_mss_najpozniej_tyle_swiec_po_dolku():
    s = zloz(swiece(*MSS), "H1")
    for okno, jest in ((3, True), (2, False)):
        z = zdarzenia("struktura", swiece(*MSS), okno=okno)
        assert ((z.kier == 1) & (z.znane == s.znane[39])).any() == jest


@pytest.mark.parametrize("kier", [1, -1])
def test_powrot_do_luki_po_przelamaniu(kier):
    # The break candle leaves a gap from -20 to -8, known when candle 40 closes.
    m1 = swiece(*MSS, (-2, 6, -8, 4), (4, 6, -5, 2), (2, 4, -15, 0), kier=kier)
    s = zloz(m1, "H1")
    z = zdarzenia("struktura", m1, wejscie="luka")
    z = z.wybierz(z.kier == kier)
    assert list(z.znane) == [godzina(OD, 42 + 2 / 60)] and z.limit[0] == cena(-8, kier)
    assert z.sl[0] == pytest.approx(1.1 + kier * (-45 * P - 0.1 * atr(s.h, s.l, s.c, 14)[39]))
    z = zdarzenia("struktura", m1, wejscie="srodek")
    assert z.wybierz(z.kier == kier).limit[0] == cena(-14, kier)
    # Without a gap there is no order at all.
    bez = swiece(*MSS, (-2, 6, -21, 4), (4, 6, -5, 2), (2, 4, -15, 0), kier=kier)
    z = zdarzenia("struktura", bez, wejscie="luka")
    assert not (z.kier == kier).any() and z.pominiete["bez luki"] >= 1


def test_liczy_sie_ostatnia_znana_luka():
    # Candle 40 is strong too, so 41 brings a second gap, 0 to 5. Price touches 5 in candle 42.
    m1 = swiece(*MSS, (-2, 20, -8, 18), (18, 25, 5, 20), (20, 21, 3, 10), (10, 12, -30, -28))
    z = zdarzenia("struktura", m1, wejscie="luka")
    z = z.wybierz(z.kier == 1)
    assert list(z.znane) == [godzina(OD, 42 + 2 / 60)] and z.limit[0] == cena(5)


@pytest.mark.parametrize(("czekanie", "jest"), [(0, True), (1, False)])
def test_luka_najpozniej_dwie_swiece_po_przelamaniu(czekanie, jest):
    # The gap from 6 to 18 is known two candles after the break, or three when a quiet one comes first.
    spokoj = [(-2, 6, -21, 4)] * czekanie
    m1 = swiece(*MSS, *spokoj, (4, 30, -21, 28), (28, 32, 18, 30), (30, 31, 5, 20))
    z = zdarzenia("struktura", m1, wejscie="luka")
    assert list(z.limit[z.kier == 1]) == ([cena(18)] if jest else [])


@pytest.mark.parametrize(("spokojne", "jest"), [(22, True), (23, False)])
def test_powrot_do_luki_najpozniej_24_swiece_po_przelamaniu(spokojne, jest):
    m1 = swiece(*MSS, (-2, 6, -8, 4), *[(4, 6, -5, 4)] * spokojne, (4, 5, -15, 0))
    z = zdarzenia("struktura", m1, wejscie="luka")
    assert (z.kier == 1).any() == jest
    # As a context the break itself lasts 120 candles, unless price closes beyond the start of the move.
    z = zdarzenia("struktura", m1)
    z = z.wybierz(z.kier == 1)
    assert len(z) == 1 and z.niewazne[0] == czas.dodaj_minuty_rynku(z.znane, 120 * 60)[0]


# Break of the swing high at -6 in candle 39. The last falling candle at or before the low is 35.
BLOK = [*SPADEK, (-18, -17, -26, -25), (-25, -21, -34, -22), (-22, -12, -23, -14), (-14, -9, -15, -10), (-10, 12, -11, 10), (10, 12, 2, 5)]  # fmt: skip


@pytest.mark.parametrize("kier", [1, -1])
def test_blok_zlecen(kier):
    m1 = swiece(*BLOK, (5, 6, -19, 0), (0, 3, -2, 1), (1, 2, -40, -38), kier=kier)
    s = zloz(m1, "H1")
    a = atr(s.h, s.l, s.c, 14)[39]
    z = zdarzenia("blok", m1)
    z = z.wybierz(z.kier == kier)
    assert list(z.znane) == [godzina(OD, 41 + 2 / 60)] and z.limit[0] == cena(-17, kier)
    assert [z.strefa_od[0], z.strefa_do[0]] == [cena(v, kier) for v in ((-26, -17)[::kier])]
    assert z.sl[0] == pytest.approx(1.1 + kier * (-34 * P - 0.1 * a)) and z.niewazne[0] == s.znane[43]
    z = zdarzenia("blok", m1, wejscie="srodek")
    assert z.wybierz(z.kier == kier).limit[0] == cena(-21.5, kier)
    # The candle that breaks the swing has a body below 3 ATR, so there is no break and no block.
    assert len(zdarzenia("blok", m1, korpus=3)) == 0


@pytest.mark.parametrize(("miedzy", "jest"), [(4, True), (5, False)])
def test_blok_najdalej_piec_swiec_przed_dolkiem(miedzy, jest):
    # Rising candles between the falling one and the low push it away.
    x = [*BLOK[:6], *[(-25, -21, -27, -24)] * miedzy, (-25, -21, -34, -22), *BLOK[7:], (5, 6, -19, 0)]
    z = zdarzenia("blok", swiece(*x))
    assert (z.kier == 1).any() == jest


@pytest.mark.parametrize(("szczyt", "jest"), [(-24, True), (-21, False)])
def test_blok_najwyzej_na_jeden_atr(szczyt, jest):
    # The block is the candle with the low: 10 or 13 pips tall, with ATR just above 10.
    x = [*BLOK[:6], *[(-25, -21, -27, -24)] * 4, (-25, szczyt, -34, -24), *BLOK[7:], (5, 6, -26, 0)]
    m1 = swiece(*x)
    s = zloz(m1, "H1")
    assert 10 * P < atr(s.h, s.l, s.c, 14)[-2] < 11 * P
    assert (zdarzenia("blok", m1, wybor="skrajna").kier == 1).any() == jest


def test_blok_dziala_dopiero_po_przelamaniu():
    # Price visits the zone in candle 38, before the break. Only the visit after it counts.
    przed = [*BLOK[:8], (-14, -9, -20, -10), *BLOK[9:]]
    z = zdarzenia("blok", swiece(*przed, (5, 6, -19, 0)))
    assert list(z.wybierz(z.kier == 1).znane) == [godzina(OD, 41 + 2 / 60)]
    z = zdarzenia("blok", swiece(*przed))
    assert not (z.kier == 1).any()


def test_blok_z_luka():
    # Candle 40 opens a gap over candle 38 (-9 to 2) and confirms it, so the block is known at its close.
    m1 = swiece(*BLOK, (5, 6, -19, 0))
    z = zdarzenia("blok", m1, luka="tak")
    assert list(z.wybierz(z.kier == 1).znane) == [godzina(OD, 41 + 2 / 60)]
    bez = swiece(*BLOK[:-1], (10, 12, -9, 5), (5, 6, -19, 0))
    assert not (zdarzenia("blok", bez, luka="tak").kier == 1).any()
    assert (zdarzenia("blok", bez).kier == 1).any()


@pytest.mark.parametrize("kier", [1, -1])
def test_przelamany_blok_dziala_w_druga_strone(kier):
    m1 = swiece(*BLOK, (5, 6, -30, -28), (-28, -24, -29, -27), (-27, -20, -30, -22), kier=kier)
    s = zloz(m1, "H1")
    z = zdarzenia("blok", m1, rodzaj="przelamany", min_sl=5)
    z = z.wybierz(z.kier == -kier)
    assert list(z.znane) == [godzina(OD, 42 + 3 / 60)] and z.limit[0] == cena(-26, kier)
    assert z.sl[0] == pytest.approx(1.1 + kier * (-17 * P + 0.1 * atr(s.h, s.l, s.c, 14)[41]))


# --- slow reference written from the definitions, minute by minute and candle by candle ---


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 80, 8, krok=0.0002)


class Wolno:
    """Candles with highs and lows that skip 16:45-18:00 New York, and swings known two candles later."""

    def __init__(self, m1, interwal):
        self.s = s = zloz(m1, interwal)
        self.a = atr(s.h, s.l, s.c, 14)
        m = czas.minuta_doby(m1.t)
        self.ok = ok = (m < 16 * 60 + 45) | (m >= 18 * 60)
        self.h, self.l = {}, {}
        for i in range(len(s)):
            a, b = np.searchsorted(m1.t, [s.t[i], s.znane[i]])
            q = np.flatnonzero(ok[a:b]) + a
            if len(q):
                g, d = q[m1.h[q] == m1.h[q].max()][-1], q[m1.l[q] == m1.l[q].min()][-1]
                self.h[i], self.l[i] = (float(m1.h[g]), int(m1.t[g])), (float(m1.l[d]), int(m1.t[d]))
        self.jest = sorted(self.h)

    def zle(self, k):
        """The side a move of direction k starts from."""
        return self.l if k > 0 else self.h

    def swingi(self, k):
        """(candle, candle that confirms it); k = 1 for highs."""
        x, w = (self.h if k > 0 else self.l), []
        for q in range(2, len(self.jest) - 2):
            v = [k * x[self.jest[q + d]][0] for d in (-2, -1, 0, 1, 2)]
            if v[2] >= max(v[:2]) and v[2] > max(v[3:]):
                w.append((self.jest[q], self.jest[q + 2]))
        return w


def _poziomy_wzorcowe(m1, zrodlo):
    """(known from, valid until for the break, for the return, ATR of D, {k: level})"""
    d = Wolno(m1, "D")
    w = []

    def adx(t):
        i = np.searchsorted(d.s.znane, t, side="right") - 1
        return d.a[i] if i >= 0 else np.nan

    doba = 1440
    if zrodlo == "dzien":
        for i in d.jest:
            od = int(d.s.znane[i])
            do = int(czas.dodaj_minuty_rynku(np.array([od]), doba)[0])
            w.append((od, do, do, d.a[i], {1: d.l[i][0], -1: d.h[i][0]}))
    elif zrodlo == "asia":
        nr, m = czas.numer_doby_fx(m1.t), czas.minuta_doby(m1.t)
        for x in np.unique(nr):
            q = (nr == x) & (m >= 20 * 60)
            if q.sum() >= 120:
                od = int(m1.t[q][0] // 3600 * 3600 + 4 * 3600)
                w.append((od, od + 17 * 3600, od + 17 * 3600, adx(od), {1: m1.l[q].min(), -1: m1.h[q].max()}))
    elif zrodlo == "swieca":
        h4 = Wolno(m1, "H4")
        for i in h4.jest:
            od = int(h4.s.znane[i])
            do = int(czas.dodaj_minuty_rynku(np.array([od]), 240)[0])
            w.append((od, do, do, adx(od), {1: h4.l[i][0], -1: h4.h[i][0]}))
    else:
        h4 = Wolno(m1, "H4")
        for k in (1, -1):
            x = h4.swingi(-k)
            for e, (i, potw) in enumerate(x):
                nast = int(h4.s.znane[x[e + 1][1]]) if e + 1 < len(x) else NIGDY
                od = int(h4.s.znane[potw])
                w.append((od, nast, NIGDY, adx(od), {k: h4.zle(k)[i][0]}))
    return w


@pytest.mark.parametrize("zrodlo", ["dzien", "asia", "swing", "swieca"])
def test_wymiatanie_zgadza_sie_z_wolnym_wzorcem(losowe, zrodlo):
    m1, k15 = losowe, Wolno(losowe, "M15")
    s = k15.s
    poziomy = _poziomy_wzorcowe(m1, zrodlo)
    oczekiwane = set()
    for od, do, do_powrotu, adr, strony in poziomy:
        for k, poziom in strony.items():
            if np.isnan(adr):
                continue
            stan, e, licznik, poprzednia = "czeka", None, 0, None
            for i in range(np.searchsorted(m1.t, od), len(m1)):
                t = int(m1.t[i])
                nr = int(np.searchsorted(s.znane, t, side="right"))  # candle of this minute
                skraj = m1.l[i] if k > 0 else m1.h[i]
                if stan == "czeka" and t >= do:
                    break
                if k15.ok[i]:
                    if stan == "czeka" and k * (skraj - poziom) < -1e-9:
                        przerwa = poprzednia is None or t - poprzednia > 1800
                        if przerwa and k * (m1.o[i] - poziom) < -1e-9:
                            break
                        stan, e, licznik = "za poziomem", skraj, nr
                    if stan == "za poziomem":
                        e = min(e, skraj) if k > 0 else max(e, skraj)
                    poprzednia = t
                if stan == "czeka" or nr >= len(s):
                    continue
                gl = k * (poziom - e)
                if gl > 0.5 * adr + 1e-9:
                    break
                ostatnia = i + 1 == len(m1) or m1.t[i + 1] >= s.znane[nr]
                if not ostatnia:
                    continue
                if s.znane[nr] > do_powrotu:
                    break
                if nr in k15.h and k * (s.c[nr] - poziom) > 1e-9:
                    if gl >= 2 * P - 1e-9:
                        oczekiwane.add((int(s.znane[nr]), k, round(poziom, 7), round(e, 7)))
                        break
                    stan = "czeka"
                elif nr - licznik >= 3:
                    break
    if zrodlo == "swing":
        strona = {k: sorted((p[0], p[4][k]) for p in poziomy if k in p[4]) for k in (1, -1)}
    else:
        strona = {k: [(p[0], p[4][k]) for p in poziomy] for k in (1, -1)}
    dobre = set()
    for t, k, poziom, e in oczekiwane:
        i = int(np.searchsorted(s.znane, t))
        inne = [x for od, x in strona[-k] if od <= s.t[i]]
        obie = inne and k * (k15.zle(k)[i][0] - poziom) < -1e-9 and k * (k15.zle(-k)[i][0] - inne[-1]) > 1e-9
        if not obie:
            dobre.add((t, k, poziom, e))
    z = zdarzenia("wymiatanie", m1, "M15", zrodlo=zrodlo, min_sl=0)
    e, l = np.where(z.kier > 0, z.strefa_od, z.strefa_do), np.where(z.kier > 0, z.strefa_do, z.strefa_od)
    wynik = {(int(t), int(k), round(float(y), 7), round(float(x), 7)) for t, k, x, y in zip(z.znane, z.kier, e, l, strict=True)}  # fmt: skip
    assert len(dobre) >= 15 and wynik == dobre and len(z) == len(dobre)


def _luki_wzorcowe(w, k):
    """(candle 3, near edge, far edge)"""
    s, dobrze, zle = w.s, w.zle(-k), w.zle(k)
    krok = s.znane[0] - s.t[0]
    luki = []
    for i in range(2, len(s)):
        if {i - 2, i - 1, i} <= w.h.keys() and s.t[i] - s.t[i - 2] == 2 * krok and not np.isnan(w.a[i - 2]):
            daleko, blisko = dobrze[i - 2][0], zle[i][0]
            a = w.a[i - 2]
            if k * (s.c[i - 1] - s.o[i - 1]) >= a - 1e-9 and k * (blisko - daleko) >= 0.25 * a - 1e-9:
                luki.append((i, blisko, daleko))
    return luki


def _powrot_wzorcowy(w, m1, k, od, do, blisko, daleko, i):
    """First touch from `od` before `do`, unless a candle after `i` closes beyond the far edge."""
    s = w.s
    zamkn = [int(s.znane[q]) for q in range(i + 1, len(s)) if k * (s.c[q] - daleko) < -1e-9]
    do = min([do, *zamkn[:1]])
    for q in range(np.searchsorted(m1.t, od), np.searchsorted(m1.t, do)):
        if w.ok[q] and k * ((m1.l[q] if k > 0 else m1.h[q]) - blisko) <= 1e-9:
            return int(m1.t[q]) + 60
    return None


def test_luka_zgadza_sie_z_wolnym_wzorcem(losowe):
    w = Wolno(losowe, "H1")
    s = w.s
    zwykle, zamkn = set(), set()
    for k in (1, -1):
        for i, blisko, daleko in _luki_wzorcowe(w, k):
            od = int(s.znane[i])
            do = int(czas.dodaj_minuty_rynku(np.array([od]), 24 * 60)[0])
            sl = min(k * w.zle(k)[i - 2][0], k * w.zle(k)[i - 1][0]) * k - k * BUFOR * w.a[i]
            if t := _powrot_wzorcowy(w, losowe, k, od, do, blisko, daleko, i):
                zwykle.add((t, k, round(blisko, 7), round(sl, 7)))
            for q in range(i + 1, len(s)):
                if s.znane[q] >= do or k * (s.c[q] - daleko) < -1e-9:
                    break
                if q in w.h and k * (w.zle(k)[q][0] - blisko) <= 1e-9 < k * (s.c[q] - blisko):
                    zamkn.add((int(s.znane[q]), k, round(sl, 7)))
                    break
    z = zdarzenia("luka", losowe, min_sl=0)
    assert len(zwykle) >= 15
    assert {(int(t), int(k), round(float(x), 7), round(float(v), 7)) for t, k, x, v in zip(z.znane, z.kier, z.limit, z.sl, strict=True)} == zwykle  # fmt: skip
    z = zdarzenia("luka", losowe, wejscie="zamkniecie", min_sl=0)
    assert {
        (int(t), int(k), round(float(v), 7)) for t, k, v in zip(z.znane, z.kier, z.sl, strict=True)
    } == zamkn


def _przelamania_wzorcowe(w, rodzaj, korpus=1.0):
    """(break candle, swing candle, candle of the extreme, direction)"""
    s, wynik = w.s, []
    for k in (1, -1):
        sw, x = w.swingi(k), w.zle(k)
        for i in range(1, len(s)):
            if i not in w.h or not k * (s.c[i] - s.o[i]) >= korpus * w.a[i - 1] - 1e-9:
                continue
            if rodzaj == "bos":
                znane = [j for j, potw in sw if potw < i]
            else:
                okno = [q for q in range(max(0, i - 24), i + 1) if q in w.h]
                e = max(okno, key=lambda q: (-k * x[q][0], q))
                znane = [j for j, potw in sw if s.znane[potw] <= x[e][1]]
            if not znane:
                continue
            j = znane[-1]
            poziom = w.zle(-k)[j][0]
            if k * (s.c[i] - poziom) <= 1e-9 or any(k * (s.c[q] - poziom) > 1e-9 for q in range(j + 1, i)):
                continue
            od_j = [q for q in range(j, i + 1) if q in w.h and (q > j or x[j][1] > w.zle(-k)[j][1])]
            d0 = max(od_j, key=lambda q: (-k * x[q][0], q))
            if rodzaj == "bos" or d0 == e:
                wynik.append((i, j, d0, k))
    return wynik


@pytest.mark.parametrize("rodzaj", ["mss", "bos"])
def test_struktura_zgadza_sie_z_wolnym_wzorcem(losowe, rodzaj):
    w = Wolno(losowe, "H1")
    s = w.s
    wzor = _przelamania_wzorcowe(w, rodzaj)
    z = zdarzenia("struktura", losowe, rodzaj=rodzaj, min_sl=0)
    assert len(wzor) >= 10
    assert {(int(t), int(k), int(a), int(b)) for t, k, (a, b, _) in zip(z.znane, z.kier, z.pkt_t[:, :3], strict=True)} == {
        (int(s.znane[i]), k, w.zle(-k)[j][1], w.zle(k)[e][1]) for i, j, e, k in wzor
    }  # fmt: skip
    oczekiwane = set()
    for i, _, e, k in wzor:
        luki = [x for x in _luki_wzorcowe(w, k) if x[0] - 2 >= e]
        ekstremum = w.zle(k)[e][0]
        koniec = int(czas.dodaj_minuty_rynku(s.znane[i : i + 1], 24 * 60)[0])
        zamkn = [int(s.znane[q]) for q in range(i + 1, len(s)) if k * (s.c[q] - ekstremum) < -1e-9]
        koniec = min([koniec, *zamkn[:1]])
        for q in range(i, min(i + 3, len(s))):
            znane = [
                x for x in luki
                if x[0] <= q and not any(k * (s.c[y] - x[2]) < -1e-9 for y in range(x[0] + 1, q + 1))
            ]  # fmt: skip
            do = int(s.znane[q + 1]) if q < i + 2 and q + 1 < len(s) else koniec
            if znane and (t := _powrot_wzorcowy(w, losowe, k, int(s.znane[q]), min(do, koniec), znane[-1][1], -k * 1e9, i)):  # fmt: skip
                oczekiwane.add((t, k, round(znane[-1][1], 7), round(ekstremum - k * BUFOR * w.a[i], 7)))
                break
    z = zdarzenia("struktura", losowe, rodzaj=rodzaj, wejscie="luka", min_sl=0)
    assert len(oczekiwane) >= 8
    assert {(int(t), int(k), round(float(x), 7), round(float(v), 7)) for t, k, x, v in zip(z.znane, z.kier, z.limit, z.sl, strict=True)} == oczekiwane  # fmt: skip


@pytest.mark.parametrize("wybor", ["przeciwna", "skrajna"])
def test_blok_zgadza_sie_z_wolnym_wzorcem(losowe, wybor):
    w = Wolno(losowe, "H1")
    s = w.s
    oczekiwane = set()
    for i, _, e, k in _przelamania_wzorcowe(w, "bos"):
        przeciwne = [q for q in range(max(0, e - 5), e + 1) if q in w.h and k * (s.c[q] - s.o[q]) < -1e-9]
        b = e if wybor == "skrajna" else (przeciwne or [None])[-1]
        if b is None:
            continue
        blisko, daleko = w.zle(-k)[b][0], w.zle(k)[b][0]
        if k * (blisko - daleko) > w.a[i] + 1e-9 or k * (s.c[i] - blisko) <= 1e-9:
            continue
        od = int(s.znane[i])
        do = int(czas.dodaj_minuty_rynku(np.array([od]), 120 * 60)[0])
        sl = k * min(k * daleko, k * w.zle(k)[e][0]) - k * BUFOR * w.a[i]
        if t := _powrot_wzorcowy(w, losowe, k, od, do, blisko, daleko, i):
            oczekiwane.add((t, k, round(blisko, 7), round(sl, 7)))
    z = zdarzenia("blok", losowe, wybor=wybor, min_sl=0)
    assert len(oczekiwane) >= 8
    assert {(int(t), int(k), round(float(x), 7), round(float(v), 7)) for t, k, x, v in zip(z.znane, z.kier, z.limit, z.sl, strict=True)} == oczekiwane  # fmt: skip


@pytest.mark.parametrize(
    ("klocek", "interwal", "p"),
    [
        ("wymiatanie", "M15", {}),
        ("wymiatanie", "M15", {"zrodlo": "asia"}),
        ("wymiatanie", "M5", {"zrodlo": "n_dni", "dni": 5, "powrot": "cena", "maks_gl": 5, "min_sl": 0}),
        ("wymiatanie", "H4", {"zrodlo": "swieca"}),
        ("luka", "M15", {}),
        ("struktura", "M5", {"wejscie": "luka", "min_sl": 5}),
        ("blok", "M15", {"wejscie": "srodek", "min_sl": 5}),
    ],
)
def test_na_innych_interwalach_nic_nie_przychodzi_przed_czasem(losowe, klocek, interwal, p):
    # Cuts right before, at and after every moment that matters, and at random minutes.
    k = REJESTR[klocek]
    p, s = k.ustawienia(p), zloz(losowe, interwal)
    pelne = k.zdarzenia(s, losowe, p)
    g = np.random.default_rng(3)
    ile = min(len(pelne), 60)
    chwile = {int(t) + d for t in g.choice(np.r_[pelne.znane, pelne.niewazne], 2 * ile) for d in (-60, 0, 60)}
    chwile |= set(g.choice(losowe.t, 60).tolist())
    assert ile >= 3
    for t in sorted(chwile):
        obciete = k.zdarzenia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), losowe.do(t), p)
        assert not (obciete.znane > t).any() and pelne.rowne_do(obciete, t), t


@pytest.mark.parametrize("minut", [0, 1, 7, 100, 1500, 6000])
def test_krotkie_dane_nie_przewracaja_klockow(losowe, minut):
    m1 = losowe.do(OD + minut * 60)
    for klocek in ("wymiatanie", "luka", "struktura", "blok"):
        k = REJESTR[klocek]
        for p in k.parametry:
            for wartosc, _ in p.opcje or ((p.domyslna, ""),):
                try:
                    ustawienia = k.ustawienia({p.klucz: wartosc})
                except ValueError:
                    continue  # options that need another source of the level
                z = k.zdarzenia(zloz(m1, "M15"), m1, ustawienia)
                assert (z.znane <= m1.wiedza_do).all()
                assert k.opis(ustawienia) and k.opis_poziomu("sl", ustawienia)


def test_pomijanie_blokow_minut_nie_zmienia_znalezionej_minuty():
    """Levels at the very highs and lows, searched from and to any minute, against a plain loop."""
    m1 = bladzenie(OD, 12, 3, krok=0.0002)
    spokojna, g = plynnosc._spokojne(m1), np.random.default_rng(4)
    bloki, n = plynnosc._bloki(m1, spokojna), 400
    od = m1.t[g.integers(0, len(m1), n)] + g.integers(0, 60, n)
    do, dlugo = od + g.integers(60, 6 * 86400, n), 2 * 86400
    kier, j = np.where(g.random(n) < 0.5, 1.0, -1.0), g.integers(0, len(m1), n)
    poziom = np.where(kier > 0, m1.l[j], m1.h[j]) + g.choice([0, 1e-5, -1e-5], n)

    def pierwsza(e, warunek, koniec):
        i = np.flatnonzero((m1.t >= od[e]) & koniec & spokojna & warunek)
        return i[0] if len(i) else -1

    dotyk = [
        pierwsza(e, m1.l <= p + EPS if k > 0 else m1.h >= p - EPS, m1.t < do[e])
        for e, (p, k) in enumerate(zip(poziom, kier, strict=True))
    ]
    assert list(plynnosc._dotyk(m1.t, m1.h, m1.l, spokojna, bloki, od, do, poziom, kier)) == dotyk
    assert 50 < np.count_nonzero(np.array(dotyk) >= 0) < n - 50
    for k, x, skraj in ((1, m1.h, bloki[0]), (-1, m1.l, bloki[1])):
        za = [pierwsza(e, k * (x - p) > EPS, m1.t <= od[e] + dlugo) for e, p in enumerate(poziom)]
        koniec = plynnosc._koniec_poziomu(m1.t, x, spokojna, skraj, od, poziom, k, dlugo)
        assert list(koniec) == [m1.t[i] + 60 if i >= 0 else NIGDY for i in za]
