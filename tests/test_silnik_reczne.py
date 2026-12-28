"""Every number here was worked out by hand from docs/moduly/silnik.md.

EURUSD: spread 1 pip, slippage 0.5 pip, chart = bid. A long bought at bid 1.1000 pays 1.10015.
"""

import numpy as np
import pytest
from pomoc import m1_z_cen, plasko

from tester.czas import z_ny
from tester.silnik import Koszty, Tasma, Wyjscia, Zlecenia, ZlecenieBezPrzyszlosci, symuluj

WTOREK = z_ny("2024-03-12 09:00")
P = 0.0001


def bieg(dane, *zlecenia, wyjscia=None, godziny=(), koszty=None, **kw):
    return symuluj(
        Tasma.z(dane), Zlecenia.z_listy(list(zlecenia)), koszty or Koszty(), wyjscia, list(godziny), **kw
    )


def zlec(kier=1, od=WTOREK, **pola):
    return {"sygnal": od, "wazne_do": od + 4 * 3600, "kier": kier, **pola}


def jedna(w):
    assert len(w) == 1, w.odrzucone
    return w


def test_zwykly_tp_long():
    # Entry 1.10015, SL 1.0990 -> risk 11.5 pips. TP 1.1020 on bid.
    d = m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1021, 1.1, 1.102), *plasko(1.102, 3)])
    w = jedna(bieg(d, zlec(sl=1.0990, tp1=1.1020)))
    assert w.wejscie_t[0] == WTOREK and w.wejscie[0] == pytest.approx(1.10015)
    assert w.wyjscie_t[0] == WTOREK + 5 * 60 and w.wyjscie[0] == pytest.approx(1.1020)
    assert w.r[0] == pytest.approx(18.5 / 11.5)
    assert w.powod_tekst(0) == "TP"
    assert w.koszt_spread[0] == pytest.approx(1 / 11.5) and w.koszt_poslizg[0] == pytest.approx(0.5 / 11.5)


def test_zwykly_sl_long():
    d = m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1, 1.0989, 1.0995), *plasko(1.0995, 3)])
    w = jedna(bieg(d, zlec(sl=1.0990, tp1=1.1020)))
    # Filled at 1.0990 less half a pip: loss 12 pips on a risk of 11.5.
    assert w.wyjscie[0] == pytest.approx(1.09895) and w.r[0] == pytest.approx(-12 / 11.5)
    assert w.powod_tekst(0) == "SL"


def test_zwykly_tp_i_sl_short():
    # Short sells at bid 1.1000 less 0.5 pip = 1.09995 and closes at ask = bid + 1 pip.
    ruch = (1.1, 1.1, 1.0979, 1.098)
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), ruch, *plasko(1.098, 2)])
    w = jedna(bieg(d, zlec(-1, sl=1.1010, tp1=1.0980)))
    assert w.wejscie[0] == pytest.approx(1.09995) and w.wyjscie[0] == pytest.approx(1.0980)
    assert w.r[0] == pytest.approx(19.5 / 10.5)
    # Bid high 1.1009 means ask 1.1010: the stop is hit although the chart never shows 1.1010.
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), (1.1, 1.1009, 1.1, 1.1), *plasko(1.1, 2)])
    w = jedna(bieg(d, zlec(-1, sl=1.1010, tp1=1.0980)))
    assert w.r[0] == pytest.approx(-11 / 10.5) and w.powod_tekst(0) == "SL"
    # One tenth of a pip lower and the stop holds; TP needs ask, not bid.
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), (1.1, 1.10089, 1.09791, 1.1), *plasko(1.1, 2)])
    assert len(bieg(d, zlec(-1, sl=1.1010, tp1=1.0980))) == 0


def test_sl_i_tp_w_jednej_swiecy_to_strata():
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), (1.1, 1.1030, 1.0980, 1.1), *plasko(1.1, 2)])
    w = jedna(bieg(d, zlec(sl=1.0990, tp1=1.1020)))
    assert w.powod_tekst(0) == "SL" and w.r[0] == pytest.approx(-12 / 11.5)


