"""ICT blocks `otwarcie` and `cisd`: examples and traps from docs/moduly/ict.md, long and mirrored short."""

import datetime as dt
from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen
from test_harmoniczne import OD
from test_price_action import zdarzenia
from warianty_ict_b import WARIANTY

from tester import czas
from tester.klocki import REJESTR
from tester.klocki.narzedzia import ZA_BLISKO, atr
from tester.silnik.stale import CENA, R
from tester.swiece import zloz

P = 1e-4


def minuty(od, ile):
    """Consecutive minutes of open market from `od`, as offsets from it."""
    tydzien, reszta = np.divmod(czas.minuty_rynku(np.array([od]))[0] + np.arange(ile), 5 * 1440)
    lokalny = tydzien * czas.TYDZIEN + reszta * 60 - czas.PRZESUNIECIE_DOBY - 3 * czas.DOBA
    return (czas.z_lokalnego(lokalny) - od) // 60


def a14(m1, interwal, chwila):
    s = zloz(m1, interwal)
    return atr(s.h, s.l, s.c, 14)[np.searchsorted(s.znane, chwila, side="right") - 1]


def bez_minut(m1, maska):
    return replace(m1, **{n: getattr(m1, n)[~maska] for n in ("t", "o", "h", "l", "c", "zakaz")})


# --- otwarcie ---

DZIEN = "2024-01-17"
SPOKOJNA_DOBA = [(4, 130), (12, 70), (24, 100)]  # 60 pips high, so ATR(14) of D is 60 as well


def g(tekst):
    """Hours from 17:00 New York."""
    godz, minuta = map(int, tekst.split(":"))
    return (godz + 7) % 24 + minuta / 60


def dzien(*punkty, kier=1, data=DZIEN, wieczor=(), jutro=()):
    """15 quiet days, then a day that is at 100 until the first point: (clock in New York, pips)."""
    od = czas.z_ny(f"{dt.date.fromisoformat(data) - dt.timedelta(22)} 17:00")  # 15 days of trading earlier
    pkt = [(0, 100), *((24 * d + h, c) for d in range(15) for h, c in SPOKOJNA_DOBA)]
    pkt += [(24 * 15 + g(h), c) for h, c in (*wieczor, *punkty)]
    pkt += [(24 * 16 + g(h), c) for h, c in jutro]
    h, c = np.array(pkt).T
    x = 1.11 + kier * P * (np.interp(np.arange(round(max(24 * 16, h[-1]) * 60) + 1), h * 60, c) - 100)
    o, z = x[:-1], x[1:]
    ceny = np.column_stack([o, np.maximum(o, z), np.minimum(o, z), z])
    return m1_z_cen(od, ceny, minuty=minuty(od, len(ceny)))


def cena(pipsy, kier=1):
    return pytest.approx(1.11 + kier * P * (pipsy - 100), abs=1e-9)


def chwila(tekst, data=DZIEN):
    return czas.z_ny(f"{data} {tekst}")


def judas(m1, interwal="M5", data=DZIEN, **p):
    """Events of the last day."""
    z = zdarzenia("otwarcie", m1, interwal, **{"min_sl": 0, **p})
    return z.wybierz(z.znane > chwila("00:00", data))


# Down to 88 at 2:10, back over 100 in the candle that closes at 2:35.
PRZYKLAD = [("00:00", 100), ("02:10", 88), ("02:35", 101)]


@pytest.mark.parametrize("kier", [1, -1])
def test_falszywy_ruch_od_polnocy(kier):
    m1 = dzien(*PRZYKLAD, kier=kier)
    z = judas(m1)
    assert list(z.kier) == [kier] and list(z.znane) == [chwila("02:35")]
    assert [z.strefa_od[0], z.strefa_do[0]] == [cena(v, kier) for v in ((88, 100) if kier > 0 else (100, 88))]
    assert z.sl[0] == pytest.approx(1.11 - kier * (12 * P + 0.1 * a14(m1, "M5", z.znane[0])), abs=1e-9)
    assert (z.tp_typ[0], z.tp1[0]) == (R, 2) and np.isnan(z.limit[0])
    assert z.niewazne[0] == chwila("17:00")
    assert z.punkty == ("otwarcie", "skraj", "powrót")
    assert list(z.pkt_t[0]) == [chwila("00:00"), chwila("02:10"), chwila("02:30")]
    assert list(z.pkt_c[0]) == [cena(100, kier), cena(88, kier), cena(101, kier)]


