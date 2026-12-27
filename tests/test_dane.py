import numpy as np
import pytest

from tester import czas
from tester.czas import z_ny, z_utc
from tester.dane import jakosc
from tester.dane.dostep import wczytaj
from tester.dane.kontrola import luki
from tester.dane.magazyn import DZIEN, BrakDanych, Magazyn, Zakres
from tester.dane.zrodlo import SwieceSurowe
from tester.swiece import oczysc, zloz


def swiece(t, cena=1.1):
    t = np.asarray(t, np.int64)
    c = np.full(len(t), cena)
    return SwieceSurowe(t, c.copy(), c + 1e-5, c - 1e-5, c.copy())


class Zrodlo:
    nazwa, maks_dni_m1 = "test", 120

    def __init__(self, blad_po=None):
        self.zapytania, self.blad_po = [], blad_po

    def pobierz(self, para, interwal, od, do):
        if self.blad_po is not None and len(self.zapytania) >= self.blad_po:
            raise RuntimeError("przerwane")
        self.zapytania.append((od, do))
        return swiece(np.arange(od, do, 6 * 3600))


def test_przerwane_pobieranie_wznawia_sie_bez_powtorek(tmp_path):
    m = Magazyn(tmp_path)
    z = Zrodlo(blad_po=2)
    with pytest.raises(RuntimeError):
        m.pobierz_braki(z, ["EURUSD"], 0, 400 * DZIEN, watki=1)
    drugie = Zrodlo()
    assert m.pobierz_braki(drugie, ["EURUSD"], 0, 400 * DZIEN, watki=1) == 2
    assert not set(z.zapytania) & set(drugie.zapytania)
    assert m.pobierz_braki(Zrodlo(blad_po=0), ["EURUSD"], 0, 400 * DZIEN) == 0
    s = m.czytaj_surowe("EURUSD", "M1", 0, 400 * DZIEN)
    assert len(s) == 1600 and (np.diff(s.t) == 6 * 3600).all()


def test_nowe_dane_dochodza_a_surowy_plik_sie_nie_zmienia(tmp_path):
    m = Magazyn(tmp_path)
    m.pobierz_braki(Zrodlo(), ["EURUSD"], 0, 10 * DZIEN)
    assert list(m.braki("EURUSD", 0, 15 * DZIEN, 120)) == [Zakres(10 * DZIEN, 15 * DZIEN)]
    with pytest.raises(FileExistsError):
        m.zapisz("EURUSD", "M1", Zakres(0, 10 * DZIEN), swiece([0]))


@pytest.mark.parametrize(
    "dzien,godziny", [("2015-01-14", 5), ("2015-07-15", 4), ("2015-03-10", 4), ("2015-11-04", 5)]
)
def test_stare_znaczniki_sa_czasem_nowojorskim(dzien, godziny):
    surowy = z_utc(f"{dzien} 08:30")
    s = jakosc.popraw_zegar(swiece([surowy]))
    assert s.t[0] == surowy + godziny * 3600 and czas.tekst_ny(s.t[0]) == f"{dzien} 08:30"


def test_przelaczenie_zegara_nie_dubluje_swiec():
    k = jakosc.KONIEC_ZEGARA_NY
    s = jakosc.popraw_zegar(swiece(np.arange(k - 8 * 3600, k + 3600, 60)))
    assert (np.diff(s.t) == 60).all()
    # 19:00 NY on 7.01 is 00:00 UTC on 8.01, where the true UTC stamps begin
    assert s.t[0] == k - 3 * 3600 and s.t[-1] == k + 3540


def test_nowych_znacznikow_nie_rusza():
    s = swiece([z_utc("2022-07-01 12:00")])
    assert jakosc.popraw_zegar(s).t[0] == s.t[0]


def _z_kolcem(start, sasiad=False):
    s = swiece(z_ny(start) + 60 * np.arange(200))
    s.h[100] += 0.0100
    if sasiad:
        s.h[101] += 0.0080
    return s


def test_odosobniony_kolec_znika_tylko_w_nowszym_zrodle():
    ile = lambda s: len(oczysc("EURUSD", s, int(s.t[-1]) + 60))  # noqa: E731
    assert ile(_z_kolcem("2025-05-14 08:00")) == 199
    assert ile(_z_kolcem("2025-05-14 08:00", sasiad=True)) == 200  # a real move, seen in two candles
    assert ile(_z_kolcem("2015-05-13 08:00")) == 200


def test_kolec_i_dzien_z_kolcem():
    s = _z_kolcem("2025-05-14 08:00")
    assert jakosc.dni_z_kolcami(s, 1e-4) == [int(czas.numer_doby_fx(s.t[:1])[0])]
    s = _z_kolcem("2015-05-13 08:00")
    assert jakosc.dni_z_kolcami(s, 1e-4) == []
    male = swiece(z_ny("2025-05-14 08:00") + 60 * np.arange(200))
    male.l[[50, 90]] -= 0.0015
    assert jakosc.dni_z_kolcami(male, 1e-4) == []
    male.l[130] -= 0.0015
    assert len(jakosc.dni_z_kolcami(male, 1e-4)) == 1