def test_luka_przez_sl_konczy_sie_po_cenie_otwarcia():
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), (1.0970, 1.1030, 1.0960, 1.1), *plasko(1.1, 2)])
    w = jedna(bieg(d, zlec(sl=1.0990, tp1=1.1020)))
    assert w.wyjscie[0] == pytest.approx(1.09695) and w.r[0] == pytest.approx(-32 / 11.5)


def test_weekend_zamyka_w_piatek_o_16():
    od = z_ny("2024-03-15 15:50")
    d = m1_z_cen(od, [*plasko(1.1, 10), *plasko(1.1005, 5)])
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020)))
    assert w.wyjscie_t[0] == z_ny("2024-03-15 16:00") and w.powod_tekst(0) == "weekend"
    assert w.wyjscie[0] == pytest.approx(1.10045) and w.koszt_swap[0] == 0


def test_weekend_gdy_brakuje_piatkowych_swiec():
    # Data stop on Friday 15:54 and come back on Sunday 17:00: Friday 17:00 has passed once.
    od = z_ny("2024-03-15 15:50")
    przerwa = (z_ny("2024-03-17 17:00") - od) // 60
    d = m1_z_cen(od, [*plasko(1.1, 5), *plasko(1.1005, 2)], minuty=[0, 1, 2, 3, 4, przerwa, przerwa + 1])
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020)))
    assert w.powod_tekst(0) == "weekend" and w.przez_luke[0]
    assert w.wyjscie[0] == pytest.approx(1.10045) and w.koszt_swap[0] == pytest.approx(0.5 / 11.5)
    # Sunday 17:00 falls into the triple-spread window: exit at bid still costs half of 3 pips.
    assert w.koszt_spread[0] == pytest.approx((0.5 + 1.5) / 11.5)


def test_wejscie_o_17_ny_czeka_do_konca_okna():
    od = z_ny("2024-03-12 17:00")
    d = m1_z_cen(od, plasko(1.1, 60 * 24))
    w = bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020))
    assert len(w) == 0 and w.otwarta_od == z_ny("2024-03-12 18:00")
    d = m1_z_cen(od, [*plasko(1.1, 62), (1.1, 1.103, 1.1, 1.103), *plasko(1.103, 5)])
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020)))
    assert w.wejscie_t[0] == z_ny("2024-03-12 18:00")
    # Valid only until 17:30: no entry at all.
    w = bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020, wazne_do=od + 1800))
    assert len(w) == 0 and w.odrzucone["wygasło"] == 1


@pytest.mark.parametrize(
    ("dzien", "noce"), [("2024-03-11", 1), ("2024-03-12", 1), ("2024-03-13", 3), ("2024-03-14", 1)]
)
def test_swap_za_noc_w_srode_potrojnie(dzien, noce):
    od = z_ny(f"{dzien} 16:00")
    d = m1_z_cen(od, [*plasko(1.1, 180), (1.1, 1.103, 1.1, 1.103), *plasko(1.103, 2)])
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020)))
    assert w.koszt_swap[0] == pytest.approx(0.5 * noce / 11.5)
    assert w.r[0] == pytest.approx((18.5 - 0.5 * noce) / 11.5)


def test_potrojny_spread_wokol_17_uruchamia_sl_shorta():
    # Ask is 3 pips above bid from 16:45, so bid 1.1007 already touches a stop at 1.1010.
    od = z_ny("2024-03-12 16:30")
    d = m1_z_cen(
        od,
        [*plasko(1.1, 5), (1.1, 1.1007, 1.1, 1.1), *plasko(1.1, 9), (1.1, 1.1007, 1.1, 1.1), *plasko(1.1, 9)],
    )
    w = jedna(bieg(d, zlec(-1, od=od, sl=1.1010, tp1=1.0980)))
    assert w.wyjscie_t[0] == od + 15 * 60