@pytest.mark.parametrize("kier", [1, -1])
def test_falszywy_ruch_od_0830(kier):
    m1 = dzien(("08:30", 100), ("09:10", 88), ("09:35", 101), kier=kier)
    z = judas(m1, od="0830", godzin=3)
    assert list(z.kier) == [kier] and list(z.znane) == [chwila("09:35")] and z.niewazne[0] == chwila("17:00")
    assert len(judas(m1)) == 0  # nothing happened in the five hours after midnight
    assert len(judas(dzien(*PRZYKLAD, kier=kier), od="0830")) == 0


@pytest.mark.parametrize("kier", [1, -1])
def test_pierwsza_strona_wyznacza_jedyny_kierunek_dnia(kier):
    z = judas(dzien(("00:00", 100), ("01:00", 110), *PRZYKLAD[1:], kier=kier))
    # The move up was the false one: the first close below 100 is known at 1:35.
    assert list(z.kier) == [-kier] and list(z.znane) == [chwila("01:35")] and z.pkt_c[0, 1] == cena(110, kier)
    # A smaller move up is not a side yet.
    z = judas(dzien(("00:00", 100), ("01:00", 108), *PRZYKLAD[1:], kier=kier))
    assert list(z.kier) == [kier] and list(z.znane) == [chwila("02:35")]


@pytest.mark.parametrize(
    "dalej", [[("03:30", 40), ("05:00", 102)], [("03:30", 170)], [("03:00", 80), ("03:30", 103)]]
)
def test_dalszy_ciag_dnia_nie_zmienia_zdarzenia(dalej):
    """The side and the extreme are read as they were at the close, not from the finished day."""
    wzor = judas(dzien(*PRZYKLAD))
    z = judas(dzien(*PRZYKLAD, *dalej))
    assert len(z) == 1 and z.rowne_do(wzor, chwila("02:35")) and z.pkt_c[0, 1] == cena(88)


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize(("dolek", "jest"), [(91.1, 0), (91, 1), (70, 1), (69.9, 0), (69, 0)])
def test_progi_falszywego_ruchu(dolek, jest, kier):
    m1 = dzien(("00:00", 100), ("02:10", dolek), ("02:35", 101), kier=kier)
    assert len(judas(m1)) == jest
    assert len(judas(m1, min_odejscie=0.1, maks_odejscie=0.6)) == 1


def test_zbyt_daleki_ruch_liczy_sie_takze_w_swiecy_powrotu():
    assert len(judas(dzien(*PRZYKLAD[:2], ("02:31", 90), ("02:32", 71), ("02:34", 101)))) == 1
    assert len(judas(dzien(*PRZYKLAD[:2], ("02:31", 90), ("02:32", 69), ("02:34", 101)))) == 0


def test_powrot_najpozniej_po_tylu_godzinach():
    o_piatej = dzien(*PRZYKLAD[:2], ("04:55", 99), ("05:00", 101))
    assert list(judas(o_piatej).znane) == [chwila("05:00")] and len(judas(o_piatej, godzin=4)) == 0
    po_piatej = dzien(*PRZYKLAD[:2], ("05:00", 99), ("05:05", 101))
    assert len(judas(po_piatej)) == 0 and list(judas(po_piatej, godzin=6).znane) == [chwila("05:05")]


def test_powrot_musi_zamknac_sie_za_otwarciem():
    m1 = dzien(
        *PRZYKLAD[:2],
        ("02:30", 95),
        ("02:33", 103),
        ("02:35", 99.9),
        ("02:40", 100),
        ("02:44", 99.5),
        ("02:50", 101),
    )
    assert list(judas(m1).znane) == [chwila("02:50")]


