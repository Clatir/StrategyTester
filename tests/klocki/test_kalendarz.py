"""Calendar blocks: every hour is checked against UTC moments worked out by hand."""

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pytest

from tester import czas, syntetyczne
from tester.badanie import rozwin
from tester.czas import z_ny, z_utc
from tester.dane.zrodlo import SwieceSurowe
from tester.klocki import REJESTR
from tester.klocki.kalendarz_dane import (
    EBC,
    FED,
    dni,
    minuta_fed,
    ostatni_roboczy_londyn,
    swieta_londyn,
    swieta_target,
    wielkanoc,
)
from tester.przyszlosc import sprawdz
from tester.silnik import Koszty, Tasma, symuluj
from tester.silnik.stale import DYSTANS, NIGDY
from tester.strategia import Rynek, budowniczy, opisz, wczytaj, zbuduj
from tester.swiece import oczysc, zloz

D = dt.date.fromisoformat
STRATEGIE = sorted((Path(__file__).parents[2] / "strategie").glob("7.1[3-7]-*.json"))


def schodki(od, do, skoki=(), para="EURUSD", bez=()):
    """Flat M1 with a range of exactly 10 pips, so ATR is known; from each (moment, price) a new level."""
    t = np.arange(od, do, 60)
    for a, b in bez:
        t = t[(t < a) | (t >= b)]
    c = np.full(len(t), 1.1)
    for chwila, cena in skoki:
        c[t >= chwila] = cena
    return oczysc(para, SwieceSurowe(t, c, c + 0.0005, c - 0.0005, c), int(do), prawdziwe=False)


def zdarzenia(klocek, m1, interwal="H1", **p):
    k = REJESTR[klocek]
    return k.zdarzenia(zloz(m1, interwal), m1, k.ustawienia(p))


def stan(w, t):
    """Exit state for a long position at moment t, as the engine reads it."""
    j = np.searchsorted(w.znane, t, side="right") - 1
    return bool(w.long[j]) if j >= 0 else None


def numer(d):
    return (D(d) - dt.date(1970, 1, 1)).days


# --- days ---------------------------------------------------------------------------------------


def test_wielkanoc():
    for d in ("2009-04-12", "2010-04-04", "2011-04-24", "2013-03-31", "2016-03-27", "2018-04-01", "2019-04-21",
              "2020-04-12", "2021-04-04", "2024-03-31", "2025-04-20", "2026-04-05"):  # fmt: skip
        assert wielkanoc(D(d).year) == D(d)


def test_swieta_target():
    assert swieta_target(2015) == {
        D(f"2015-{x}") for x in ("01-01", "04-03", "04-06", "05-01", "12-25", "12-26")
    }


@pytest.mark.parametrize(
    ("rok", "daty"),
    [
        (2009, "01-01 04-10 04-13 05-04 05-25 08-31 12-25 12-28"),
        (2010, "01-01 04-02 04-05 05-03 05-31 08-30 12-27 12-28"),
        (2011, "01-03 04-22 04-25 04-29 05-02 05-30 08-29 12-26 12-27"),
        (2012, "01-02 04-06 04-09 05-07 06-04 06-05 08-27 12-25 12-26"),
        (2018, "01-01 03-30 04-02 05-07 05-28 08-27 12-25 12-26"),
        (2020, "01-01 04-10 04-13 05-08 05-25 08-31 12-25 12-28"),
        (2022, "01-03 04-15 04-18 05-02 06-02 06-03 08-29 09-19 12-26 12-27"),
        (2023, "01-02 04-07 04-10 05-01 05-08 05-29 08-28 12-25 12-26"),
    ],
)
def test_dni_wolne_w_londynie(rok, daty):
    assert swieta_londyn(rok) == {D(f"{rok}-{x}") for x in daty.split()}


def test_ostatni_dzien_roboczy_londynu():
    # Bank holiday on the last Monday (May, August), Good Friday, a weekend, a moved holiday, an ordinary month.
    for d in ("2010-05-28", "2015-08-28", "2013-03-28", "2018-03-29", "2024-03-28", "2014-08-29", "2012-05-31",
              "2022-05-31", "2021-05-28", "2016-12-30", "2015-12-31", "2015-06-30"):  # fmt: skip
        assert ostatni_roboczy_londyn(D(d).year, D(d).month) == D(d)
    m = dni("koniec_miesiaca", numer("2009-09-25"), numer("2020-12-31"))
    assert len(m) == 4 + 11 * 12


