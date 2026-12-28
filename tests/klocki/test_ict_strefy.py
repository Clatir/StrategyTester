"""`breaker` and `ote`: the examples of docs/moduly/ict.md, their traps, then a slow plain reference."""

from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen
from test_harmoniczne import OD
from test_plynnosc import Wolno, _powrot_wzorcowy, _przelamania_wzorcowe
from test_price_action import zdarzenia
from warianty_ict_c import WARIANTY

from tester import czas
from tester.klocki import REJESTR, plynnosc
from tester.klocki.narzedzia import BUFOR, ZA_BLISKO, atr
from tester.przyszlosc import DOTYKI, _z_dotykiem, sprawdz, wersje
from tester.silnik.stale import CENA, R
from tester.strategia import Rynek, wczytaj
from tester.swiece import zloz

P = 1e-4
KWADRANS = 900
RANO = czas.z_ny("2024-01-16 01:00")  # a Tuesday: the examples end before the wide spread of 16:45
CICHO = [(60, 70, 50, 60)] * 14  # candle n of an example is candle 13 + n of the data

# L1 = 30 in the third candle, H = 70 in the sixth, L2 = 20 in the ninth, the break in the eleventh.
DO_PRZELAMANIA = [
    (60, 62, 55, 57), (57, 58, 45, 47), (47, 48, 30, 33), (33, 44, 32, 43), (43, 55, 40, 54), (54, 70, 52, 68),
    (68, 69, 50, 52), (52, 53, 33, 35), (35, 36, 20, 24), (24, 45, 23, 44), (44, 74, 43, 73),
]  # fmt: skip
PO = [(73, 85, 71, 83), (83, 84, 69, 75), (75, 76, 30, 40)]
UKLAD = [*DO_PRZELAMANIA, *PO]


def zmien(**inne):
    """The example with some candles replaced: `n12` is the twelfth."""
    w = list(UKLAD)
    for n, x in inne.items():
        w[int(n[1:]) - 1] = x
    return w


def m15(swiece, kier=1, *, minuty=(), od=RANO, cicho=CICHO):
    """M1 of M15 candles in pips from 1.1, then single minutes. In a candle the low (for a short: the
    high) comes in the second minute and the high in the third."""
    ceny = []
    for o, h, l, c in (*cicho, *swiece):
        ceny += [(o, o, o, o), (o, o, l, l), (l, h, l, h), (h, h, c, c), *[(c, c, c, c)] * 11]
    ceny = np.array([*ceny, *minuty], float)
    if kier < 0:
        ceny = -ceny[:, [0, 2, 1, 3]]
    return m1_z_cen(od, 1.1 + P * ceny)


def w_przykladzie(klocek, m1, kier, **p):
    """Events in the direction of the example, without those of the quiet candles before it."""
    z = zdarzenia(klocek, m1, "M15", **{"min_sl": 0, **p})
    return z.wybierz((z.kier == kier) & (z.znane > m1.t[0] + 24 * KWADRANS))


def cena(pipsy, kier):
    return pytest.approx(1.1 + kier * pipsy * P, abs=1e-9)


def strefa(z, blizej, dalej, kier):
    dol, gora = (dalej, blizej) if kier > 0 else (blizej, dalej)
    assert z.strefa_od == cena(dol, kier) and z.strefa_do == cena(gora, kier)


def sl_za(m1, pipsy, swieca, kier):
    """Behind a price, with ATR of the given candle of the example."""
    s = zloz(m1, "M15")
    return pytest.approx(1.1 + kier * (pipsy * P - BUFOR * atr(s.h, s.l, s.c, 14)[13 + swieca]), abs=1e-9)


def koniec_minuty(swieca, minuta, od=RANO):
    """Both counted from one."""
    return od + (13 + swieca) * KWADRANS + minuta * 60


obie = pytest.mark.parametrize("kier", [1, -1])


# --- breaker ---


@obie
def test_unicorn_czeka_na_powrot_do_czesci_wspolnej_breakera_i_luki(kier):
    m1 = m15(UKLAD, kier)
    z = w_przykladzie("breaker", m1, kier)
    # The gap from 45 to 71 covers the whole breaker. Candle 12 completes it, candle 13 touches 70.
    assert list(z.znane) == [koniec_minuty(13, 2)] and z.limit[0] == cena(70, kier)
    strefa(z, 70, 52, kier)
    assert z.sl[0] == sl_za(m1, 20, 12, kier) and (z.tp_typ[0], z.tp1[0]) == (R, 2)
    assert z.niewazne[0] == koniec_minuty(14, 15)  # it closes at 40, below the zone
    # The swings have their minutes (of equal ones the last), the candles their beginning.
    punkty = [(3, 2, 30), (6, 3, 70), (9, 2, 20), (6, 0, 52), (11, 0, 73), (11, 0, 45), (13, 1, 70)]
    assert list(z.pkt_t[0]) == [koniec_minuty(n, m) for n, m, _ in punkty]
    assert list(z.pkt_c[0]) == [cena(v, kier) for _, _, v in punkty]
    assert z.pominiete[ZA_BLISKO] == 0