def test_minuta_w_obie_strony_kasuje_dzien():
    m1 = dzien(*PRZYKLAD)
    i = np.searchsorted(m1.t, chwila("00:30"))
    h, l = m1.h.copy(), m1.l.copy()
    h[i] = 1.11 + 9.5 * P
    assert list(judas(replace(m1, h=h)).kier) == [-1]
    l[i] = 1.11 - 9.5 * P
    assert len(judas(replace(m1, h=h, l=l))) == 0
    assert list(judas(replace(m1, l=l)).kier) == [1]


def test_otwarcie_spoznione_najwyzej_o_piec_minut():
    m1 = dzien(("00:10", 100), *PRZYKLAD[1:])
    for pierwsza, jest in (("00:05", 1), ("00:06", 0)):
        dziura = (m1.t >= chwila("00:00")) & (m1.t < chwila(pierwsza))
        z = judas(bez_minut(m1, dziura))
        assert len(z) == jest
        if jest:
            assert z.pkt_t[0, 0] == chwila(pierwsza)
    # The time to come back runs from midnight, not from the late first minute.
    m1 = dzien(("00:10", 100), PRZYKLAD[1], ("05:00", 99), ("05:05", 101))
    assert len(judas(bez_minut(m1, (m1.t >= chwila("00:00")) & (m1.t < chwila("00:05"))))) == 0


def test_otwarcie_jest_znane_po_zamknieciu_swojej_minuty():
    m1 = dzien(("00:00", 100), ("00:01", 88), ("00:03", 101), ("04:00", 101))
    z = judas(m1)
    # The very first minute already is the false move; the candle that holds it can be the return.
    assert list(z.znane) == [chwila("00:05")] and z.pkt_c[0, 0] == cena(100)
    for t in ("00:00", "00:01", "00:04"):
        assert len(judas(m1.do(chwila(t)))) == 0
    assert len(judas(m1.do(chwila("00:05")))) == 1


def test_atr_pochodzi_z_doby_zamknietej_przed_otwarciem():
    # The evening before midnight belongs to the same day and is twice as high as an ordinary one.
    for dolek, jest in ((91, 1), (69, 0)):
        m1 = dzien(
            ("00:00", 100), ("02:10", dolek), ("02:35", 101), ("12:00", 180), wieczor=[("20:00", 160), ("22:00", 40)]
        )  # fmt: skip
        assert len(judas(m1)) == jest, dolek
    # Without a closed ATR there is no threshold.
    m1 = dzien(*PRZYKLAD)
    krotkie = bez_minut(m1, m1.t < m1.t[0] + 5 * czas.DOBA)
    assert len(judas(krotkie)) == 0


@pytest.mark.parametrize("data", ["2024-03-08", "2024-03-11", "2024-11-01", "2024-11-04"])
def test_zmiana_czasu_nie_przesuwa_godziny(data):
    z = judas(dzien(*PRZYKLAD, data=data), data=data)
    assert list(z.znane) == [chwila("02:35", data)] and z.niewazne[0] == chwila("17:00", data)
    assert z.pkt_t[0, 0] == chwila("00:00", data)


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize(("skraj", "jest"), [(90, 1), (88, 0), (87, 0)])
def test_sesja_wymaga_zejscia_za_zakres_azji(skraj, jest, kier):
    wieczor = [("19:00", 80), ("20:00", 100), ("22:00", skraj), ("23:00", 100)]  # 19:00 is before Asia
    m1 = dzien(*PRZYKLAD, kier=kier, wieczor=wieczor)
    assert len(judas(m1, sesja="tak")) == jest and len(judas(m1)) == 1


@pytest.mark.parametrize(("skraj", "jest"), [(90, 1), (87, 0)])
def test_sesja_od_0830_patrzy_na_londyn(skraj, jest):
    # 85 at 1:00 and at 6:00 is outside 2:00-5:00.
    noc = [
        ("00:00", 100),
        ("01:00", 85),
        ("02:00", 100),
        ("03:00", skraj),
        ("05:00", 100),
        ("06:00", 85),
        ("07:00", 100),
    ]
    m1 = dzien(*noc, ("08:30", 100), ("09:10", 88), ("09:35", 101))
    assert len(judas(m1, od="0830", sesja="tak")) == jest and len(judas(m1, od="0830")) == 1