def test_listy_decyzji():
    for lista, do_2020 in ((FED, 89), (EBC, 111)):
        assert list(lista) == sorted(set(lista)) and all(d.weekday() < 5 for d in lista)
        assert sum(d.year <= 2020 for d in lista) == do_2020
        assert all(sum(d.year == r for d in lista) == 8 for r in range(2021, 2027))
    # Unscheduled decisions were not known in advance; the meeting of March 2020 was cancelled.
    assert not {D(x) for x in ("2020-03-03", "2020-03-15", "2020-03-18")} & set(FED)
    assert not {D("2020-03-18"), D("2022-06-15")} & set(EBC)


def test_godzina_ogloszenia_fed():
    d = [
        numer(x) for x in ("2010-01-27", "2012-09-13", "2012-10-24", "2013-01-30", "2013-03-20", "2020-12-16")
    ]
    assert minuta_fed(np.array(d)).tolist() == [855, 750, 855, 855, 840, 840]


# --- context: day -------------------------------------------------------------------------------


def test_dzien_jest_znany_od_poczatku_doby_i_wygasa_z_nia():
    m1 = schodki(z_ny("2015-04-01 16:00"), z_ny("2015-04-09 12:00"))
    z = zdarzenia("dzien", m1, "D", kalendarz="roboczy")
    # 2 April, then Good Friday and Easter Monday off, then 7, 8 and 9 April.
    oczekiwane = [
        (z_ny(a), z_ny(b))
        for a, b in (
            ("2015-04-01 17:00", "2015-04-02 17:00"), ("2015-04-06 17:00", "2015-04-07 17:00"),
            ("2015-04-07 17:00", "2015-04-08 17:00"), ("2015-04-08 17:00", "2015-04-09 17:00"),
        )
    ]  # fmt: skip
    for k in (1, -1):
        m = z.kier == k
        assert list(zip(z.znane[m].tolist(), z.niewazne[m].tolist(), strict=True)) == oczekiwane
    assert np.isinf(z.strefa_od).all()


def test_dzien_na_granicy_wiedzy():
    od, granica = z_ny("2015-06-29 16:00"), z_ny("2015-06-30 17:00")
    assert len(zdarzenia("dzien", schodki(od, granica - 60), "H1", kalendarz="roboczy")) == 2
    assert len(zdarzenia("dzien", schodki(od, granica), "H1", kalendarz="roboczy")) == 4


@pytest.mark.parametrize(
    ("kalendarz", "dzien"), [("fed", "2015-06-17"), ("ebc", "2015-06-03"), ("koniec_miesiaca", "2015-06-30")]
)
def test_dzien_z_listy(kalendarz, dzien):
    m1 = schodki(z_ny("2015-05-31 17:00"), z_ny("2015-07-03 17:00"))
    z = zdarzenia("dzien", m1, "D", kalendarz=kalendarz)
    assert z.kier.tolist() == [1, -1] and set(z.niewazne) == {z_ny(f"{dzien} 17:00")}


# --- signal: hour -------------------------------------------------------------------------------

# 08:00 in Frankfurt: winter, summer, and the weeks when only one side has changed the clock.
RANO = {
    "2015-01-15": ("2015-01-15 07:00", "02:00"),
    "2015-07-15": ("2015-07-15 06:00", "02:00"),
    "2015-03-16": ("2015-03-16 07:00", "03:00"),
    "2015-10-27": ("2015-10-27 07:00", "03:00"),
}
FRANKFURT = {
    "strefa": "Europe/Berlin", "wejscie_g": 8, "wejscie_m": 0,
    "strefa_wyjscia": "Europe/Berlin", "wyjscie_g": 14, "wyjscie_m": 10,
}  # fmt: skip