def test_dwa_cele_i_swap_od_polowy():
    # Half closed at 1.1020 on Tuesday, the rest at 1.1040 after 17:00.
    od = z_ny("2024-03-12 16:00")
    d = m1_z_cen(
        od,
        [
            *plasko(1.1, 5),
            (1.1, 1.1021, 1.1, 1.102),
            *plasko(1.102, 130),
            (1.102, 1.105, 1.102, 1.104),
            *plasko(1.104, 2),
        ],
    )
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020, tp2=1.1040, udzial1=0.5)))
    assert w.r[0] == pytest.approx((0.5 * 18.5 + 0.5 * 38.5 - 0.5 * 0.5) / 11.5)
    assert w.wyjscie1_t[0] == od + 5 * 60 and w.wyjscie1[0] == pytest.approx(1.1020)
    # TP1, then the stop for the rest.
    d = m1_z_cen(
        od, [*plasko(1.1, 5), (1.1, 1.1021, 1.1, 1.102), (1.102, 1.102, 1.098, 1.099), *plasko(1.099, 2)]
    )
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020, tp2=1.1040, udzial1=0.5)))
    assert w.r[0] == pytest.approx((0.5 * 18.5 - 0.5 * 12) / 11.5)
    # Both targets inside one minute.
    d = m1_z_cen(od, [*plasko(1.1, 5), (1.1, 1.105, 1.1, 1.102), *plasko(1.099, 2)])
    w = jedna(bieg(d, zlec(od=od, sl=1.0990, tp1=1.1020, tp2=1.1040, udzial1=0.5)))
    assert w.r[0] == pytest.approx((0.5 * 18.5 + 0.5 * 38.5) / 11.5)


def test_limit_wchodzi_po_ask_na_poziomie_a_tp_w_tej_swiecy_sie_nie_liczy():
    # Bid 1.0990 = ask 1.0991: not enough for a limit at 1.0990. Bid 1.0989 fills it.
    d = m1_z_cen(
        WTOREK,
        [
            *plasko(1.1, 2),
            (1.1, 1.1, 1.0990, 1.1),
            (1.1, 1.1030, 1.0989, 1.1),
            (1.1, 1.103, 1.1, 1.1),
            *plasko(1.1, 2),
        ],
    )
    w = jedna(bieg(d, zlec(limit=1.0990, sl=1.0980, tp_typ=2, tp1=2.0)))
    assert w.wejscie_t[0] == WTOREK + 180 and w.wejscie[0] == pytest.approx(1.0990)
    assert w.wyjscie_t[0] == WTOREK + 240 and w.r[0] == pytest.approx(2.0)
    assert w.koszt_poslizg[0] == 0
    # The stop in the entry minute counts.
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), (1.1, 1.1, 1.0979, 1.1), *plasko(1.1, 2)])
    w = jedna(bieg(d, zlec(limit=1.0990, sl=1.0980, tp_typ=2, tp1=2.0)))
    assert w.r[0] == pytest.approx(-10.5 / 10) and w.wyjscie_t[0] == w.wejscie_t[0]
    # Opening below the limit is a market fill: ask 1.0986 plus half a pip of slippage.
    d = m1_z_cen(WTOREK, [(1.0985, 1.0985, 1.0985, 1.0985), (1.0985, 1.102, 1.0985, 1.1), *plasko(1.1, 2)])
    assert bieg(d, zlec(limit=1.0990, sl=1.0980, tp_typ=2, tp1=2.0)).wejscie[0] == pytest.approx(1.09865)


def test_limit_short():
    d = m1_z_cen(
        WTOREK, [*plasko(1.1, 2), (1.1, 1.1010, 1.1, 1.1), (1.1, 1.1, 1.0988, 1.0988), *plasko(1.0988, 2)]
    )
    w = jedna(bieg(d, zlec(-1, limit=1.1010, sl=1.1020, tp_typ=2, tp1=2.0)))
    assert w.wejscie[0] == pytest.approx(1.1010) and w.wyjscie[0] == pytest.approx(1.0990)
    assert w.r[0] == pytest.approx(2.0)


def test_sl_i_tp_jako_odleglosc_i_wielokrotnosc_ryzyka():
    d = m1_z_cen(WTOREK, [*plasko(1.1, 2), (1.1, 1.1035, 1.1, 1.1), *plasko(1.1, 2)])
    w = jedna(bieg(d, zlec(sl_typ=1, sl=0.0010, tp_typ=2, tp1=3.0)))
    assert w.sl[0] == pytest.approx(1.09915) and w.tp1[0] == pytest.approx(1.10315)
    assert w.r[0] == pytest.approx(3.0)
    w = jedna(bieg(d, zlec(sl_typ=1, sl=0.0010, tp_typ=1, tp1=0.0020)))
    assert w.r[0] == pytest.approx(2.0)