@obie
def test_sam_breaker_dziala_od_zamkniecia_przelamania(kier):
    m1 = m15(UKLAD, kier)
    z = w_przykladzie("breaker", m1, kier, luka="nie")
    assert list(z.znane) == [koniec_minuty(13, 2)] and z.limit[0] == cena(70, kier)
    assert z.sl[0] == sl_za(m1, 20, 11, kier) and "luka" not in z.punkty
    # Without waiting for a gap already candle 12 may touch it.
    z = w_przykladzie("breaker", m15(zmien(n12=(73, 85, 69, 83)), kier), kier, luka="nie")
    assert list(z.znane) == [koniec_minuty(12, 2)]


@obie
def test_polowa_strefy_i_sl_za_breakerem(kier):
    m1 = m15(UKLAD, kier)
    z = w_przykladzie("breaker", m1, kier, wejscie="srodek")
    assert list(z.znane) == [koniec_minuty(14, 2)] and z.limit[0] == cena(61, kier)
    z = w_przykladzie("breaker", m1, kier, sl="blok")
    assert z.sl[0] == sl_za(m1, 52, 12, kier) and z.limit[0] == cena(70, kier)


@obie
def test_breaker_z_ruchem_i_pierwsza_luka(kier):
    """The falling candle 3 is [30, 48]. The first gap on it is [36, 43], known with the break; the next
    one, [45, 71], comes a candle later and changes nothing."""
    m1 = m15(UKLAD, kier)
    z = w_przykladzie("breaker", m1, kier, swieca="z_ruchem")
    assert list(z.znane) == [koniec_minuty(14, 2)] and z.limit[0] == cena(43, kier)
    strefa(z, 43, 36, kier)
    assert z.sl[0] == sl_za(m1, 20, 11, kier)
    # The stop behind the breaker goes behind the candle, not behind the part with the gap.
    assert w_przykladzie("breaker", m1, kier, swieca="z_ruchem", sl="blok").sl[0] == sl_za(m1, 30, 11, kier)
    z = w_przykladzie("breaker", m1, kier, swieca="z_ruchem", luka="nie")
    assert z.limit[0] == cena(48, kier)
    strefa(z, 48, 30, kier)


@obie
@pytest.mark.parametrize(("l2", "jest"), [(29.9, True), (30, False), (31, False)])
def test_bez_zejscia_pod_poprzedni_dolek_nie_ma_breakera(kier, l2, jest):
    m1 = m15(zmien(n6=(54, 70, 53, 68), n9=(35, 36, l2, 32), n10=(32, 45, 31.5, 44)), kier)
    for luka in ("tak", "nie"):
        assert len(w_przykladzie("breaker", m1, kier, luka=luka)) == jest
    # The break of structure is there all the same.
    assert len(w_przykladzie("struktura", m1, kier)) == 1


def test_liczy_sie_ostatni_dolek_przed_szczytem():
    # The dip to 10 in the quiet candles is no longer the last swing low, the one at 30 is.
    cicho = [*CICHO[:8], (60, 70, 10, 60), *CICHO[9:]]
    assert len(w_przykladzie("breaker", m15(UKLAD, cicho=cicho), 1, okno=12)) == 1
    # Without the swing at 30 the last one is that dip, and the new low is not below it.
    x = zmien(
        n3=(47, 48, 38, 44), n4=(44, 47, 37, 43), n5=(43, 55, 36, 54), n7=(68, 69, 35, 40), n8=(40, 41, 34, 35)
    )  # fmt: skip
    m1 = m15(x, cicho=cicho)
    assert len(w_przykladzie("struktura", m1, 1, okno=12)) == 1
    assert len(w_przykladzie("breaker", m1, 1, okno=12, luka="nie")) == 0


@obie
def test_dolek_w_swiecy_szczytu_nie_jest_poprzednim_dolkiem(kier):
    # Candle 6 is a high and, before that, a low at 25. The new low at 27 is compared with the one at 30.
    m1 = m15(zmien(n6=(54, 70, 25, 68), n9=(35, 36, 27, 28), n10=(28, 45, 27.5, 44)), kier)
    z = w_przykladzie("breaker", m1, kier, okno=4, swieca="z_ruchem", luka="nie")
    assert len(z) == 1 and list(z.pkt_c[0, :3]) == [cena(v, kier) for v in (30, 70, 27)]