@pytest.mark.parametrize("dzien", RANO)
def test_pora_we_frankfurcie(dzien):
    utc, ny = RANO[dzien]
    t = z_utc(utc)
    assert t == z_ny(f"{dzien} {ny}")
    m1 = schodki(t - 5 * 86400, t + 86400)
    z = zdarzenia("pora", m1, **FRANKFURT, kierunek="euro_dol", sl_atr=3)
    e = np.flatnonzero(z.znane == t)
    assert len(e) == 1 and z.kier[e[0]] == -1
    assert z.sl_typ[e[0]] == DYSTANS and z.sl[e[0]] == pytest.approx(0.0030)
    assert np.isnan(z.tp1).all() and (z.niewazne == NIGDY).all() and np.isnan(z.limit).all()
    doby = czas.numer_doby_fx(z.znane)
    assert len(set(doby)) == len(z) and ((doby + 3) % 7 < 5).all()


def test_pora_wieczorem_nalezy_do_nastepnej_doby():
    # 18:05 in New York on Tuesday opens the FX day of Wednesday, and Sunday that of Monday.
    m1 = schodki(z_ny("2015-06-10 17:00"), z_ny("2015-06-18 17:00"))
    z = zdarzenia("pora", m1, strefa="America/New_York", wejscie_g=18, wejscie_m=5)
    assert [czas.tekst_ny(t) for t in z.znane][-4:] == [
        "2015-06-14 18:05", "2015-06-15 18:05", "2015-06-16 18:05", "2015-06-17 18:05",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("kierunek", "oczekiwane"),
    [
        ("euro_dol", {"EURUSD": -1}),
        ("euro_gora", {"EURUSD": 1}),
        ("dolar_gora", {"EURUSD": -1, "AUDUSD": -1, "USDCHF": 1}),
        ("dolar_dol", {"EURUSD": 1, "AUDUSD": 1, "USDCHF": -1}),
    ],
)
def test_kierunek_przez_role_waluty(kierunek, oczekiwane):
    for para in syntetyczne.CENY:
        m1 = schodki(z_ny("2015-06-07 17:00"), z_ny("2015-06-12 17:00"), para=para)
        assert set(zdarzenia("pora", m1, kierunek=kierunek).kier) == (
            {oczekiwane[para]} if para in oczekiwane else set()
        )


def test_atr_tylko_z_zamknietych_swiec():
    t = z_utc("2015-07-15 06:00")
    m1 = schodki(t - 5 * 86400, t + 86400, [(t, 1.15)])  # a jump in the very minute of the entry
    z = zdarzenia("pora", m1, **FRANKFURT, sl_atr=3)
    assert z.sl[z.znane == t] == pytest.approx(0.0030)


def test_za_bliski_sl_jest_pomijany():
    m1 = schodki(z_ny("2015-06-07 17:00"), z_ny("2015-06-12 17:00"))
    assert len(zdarzenia("pora", m1, sl_atr=1, min_sl=10)) > 0  # exactly 10 pips
    z = zdarzenia("pora", m1, sl_atr=1, min_sl=11)
    assert len(z) == 0 and sum(z.pominiete.values()) > 0


def test_zegar_i_sprzeczne_godziny():
    k = REJESTR["pora"]
    assert k.zegar(k.ustawienia()) is True
    assert not REJESTR["po_ruchu"].zegar and not REJESTR["tydzien"].zegar
    with pytest.raises(ValueError, match="wyjści"):
        k.ustawienia({**FRANKFURT, "wejscie_g": 14, "wejscie_m": 10})
    p = REJESTR["po_ruchu"]
    with pytest.raises(ValueError, match="ruch"):
        p.ustawienia({"ruch_od": 10, "ruch_do": 10})


# --- exits --------------------------------------------------------------------------------------


@pytest.mark.parametrize("dzien", RANO)
def test_wyjscie_o_godzinie(dzien):
    t = z_utc(RANO[dzien][0])
    k = REJESTR["pora"]
    w = k.wyjscia(zloz(schodki(t - 5 * 86400, t + 2 * 86400), "H1"), k.ustawienia(FRANKFURT))
    koniec = t + 6 * 3600 + 600
    assert [stan(w, x) for x in (t - 60, t, koniec - 60, koniec, koniec + 3600)] == [
        True, False, False, True, True,
    ]  # fmt: skip
    assert (w.long == w.short).all() and (np.diff(w.znane) > 0).all()


