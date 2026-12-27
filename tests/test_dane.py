import numpy as np
import pytest

from tester import czas
from tester.czas import z_ny, z_utc
from tester.dane import jakosc
from tester.dane.magazyn import DZIEN, Magazyn, Zakres
from tester.dane.zrodlo import SwieceSurowe
from tester.swiece import oczysc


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


def test_zakaz_wejsc_w_okresie_skazonym_i_w_zlych_dniach():
    t = np.array(
        [
            z_ny(x)
            for x in (
                "2021-01-06 10:00",
                "2022-05-11 10:00",
                "2024-07-31 10:00",
                "2024-08-06 10:00",
                "2024-08-07 10:00",
            )
        ]
    )
    zle = czas.numer_doby_fx(t[4:])
    assert list(jakosc.zakaz_wejsc(t, zle)) == [False, True, True, False, True]