@obie
def test_strefa_dotknieta_zanim_byla_znana_przepada(kier):
    # The third candle of the gap comes down to 69, into the breaker.
    m1 = m15(zmien(n12=(73, 85, 69, 83)), kier)
    assert len(w_przykladzie("breaker", m1, kier)) == 0
    m1 = m15(zmien(n12=(73, 85, 70, 83)), kier)
    assert len(w_przykladzie("breaker", m1, kier)) == 0
    m1 = m15(zmien(n12=(73, 85, 70.1, 83)), kier)
    assert len(w_przykladzie("breaker", m1, kier)) == 1


@obie
def test_luka_musi_zachodzic_na_breaker(kier):
    """Later gaps begin above the close of the break, so they never lie on the breaker."""
    # Candle 10 reaches 72: no gap at all. Then 70: only [70, 80], right above the breaker.
    for szczyt, dolek in ((72, 71), (70, 80)):
        m1 = m15(zmien(n10=(24, szczyt, 23, 44), n12=(73, 95, dolek, 93)), kier)
        z = w_przykladzie("breaker", m1, kier)
        assert len(z) == 0 and z.pominiete["bez luki"] == 1
        assert len(w_przykladzie("breaker", m1, kier, luka="nie")) == 1
    # From 60 they share [60, 70], so the zone ends there and not at 52.
    m1 = m15(zmien(n10=(24, 60, 23, 44), n12=(73, 95, 80, 93)), kier)
    strefa(w_przykladzie("breaker", m1, kier), 70, 60, kier)


@obie
def test_luka_sprzed_dolka_sie_nie_liczy(kier):
    """Candle 4 leaves the gap [48, 55] on the breaker [52, 70], but this belongs to the move before the
    low. After the low there is none."""
    x = zmien(
        n4=(33, 60, 32, 58), n5=(58, 62, 55, 60), n6=(60, 70, 52, 68), n9=(35, 50, 20, 24), n10=(24, 72, 23, 44)
    )  # fmt: skip
    m1 = m15(x, kier)
    s = zloz(m1, "M15")
    gi, gk, *_ = plynnosc.luki(s, plynnosc.bez_spreadu(s, m1), 1, 0.25)
    assert list(gi[gk == kier]) == [13 + 5]
    z = w_przykladzie("breaker", m1, kier)
    assert len(z) == 0 and z.pominiete["bez luki"] == 1
    assert len(w_przykladzie("breaker", m1, kier, luka="nie")) == 1


@obie
@pytest.mark.parametrize(("miedzy", "jest"), [(0, True), (1, False)])
def test_breaker_najdalej_piec_swiec_przed_szczytem(kier, miedzy, jest):
    # Only the first candle rises. One more falling candle pushes it six candles away from the high.
    x = [
        (55, 62, 54, 60), *[(60, 61, 47, 50)] * miedzy, (57, 58, 45, 47), (47, 48, 30, 33), (43, 44, 32, 33),
        (54, 55, 40, 43), (68, 70, 52, 54), *UKLAD[6:],
    ]  # fmt: skip
    z = w_przykladzie("breaker", m15(x, kier), kier, luka="nie")
    assert len(z) == jest
    if jest:
        strefa(z, 62, 54, kier)


@obie
@pytest.mark.parametrize(("dolek", "jest"), [(53, True), (48, False)])
def test_breaker_najwyzej_na_jeden_atr(kier, dolek, jest):
    m1 = m15(zmien(n6=(54, 70, dolek, 68)), kier)
    s = zloz(m1, "M15")
    assert 17 * P < atr(s.h, s.l, s.c, 14)[13 + 11] < 22 * P
    assert len(w_przykladzie("breaker", m1, kier, luka="nie")) == jest


@obie
@pytest.mark.parametrize(("szczyt", "jest"), [(72.9, True), (73, False), (78, False)])
def test_przelamanie_musi_zamknac_sie_nad_breakerem(kier, szczyt, jest):
    # Only the first candle rises and it reaches higher than the swing at 70. The break closes at 73.
    x = [
        (65, szczyt, 62, 70), (70, 70, 45, 47), (47, 48, 30, 33), (43, 44, 32, 33), (54, 55, 40, 43), (68, 70, 52, 54),
        *UKLAD[6:],
    ]  # fmt: skip
    m1 = m15(x, kier)
    assert len(w_przykladzie("struktura", m1, kier)) == 1
    assert len(w_przykladzie("breaker", m1, kier, luka="nie")) == jest


@obie
def test_strefa_breakera_dziala_48_swiec_i_ginie_po_zamknieciu_za_nia(kier):
    # Known on the close of candle 12. The low of 71 stays just above it.
    od = RANO - 5 * KWADRANS  # midnight: 48 candles later it is not the hour of the wide spread yet
    for ile, jest in ((47, True), (48, False)):
        m1 = m15([*UKLAD[:12], *[(75, 80, 71, 75)] * ile, (75, 76, 65, 74)], kier, od=od)
        z = w_przykladzie("breaker", m1, kier, waznosc=48)
        assert list(z.znane) == ([koniec_minuty(13 + ile, 2, od)] if jest else [])
        assert not jest or z.niewazne[0] == koniec_minuty(12 + 48, 15, od)