def test_wyjscie_w_innej_strefie_niz_wejscie():
    # 16:05 in London to 16:00 in New York: from 11:05 or, in the weeks of different clocks, 12:05 NY.
    k = REJESTR["pora"]
    p = k.ustawienia({
        "strefa": "Europe/London", "wejscie_g": 16, "wejscie_m": 5,
        "strefa_wyjscia": "America/New_York", "wyjscie_g": 16, "wyjscie_m": 0,
    })  # fmt: skip
    for dzien, ny in (("2015-07-15", "11:05"), ("2015-03-16", "12:05")):
        t = z_ny(f"{dzien} {ny}")
        w = k.wyjscia(zloz(schodki(t - 5 * 86400, t + 86400), "H1"), p)
        koniec = z_ny(f"{dzien} 16:00")
        assert [stan(w, x) for x in (t - 60, t, koniec - 60, koniec)] == [True, False, False, True]


@pytest.mark.parametrize(
    ("dzien", "koniec"),
    [("2010-01-27", "14:10"), ("2012-09-13", "12:25"), ("2012-10-24", "14:10"), ("2015-06-17", "13:55"), ("2015-06-16", "13:55")],
)  # fmt: skip
def test_wyjscie_przed_decyzja_fed(dzien, koniec):
    k = REJESTR["pora"]
    p = k.ustawienia({"strefa": "Europe/London", "wejscie_g": 8, "wejscie_m": 0, "koniec": "fed"})
    t = z_ny(f"{dzien} {koniec}")
    w = k.wyjscia(zloz(schodki(t - 5 * 86400, t + 86400), "H1"), p)
    assert [stan(w, x) for x in (z_ny(f"{dzien} 03:00"), t - 60, t)] == [False, False, True]


def test_wejscie_po_ogloszeniu_nie_ma_wyjscia_przed_nim():
    k = REJESTR["pora"]
    p = k.ustawienia({"strefa": "America/New_York", "wejscie_g": 15, "wejscie_m": 0, "koniec": "fed"})
    w = k.wyjscia(zloz(schodki(z_ny("2015-06-14 17:00"), z_ny("2015-06-19 17:00")), "H1"), p)
    assert w.long.all()  # no window, so the engine rejects every entry


def test_wyjscie_nastepnego_dnia_i_na_koniec_tygodnia():
    k = REJESTR["po_ruchu"]
    s = zloz(schodki(z_ny("2015-06-07 17:00"), z_ny("2015-06-12 17:00")), "H1")
    p = k.ustawienia({
        "strefa": "Europe/London", "wejscie_g": 17, "wejscie_m": 0, "zmiany": "brak",
        "strefa_wyjscia": "Europe/London", "wyjscie_g": 12, "wyjscie_m": 0,
    })  # fmt: skip
    w = k.wyjscia(s, p)
    assert [stan(w, z_ny(f"2015-06-{x}")) for x in ("09 11:59", "09 12:00", "10 06:59", "10 07:00")] == [
        True, False, False, True,
    ]  # fmt: skip
    assert len(k.wyjscia(s, k.ustawienia({"koniec": "tydzien"})).znane) == 0


def test_stany_wyjscia_sa_te_same_po_ucieciu_danych_w_dowolnej_chwili():
    # Two days without a single candle: the exit hours inside the hole still have to be known.
    dziura = (z_ny("2015-06-09 03:00"), z_ny("2015-06-11 09:00"))
    m1 = schodki(z_ny("2015-06-04 09:20"), z_ny("2015-06-12 17:00"), bez=[dziura])
    for klocek, p in (("pora", {}), ("pora", {"koniec": "fed"}), ("po_ruchu", {})):
        k = REJESTR[klocek]
        for interwal in ("M15", "H1", "H4"):
            s = zloz(m1, interwal)
            pelne = k.wyjscia(s, k.ustawienia(p))
            assert pelne.znane[0] <= s.t[0] and pelne.znane[-1] > s.znane[-1] + 28 * 86400
            for t in range(int(s.znane[0]), m1.wiedza_do, 7 * 60):
                b = k.wyjscia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), k.ustawienia(p))
                n, m = pelne.znane <= t, b.znane <= t
                assert np.array_equal(pelne.znane[n], b.znane[m]) and np.array_equal(pelne.long[n], b.long[m])


# --- signal: hour after a move ------------------------------------------------------------------