def test_godziny_wejsc():
    od = z_ny("2024-03-12 04:39")
    d = m1_z_cen(od, [*plasko(1.1, 200), (1.1, 1.103, 1.1, 1.1), *plasko(1.1, 2)])
    okna = [(120, 280), (420, 600)]
    assert jedna(bieg(d, zlec(od=od, sl=1.099, tp1=1.102), godziny=okna)).wejscie_t[0] == od
    # 04:40 is already outside London, so the order waits for 07:00.
    w = jedna(bieg(d, zlec(od=od + 60, sl=1.099, tp1=1.102), godziny=okna))
    assert w.wejscie_t[0] == z_ny("2024-03-12 07:00")


def test_dni_wejsc():
    """The day is the one in the calendar of New York, at the moment of entry."""
    od = z_ny("2024-03-12 10:00")  # Tuesday
    d = m1_z_cen(od, [*plasko(1.1, 3 * 1440), (1.1, 1.103, 1.1, 1.1), *plasko(1.1, 2)])
    zl = zlec(od=od, wazne_do=od + 3 * 86400, sl=1.099, tp1=1.102)
    for dni, godziny, kiedy in (
        ((), [], "2024-03-12 10:00"), ((1,), [], "2024-03-12 10:00"), ((3,), [], "2024-03-14 00:00"),
        ((3,), [(420, 600)], "2024-03-14 07:00"), ((2, 4), [(1200, 120)], "2024-03-13 00:00"),
    ):  # fmt: skip
        assert jedna(bieg(d, zl, dni=dni, godziny=godziny)).wejscie_t[0] == z_ny(kiedy), (dni, godziny)
    # Not on any day before the end of validity.
    assert bieg(d, zlec(od=od, wazne_do=od + 3600, sl=1.099, tp1=1.102), dni=(3,)).odrzucone["wygasło"] == 1


def test_niedziela_wieczorem_jest_osobnym_dniem():
    od = z_ny("2024-03-10 17:00")
    d = m1_z_cen(od, [*plasko(1.1, 1440), (1.1, 1.103, 1.1, 1.1), *plasko(1.1, 2)])
    zl = zlec(od=od, wazne_do=od + 2 * 86400, sl=1.099, tp1=1.102)
    assert jedna(bieg(d, zl, dni=(6,))).wejscie_t[0] == z_ny("2024-03-10 18:00")
    assert jedna(bieg(d, zl, dni=(0,))).wejscie_t[0] == z_ny("2024-03-11 00:00")


def test_sygnal_przepada_gdy_cena_dojdzie_do_sl_lub_tp_przed_wejsciem():
    okno = [(9 * 60 + 5, 12 * 60)]
    for ruch, powod in (
        ((1.1, 1.1, 1.0990, 1.1), "SL przed wejściem"),
        ((1.1, 1.1020, 1.1, 1.1), "TP przed wejściem"),
    ):
        d = m1_z_cen(WTOREK, [*plasko(1.1, 2), ruch, *plasko(1.1, 10)])
        w = bieg(d, zlec(sl=1.0990, tp1=1.1020), godziny=okno)
        assert len(w) == 0 and w.odrzucone[powod] == 1
        # The same move before the signal does not matter.
        w = bieg(d, zlec(od=WTOREK + 180, sl=1.0990, tp1=1.1020), godziny=okno)
        assert w.otwarta_od == WTOREK + 300


def test_uniewaznienie_i_zly_uklad_cen():
    d = m1_z_cen(WTOREK, plasko(1.1, 20))
    assert bieg(d, zlec(sl=1.09, tp1=1.11, niewazne_od=WTOREK)).odrzucone["unieważnione"] == 1
    assert bieg(d, zlec(sl=1.1, tp1=1.11)).odrzucone["cena za SL lub TP"] == 1
    assert bieg(d, zlec(sl=1.09, tp1=1.1001)).odrzucone["cena za SL lub TP"] == 1
    assert bieg(d, zlec(sl=1.09, tp1=1.11, tp2=1.105)).odrzucone["cena za SL lub TP"] == 1