@obie
def test_za_bliski_sl_breakera_jest_policzony(kier):
    m1 = m15(UKLAD, kier)
    assert len(w_przykladzie("breaker", m1, kier, min_sl=51)) == 1
    z = w_przykladzie("breaker", m1, kier, min_sl=53)
    assert len(z) == 0 and z.pominiete[ZA_BLISKO] == 1


# --- ote ---


@obie
def test_ote_czeka_na_zniesieniu_ruchu_z_zamknietych_minut(kier):
    m1 = m15(UKLAD, kier)
    z = w_przykladzie("ote", m1, kier)
    # The highest price before the touch is 85, so the level is 85 - 0.705 x 65.
    assert list(z.znane) == [koniec_minuty(14, 2)] and z.limit[0] == cena(39.175, kier)
    assert (z.tp_typ[0], z.tp1[0]) == (CENA, cena(85, kier)) and z.sl[0] == sl_za(m1, 20, 11, kier)
    strefa(z, 85 - 0.62 * 65, 85 - 0.79 * 65, kier)
    assert list(z.pkt_c[0]) == [cena(v, kier) for v in (70, 20, 73, 85, 39.175)]
    t = [koniec_minuty(n, m) for n, m in ((6, 3), (9, 2), (11, 0), (12, 3), (14, 1))]
    assert list(z.pkt_t[0]) == t
    # 24 candles after the break: the close at 40 is not beyond the start of the move.
    assert z.niewazne[0] == koniec_minuty(11 + 24, 15)


@obie
def test_ote_zaraz_po_przelamaniu(kier):
    # On the close of the break the level is 74 - 0.705 x 54 = 35.93.
    for dolek, jest in ((35.94, False), (35.93, True)):
        z = w_przykladzie("ote", m15(DO_PRZELAMANIA, kier, minuty=[(73, 73, dolek, 60)]), kier)
        assert list(z.znane) == ([koniec_minuty(12, 1)] if jest else [])
        assert not jest or (z.limit[0] == cena(35.93, kier) and z.tp1[0] == cena(74, kier))


@obie
def test_cofniecie_przed_zamknieciem_przelamania_sie_nie_liczy(kier):
    # In candle 11 price goes back from 45 to 26, more than 70.5% of the move so far, and only then breaks.
    z = w_przykladzie("ote", m15(zmien(n11=(44, 74, 26, 73)), kier), kier)
    assert list(z.znane) == [koniec_minuty(14, 2)] and z.limit[0] == cena(39.175, kier)


@obie
def test_szczyt_ruchu_nie_obejmuje_minuty_dotkniecia_ani_pozniejszych(kier):
    """The trap: a finished chart shows a high that nobody could see when the order was filled."""
    # One minute goes to 90 and to 39. The level from before it was 39.175, afterwards it would be 40.65.
    for minuta in ((83, 90, 39, 60), (83, 90, 39, 90), (83, 83, 39, 39), (83, 140, 21, 140)):
        z = w_przykladzie("ote", m15(UKLAD[:12], kier, minuty=[minuta, (60, 150, 60, 150)]), kier)
        assert list(z.znane) == [koniec_minuty(13, 1)], minuta
        assert z.limit[0] == cena(39.175, kier) and z.tp1[0] == cena(85, kier)
    # When the minute does not come to the old level, the next one already waits at the new one.
    z = w_przykladzie("ote", m15(UKLAD[:12], kier, minuty=[(83, 90, 39.5, 60), (60, 60, 40.65, 50)]), kier)
    assert list(z.znane) == [koniec_minuty(13, 2)] and z.limit[0] == cena(40.65, kier)


@obie
def test_szczyt_z_minuty_dolka_nie_nalezy_do_ruchu(kier):
    """What came first inside that minute is unknown."""
    ceny = m15(DO_PRZELAMANIA, kier, minuty=[(73, 73, 35.93, 60)])
    i = np.searchsorted(ceny.t, koniec_minuty(9, 2))  # of two equal lows the last one counts
    skraj = ceny.h if kier > 0 else ceny.l
    assert (ceny.l if kier > 0 else ceny.h)[i] == cena(20, kier)
    skraj[i] = 1.1 + kier * 90 * P
    z = w_przykladzie("ote", ceny, kier)
    assert z.limit[0] == cena(35.93, kier) and z.tp1[0] == cena(74, kier)


def test_bez_zadnej_minuty_po_dolku_nie_ma_jeszcze_poziomu():
    # The low of the move comes in the very last minute of the break, so no minute of the move is closed.
    m1 = m15(zmien(n9=(35, 36, 25, 27))[:11], minuty=[(73, 80, 30, 78), (78, 79, 30, 40)])
    i = np.searchsorted(m1.t, koniec_minuty(12, 0)) - 1
    m1.l[i] = 1.1 + 19 * P
    z = w_przykladzie("ote", m1, 1)
    assert list(z.znane) == [koniec_minuty(12, 2)] and z.limit[0] == cena(80 - 0.705 * 61, 1)