EBC_P = {
    "strefa": "Europe/Berlin", "wejscie_g": 14, "wejscie_m": 45, "ruch_od": 60, "ruch_do": 0, "jak": "za",
    "zmiany": "ebc", "sl_atr": 1,
}  # fmt: skip
FIX_P = {
    "strefa": "Europe/London", "wejscie_g": 16, "wejscie_m": 3, "ruch_od": 18, "ruch_do": 0, "jak": "przeciw",
    "zmiany": "fixing", "sl_atr": 2,
}  # fmt: skip


def po_ruchu(t, skoki, *, para="EURUSD", bez=(), **p):
    m1 = schodki(t - 4 * 86400, t + 7200, skoki, para, bez)
    z = zdarzenia("po_ruchu", m1, **p)
    return z.wybierz(z.znane == t)


@pytest.mark.parametrize("k", [1, -1])
def test_ruch_liczy_sie_dokladnie_miedzy_dwiema_chwilami(k):
    t = z_utc("2015-06-03 12:45")  # 14:45 in Frankfurt
    pocz = t - 3600
    ruch = 1.1 + k * 0.0040
    # The last minute before the entry counts, the minute of the entry does not.
    assert po_ruchu(t, [(t - 60, ruch)], **EBC_P).kier.tolist() == [k]
    assert po_ruchu(t, [(t, ruch)], **EBC_P).kier.tolist() == []
    # The first minute after the decision counts, the last one before it does not.
    assert po_ruchu(t, [(pocz, ruch)], **EBC_P).kier.tolist() == [k]
    assert po_ruchu(t, [(pocz - 60, ruch)], **EBC_P).kier.tolist() == []
    z = po_ruchu(t, [(pocz, ruch)], **{**EBC_P, "jak": "przeciw"})
    assert z.kier.tolist() == [-k]
    assert z.pkt_c[0].tolist() == pytest.approx([1.1, ruch])


def test_sl_z_atr_sprzed_ruchu():
    t = z_utc("2015-06-03 12:45")
    z = po_ruchu(t, [(t - 3000, 1.12)], **EBC_P)
    assert z.sl[0] == pytest.approx(0.0010)  # 200 pips of the decision hour are not in it


@pytest.mark.parametrize(
    ("chwila", "p"),
    [
        ("2022-06-09 12:45", EBC_P),  # 14:45 in Frankfurt, the old hours
        ("2022-07-21 13:15", EBC_P),  # 15:15: the first decision at 14:15
        ("2015-01-30 16:01", FIX_P),  # the fixing window took one minute
        ("2015-02-27 16:03", FIX_P),  # and since 16 February 2015 five
    ],
)
def test_zmiany_godzin_w_historii(chwila, p):
    t = z_utc(chwila)
    pocz = z_utc(chwila[:11] + "15:45") if p is FIX_P else t - 3600
    kier = 1 if p["jak"] == "za" else -1
    assert po_ruchu(t, [(pocz, 1.105)], **p).kier.tolist() == [kier]
    assert po_ruchu(t, [(pocz - 60, 1.105)], **p).kier.tolist() == []
    k = REJESTR["po_ruchu"]
    w = k.wyjscia(zloz(schodki(t - 3 * 86400, t + 86400), "H1"), k.ustawienia(p))
    assert [stan(w, x) for x in (t - 60, t)] == [True, False]


def test_brak_swiezej_ceny_to_brak_sygnalu():
    t = z_utc("2015-06-03 12:45")
    skoki = [(t - 1800, 1.105)]
    assert len(po_ruchu(t, skoki, bez=[(t - 3600 - 600, t - 3600)], **EBC_P)) == 1
    assert len(po_ruchu(t, skoki, bez=[(t - 3600 - 1200, t - 3600)], **EBC_P)) == 0


def test_pary_po_ruchu():
    t = z_utc("2015-06-03 12:45")
    for pary, jakie in (
        ("wszystkie", tuple(syntetyczne.CENY)), ("eurusd", ("EURUSD",)), ("euro", ("EURUSD", "EURGBP", "EURAUD")),
    ):  # fmt: skip
        for para in syntetyczne.CENY:
            z = po_ruchu(t, [(t - 600, 1.105)], para=para, pary=pary, **EBC_P)
            assert len(z) == (para in jakie)