def test_jedna_pozycja_naraz():
    d = m1_z_cen(
        WTOREK,
        [*plasko(1.1, 5), (1.1, 1.1021, 1.1, 1.1), *plasko(1.1, 5), (1.1, 1.1021, 1.1, 1.1), *plasko(1.1, 3)],
    )
    z = [zlec(od=WTOREK + 60 * i, sl=1.099, tp1=1.102) for i in (0, 2, 5, 6)]
    w = bieg(d, *z)
    # The second waits behind the first, the third would enter in the minute of the first exit.
    assert list(w.zlecenie) == [0, 3] and w.odrzucone["pozycja już otwarta"] == 2


def test_wyjscie_na_sygnal():
    znane = np.array([WTOREK - 3600, WTOREK + 300])
    wy = Wyjscia.stany(znane, [False, True], [False, False])
    d = m1_z_cen(WTOREK, [*plasko(1.1, 5), *plasko(1.1008, 5)])
    w = jedna(bieg(d, zlec(sl=1.099), wyjscia=wy))
    assert w.powod_tekst(0) == "sygnał wyjścia" and w.wyjscie_t[0] == WTOREK + 300
    assert w.wyjscie[0] == pytest.approx(1.10075)
    # The state is already on: no entry.
    w = bieg(d, zlec(od=WTOREK + 300, sl=1.099), wyjscia=wy)
    assert w.odrzucone["warunek wyjścia już spełniony"] == 1


def test_kroczacy_sl():
    znane = np.array([WTOREK - 3600, WTOREK + 300])
    wy = Wyjscia.kroczacy(znane, [1.0980, 1.0996], [np.nan, np.nan])
    d = m1_z_cen(
        WTOREK,
        [*plasko(1.1, 3), (1.1, 1.1, 1.0995, 1.1), *plasko(1.1, 3), (1.1, 1.1, 1.0995, 1.1), *plasko(1.1, 3)],
    )
    w = jedna(bieg(d, zlec(sl=1.099), wyjscia=wy))
    # At minute 3 only 1.0980 was known; the new level works from minute 5 and is hit at minute 7.
    assert w.wyjscie_t[0] == WTOREK + 7 * 60 and w.wyjscie[0] == pytest.approx(1.09955)
    assert w.powod_tekst(0) == "SL kroczący" and w.r[0] == pytest.approx(-6 / 11.5)


def test_bez_wejsc_godzine_po_luce():
    d = m1_z_cen(WTOREK, plasko(1.1, 100), minuty=[0, 1, *range(32, 130)])
    w = bieg(d, zlec(od=WTOREK + 120, sl=1.099, tp1=1.102))
    assert w.otwarta_od == WTOREK + (32 + 60) * 60
    # A gap of 29 minutes is still a quiet market, not a gap.
    d = m1_z_cen(WTOREK, plasko(1.1, 100), minuty=[0, 1, *range(31, 129)])
    w = bieg(d, zlec(od=WTOREK + 120, sl=1.099, tp1=1.102))
    assert w.otwarta_od == WTOREK + 31 * 60


def test_wykres_mid_dolicza_pol_spreadu_z_kazdej_strony():
    d = m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1021, 1.1, 1.102), *plasko(1.102, 3)])
    w = jedna(bieg(d, zlec(sl=1.0990, tp1=1.1020), koszty=Koszty(wykres="mid")))
    assert w.wejscie[0] == pytest.approx(1.1001) and w.koszt_spread[0] == pytest.approx(1 / 11)


def test_zlecenie_gotowe_przed_sygnalem_jest_bledem():
    with pytest.raises(ZlecenieBezPrzyszlosci):
        Zlecenia.z_listy([zlec(sl=1.09) | {"gotowe": WTOREK - 60}])


def test_bez_wejsc_na_zlych_danych():
    from dataclasses import replace

    d = m1_z_cen(WTOREK, [*plasko(1.1, 20)])
    zakaz = np.arange(20) < 12
    w = bieg(replace(d, zakaz=zakaz), zlec(sl=1.099, tp1=1.102))
    assert w.otwarta_od == WTOREK + 12 * 60


