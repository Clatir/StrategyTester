"""Yields and COT reports: what is read from the publishers' files and when it becomes known. Made-up numbers."""

import datetime as dt
import io
import zipfile
from dataclasses import replace

import numpy as np
import pytest
from bankowe import arkusz, odpowiedzi
from pomoc import bladzenie, m1_z_cen, plasko, z_makro

from tester import czas
from tester.dane import makro
from tester.dane.magazyn import BrakDanych
from tester.makro import Makro, Szereg
from tester.obok import ZObok, z_obok
from tester.przebieg import skrot_danych
from tester.syntetyczne import Syntetyczne


def dni(*x: str) -> np.ndarray:
    return np.array(x, "datetime64[D]")


def ny(t: np.ndarray) -> list[str]:
    return [czas.tekst_ny(int(x)) for x in t]


def test_stopa_jest_znana_dzien_po_nastepnym_notowaniu():
    # Monday; Thursday before Easter 2020, when the next quote came on Tuesday; Friday; the last one of the series.
    x = makro.znane_stopy(
        dni("2020-04-06", "2020-04-07", "2020-04-09", "2020-04-14", "2020-04-17", "2020-04-20")
    )
    assert ny(x) == [
        "2020-04-08 17:00", "2020-04-10 17:00", "2020-04-15 17:00", "2020-04-20 17:00", "2020-04-21 17:00", "2020-04-22 17:00",
    ]  # fmt: skip


def test_cot_jest_znany_w_poniedzialek_a_zalegly_po_nadrobieniu():
    x = makro.znane_cot(
        dni("2013-09-24", "2013-10-01", "2013-11-05", "2013-11-12", "2018-12-18", "2018-12-24", "2019-03-05", "2019-03-12", "2020-01-14")
    )  # fmt: skip
    assert ny(x) == [
        "2013-09-30 17:00", "2013-11-12 17:00", "2013-11-12 17:00", "2013-11-18 17:00", "2018-12-24 17:00", "2019-03-11 17:00",
        "2019-03-11 17:00", "2019-03-18 17:00", "2020-01-20 17:00",
    ]  # fmt: skip


def test_cot_z_tygodnia_z_dwoma_dniami_wolnymi_jest_znany_pozniej():
    # Christmas Day and the free 26 December 2014: the CFTC published on Tuesday 30 December.
    x = makro.znane_cot(dni("2014-12-16", "2014-12-23", "2014-12-30", "2012-11-27"))
    assert ny(x) == ["2014-12-22 17:00", "2014-12-30 17:00", "2015-01-05 17:00", "2012-12-05 17:00"]


def test_ostatnia_znana_wartosc_i_jej_wiek():
    d = czas.DOBA
    s = Szereg(np.array([0, d]), np.array([2 * d, 3 * d]), np.array([1.0, 2.0]))
    x = s.na(np.array([2 * d - 1, 2 * d, 3 * d - 1, 3 * d, 13 * d, 13 * d + 1]), 12)
    assert np.array_equal(x, [np.nan, 1, 1, 2, 2, np.nan], equal_nan=True)
    assert np.isnan(Szereg(*(np.empty(0),) * 3).na(np.array([5]), 12)).all()


def test_obciecie_danych_obcina_tez_makro():
    m = z_makro(bladzenie(czas.z_ny("2024-01-08 17:00"), 20, 1))
    t = int(m.t[0]) + 9 * czas.DOBA
    u = m.do(t)
    for a, b in ((m.makro.stopy, u.makro.stopy), (m.makro.cot, u.makro.cot)):
        for k in a:
            assert len(b[k]) == (a[k].znane <= t).sum() < len(a[k])
    assert m1_z_cen(0, plasko(1.1, 3)).do(60).makro is None


def test_bez_makro_skrot_danych_jest_taki_jak_dawniej():
    m = m1_z_cen(czas.z_ny("2024-01-08 17:00"), plasko(1.1, 50))
    assert skrot_danych(m) == "4046debb296fbe6b"
    x, y = z_makro(m, 1), z_makro(m, 2)
    assert len({skrot_danych(m), skrot_danych(x), skrot_danych(y)}) == 3 and skrot_danych(x) == skrot_danych(
        z_makro(m, 1)
    )


def test_zrodlo_dolacza_makro_tylko_gdy_strategia_go_czyta():
    od = czas.z_ny("2024-01-08 17:00")
    zr = Syntetyczne(1, False, od, od + 40 * czas.DOBA)
    zwykla = {
        "format": 1, "nazwa": "x", "kontekst": [], "sygnal": {"klocek": "donchian", "interwal": "H4", "ustawienia": {}},
        "potwierdzenie": [], "waznosc": {"swiece": 1, "interwal": "H4"}, "godziny": [], "sl": {"typ": "sygnal"}, "tp": {"typ": "sygnal"},
    }  # fmt: skip
    ze_stopami = {**zwykla, "kontekst": [{"klocek": "poziom_stop", "interwal": "D", "ustawienia": {}}]}
    assert z_obok(zr, [zwykla]) is zr
    zo = z_obok(zr, [zwykla, ze_stopami])
    assert isinstance(zo, ZObok) and not zo.pary and set(zo("EURUSD").makro.stopy) == set(makro.WALUTY)
    assert max(int(s.znane[-1]) for s in zo("EURUSD").makro.stopy.values()) <= zr.do


