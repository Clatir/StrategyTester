import json

import pytest

from tester import zamek as modul_zamka
from tester.historia import HistoriaNaruszona
from tester.licznik import BezLicznika, Licznik, pilnuj
from tester.wersja import wersja_kodu
from tester.zamek import ZajetyPlik, zamek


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
    assert (a.nr, b.nr, c.nr) == (1, 2, 3) and licznik.przebiegi() == 3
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
    pelny = licznik.historia.plik.read_text()
    wiersze = pelny.splitlines(keepends=True)
    zmieniony = json.loads(wiersze[1]) | {"strategia": "X"}
    zepsute = {
        "skasowany": None, "pusty": "", "bez końca": "".join(wiersze[:-1]), "bez początku": "".join(wiersze[1:]),
        "zmieniony": wiersze[0] + json.dumps(zmieniony) + "\n" + "".join(wiersze[2:]), "ucięty": pelny[:-5],
    }  # fmt: skip
    for tresc in zepsute.values():
        if tresc is None:
            licznik.historia.plik.unlink()
        else:
            licznik.historia.plik.write_text(tresc)
        with pytest.raises(HistoriaNaruszona):
            licznik.przebiegi()
        with pytest.raises(HistoriaNaruszona):
            start(licznik)
    licznik.historia.plik.write_text(pelny)
    assert licznik.przebiegi() == 4
    licznik.historia.swiadek.unlink()
    with pytest.raises(HistoriaNaruszona):
        start(licznik)
    assert not [
        n for n in (*dir(licznik), *dir(licznik.historia)) if "zer" in n or "usu" in n or "reset" in n
    ]


def test_przerwany_zapis_nie_blokuje_licznika(licznik):
    start(licznik)
    stary = licznik.historia.swiadek.read_text()
    start(licznik, 2)
    licznik.historia.swiadek.write_text(stary)  # killed between the two writes
    assert start(licznik, 3).nr == 3


def test_kopia_publiczna_nie_ma_wynikow(licznik):
    licznik.zakoncz(start(licznik), {"sredni_r": 0.123})
    assert "0.123" not in json.dumps(licznik.bez_wynikow()) and "wynik" not in licznik.bez_wynikow()[0]


def test_nietypowe_znaki_w_opisie_nie_psuja_licznika(licznik):
    for x, znak in enumerate("\u2028\u2029\x85\n\r"):
        start(licznik, x, strategia=f"a{znak}b")
    assert licznik.przebiegi() == 5


def test_przerwany_wpis_jest_pomijany_a_nastepny_zapisuje_sie_poprawnie(licznik):
    start(licznik)
    caly = licznik.historia.plik.read_bytes()
    licznik.historia.plik.write_bytes(caly + b'{"typ": "koniec", "nr"')
    assert licznik.przebiegi() == 1
    start(licznik, 2)
    assert licznik.przebiegi() == 2 and licznik.historia.plik.read_bytes().startswith(caly)


def test_awaria_przy_pierwszym_wpisie(licznik, monkeypatch):
    prawdziwy = licznik.historia._zapisz_swiadka
    monkeypatch.setattr(
        licznik.historia, "_zapisz_swiadka", lambda n, s: prawdziwy(n, s) if n == 0 else 1 / 0
    )
    with pytest.raises(ZeroDivisionError):
        start(licznik)
    monkeypatch.undo()
    assert licznik.przebiegi() == 1 and start(licznik, 2).nr == 2


def test_utrata_folderu_wynikow_nie_zeruje_licznika(tmp_path):
    def nowy():
        return Licznik(tmp_path / "wyniki", tmp_path / "dane" / "kontrola.json")

    start(nowy())
    nowy().historia.plik.unlink()
    with pytest.raises(HistoriaNaruszona):
        start(nowy())


def test_opublikowana_kopia_wykrywa_utrate_obu_plikow(licznik):
    start(licznik)
    start(licznik, 2)
    kopia = json.loads(json.dumps(licznik.bez_wynikow()))
    start(licznik, 3)
    licznik.sprawdz_z_kopia(kopia)
    licznik.historia.plik.unlink()
    licznik.historia.swiadek.unlink()
    start(licznik)
    with pytest.raises(HistoriaNaruszona):
        licznik.sprawdz_z_kopia(kopia)


def _pisz(folder, ile):
    from pathlib import Path

    for x in range(ile):
        start(Licznik(Path(folder)), x)


def test_odczyt_i_zapis_z_kilku_procesow_naraz(licznik):
    from tester.rownolegle import pula

    with pula(3) as p:
        prace = [p.submit(_pisz, str(licznik.historia.plik.parent), 15) for _ in range(3)]
        while not all(x.done() for x in prace):
            licznik.przebiegi()
        [x.result() for x in prace]
    assert licznik.przebiegi() == 45
    assert [w["nr"] for w in licznik.wpisy()] == list(range(1, 46))


def test_zamek_wpuszcza_jednego_i_nie_zostaje_po_zabitym_procesie(tmp_path):
    p = tmp_path / "x.jsonl"
    p.with_suffix(".zamek").write_text("")  # left on disk by a killed process
    with zamek(p, 0.1), pytest.raises(ZajetyPlik), zamek(p, 0.1):
        pass
    with zamek(p, 0.1):
        pass
    assert modul_zamka.CZEKAJ_S >= 30


def test_przebieg_pomocniczy_wymaga_policzonej_proby(licznik):
    for rodzaj in ("koszty", "losowe", "sejf"):
        with pytest.raises(BezLicznika):
            start(licznik, 1, rodzaj=rodzaj)
    start(licznik, 1)
    assert start(licznik, 1, rodzaj="koszty").nr == 2 and licznik.proby() == 1


def test_zmiana_zasad_w_kodzie_to_nowa_proba(licznik, monkeypatch):
    start(licznik)
    monkeypatch.setattr("tester.licznik.skrot_zasad", lambda: "inne")
    start(licznik)
    assert licznik.proby() == 2


def test_prawdziwe_ceny_tylko_przez_licznik(licznik):
    pilnuj(False, None)
    with pytest.raises(BezLicznika):
        pilnuj(True, None)
    p = start(licznik)
    pilnuj(True, p)
    with pytest.raises(BezLicznika):
        pilnuj(True, type(p)(p.nr + 1, p.plik, p.swiadek))