def test_silnik_pilnuje_sejfu():
    from dataclasses import replace

    from tester.sejf import SEJF_OD, SejfZamkniety

    d = replace(m1_z_cen(SEJF_OD + 86400, plasko(1.1, 5)), prawdziwe=True)
    with pytest.raises(SejfZamkniety):
        bieg(d, zlec(od=SEJF_OD + 86400, sl=1.099))


def test_kroczacy_sl_po_stronie_zysku_nie_daje_wejscia():
    # Trailing level 1.0995 between the limit 1.0990 and the open: entry would close at once with a gain.
    wy = Wyjscia.kroczacy(np.array([WTOREK - 60]), [1.0995], [np.nan])
    d = m1_z_cen(WTOREK, [(1.1, 1.1, 1.0988, 1.0990), *plasko(1.0990, 5)])
    w = bieg(d, zlec(limit=1.0990, sl=1.0980), wyjscia=wy)
    assert len(w) == 0 and w.odrzucone["warunek wyjścia już spełniony"] == 1
    # The fixed stop above the limit is refused the same way.
    assert bieg(d, zlec(limit=1.0990, sl=1.0995)).odrzucone["cena za SL lub TP"] == 1


def test_powod_odrzucenia_to_pierwsze_zdarzenie():
    d = m1_z_cen(WTOREK, plasko(1.1, 20), minuty=[0, *range(10, 29)])
    pola = dict(sl=1.09, gotowe=WTOREK + 600)
    w = bieg(d, zlec(**pola, wazne_do=WTOREK + 300, niewazne_od=WTOREK + 120))
    assert w.odrzucone["unieważnione"] == 1
    w = bieg(d, zlec(**pola, wazne_do=WTOREK + 120, niewazne_od=WTOREK + 300))
    assert w.odrzucone["wygasło"] == 1


def test_tp2_bez_tp1_jest_bledem():
    with pytest.raises(ValueError, match="TP2"):
        Zlecenia.z_listy([zlec(sl=1.09, tp2=1.2)])


def test_limit_wypelniony_na_otwarciu_placi_poslizg_ale_nie_gorzej_niz_limit():
    # Ask at the open is 1.0986 (slippage 0.5 pip), then 1.09897 (only 0.3 pip fits under the limit).
    for otw, wejscie, koszt in ((1.0985, 1.09865, 0.5), (1.09887, 1.0990, 0.3)):
        d = m1_z_cen(WTOREK, [(otw, 1.102, otw, 1.1), (1.1, 1.103, 1.1, 1.1), *plasko(1.1, 2)])
        w = jedna(bieg(d, zlec(limit=1.0990, sl=1.0980, tp_typ=2, tp1=2.0)))
        ryzyko = (wejscie - 1.0980) / P
        assert w.wejscie[0] == pytest.approx(wejscie) and w.koszt_poslizg[0] == pytest.approx(koszt / ryzyko)


def test_silnik_wymaga_licznika_na_prawdziwych_cenach():
    from dataclasses import replace

    from tester.licznik import BezLicznika

    d = replace(m1_z_cen(z_ny("2015-03-10 09:00"), plasko(1.1, 5)), prawdziwe=True)
    with pytest.raises(BezLicznika):
        bieg(d, zlec(od=z_ny("2015-03-10 09:00"), sl=1.099))


def test_odwrocenie_pozycji_w_minucie_wyjscia():
    """The exit and the opposite entry come from the same candle, so both happen at the same open."""
    t = WTOREK + 300
    wy = Wyjscia.stany(np.array([WTOREK - 3600, t]), [False, True], [False, False])
    d = m1_z_cen(WTOREK, [*plasko(1.1, 5), *plasko(1.1008, 5), (1.1008, 1.1008, 1.0950, 1.0960)])
    w = bieg(d, zlec(sl=1.099), zlec(-1, od=t, sl=1.102, tp1=1.096), wyjscia=wy)
    assert list(w.zlecenie) == [0, 1], w.odrzucone
    assert w.wyjscie_t[0] == t == w.wejscie_t[1]


