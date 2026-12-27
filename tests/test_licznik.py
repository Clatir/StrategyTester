import json

import pytest

from tester.licznik import Licznik, LicznikNaruszony, wersja_kodu


@pytest.fixture
def licznik(tmp_path):
    return Licznik(tmp_path)


def start(l, x=1, rodzaj="wariant", strategia="S", **zakres):
    return l.rozpocznij(
        rodzaj, strategia, {"nazwa": strategia, "x": x}, zakres=zakres, koszty={}, dane="syntetyczne"
    )


def test_kazdy_przebieg_sie_liczy_takze_nieudany(licznik):
    assert licznik.przebiegi() == 0
    a, b, c = start(licznik), start(licznik, 2), start(licznik, 2)
    licznik.zakoncz(a, {"sredni_r": -0.1})
    licznik.zakoncz(b, {"blad": "przerwane"})
    assert (a, b, c) == (1, 2, 3) and licznik.przebiegi() == 3
    # The third run repeats the second one; a different date range is a new trial.
    assert licznik.proby() == 2
    start(licznik, 2, od="2015")
    start(licznik, 2, rodzaj="koszty")
    start(licznik, 5, rodzaj="ablacja", strategia="Inna")
    assert licznik.proby() == 4 and licznik.proby("S") == 3 and licznik.przebiegi() == 6


def test_wpis_ma_ustawienia_zakres_date_wersje_i_wynik(licznik):
    nr = start(licznik, od="2010", do="2020")
    licznik.zakoncz(nr, {"n": 5})
    s, k = licznik.wpisy()
    assert s["definicja"]["x"] == 1 and s["zakres"] == {"od": "2010", "do": "2020"}
    assert s["czas"] and s["kod"] == wersja_kodu() and k["wynik"] == {"n": 5}


def test_licznika_nie_da_sie_wyzerowac_ani_poprawic(licznik):
    for x in range(4):
        start(licznik, x)
    pelny = licznik.plik.read_text()
    wiersze = pelny.splitlines(keepends=True)
    zmieniony = json.loads(wiersze[1]) | {"strategia": "X"}
    zepsute = {
        "skasowany": None, "pusty": "", "bez końca": "".join(wiersze[:-1]), "bez początku": "".join(wiersze[1:]),
        "zmieniony": wiersze[0] + json.dumps(zmieniony) + "\n" + "".join(wiersze[2:]), "ucięty": pelny[:-5],
    }  # fmt: skip
    for tresc in zepsute.values():
        if tresc is None:
            licznik.plik.unlink()
        else:
            licznik.plik.write_text(tresc)
        with pytest.raises(LicznikNaruszony):
            licznik.przebiegi()
        with pytest.raises(LicznikNaruszony):
            start(licznik)
    licznik.plik.write_text(pelny)
    assert licznik.przebiegi() == 4
    licznik.swiadek.unlink()
    with pytest.raises(LicznikNaruszony):
        start(licznik)
    assert not [n for n in dir(licznik) if "zer" in n or "usu" in n or "reset" in n]


def test_przerwany_zapis_nie_blokuje_licznika(licznik):
    start(licznik)
    stary = licznik.swiadek.read_text()
    start(licznik, 2)
    licznik.swiadek.write_text(stary)  # killed between the two writes
    assert start(licznik, 3) == 3


def test_kopia_publiczna_nie_ma_wynikow(licznik):
    licznik.zakoncz(start(licznik), {"sredni_r": 0.123})
    assert "0.123" not in json.dumps(licznik.bez_wynikow()) and "wynik" not in licznik.bez_wynikow()[0]