@obie
def test_cele_ote(kier):
    m1 = m15(UKLAD, kier)
    z = w_przykladzie("ote", m1, kier, odch=0.27)
    assert (z.tp_typ[0], z.tp1[0]) == (CENA, cena(85 + 0.27 * 65, kier))
    z = w_przykladzie("ote", m1, kier, cel="ryzyko", odch=0.27)
    assert (z.tp_typ[0], z.tp1[0]) == (R, 2)


@obie
@pytest.mark.parametrize(("poziom", "od", "do"), [(50, 50, 79), (62, 62, 79), (79, 62, 79), (90, 62, 90)])
def test_strefa_ote_obejmuje_poziom_zlecenia(kier, poziom, od, do):
    z = w_przykladzie("ote", m15([*UKLAD[:13], (75, 76, 21, 40)], kier), kier, poziom=poziom)
    assert z.limit[0] == cena(85 - poziom / 100 * 65, kier)
    strefa(z, 85 - od / 100 * 65, 85 - do / 100 * 65, kier)
    assert z.strefa_od[0] <= z.limit[0] <= z.strefa_do[0]


@obie
def test_ote_ginie_po_zamknieciu_za_dolkiem_i_po_czasie(kier):
    stoi = [(75, 80, 60, 75)]
    for ile, jest in ((23, True), (24, False)):
        z = w_przykladzie("ote", m15([*DO_PRZELAMANIA, *stoi * ile, (75, 76, 21, 40)], kier), kier)
        assert len(z) == jest
    assert (
        len(w_przykladzie("ote", m15([*DO_PRZELAMANIA, *stoi * 5, (75, 76, 21, 40)], kier), kier, waznosc=5))
        == 0
    )
    # A second touch gives nothing, and a close below the start of the move ends the first.
    m1 = m15([*UKLAD, (40, 90, 38, 88), (88, 89, 30, 35), (35, 36, 18, 19)], kier)
    z = w_przykladzie("ote", m1, kier)
    assert list(z.znane) == [koniec_minuty(14, 2)] and z.niewazne[0] == koniec_minuty(17, 15)


# --- the hour of the wide spread ---


@obie
def test_minuty_szerokiego_spreadu_nie_wypelniaja_zlecenia(kier):
    """Candle 13 begins at 16:45 and comes to the breaker, the next four too. The first calm one is 18."""
    od = czas.z_ny("2024-01-16 16:45") - 26 * KWADRANS
    # A spike to 140 in this hour is not the end of the move either.
    for szczyt in (84, 140):
        m1 = m15([*UKLAD[:13], *[(75, szczyt, 30, 75)] * 4, (75, 76, 30, 40)], kier, od=od)
        for klocek, limit in (("breaker", 70), ("ote", 39.175)):
            z = w_przykladzie(klocek, m1, kier)
            assert list(z.znane) == [czas.z_ny("2024-01-16 18:02")] and z.limit[0] == cena(limit, kier)
        assert z.tp1[0] == cena(85, kier)


@obie
@pytest.mark.parametrize("szpilka", [3, 6, 9])
def test_szpilka_ze_spreadu_nie_tworzy_dolka_ani_szczytu(kier, szpilka):
    """The candle of L1, H or L2 stands between 17:00 and 18:00: it is no point of any pattern."""
    od = czas.z_ny("2024-01-16 17:00") - (13 + szpilka) * KWADRANS
    m1, poczatek = m15(UKLAD, kier, od=od), koniec_minuty(szpilka, 0, od)
    for klocek in ("breaker", "ote"):
        z = w_przykladzie(klocek, m1, kier)
        assert not ((z.pkt_t >= poczatek) & (z.pkt_t < poczatek + KWADRANS)).any(), klocek


# --- slow reference, minute by minute ---


@pytest.fixture(scope="module", params=[None, 5, 4], ids=["surowe", "5 miejsc", "4 miejsca"])
def losowe(request):
    m1 = bladzenie(OD, 80, 8, krok=0.0002)
    if request.param is None:
        return m1
    # Rounded prices bring equal highs and lows and candles that close where they opened. Then holes.
    g = np.random.default_rng(request.param)
    zostaje = g.random(len(m1)) > 0.03
    for i in g.integers(0, len(m1), 20):
        zostaje[i : i + int(g.integers(5, 600))] = False
    return replace(
        m1, t=m1.t[zostaje], zakaz=m1.zakaz[zostaje], **{n: getattr(m1, n)[zostaje].round(request.param) for n in "ohlc"}
    )  # fmt: skip