def test_po_luce_przez_sl_mozna_wejsc_w_tej_samej_minucie():
    t = WTOREK + 300
    w = bieg(
        m1_z_cen(WTOREK, [*plasko(1.1, 5), *plasko(1.0980, 5)]), zlec(sl=1.099), zlec(-1, od=t, sl=1.102)
    )
    assert list(w.zlecenie) == [0] and w.otwarta_od == t


def test_sl_w_srodku_minuty_dalej_blokuje_wejscie_w_tej_minucie():
    t = WTOREK + 300
    d = m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1, 1.0985, 1.1), *plasko(1.1, 5)])
    w = bieg(d, zlec(sl=1.099), zlec(-1, od=t, sl=1.102))
    assert w.odrzucone["pozycja już otwarta"] == 1


def test_sl_po_najgorszej_cenie_minuty():
    """Long from 1.10015 with SL 1.0990: the minute falls to 1.0970, 20 pips below SL."""
    ryzyko = 1.10015 - 1.0990
    w = bieg(m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1, 1.0970, 1.0980)]), zlec(sl=1.099))
    assert w.sl_gorzej[0] == pytest.approx(0.0020 / ryzyko)
    # Half was already closed at TP1.
    swiece = [*plasko(1.1, 5), (1.1, 1.1020, 1.1, 1.1), (1.1, 1.1, 1.0970, 1.0980)]
    w = bieg(m1_z_cen(WTOREK, swiece), zlec(sl=1.099, tp1=1.101, tp2=1.11, udzial1=0.5))
    assert w.sl_gorzej[0] == pytest.approx(0.0010 / ryzyko)
    # Short: SL is hit by ask, which is one spread above the high.
    w = bieg(m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1030, 1.1, 1.1)]), zlec(-1, sl=1.101))
    assert w.sl_gorzej[0] == pytest.approx((1.1031 - 1.101) / (1.101 - (1.1 - 0.00005)))


def test_sl_na_otwarciu_i_tp_nie_maja_gorszej_ceny():
    w = bieg(m1_z_cen(WTOREK, [*plasko(1.1, 5), *plasko(1.0980, 5)]), zlec(sl=1.099))
    assert list(w.sl_gorzej) == [0]
    w = bieg(m1_z_cen(WTOREK, [*plasko(1.1, 5), (1.1, 1.1020, 1.1, 1.1)]), zlec(sl=1.099, tp1=1.101))
    assert list(w.sl_gorzej) == [0]


# --- bounds of SL and TP. Entry of a long at 1.10015 (1 pip of spread, half a pip of slippage).


def ruch(*pipsy):
    """A quiet minute and then one minute per move, in pips from 1.1000."""
    return m1_z_cen(WTOREK, [*plasko(1.1, 2), *((1.1 + x * P,) * 4 for x in pipsy), *plasko(1.1, 2)])


@pytest.mark.parametrize(("sl", "granice", "wynik"), [
    (1.0990, {"sl_min": 20 * P}, 1.10015 - 20 * P),  # 11.5 pips is too near
    (1.0990, {"sl_max": 8 * P}, 1.10015 - 8 * P),  # and here too far
    (1.0990, {"sl_min": 5 * P, "sl_max": 15 * P}, 1.0990),
    (1.0990, {"sl_min": 11.5 * P, "sl_max": 11.5 * P}, 1.0990),  # exactly at the bound
])  # fmt: skip
def test_sl_przesuwa_sie_do_granicy(sl, granice, wynik):
    w = jedna(bieg(ruch(30), zlec(sl=sl, tp_typ=2, tp1=1.0, **granice)))
    assert w.sl[0] == pytest.approx(wynik)
    # 1R is the moved stop, also for the target.
    assert w.tp1[0] - w.wejscie[0] == pytest.approx(w.wejscie[0] - wynik)


def test_strata_liczy_sie_od_przesunietego_sl():
    # Stop 20 pips from 1.10015 = 1.09815. Filled half a pip lower: 20.5 pips lost on a risk of 20.
    w = jedna(bieg(ruch(-15, -18.5), zlec(sl=1.0990, sl_min=20 * P)))
    assert w.wyjscie_t[0] == WTOREK + 3 * 60 and w.r[0] == pytest.approx(-20.5 / 20)
    short = jedna(bieg(ruch(17.5), zlec(-1, sl=1.1005, sl_min=19 * P)))  # 1.09995 + 19 pips, closed at ask
    assert short.sl[0] == pytest.approx(1.10185) and short.r[0] == pytest.approx(-19.5 / 19)