@pytest.mark.parametrize(("minut", "jest"), [(120, 1), (119, 0)])
def test_dziurawa_sesja_nie_daje_zdarzenia(minut, jest):
    m1 = dzien(*PRZYKLAD, wieczor=[("20:00", 100), ("21:00", 90), ("22:00", 100)])
    azja = chwila("00:00") - 4 * 3600
    dziura = (m1.t >= azja + minut * 60) & (m1.t < chwila("00:00"))
    assert len(judas(bez_minut(m1, dziura), sesja="tak")) == jest


def test_o_sesji_decyduje_pierwszy_powrot():
    # The first return comes before Asia's low at 89 is taken, the second one after.
    wieczor = [("20:00", 100), ("22:00", 89), ("23:00", 100)]
    m1 = dzien(("00:00", 100), ("01:00", 90), ("01:30", 101), ("02:10", 86), ("02:35", 101), wieczor=wieczor)
    assert len(judas(m1, sesja="tak")) == 0 and list(judas(m1).znane) == [chwila("01:30")]


def test_zdarzenie_ginie_po_zamknieciu_za_skrajem():
    # A wick below 88 inside one candle is not enough.
    m1 = dzien(
        *PRZYKLAD, ("03:00", 90), ("03:02", 86), ("03:05", 90), ("04:00", 90), ("04:05", 87.5), ("05:00", 101)
    )
    z = judas(m1)
    assert list(z.niewazne) == [chwila("04:05")]


@pytest.mark.parametrize(
    ("interwal", "powrot", "jest"),
    [
        ("M5", "16:45", 1),
        ("M5", "16:50", 0),  # a candle made only of the wide spread
        ("H1", "17:00", 0),  # over the moment it became known
        ("M5", "18:10", 0),
    ],
)
def test_powrot_tylko_przed_godzina_szerokiego_spreadu(interwal, powrot, jest):
    dol = [("08:30", 100), ("09:10", 88), ("16:40", 95)]
    if powrot < "18":
        m1 = dzien(*dol, ("16:59" if powrot == "17:00" else powrot, 101))
    else:
        m1 = dzien(*dol, jutro=[("18:05", 95), (powrot, 101), ("20:00", 101)])
    z = judas(m1, interwal, od="0830", godzin=12)
    assert list(z.znane) == [chwila(powrot)] * jest


def test_szpilka_z_rozszerzonego_spreadu_nie_jest_falszywym_ruchem():
    m1 = dzien(("08:30", 100), ("16:46", 100), ("16:48", 85), ("16:50", 101))
    assert len(judas(m1, od="0830", godzin=12)) == 0


def test_za_bliski_sl_jest_policzony():
    m1 = dzien(*PRZYKLAD)
    z = zdarzenia("otwarcie", m1, "M5", min_sl=20)
    assert len(z.wybierz(z.znane > chwila("00:00"))) == 0 and z.pominiete[ZA_BLISKO] >= 1
    assert len(judas(m1, min_sl=12)) == 1


def test_sprzeczne_progi_i_opis():
    k = REJESTR["otwarcie"]
    with pytest.raises(ValueError, match="fałszywy ruch"):
        k.ustawienia({"min_odejscie": 0.6})
    opis = k.opis(k.ustawienia({}))
    assert "00:00 NY" in opis and "0.15" in opis and "5 godzin po otwarciu" in opis and "16:45" not in opis
    assert "20:00–00:00" not in opis and "20:00–00:00" in k.opis(k.ustawienia({"sesja": "tak"}))
    pozno = k.opis(k.ustawienia({"od": "0830", "sesja": "tak", "godzin": 9}))
    assert "08:30 NY" in pozno and "02:00–05:00" in pozno and "przed 16:45 NY" in pozno
    assert k.role == ("kontekst", "sygnal", "potwierdzenie") and not k.kontekst_bez_strefy


# --- cisd ---

START = "2024-01-16 01:00"
SERIA = [(45, 51, 44, 50), (50, 52, 40, 42), (42, 44, 30, 32), (32, 33, 20, 24)]
ODBICIE = [(24, 38, 22, 36), (36, 55, 35, 53)]
POWROT = (53, 54, 48, 52)