def test_bledny_sasiad_nie_potwierdza_kolca():
    s = _z_kolcem("2025-05-14 08:00")
    s.l[99] = 0.0
    s.h[99] = 5.0
    assert len(oczysc("EURUSD", s, int(s.t[-1]) + 60)) == 198


def test_zakaz_obejmuje_wczesniejsze_dni_tego_samego_tygodnia():
    t = np.array(
        [
            z_ny(x)
            for x in (
                "2024-09-06 10:00",
                "2024-09-09 10:00",
                "2024-09-11 10:00",
                "2024-09-12 10:00",
                "2024-09-16 10:00",
            )
        ]
    )
    assert list(jakosc.zakaz_wejsc(t, czas.numer_doby_fx(t[2:3]))) == [False, True, True, False, False]
    # the week in which the mixed period starts is banned from its Sunday
    t = np.array([z_ny("2021-01-01 10:00"), z_ny("2021-01-03 17:00")])
    assert list(jakosc.zakaz_wejsc(t)) == [False, True]


def test_zakaz_wejsc_w_okresie_skazonym():
    dni = ("2020-12-30 10:00", "2022-05-11 10:00", "2024-07-31 10:00", "2024-08-06 10:00")
    assert list(jakosc.zakaz_wejsc(np.array([z_ny(x) for x in dni]))) == [False, True, True, False]


def test_nieskonczony_dzien_nie_jest_zapisywany_jako_pelny(tmp_path):
    import time

    m = Magazyn(tmp_path)
    dzis = int(time.time()) // DZIEN * DZIEN
    m.pobierz_braki(Zrodlo(), ["EURUSD"], dzis - 5 * DZIEN, dzis + 20 * DZIEN)
    assert m.pokrycie("EURUSD")[-1].do == dzis


def test_pusta_odpowiedz_po_pierwszych_swiecach_jest_bledem(tmp_path):
    class Puste(Zrodlo):
        def pobierz(self, para, interwal, od, do):
            return SwieceSurowe.puste()

    m = Magazyn(tmp_path)
    m.pobierz_braki(Puste(), ["EURUSD"], 0, 10 * DZIEN)  # before the first candle: normal
    m.pobierz_braki(Zrodlo(), ["EURUSD"], 0, 20 * DZIEN)
    with pytest.raises(BrakDanych):
        m.pobierz_braki(Puste(), ["EURUSD"], 0, 30 * DZIEN)
    assert m.pokrycie("EURUSD")[-1].do == 20 * DZIEN


def _pelny_magazyn(tmp_path, od, do):
    m = Magazyn(tmp_path)
    m.zapisz("EURUSD", "M1", Zakres(od, do), swiece(np.arange(od, do, 60)))
    return m


def test_silnik_nie_dostaje_niepelnych_danych(tmp_path):
    od, do = z_utc("2022-05-02"), z_utc("2022-05-20")
    m = _pelny_magazyn(tmp_path, od, do)
    assert len(wczytaj(m, "EURUSD", od, do))
    with pytest.raises(BrakDanych):
        wczytaj(m, "EURUSD", od, do + DZIEN)


def test_pierwsza_ucieta_swieca_nie_powstaje(tmp_path):
    m = _pelny_magazyn(tmp_path, z_utc("2022-05-02"), z_utc("2022-05-20"))
    d = zloz(wczytaj(m, "EURUSD", z_utc("2022-05-10"), z_utc("2022-05-14")), "D")
    assert czas.tekst_ny(d.t[0]) == "2022-05-10 17:00" and (d.n == 1440).all()


def test_nowsze_dane_wymagaja_kontroli_jakosci(tmp_path):
    od, do = z_utc("2023-12-20"), z_utc("2023-12-22")
    m = _pelny_magazyn(tmp_path, od, do)
    m.zapisz_zle_dni(z_utc("2026-01-01"), {"EURUSD": [5]})
    m.zapisz_zle_dni(z_utc("2024-01-01"), {"EURUSD": []})  # a shorter check changes nothing
    assert list(m.zle_dni("EURUSD", z_utc("2025-01-01"))) == [5]
    with pytest.raises(BrakDanych):
        m.zle_dni("EURUSD", z_utc("2026-02-01"))


def test_luka_przez_weekend_jest_w_raporcie():
    a = np.arange(z_ny("2016-09-12 10:00"), z_ny("2016-09-13 20:00"), 60)
    b = np.arange(z_ny("2016-09-26 10:00"), z_ny("2016-09-26 12:00"), 60)
    c = np.arange(z_ny("2016-09-30 16:00"), z_ny("2016-09-30 17:00"), 60)
    e = np.arange(z_ny("2016-10-02 17:00"), z_ny("2016-10-02 18:00"), 60)
    s = swiece(np.r_[a, b, c, e])
    l = luki(oczysc("EURUSD", s, int(s.t[-1]) + 60))
    # Tue 20:00 to Mon 10:00 thirteen days later, minus two weekends; the plain weekend is not a gap
    assert [x.minuty for x in l] == [(13 * 24 - 10 - 2 * 48) * 60, (4 * 24 + 4) * 60]