def test_tp_przesuwa_sie_do_granicy():
    w = jedna(bieg(ruch(9, 40), zlec(sl=1.0990, tp1=1.1005, tp_min=10 * P)))
    assert w.tp1[0] == pytest.approx(1.10115) and w.r[0] == pytest.approx(10 / 11.5)
    w = jedna(bieg(ruch(40), zlec(sl=1.0990, tp1=1.1020, tp2=1.1030, udzial1=0.5, tp_max=25 * P)))
    assert w.tp1[0] == pytest.approx(1.1020) and w.tp2[0] == pytest.approx(1.10265)
    # Both beyond the bound: one target is left and it closes everything.
    w = jedna(bieg(ruch(40), zlec(sl=1.0990, tp1=1.1020, tp2=1.1030, udzial1=0.5, tp_max=15 * P)))
    assert np.isnan(w.tp2[0]) and w.wyjscie1_t[0] == 0 and w.r[0] == pytest.approx(15 / 11.5)


def test_poza_granicami_mozna_nie_wchodzic():
    poza = "SL lub TP poza granicami"
    d = ruch(40)
    assert bieg(d, zlec(sl=1.0990, sl_min=12 * P, sl_pomin=1)).odrzucone[poza] == 1
    assert bieg(d, zlec(sl=1.0990, sl_max=11 * P, sl_pomin=1)).odrzucone[poza] == 1
    assert bieg(d, zlec(sl=1.0990, sl_min=11 * P, sl_max=12 * P, sl_pomin=1)).otwarta_od == WTOREK
    assert bieg(d, zlec(sl=1.0990, tp1=1.1005, tp_min=10 * P, tp_pomin=1)).odrzucone[poza] == 1
    assert bieg(d, zlec(sl=1.0990, tp1=1.1020, tp2=1.1030, udzial1=0.5, tp_max=25 * P, tp_pomin=1)).odrzucone[poza] == 1  # fmt: skip


def test_szerszy_sl_nie_ozywia_sygnalu_ktory_juz_przegral():
    # The price is at the stop of the signal when the order is opened.
    d = m1_z_cen(WTOREK, plasko(1.1, 5))
    for pomin in (0, 1):
        w = bieg(d, zlec(sl=1.1, sl_min=20 * P, sl_pomin=pomin))
        assert len(w) == 0 and w.odrzucone["cena za SL lub TP"] == 1
    # A distance is nothing on the chart: 1 pip would be inside the spread, 20 pips are fine.
    assert bieg(d, zlec(sl_typ=1, sl=P)).odrzucone["cena za SL lub TP"] == 1
    assert bieg(d, zlec(sl_typ=1, sl=P, sl_min=20 * P)).otwarta_od == WTOREK
    # The largest stop smaller than the costs leaves no room at all.
    assert bieg(d, zlec(sl=1.0990, sl_max=P)).odrzucone["cena za SL lub TP"] == 1


def test_sl_przesuniety_w_glab_spreadu_odrzuca_tez_zlecenie_limit():
    # Ask comes down to the limit within the minute, when bid is 3 pips lower: a stop 2 or 3 pips away
    # has already been passed there, one 4 pips away has not.
    d = m1_z_cen(WTOREK, [(1.1010, 1.1010, 1.0990, 1.0992), *plasko(1.0992, 3)])
    for sl_max, wchodzi in ((2, False), (3, False), (4, True)):
        w = bieg(d, zlec(limit=1.1, sl=1.0980, sl_max=sl_max * P), koszty=Koszty(spread={"EURUSD": 3.0}))
        assert (w.odrzucone["cena za SL lub TP"] == 0) == wchodzi == bool(len(w) or w.otwarta_od), sl_max


def test_sprzeczne_granice_sa_bledem():
    with pytest.raises(ValueError, match="większa niż największa"):
        bieg(ruch(1), zlec(sl=1.0990, sl_min=20 * P, sl_max=10 * P))