def test_sztuczne_stopy_sa_powtarzalne_i_nie_znaja_przyszlosci():
    od, do = czas.z_ny("2019-01-06 17:00"), czas.z_ny("2020-01-05 17:00")
    a, b = Syntetyczne(3, False, od, do).makro(), Syntetyczne(3, False, od, do).makro()
    assert a.odcisk() == b.odcisk() != Syntetyczne(4, False, od, do).makro().odcisk()
    assert set(a.cot) == set(makro.KONTRAKTY)
    for x in (*a.stopy.values(), *a.cot.values()):
        assert (np.diff(x.znane) >= 0).all() and (x.znane > x.dzien + czas.DOBA).all()


# --- the publishers' files


D1, D2 = dt.date(2020, 1, 2), dt.date(2020, 1, 3)


def test_pliki_csv_bez_naglowkow_i_dni_bez_notowania():
    assert makro.czytaj_fred(
        b"observation_date,DGS2\n2020-01-01,\n2020-01-02,1.58\n2020-01-03,.\n2005-12-30,4\n"
    ) == {D1: 1.58}
    assert makro.czytaj_ebc(b"KEY,TIME_PERIOD,OBS_VALUE\nYC,2020-01-02,-0.61\nYC,2020-01-03,-0.62\n") == {
        D1: -0.61,
        D2: -0.62,
    }
    snb = '\ufeff"CubeId";"rendoblid"\n\n"Date";"D0";"Value"\n"2020-01-02";"2J";"-0.7"\n"2020-01-03";"2J";\n"2020-01-03";"10J0";"0.1"\n'
    assert makro.czytaj_snb(snb.encode()) == {D1: -0.7}


def test_stopa_australii_bierze_kolumne_dwuletniej_z_obu_plikow():
    dawne = arkusz(
        [["Mnemonic", "INNA", "FCMYGBAG2D"], ["02-Jan-2020", 9, 0.9], ["03-Jan-2020", 9, ""]], "Data"
    )
    nowe = b"Series ID,FCMYGBAG2D,FCMYGBAG3D\n03-Jan-2020,0.8,7\n06-Jan-2020,,7\n"
    assert makro.czytaj_rba(nowe, dawne) == {D1: 0.9, D2: 0.8}
    with pytest.raises(makro.BladMakro, match="układ pliku"):
        makro.czytaj_rba(b"a,b\n", dawne)


def test_stopa_anglii_bierze_dwa_lata_i_tylko_potrzebne_pliki():
    plik = arkusz(
        [["UK nominal spot curve"], ["years:", 0.5, 1.0, 1.5, 2.0, 2.5], ["2020-01-02", 1, 2, 3, 4.5, 5]],
        "4. spot curve",
    )
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("GLC Nominal daily data_2016 to 2024.xlsx", plik)
        z.writestr("GLC Nominal daily data_1979 to 1984.xlsx", b"nie do czytania")
        z.writestr("opis.txt", b"nie do czytania")
    assert makro.czytaj_anglie(b.getvalue()) == {D1: 4.5}


def test_cot_to_kupione_minus_sprzedane_przez_wszystkie():
    w = {"report_date_as_yyyy_mm_dd": "2020-01-02T00:00:00.000", "open_interest_all": "200", "noncomm_positions_long_all": "30", "noncomm_positions_short_all": "80"}  # fmt: skip
    assert makro.czytaj_cot(
        [w, {**w, "report_date_as_yyyy_mm_dd": "2020-01-09", "open_interest_all": "0"}]
    ) == {D1: -0.25}


def test_pobieranie_zapisuje_komplet_albo_nic(tmp_path):
    with pytest.raises(makro.BladMakro, match=r"publicreporting\.cftc\.gov"):
        makro.pobierz(tmp_path, odpowiedzi("cftc"), lambda _: None)
    with pytest.raises(BrakDanych, match="Dane"):
        makro.wczytaj(tmp_path, 2**40)
    makro.pobierz(tmp_path, odpowiedzi(), lambda _: None)
    m = makro.wczytaj(tmp_path, czas.z_utc("2020-03-01"))
    assert set(m.stopy) == set(makro.WALUTY) and set(m.cot) == set(makro.KONTRAKTY)
    assert m.stopy["GBP"].wartosc[0] == 1.5 and np.isclose(m.cot["EUR"].wartosc[0], 1 / 3)
    assert max(int(x.znane[-1]) for x in (*m.stopy.values(), *m.cot.values())) <= czas.z_utc("2020-03-01")
    assert isinstance(m, Makro) and replace(m).odcisk() == m.odcisk()
