"""The calibration itself: does it notice a method that sees the future?"""

import json

import numpy as np

from tester import kalibracja
from tester.czas import z_ny
from tester.ocena import BRAK, OBIECUJACA
from tester.syntetyczne import swiece


def zestaw(roznica=0.0, bije=False, werdykt=BRAK):
    x = {"nazwa": "a", "n": 200, "srednia": roznica, "przedzial": {"od": -0.1, "do": 0.1}, "p_holm": 0.5,
         "losowe": {"lepsza_od": 99.0 if bije else 50.0, "srednia": 0.0}, "werdykt": werdykt, "dsr": 0.1, "wklad": []}  # fmt: skip
    return [x, {**x, "nazwa": "b"}]


def uwagi(zestawy, **k):
    return kalibracja.uwagi(kalibracja.podsumuj(zestawy), **{"przewaga": False, "z_kosztami": False, **k})


def test_szum_przechodzi_a_przeciek_nie():
    los = np.random.default_rng(1).normal(0, 0.05, 200)
    assert uwagi([zestaw(x) for x in los]) == []
    assert "wiecej_niz_losowe" in uwagi([zestaw(x + 0.02) for x in los])[0]
    assert uwagi([zestaw(x + 0.02) for x in los], z_kosztami=True)
    assert "bije_losowe" in uwagi([zestaw(x, bije=i % 5 == 0) for i, x in enumerate(los)])[0]


def test_werdykt_na_szumie_i_na_przewadze():
    dobre = [zestaw(0.0, werdykt=OBIECUJACA)] * 9 + [zestaw()]
    assert "za często" in uwagi(dobre)[0] and uwagi(dobre, przewaga=True) == []
    assert uwagi([zestaw()] * 10, przewaga=True) == ["dodana przewaga nie została znaleziona"]


def test_kalibracja_bez_transakcji_niczego_nie_dowodzi():
    pusto = [[{**x, "n": 5, "srednia": 9.0} for x in zestaw(9.0, bije=True)]] * 200
    assert uwagi(pusto) == ["za mało transakcji, żeby cokolwiek sprawdzić"]


def test_przeciek_w_jednej_strategii_nie_ginie_w_sredniej():
    # One of twenty strategies beats random entries in 20% of sets: the mean of all rises only by 1 point.
    def z(i):
        x = zestaw()[0]
        return [{**x, "nazwa": str(n)} for n in range(19)] + [{**zestaw(bije=i % 5 == 0)[0], "nazwa": "zła"}]

    u = uwagi([z(i) for i in range(100)])
    assert len(u) == 1 and u[0].startswith("zła: bije_losowe w 20.0%")


def test_kalibracja_rundy_bierze_jej_strategie_i_pary():
    lista, u = kalibracja._zakres(1)
    assert lista[0].nazwa.startswith("9.1") and len(u.zakres.pary) == 5 and u.wczesniej == 27
    assert kalibracja.wersja(1) != kalibracja.wersja()
    assert kalibracja._zakres(0)[0] == kalibracja.badane()


def test_zbyt_czesta_ocena_wkladu_na_szumie():
    def z(ile):
        return [
            [
                {**x, "wklad": ["poprawia wynik"] * ile + ["bez wyraźnego wpływu"] * (40 - ile)}
                for x in zestaw()
            ]
        ] * 9

    assert uwagi(z(1)) == [] and "poprawia wynik" in uwagi(z(4))[0]


def test_pary_z_jedna_waluta_sa_skorelowane():
    od, do = z_ny("2020-01-05 17:00"), z_ny("2020-03-01 17:00")
    r = {p: np.diff(np.log(swiece(3, False, od, do, p).c)) for p in ("EURUSD", "AUDUSD", "USDCHF", "EURAUD")}
    n = min(map(len, r.values()))
    k = np.corrcoef([x[:n] for x in r.values()])
    assert 0.35 < k[0, 1] < 0.65 and -0.65 < k[0, 2] < -0.35 and -0.65 < k[1, 3] < -0.35


def test_urwany_wiersz_nie_przerywa_kalibracji(tmp_path, monkeypatch):
    monkeypatch.setattr(kalibracja, "zestaw", None)
    plik = tmp_path / "szum.jsonl"
    plik.write_text(
        "".join(
            json.dumps({"kod": kalibracja.wersja(), "ziarno": i, "wynik": zestaw()}) + "\n" for i in range(3)
        )
        + '{"kod": "x'
    )
    w = kalibracja.policz(3, False, True, plik, 1, lambda *_: None)
    assert w["zestawy"] == 3 and plik.read_text().endswith("\n")