@pytest.fixture(scope="module")
def wolno(losowe):
    pamiec = {}

    def daj(interwal):
        if interwal not in pamiec:
            pamiec[interwal] = Wolno(losowe, interwal)
        return pamiec[interwal]

    return daj


def _luki(w, k, korpus):
    """(third candle, near edge, far edge) of every gap in direction k, in order of the third candle."""
    s, dobrze, zle, krok = w.s, w.zle(-k), w.zle(k), w.s.znane[0] - w.s.t[0]
    for i in range(2, len(s)):
        a = w.a[i - 2]
        if not {i - 2, i - 1, i} <= w.h.keys() or s.t[i] - s.t[i - 2] != 2 * krok or np.isnan(a):
            continue
        daleko, blisko, cialo = dobrze[i - 2][0], zle[i][0], k * (s.c[i - 1] - s.o[i - 1])
        if cialo > 0 and cialo >= korpus * a - 1e-9 and k * (blisko - daleko) >= 0.25 * a - 1e-9:
            yield i, blisko, daleko


def _breakery(w, m1, korpus, luka, swieca, sl):
    s, wynik = w.s, set()
    luki = {k: list(_luki(w, k, korpus)) for k in (1, -1)}
    swingi = {k: w.swingi(-k) for k in (1, -1)}
    for b, j, e, k in _przelamania_wzorcowe(w, "mss", korpus):
        zle, dobre = w.zle(k), w.zle(-k)
        l2, t2 = zle[e]
        przed = [q for q, potw in swingi[k] if q < j and s.znane[potw] <= t2]
        if not przed or k * (zle[przed[-1]][0] - l2) <= 1e-9:
            continue
        znak = k if swieca == "przeciwna" else -k
        kolor = [q for q in range(max(0, j - 5), j + 1) if q in w.h and znak * (s.c[q] - s.o[q]) > 1e-9]
        if not kolor:
            continue
        blisko, daleko = dobre[kolor[-1]][0], zle[kolor[-1]][0]
        za = l2 if sl == "dolek" else daleko
        if k * (blisko - daleko) > w.a[b] + 1e-9 or k * (s.c[b] - blisko) <= 1e-9:
            continue
        znany = b
        if luka == "tak":
            for i, lb, ld in luki[k]:
                gora, dol = min(k * lb, k * blisko), max(k * ld, k * daleko)
                if i - 2 >= e and i <= b + 1 and gora - dol > 1e-9:
                    break
            else:
                continue
            blisko, daleko, znany = k * gora, k * dol, max(i, b)
            if znany > b and k * (zle[znany][0] - blisko) <= 1e-9:
                continue
        od = int(s.znane[znany])
        do = int(czas.dodaj_minuty_rynku(np.array([od]), 48 * (s.znane[0] - s.t[0]) // 60)[0])
        if t := _powrot_wzorcowy(w, m1, k, od, do, blisko, daleko, znany):
            wynik.add((t, k, round(blisko, 7), round(daleko, 7), round(za - k * BUFOR * w.a[znany], 7)))
    return wynik


@pytest.mark.parametrize("interwal", ["H1", "M15"])
@pytest.mark.parametrize(
    ("luka", "swieca", "sl", "korpus"),
    [("tak", "przeciwna", "dolek", 0.5), ("nie", "przeciwna", "blok", 1), ("tak", "z_ruchem", "blok", 0.5), ("nie", "z_ruchem", "dolek", 0.5)],
)  # fmt: skip
def test_breaker_zgadza_sie_z_wolnym_wzorcem(losowe, wolno, interwal, luka, swieca, sl, korpus):
    wzor = _breakery(wolno(interwal), losowe, korpus, luka, swieca, sl)
    z = zdarzenia("breaker", losowe, interwal, luka=luka, swieca=swieca, sl=sl, korpus=korpus, min_sl=0)
    blisko, daleko = (np.where((z.kier > 0) == g, z.strefa_do, z.strefa_od) for g in (True, False))
    wynik = {
        (int(t), int(k), *(round(float(x), 7) for x in ceny))
        for t, k, *ceny in zip(z.znane, z.kier, blisko, daleko, z.sl, strict=True)
    }
    assert wynik == wzor and len(z) == len(wzor) and np.array_equal(z.limit, blisko)
    assert len(wzor) >= (3 if interwal == "H1" else 15)


@pytest.mark.parametrize("interwal", ["H1", "M15"])
@pytest.mark.parametrize(("poziom", "korpus", "waznosc"), [(70.5, 1, 24), (50, 0.5, 60)])
def test_ote_zgadza_sie_z_wolnym_wzorcem(losowe, wolno, interwal, poziom, korpus, waznosc):
    w, m1, wzor = wolno(interwal), losowe, set()
    s = w.s
    krok = int(s.znane[0] - s.t[0]) // 60
    for b, _, e, k in _przelamania_wzorcowe(w, "mss", korpus):
        start, t0 = w.zle(k)[e]
        koniec = int(czas.dodaj_minuty_rynku(s.znane[b : b + 1], waznosc * krok)[0])
        za = [int(s.znane[q]) for q in range(b + 1, len(s)) if k * (s.c[q] - start) < -1e-9]
        koniec = min([koniec, *za[:1]])
        dobry, zly = (m1.h, m1.l) if k > 0 else (m1.l, m1.h)
        po_dolku = np.searchsorted(m1.t, t0) + 1
        for i in range(np.searchsorted(m1.t, s.znane[b]), np.searchsorted(m1.t, koniec)):
            if not w.ok[i]:
                continue
            przed = np.flatnonzero(w.ok[po_dolku:i]) + po_dolku  # only minutes that are over
            if not len(przed):
                continue
            szczyt = k * (k * dobry[przed]).max()
            limit = szczyt - poziom / 100 * (szczyt - start)
            if k * (zly[i] - limit) <= 1e-9:
                sl = start - k * BUFOR * w.a[b]
                wzor.add((int(m1.t[i]) + 60, k, round(limit, 9), round(sl, 9), round(szczyt, 9), koniec))
                break
    z = zdarzenia("ote", m1, interwal, poziom=poziom, korpus=korpus, waznosc=waznosc, min_sl=0)
    wynik = {
        (int(t), int(k), round(float(x), 9), round(float(y), 9), round(float(v), 9), int(n))
        for t, k, x, y, v, n in zip(z.znane, z.kier, z.limit, z.sl, z.tp1, z.niewazne, strict=True)
    }
    assert wynik == wzor and len(z) == len(wzor)
    assert len(wzor) >= (3 if interwal == "H1" else 20)


# --- what is known and when ---


# Prices with holes and equal highs are enough here; whole ones on H1 are in `test_wiedza.py`.
dziurawe = pytest.mark.parametrize("losowe", [5], ids=["5 miejsc"], indirect=True)


@dziurawe
@pytest.mark.parametrize("interwal", ["M5", "H4"])
@pytest.mark.parametrize(("klocek", "p"), WARIANTY, ids=lambda x: x if isinstance(x, str) else str(len(x)))
def test_na_innych_interwalach_nic_nie_przychodzi_przed_czasem(losowe, klocek, p, interwal):
    k = REJESTR[klocek]
    p = k.ustawienia(p)
    pelne = k.zdarzenia(zloz(losowe, interwal), losowe, p)
    g = np.random.default_rng(3)
    chwile = set(g.choice(losowe.t, 25).tolist())
    if len(pelne):
        t = np.r_[pelne.znane, pelne.niewazne, pelne.pkt_t[:, -2]]
        chwile |= {int(x) + d for x in g.choice(t, 25) for d in (-60, 0, 60)}
    for t in sorted(chwile):
        m1 = losowe.do(t)
        obciete = k.zdarzenia(zloz(m1, interwal), m1, p)
        assert not (obciete.znane > t).any() and pelne.rowne_do(obciete, t), t


@dziurawe
@pytest.mark.parametrize(("klocek", "p"), WARIANTY, ids=lambda x: x if isinstance(x, str) else str(len(x)))
def test_zlecenie_nie_zalezy_od_przebiegu_minuty_dotkniecia(losowe, klocek, p):
    """The touch replaced by made-up minutes, as in the guard: a deep one, a shallow one, one that comes
    back. The order has to be the same to the last bit, because it stood there before."""
    k = REJESTR[klocek]
    p = k.ustawienia(p)
    z = k.zdarzenia(zloz(losowe, "M15"), losowe, p)
    assert len(z) >= 5
    for e in np.random.default_rng(1).choice(len(z), min(len(z), 25), replace=False):
        t, limit, kier = int(z.znane[e]) - 60, float(z.limit[e]), int(z.kier[e])
        for gleboko, wraca in DOTYKI:
            d = _z_dotykiem(losowe.do(t), t, limit, kier, gleboko, wraca)
            # As high as price can get, in the minute of the touch itself.
            wysoko = replace(d, **{"h" if kier > 0 else "l": np.r_[(d.h if kier > 0 else d.l)[:-1], limit + kier * 0.05]})  # fmt: skip
            for x in (d, wysoko):
                y = k.zdarzenia(zloz(x, "M15"), x, p)
                m = np.flatnonzero((y.znane == t + 60) & (y.kier == kier) & (y.limit == limit))
                assert len(m) >= 1
                for pole in ("sl", "tp_typ", "tp1", "strefa_od", "strefa_do"):
                    assert getattr(z, pole)[e] in getattr(y, pole)[m], pole


@dziurawe
@pytest.mark.parametrize(("klocek", "p"), WARIANTY, ids=lambda x: x if isinstance(x, str) else str(len(x)))
def test_straznik_przyszlosci_przepuszcza_strategie_z_klockiem(losowe, klocek, p):
    s = wczytaj({
        "format": 1, "nazwa": "x", "uzasadnienie": "x",
        "kontekst": [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 2, "wolna": 3}}],
        "sygnal": {"klocek": klocek, "interwal": "M15", "ustawienia": p}, "potwierdzenie": [],
        "waznosc": {"swiece": 1, "interwal": "M15"}, "godziny": [], "sl": {"typ": "sygnal"}, "tp": {"typ": "sygnal"},
    })  # fmt: skip
    r = Rynek(losowe)
    w = wersje([s], r)
    assert len(w[0].plan.zlecenia)
    sprawdz(w, r)