def test_prog_wobec_zwyklego_ruchu_o_tej_porze():
    # Moves of 10 pips in the measured hour on 20 days, then 9 or 11 pips.
    dzis = z_utc("2015-06-03 12:45")
    chwile = [dzis - i * 86400 for i in range(1, 60)]
    chwile = [t for t in chwile if czas.dzien_tygodnia(np.array([t]))[0] < 5][:20][::-1]
    skoki, cena = [], 1.1
    for i, t in enumerate(chwile):
        cena += 0.0010 * (-1) ** i
        skoki.append((t - 600, cena))
    for pipsy, jest in ((9, 0), (11, 1)):
        m1 = schodki(chwile[0] - 5 * 86400, dzis + 3600, [*skoki, (dzis - 600, cena + pipsy * 0.0001)])
        z = zdarzenia("po_ruchu", m1, prog=1, **EBC_P)
        # Earlier days have too few days before them to be compared with.
        assert (z.znane == dzis).sum() == jest and (z.znane < chwile[15]).sum() == 0


# --- momentum and the start of the week -----------------------------------------------------------


def test_momentum():
    poziomy = [1.10, 1.11, 1.12, 1.13, 1.14, 1.15, 1.135, 1.10, 1.09]  # closes of D candles
    otwarcia = [z_ny(f"2015-{x} 17:00") for x in
                ("05-31", "06-01", "06-02", "06-03", "06-04", "06-07", "06-08", "06-09", "06-10", "06-11")]  # fmt: skip
    m1 = schodki(otwarcia[0], otwarcia[-1], list(zip(otwarcia, poziomy, strict=False)))
    s = zloz(m1, "D")
    assert s.c.tolist() == poziomy

    def stany(**p):
        z = zdarzenia("momentum", m1, "D", krotki=1, sredni=2, dlugi=4, **p)
        return [
            next((int(z.kier[e]) for e in range(len(z)) if z.znane[e] <= t < z.niewazne[e]), 0)
            for t in s.znane
        ]

    # Signs over 1, 2 and 4 candles from the fifth close: +++, +++, --+, ---, ---.
    assert stany(zgodnosc="wiekszosc") == [0, 0, 0, 0, 1, 1, -1, -1, -1]
    assert stany(zgodnosc="wszystkie") == [0, 0, 0, 0, 1, 1, 0, -1, -1]
    assert stany(zgodnosc="sredni") == [0, 0, 1, 1, 1, 1, -1, -1, -1]
    assert stany(zgodnosc="dlugi") == [0, 0, 0, 0, 1, 1, 1, -1, -1]


def test_momentum_bez_zmiany_ceny_nie_ma_kierunku():
    m1 = schodki(z_ny("2015-05-31 17:00"), z_ny("2015-06-12 17:00"))
    assert len(zdarzenia("momentum", m1, "D", krotki=1, sredni=2, dlugi=3)) == 0


def test_poczatek_tygodnia():
    # The second Monday has no trading until noon, so its candle 01:00-05:00 does not exist.
    dziura = (z_ny("2015-06-07 17:00"), z_ny("2015-06-08 12:00"))
    m1 = schodki(z_ny("2015-05-31 17:00"), z_ny("2015-06-19 17:00"), bez=[dziura])
    z = zdarzenia("tydzien", m1, "H4", sl_atr=5)
    assert z.znane.tolist() == [z_ny("2015-06-15 05:00")] * 2 and z.kier.tolist() == [1, -1]
    assert z.sl == pytest.approx(0.0050)
    assert REJESTR["tydzien"].wyjscia is None


# --- strategies -----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sztuczne():
    od, do = z_utc("2014-01-01"), z_utc("2016-04-01")
    return {p: syntetyczne.swiece(7, False, od, do, p) for p in ("EURUSD", "EURGBP", "USDCHF")}


def test_sa_wszystkie_strategie():
    assert [p.name[:4] for p in STRATEGIE] == ["7.13", "7.14", "7.15", "7.16", "7.17"]


