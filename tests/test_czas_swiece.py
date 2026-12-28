import numpy as np
import pytest

from tester import czas
from tester.czas import tekst_ny, z_ny, z_utc
from tester.dane.zrodlo import SwieceSurowe
from tester.swiece import oczysc, zloz


def m1(od, do, prawdziwe=False):
    t = np.arange(od, do, 60)
    c = 1.1 + np.arange(len(t)) * 1e-6
    return oczysc("EURUSD", SwieceSurowe(t, c, c + 1e-5, c - 1e-5, c), do, prawdziwe=prawdziwe)


# USA changes on 2024-03-10 and 2024-11-03, Europe on 2024-03-31 and 2024-10-27.
@pytest.mark.parametrize("dzien", ["2024-03-06", "2024-03-13", "2024-04-03", "2024-10-30", "2024-11-06"])
def test_h4_i_d_zaczynaja_sie_o_17_ny_w_kazdym_tygodniu(dzien):
    od = z_ny(f"{dzien} 17:00")
    d = m1(od, od + 86400)
    h4, dd = zloz(d, "H4"), zloz(d, "D")
    assert [tekst_ny(x)[-5:] for x in h4.t] == ["17:00", "21:00", "01:00", "05:00", "09:00", "13:00"]
    assert [tekst_ny(x)[-5:] for x in h4.znane] == ["21:00", "01:00", "05:00", "09:00", "13:00", "17:00"]
    assert len(dd) == 1 and dd.t[0] == od and dd.znane[0] == od + 86400 and dd.n[0] == 1440


def test_offset_zgodny_z_baza_stref():
    import datetime as dt

    for t in np.random.default_rng(1).integers(z_utc("2009-01-01"), z_utc("2027-01-01"), 3000):
        d = dt.datetime.fromtimestamp(int(t), czas.NY)
        assert czas.minuta_doby(np.array([t]))[0] == d.hour * 60 + d.minute
        assert czas.dzien_tygodnia(np.array([t]))[0] == d.weekday()


def test_tydzien_przechodzi_przez_zmiane_czasu():
    od, do = z_ny("2024-03-08 09:00"), z_ny("2024-03-11 09:00")
    h4 = zloz(m1(od, do), "H4")
    assert [tekst_ny(x) for x in h4.t] == [
        "2024-03-08 09:00", "2024-03-08 13:00", "2024-03-10 17:00",
        "2024-03-10 21:00", "2024-03-11 01:00", "2024-03-11 05:00",
    ]  # fmt: skip


def test_niezamknieta_swieca_nie_istnieje():
    od = z_ny("2024-05-14 09:00")
    pelne = m1(od, od + 4 * 3600)
    assert len(zloz(pelne, "H4")) == 1
    assert len(zloz(pelne.do(od + 4 * 3600 - 60), "H4")) == 0
    # known exactly at 13:00, the example from the specification
    assert tekst_ny(zloz(pelne.do(od + 4 * 3600), "H4").znane[0])[-5:] == "13:00"


def test_weekend_i_bledne_swiece_odpadaja():
    t = np.array(
        [
            z_ny("2024-05-10 16:59"),
            z_ny("2024-05-10 17:00"),
            z_ny("2024-05-12 17:00"),
            z_ny("2024-05-12 17:01"),
        ]
    )
    c = np.full(4, 1.1)
    h = c.copy()
    h[3] = 1.0
    d = oczysc("EURUSD", SwieceSurowe(t, c, h, c, c), int(t[-1]) + 60)
    assert [tekst_ny(x) for x in d.t] == ["2024-05-10 16:59", "2024-05-12 17:00"]


def test_ohlc_i_numery_tygodnia():
    od = z_ny("2024-05-14 09:00")
    d = m1(od, od + 3600)
    h = zloz(d, "H1")
    assert (h.o[0], h.c[0], h.h[0], h.l[0]) == (d.o[0], d.c[-1], d.h.max(), d.l.min())
    a = czas.numer_tygodnia_fx(
        np.array([z_ny("2024-05-10 16:59"), z_ny("2024-05-12 17:00"), z_ny("2024-05-17 16:59")])
    )
    assert a[0] + 1 == a[1] == a[2]


def test_szybki_zegar_jest_taki_sam_jak_zwykly():
    """Long tables are read by compiled code, short ones by numpy; both must show the same clock."""
    t = np.arange(czas.z_utc("2012-02-01"), czas.z_utc("2013-12-01"), 1740)
    assert len(t) > czas.DUZO
    for x in (t, np.random.default_rng(1).permutation(t)):
        for strefa in ("America/New_York", "Europe/London", "Asia/Tokyo"):
            krotkie = np.concatenate([czas.lokalny(k, strefa) for k in np.array_split(x, 9)])
            assert np.array_equal(czas.lokalny(x, strefa), krotkie)