@pytest.mark.parametrize("klocek", ["breaker", "ote"])
def test_cel_na_plynnosci_lezy_przed_cena_i_dosc_daleko(losowe, klocek):
    p = {"korpus": 0.5, "min_sl": 0, **({"luka": "nie"} if klocek == "breaker" else {})}
    wszystkie = zdarzenia(klocek, losowe, "M15", **p)
    znane = {(int(t), float(x)) for t, x in zip(wszystkie.znane, wszystkie.limit, strict=True)}
    ile = []
    for min_rr in (1, 5):
        z = zdarzenia(klocek, losowe, "M15", **p, cel="plynnosc", min_rr=min_rr)
        ile.append(len(z))
        assert {(int(t), float(x)) for t, x in zip(z.znane, z.limit, strict=True)} <= znane
        assert (z.tp_typ == CENA).all()
        assert (z.kier * (z.tp1 - z.limit) >= min_rr * z.kier * (z.limit - z.sl) - 1e-9).all()
        assert z.pominiete["bez celu na płynności"] == len(wszystkie) - len(z)
    assert ile[0] >= 5 and ile[0] > ile[1]


# --- the rest ---


@pytest.mark.parametrize("minut", [0, 1, 15, 45, 100, 1500, 6000])
def test_krotkie_dane_nie_przewracaja_klockow(minut):
    m1 = bladzenie(czas.z_ny("2024-03-06 11:07"), 8, 8, krok=0.0002)  # the middle of a week and of a candle
    m1 = m1.do(int(m1.t[0]) + minut * 60)
    for klocek in ("breaker", "ote"):
        k = REJESTR[klocek]
        for p in k.parametry:
            for wartosc in [o for o, _ in p.opcje] or [p.min, p.maks]:
                ustawienia = k.ustawienia({p.klucz: wartosc})
                for interwal in ("M15", "D"):
                    z = k.zdarzenia(zloz(m1, interwal), m1, ustawienia)
                    assert (z.znane <= m1.wiedza_do).all()