def swiece(*x, kier=1, od=START, minut=15, tlo=45):
    """14 candles 20 pips high, then the given ones. The low (for a short the high) comes in the second minute."""
    od, ceny = czas.z_ny(od), []
    for o, h, l, c in (*[(tlo, tlo + 10, tlo - 10, tlo)] * 14, *x):
        ceny += [(o, o, o, o), (o, o, l, l), (l, h, l, h), (h, h, c, c), *[(c, c, c, c)] * (minut - 4)]
    ceny = [(o, h, l, c) if kier > 0 else (-o, -l, -h, -c) for o, h, l, c in ceny]
    return m1_z_cen(od, 1.1 + P * np.array(ceny, float), minuty=minuty(od, len(ceny)))


def pips(v, kier=1):
    return pytest.approx(1.1 + kier * v * P, abs=1e-9)


def cisd(m1, interwal="M15", **p):
    return zdarzenia("cisd", m1, interwal, **{"min_sl": 0, **p})


def zamkniecie(m1, nr, interwal="M15"):
    """Close of the given candle, counted from 1 after the quiet ones."""
    return zloz(m1, interwal).znane[13 + nr]


@pytest.mark.parametrize("kier", [1, -1])
def test_cisd_na_zamknieciu_nad_otwarciem_serii(kier):
    m1 = swiece(*SERIA, *ODBICIE, kier=kier)
    z = cisd(m1)
    assert list(z.kier) == [kier] and list(z.znane) == [zamkniecie(m1, 6)]
    assert [z.strefa_od[0], z.strefa_do[0]] == [pips(v, kier) for v in ((20, 50) if kier > 0 else (50, 20))]
    assert z.sl[0] == pytest.approx(1.1 + kier * (20 * P - 0.1 * a14(m1, "M15", z.znane[0])), abs=1e-9)
    assert (z.tp_typ[0], z.tp1[0]) == (R, 2) and np.isnan(z.limit[0])
    assert z.niewazne[0] == z.znane[0] + 120 * 900  # 120 candles, no weekend on the way
    assert z.punkty == ("seria", "skraj", "zamknięcie za poziomem") and list(z.pkt_c[0]) == [
        pips(v, kier) for v in (50, 20, 53)
    ]


@pytest.mark.parametrize("kier", [1, -1])
def test_cisd_od_ostatniej_swiecy_serii(kier):
    m1 = swiece(*SERIA, *ODBICIE, kier=kier)
    z = cisd(m1, poziom="ostatnia")
    assert list(z.znane) == [zamkniecie(m1, 5)] and (z.strefa_do if kier > 0 else z.strefa_od)[0] == pips(
        32, kier
    )


@pytest.mark.parametrize("kier", [1, -1])
def test_cisd_dlugosc_serii_i_sam_knot(kier):
    m1 = swiece(*SERIA, *ODBICIE, kier=kier)
    assert len(cisd(m1, min_serii=3)) == 1 and len(cisd(m1, min_serii=4)) == 0
    assert len(cisd(swiece(*SERIA, ODBICIE[0], (36, 55, 35, 49), kier=kier))) == 0
    assert len(cisd(swiece(*SERIA, ODBICIE[0], (36, 55, 35, 50), kier=kier))) == 0  # at the level, not beyond


@pytest.mark.parametrize("kier", [1, -1])
def test_cisd_zlecenie_na_poziomie(kier):
    m1 = swiece(*SERIA, *ODBICIE, POWROT, kier=kier)
    z = cisd(m1, wejscie="poziom")
    assert list(z.znane) == [zamkniecie(m1, 6) + 120] and list(z.limit) == [pips(50, kier)]
    assert z.sl[0] == pytest.approx(1.1 + kier * (20 * P - 0.1 * a14(m1, "M15", zamkniecie(m1, 6))), abs=1e-9)
    assert z.niewazne[0] == zamkniecie(m1, 6) + 24 * 900 and z.punkty == (
        "seria",
        "skraj",
        "zamknięcie za poziomem",
        "powrót",
    )
    assert len(cisd(swiece(*SERIA, *ODBICIE, (53, 54, 50.5, 52), kier=kier), wejscie="poziom")) == 0