@pytest.mark.parametrize("plik", STRATEGIE, ids=lambda p: p.stem)
def test_strategia_i_jej_warianty(plik, sztuczne):
    d = json.loads(plik.read_text(encoding="utf-8"))
    b = rozwin(d)
    assert 2 <= len(b.warianty) <= 7 and d["nazwa"].startswith(plik.stem[:4])
    rynek = Rynek(sztuczne["EURUSD"])
    for w, opis in zip(b.warianty, b.opisy, strict=True):
        s = wczytaj(w)
        assert opisz(s) and opis
        plan = zbuduj(s, rynek)
        assert len(plan.zlecenia) >= 10, (plik.stem, opis)
        t = symuluj(Tasma.z(rynek.m1), plan.zlecenia, Koszty(), plan.wyjscia, s.okna)
        assert len(t) >= 0.7 * len(plan.zlecenia), (plik.stem, opis, t.odrzucone)
        assert np.isin(t.wejscie_t, plan.zlecenia.gotowe).mean() > 0.95  # on the minute, not later


@pytest.mark.parametrize("plik", STRATEGIE, ids=lambda p: p.stem)
def test_strategie_nie_czytaja_przyszlosci(plik, sztuczne):
    s = wczytaj(json.loads(plik.read_text(encoding="utf-8")))
    m1 = sztuczne["EURUSD"]
    r = Rynek(m1)
    sprawdz(budowniczy(s), m1, zbuduj(s, r), szybko=lambda t: zbuduj(s, r.do(t)), kroki=s.kroki)


def _transakcje(numer_strategii, m1, **zmiany):
    plik = next(p for p in STRATEGIE if p.name.startswith(numer_strategii))
    d = json.loads(plik.read_text(encoding="utf-8"))
    d["sygnal"]["ustawienia"].update(zmiany)
    s = wczytaj(d)
    p = zbuduj(s, Rynek(m1))
    return symuluj(Tasma.z(m1), p.zlecenia, Koszty(), p.wyjscia, s.okna)


def _minuty(t, strefa="America/New_York"):
    return set(((czas.lokalny(t, strefa) % 86400) // 60).tolist())


def test_transakcje_przed_fixingiem_ebc(sztuczne):
    t = _transakcje("7.13", sztuczne["EURUSD"], sl_atr=10)
    assert (t.kier == -1).all() and _minuty(t.wejscie_t, "Europe/Berlin") == {480}
    # In New York it is 2:00, and 3:00 in the weeks of different clocks.
    assert _minuty(t.wejscie_t) == {120, 180}
    assert _minuty(t.wyjscie_t, "Europe/Berlin") == {850}
    daty = set(czas.numer_doby_fx(t.wejscie_t).tolist())
    wolne = ("2014-04-18", "2014-04-21", "2014-05-01", "2014-12-25", "2014-12-26")
    assert len(daty) > 500 and not daty & {numer(x) for x in wolne}
    assert len(_transakcje("7.13", sztuczne["EURGBP"])) == 0


def test_transakcje_na_koniec_miesiaca(sztuczne):
    t = _transakcje("7.14", sztuczne["USDCHF"], sl_atr=10)
    dzien = czas.numer_doby_fx(t.wejscie_t)
    assert set(dzien) <= set(dni("koniec_miesiaca", int(dzien[0]), int(dzien[-1]))) and len(t) >= 25
    przed = dzien < numer("2015-02-16")
    assert _minuty(t.wejscie_t[przed], "Europe/London") == {961}
    assert _minuty(t.wejscie_t[~przed], "Europe/London") == {963}
    assert _minuty(t.wyjscie_t, "Europe/London") == {975}


def test_transakcje_w_dniu_fed_i_ebc(sztuczne):
    def numery(lista):
        return {(d - dt.date(1970, 1, 1)).days for d in lista}

    t = _transakcje("7.15", sztuczne["USDCHF"], sl_atr=10)
    assert (t.kier == -1).all() and _minuty(t.wyjscie_t) == {835} and len(t) >= 15
    assert set(czas.numer_doby_fx(t.wejscie_t)) <= numery(FED)
    t = _transakcje("7.16", sztuczne["EURUSD"], sl_atr=10)
    assert _minuty(t.wejscie_t, "Europe/Berlin") == {885} and _minuty(t.wyjscie_t) == {960} and len(t) >= 15
    assert set(czas.numer_doby_fx(t.wejscie_t)) <= numery(EBC)
    assert len(_transakcje("7.16", sztuczne["USDCHF"])) == 0