def test_warianty_maja_kazda_opcje():
    for klocek in ("breaker", "ote"):
        k = REJESTR[klocek]
        uzyte = [k.ustawienia(p) for x, p in WARIANTY if x == klocek]
        for p in k.parametry:
            assert {o for o, _ in p.opcje} <= {u[p.klucz] for u in uzyte}, p.klucz


def test_kazde_ustawienie_zmienia_opis():
    stale = {"swing", "min_sl"}  # said elsewhere or only in the settings, as in the other blocks
    inne = {"okno": 30, "korpus": 2, "waznosc": 30, "poziom": 62, "odch": 0.27, "min_rr": 3}
    for klocek in ("breaker", "ote"):
        k = REJESTR[klocek]

        def opis(k=k, **p):
            u = k.ustawienia(p)
            return k.opis(u), k.opis_poziomu("sl", u), k.opis_poziomu("tp", u)

        for p in k.parametry:
            for wartosc in [o for o, _ in p.opcje if o != p.domyslna] or [inne.get(p.klucz)]:
                obok = {"cel": "plynnosc"} if p.klucz == "min_rr" else {}
                if p.klucz not in stale:
                    assert opis(**{p.klucz: wartosc}, **obok) != opis(**obok), (klocek, p.klucz, wartosc)
            assert p.podpowiedz or p.klucz == "swing", p.klucz


def test_opis_podaje_takze_stale_reguly():
    k = REJESTR["breaker"]
    unicorn, sam = (k.opis(k.ustawienia({"luka": x})) for x in ("tak", "nie"))
    assert "0.25 × ATR(14)" in unicorn and "świecę po przełamaniu" in unicorn
    assert "luka" not in sam and "FVG" not in sam
    for x in (unicorn, sam):
        assert "do 5 świec" in x and "najwyżej 1 × ATR(14)" in x and "48 świec" in x
    k = REJESTR["ote"]
    assert "70.5%" in k.opis(k.ustawienia({})) and "24 świece po przełamaniu" in k.opis(k.ustawienia({}))
    assert k.opis_poziomu("tp", k.ustawienia({})) == "koniec ruchu przed cofnięciem"