def test_cisd_zlecenie_czeka_tyle_swiec():
    for ile, jest in ((2, 1), (3, 0)):
        m1 = swiece(*SERIA, *ODBICIE, *[(53, 54, 51, 53)] * ile, POWROT)
        assert len(cisd(m1, wejscie="poziom", waznosc=3)) == jest


def test_cisd_zlecenia_nie_wypelnia_szpilka_ze_spreadu():
    spokoj, szpilka = (53, 54, 51, 53), (53, 54, 40, 53)
    # The signal closes at 16:45, and the next five candles are the time of a wide spread.
    m1 = swiece(*SERIA, *ODBICIE, szpilka, *[spokoj] * 4, (53, 54, 49, 53), od="2024-01-16 11:45")
    z = cisd(m1, wejscie="poziom")
    assert list(z.znane) == [chwila("18:02", "2024-01-16")]


@pytest.mark.parametrize("kier", [1, -1])
def test_nizszy_dolek_po_sygnale_tworzy_nowy_uklad(kier):
    dalej = [(53, 54, 10, 15), (15, 60, 14, 58)]
    m1 = swiece(*SERIA, *ODBICIE, *dalej, kier=kier)
    z, wzor = cisd(m1), cisd(swiece(*SERIA, *ODBICIE, kier=kier))
    # The fall back takes the way up with it, which is a signal for the other side.
    assert list(z.kier) == [kier, -kier, kier]
    z = z.wybierz(z.kier == kier)
    assert list(z.znane) == [zamkniecie(m1, 6), zamkniecie(m1, 8)]
    assert z.rowne_do(wzor, zamkniecie(m1, 6)) and z.niewazne[0] == zamkniecie(m1, 7)
    # The new series is one candle long: from 53 down to 10.
    assert [z.strefa_od[1], z.strefa_do[1]] == [pips(v, kier) for v in ((10, 53) if kier > 0 else (53, 10))]


@pytest.mark.parametrize("wejscie", ["zamkniecie", "poziom"])
def test_cisd_ginie_dopiero_po_zamknieciu_za_dolkiem(wejscie):
    # Closes below the level and a wick below the low change nothing.
    m1 = swiece(*SERIA, *ODBICIE, (53, 54, 28, 30), (30, 34, 15, 32), (32, 33, 12, 19))
    z = cisd(m1, wejscie=wejscie)
    assert z.kier[0] == 1 and z.niewazne[0] == zamkniecie(m1, 9)


def test_dolek_nie_czeka_na_potwierdzenie_i_nie_zna_pozniejszego():
    # The low is made by the signal candle itself; no swing could be confirmed yet.
    m1 = swiece(*SERIA[:3], (32, 60, 18, 55))
    z = cisd(m1)
    assert list(z.znane) == [zamkniecie(m1, 4)] and [z.strefa_od[0], z.strefa_do[0]] == [pips(18), pips(50)]
    assert cisd(swiece(*SERIA[:3], (32, 60, 18, 55), (55, 56, 5, 8))).rowne_do(z, zamkniecie(m1, 4))


def test_dolek_w_wzrostowej_swiecy_tuz_po_serii():
    z = cisd(swiece(*SERIA[:3], (32, 36, 18, 35), (35, 55, 34, 53)))
    assert len(z) == 1 and [z.strefa_od[0], z.strefa_do[0]] == [pips(18), pips(50)]
    # One quiet candle in between and the series no longer leads to the low.
    assert len(cisd(swiece(*SERIA[:3], (32, 34, 28, 32), (32, 36, 18, 35), (35, 55, 34, 53)))) == 0
    # The same when the candle in between is missing.
    m1 = swiece(*SERIA[:3], (32, 34, 28, 32), (32, 36, 18, 35), (35, 55, 34, 53))
    od = zamkniecie(m1, 3)
    assert len(cisd(bez_minut(m1, (m1.t >= od) & (m1.t < od + 900)))) == 0


def test_z_rownych_dolkow_liczy_sie_ostatni():
    m1 = swiece(*SERIA[:2], (42, 44, 20, 24), (24, 35, 23, 34), (34, 36, 20, 25), (25, 45, 24, 44))
    z = cisd(m1)
    assert list(z.znane) == [zamkniecie(m1, 6)] and z.strefa_do[0] == pips(34)


def test_swieca_bez_korpusu_i_brak_swiecy_koncza_serie():
    z = cisd(swiece(*SERIA[:2], (42, 44, 30, 42), (42, 43, 20, 24), *ODBICIE))
    assert len(z) == 1 and z.strefa_do[0] == pips(42)
    m1 = swiece(*SERIA, *ODBICIE)
    od = zamkniecie(m1, 2)
    z = cisd(bez_minut(m1, (m1.t >= od) & (m1.t < od + 900)))
    assert len(z) == 1 and z.strefa_do[0] == pips(32)


@pytest.mark.parametrize(
    ("od", "interwal", "minut", "poziom"),
    [
        ("2024-01-16 03:00", "H1", 60, 50),  # the hour from 17:00 comes right before the series
        ("2024-01-16 02:00", "H1", 60, 42),  # it is the first candle of the series
        ("2024-01-16 01:00", "H1", 60, 32),  # the second
        ("2024-01-16 01:00", "H4", 240, 50),
        ("2024-01-17 01:00", "H4", 240, 42),  # the first candle of the series closes on Friday at 17:00
    ],
)
def test_weekend_i_godzina_spreadu_koncza_serie(od, interwal, minut, poziom):
    z = cisd(swiece(*SERIA, *ODBICIE, od=od, minut=minut), interwal)
    assert list(z.strefa_do) == [pips(poziom)]


def test_cisd_najpozniej_tyle_swiec_po_dolku():
    wolno = [(24, 38, 22, 36), (36, 40, 30, 38), (38, 42, 35, 40), (40, 55, 38, 53)]
    m1 = swiece(*SERIA, *wolno)
    z = cisd(m1, okno=4)
    assert list(z.znane) == [zamkniecie(m1, 8)] and z.strefa_od[0] == pips(20)
    # With three candles the low is the one right after the series, with two it has nothing to do with it.
    assert cisd(m1, okno=3).strefa_od[0] == pips(22) and len(cisd(m1, okno=2)) == 0


def test_cisd_korpus_liczy_sie_do_atr_sprzed_sygnalu():
    m1 = swiece(*SERIA, ODBICIE[0], (36, 80, 35, 75))
    s = zloz(m1, "M15")
    przed, po = atr(s.h, s.l, s.c, 14)[-2:]
    korpus = 39 * P / ((przed + po) / 2)
    assert po > przed and len(cisd(m1, korpus=korpus)) == 1
    assert len(cisd(m1, korpus=39 * P / przed + 0.01)) == 0


def test_szpilka_ze_spreadu_nie_jest_dolkiem():
    m1 = swiece(*SERIA, *ODBICIE, od="2024-01-15 23:00", minut=60)
    l = m1.l.copy()
    l[m1.t == chwila("16:50", "2024-01-16")] = 1.1 + 5 * P  # in the candle that makes the low
    z = cisd(replace(m1, l=l), "H1")
    assert len(z) == 1 and z.strefa_od[0] == pips(20)


def test_swieca_z_samego_spreadu_nie_jest_sygnalem_ale_jej_zamkniecie_sie_liczy():
    m1 = swiece(*SERIA, *ODBICIE, (53, 60, 48, 58), od="2024-01-15 22:00", minut=60)
    assert zamkniecie(m1, 6, "H1") == chwila("18:00", "2024-01-16") and len(cisd(m1, "H1")) == 0


def test_cisd_opis_i_ustawienia():
    k = REJESTR["cisd"]
    opis = {n: k.opis(k.ustawienia(p)) for n, p in {
        "": {}, "ostatnia": {"poziom": "ostatnia"}, "seria": {"min_serii": 3}, "korpus": {"korpus": 1}, "okno": {"okno": 30},
        "poziom": {"wejscie": "poziom"}, "dlugo": {"wejscie": "poziom", "waznosc": 50},
    }.items()}  # fmt: skip
    assert len(set(opis.values())) == len(opis)
    assert "otwarciem pierwszej" in opis[""] and "24 świece po tym dołku" in opis[""]
    assert "co najmniej 3 świece" in opis["seria"] and "50 świec" in opis["dlugo"]
    assert k.opis_poziomu("tp", k.ustawienia({})) == "2 × ryzyko"
    assert "3 × ryzyko" in k.opis_poziomu("tp", k.ustawienia({"cel": "plynnosc", "min_rr": 3}))
    # Alone the signal comes all the time, and the editor has to say so.
    assert any("kontek" in p.podpowiedz and "bardzo częsty" in p.podpowiedz for p in k.parametry)
    assert k.role == ("sygnal", "potwierdzenie", "kontekst") and k.kontekst_bez_strefy


# --- both, on random walks ---


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 75, 11, krok=0.0002)


@pytest.mark.parametrize("wejscie", ["zamkniecie", "poziom"])
def test_cisd_cel_na_plynnosci(losowe, wejscie):
    zwykle = cisd(losowe, "H1", wejscie=wejscie)
    z = cisd(losowe, "H1", wejscie=wejscie, cel="plynnosc", min_rr=1.5)
    assert 0 < len(z) < len(zwykle) and (z.tp_typ == CENA).all()
    assert len(z) + z.pominiete["bez celu na płynności"] == len(zwykle)
    wejscia = np.where(np.isnan(z.limit), z.pkt_c[:, -1], z.limit)
    assert (z.kier * (z.tp1 - wejscia) >= 1.5 * z.kier * (wejscia - z.sl) - 1e-9).all()


@pytest.mark.parametrize(
    ("klocek", "interwal", "p"),
    [
        ("otwarcie", "M5", {"min_sl": 0}),
        (
            "otwarcie",
            "M15",
            {
                "od": "0830",
                "sesja": "tak",
                "godzin": 8,
                "min_odejscie": 0.05,
                "maks_odejscie": 5,
                "min_sl": 0,
            },
        ),
        ("otwarcie", "H4", {"min_odejscie": 0.05, "maks_odejscie": 5, "min_sl": 0}),
        ("cisd", "M5", {"min_sl": 0}),
        ("cisd", "M15", {"wejscie": "poziom", "poziom": "ostatnia"}),
        ("cisd", "H4", {"cel": "plynnosc", "min_rr": 0.5, "min_sl": 0}),
    ],
)
def test_na_innych_interwalach_nic_nie_przychodzi_przed_czasem(losowe, klocek, interwal, p):
    k = REJESTR[klocek]
    p, s = k.ustawienia(p), zloz(losowe, interwal)
    pelne, g = k.zdarzenia(s, losowe, p), np.random.default_rng(3)
    ile = min(len(pelne), 40)
    assert ile >= 3 and (pelne.niewazne > pelne.znane).all()
    chwile = {int(t) + d for t in g.choice(np.r_[pelne.znane, pelne.niewazne], 2 * ile) for d in (-60, 0, 60)}
    for t in sorted(chwile | set(g.choice(losowe.t, 40).tolist())):
        obciete = k.zdarzenia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), losowe.do(t), p)
        assert not (obciete.znane > t).any() and pelne.rowne_do(obciete, t), t


@pytest.mark.parametrize("minut", [0, 1, 7, 15, 45, 100, 1500, 6000])
@pytest.mark.parametrize(("klocek", "p"), WARIANTY, ids=lambda x: x if isinstance(x, str) else str(len(x)))
def test_krotkie_dane_nie_przewracaja_klockow(losowe, klocek, p, minut):
    k, srodek = REJESTR[klocek], OD + 3700 * 60  # the second data start in the middle of a week
    pozniej = losowe.do(srodek + minut * 60)
    for m1 in (losowe.do(OD + minut * 60), bez_minut(pozniej, pozniej.t < srodek)):
        z = k.zdarzenia(zloz(m1, "M15"), m1, k.ustawienia(p))
        assert (z.znane <= m1.wiedza_do).all()


def test_lista_wariantow_ma_kazda_wartosc_kazdej_opcji():
    for klocek in ("otwarcie", "cisd"):
        k = REJESTR[klocek]
        wartosci = [k.ustawienia(p) for n, p in WARIANTY if n == klocek]
        for q in k.parametry:
            assert {o for o, _ in q.opcje} <= {w[q.klucz] for w in wartosci}, q.klucz
