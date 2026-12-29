"""How long a test will take: said before it starts, and better after every finished one."""

import json
import time
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from pomoc import bladzenie, z_makro, z_sasiadami, zdarzenia
from program import PROSTA, czekaj, klient, ustaw_foldery

from tester import sciezki
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.przebieg import Przerwane
from tester.strategia import wczytaj
from tester.swiece import zloz
from tester.web import czas_testu, testy
from tester.web.praca import Praca

ICT = {
    "nazwa": "Luka po wymieceniu", "uzasadnienie": "Test programu.",
    "kontekst": [{"klocek": "wymiatanie", "interwal": "M15", "ustawienia": {}}],
    "sygnal": {"klocek": "luka", "interwal": "M5", "ustawienia": {}},
    "potwierdzenie": [], "waznosc": {"swiece": 12, "interwal": "M5"}, "warianty": [],
}  # fmt: skip
SWIECOWA = {**PROSTA, "warianty": []}
ZLECENIE = {"strategie": [SWIECOWA], "pary": ["EURUSD", "AUDUSD"], "od": "2012-01-02", "do": "2017-01-02"}


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)
    monkeypatch.setattr(czas_testu.rownolegle, "pamiec_gb", lambda: 64.0)


def szacunek(procesy=1, **zmiany) -> float:
    return testy._szacunek(testy.przygotuj({**ZLECENIE, **zmiany}, probny=True), procesy, probny=True)


def podglad(k, **zmiany) -> dict:
    o = k.post("/api/test/podglad", json={**ZLECENIE, **zmiany})
    assert o.status_code == 200, o.text
    return o.json()


# --- the guess


def test_szacunek_rosnie_z_tym_co_naprawde_trwa():
    zwykly = szacunek()
    assert szacunek(pary=["EURUSD"]) < zwykly < szacunek(pary=["EURUSD", "AUDUSD", "EURGBP"])
    assert szacunek(do="2014-01-02") < 0.7 * zwykly, "mniej lat"
    assert szacunek(strategie=[PROSTA], warianty=True) > 1.3 * zwykly, "wariant to następne wersje"
    assert szacunek(strategie=[SWIECOWA, {**SWIECOWA, "nazwa": "Druga"}]) > 1.3 * zwykly
    assert szacunek(strategie=[ICT]) > 3 * zwykly, "klocki ICT czytają każdą minutę"
    assert szacunek(procesy=2) < 0.8 * zwykly


def test_jedna_para_nie_dzieli_sie_rowno_na_rdzenie():
    """Every piece of the check loads the candles again, so eight cores do not make it eight times shorter."""

    def sama_kontrola(par, procesy, gotowe=0):
        z = testy.przygotuj({**ZLECENIE, "strategie": [ICT], "pary": par}, probny=True)
        u = replace(z.ustawienia, ile_losowych=0, wklad=False)
        stale = czas_testu.S_STARTU + czas_testu.S_OCENY
        return czas_testu.szacunek(replace(z, ustawienia=u), u.zakres.od, procesy, gotowe) - stale

    jedna = sama_kontrola(["EURUSD"], 1)
    assert sama_kontrola(["EURUSD"], 8) > 0.2 * jedna, "a nie 0.125"
    assert sama_kontrola(["EURUSD"], 4) > sama_kontrola(["EURUSD"], 8)
    piec = ["EURUSD", "AUDUSD", "EURGBP", "USDCHF", "EURAUD"]
    assert sama_kontrola(piec, 1) == pytest.approx(5 * jedna)
    assert sama_kontrola(piec, 1, gotowe=5) == 0, "wszystko sprawdzone przed przerwaniem"


def test_swiece_na_rozgrzewke_tez_przechodza_kontrole():
    """With real prices there are up to two years of them before the range."""
    z = testy.przygotuj(
        {**ZLECENIE, "strategie": [ICT], "od": "2015-01-01", "do": "2017-01-01"}, probny=False
    )
    u = z.ustawienia.zakres
    assert testy._szacunek(z, 1, probny=False) > 1.3 * czas_testu.szacunek(z, u.od, 1)


def test_szacunek_zna_losowe_wejscia_i_kontrole_przyszlosci():
    z = testy.przygotuj(ZLECENIE, probny=True)

    def ile(**u):
        return testy._szacunek(replace(z, ustawienia=replace(z.ustawienia, **u)), 1, probny=True)

    assert ile(ile_losowych=20_000) > ile() > ile(straznik=False) > 0


def test_losowe_poziomy_licza_sie_do_czasu():
    """Only for blocks with levels, and only in a test that asks what each block gives."""

    def ile(d, wklad=True):
        z = testy.przygotuj({**ZLECENIE, "strategie": [d]}, probny=True)
        u = replace(z.ustawienia, wklad=wklad, straznik=False)
        return czas_testu.szacunek(replace(z, ustawienia=u), u.zakres.od, 1)

    assert ile(SWIECOWA) == ile(SWIECOWA, wklad=False)
    m5, h1 = ICT, {**ICT, "sygnal": {**ICT["sygnal"], "interwal": "H1"}, "kontekst": [{**ICT["kontekst"][0], "interwal": "H4"}]}  # fmt: skip
    dodaje = [ile(d) - ile(d, wklad=False) for d in (h1, m5)]
    assert 0 < 2 * dodaje[0] < dodaje[1], "krótsze świece to więcej poziomów"


def test_mala_pamiec_i_inne_pary_zostawiaja_mniej_procesow(monkeypatch):
    czworo = szacunek(procesy=4)
    monkeypatch.setattr(czas_testu.rownolegle, "pamiec_gb", lambda: 3.0)
    assert szacunek(procesy=4) == pytest.approx(szacunek(procesy=2)) and szacunek(procesy=4) > czworo


# --- learning


def zmierz(*ile: float) -> None:
    """Tests that took `ile` times as long as was said."""
    for x in ile:
        czas_testu.zapamietaj(100.0, 100.0 * x)


def test_pierwszy_szacunek_jest_nazwany_a_nastepne_poprawia_ten_komputer():
    k = klient(probny=True, praca=Praca(1))
    pierwszy = podglad(k)
    assert pierwszy["sekund"] > 0 and pierwszy["pierwszy_szacunek"] is True
    zmierz(2.0)
    drugi = podglad(k)
    assert drugi["sekund"] == pytest.approx(2 * pierwszy["sekund"], abs=1.5)
    assert drugi["pierwszy_szacunek"] is False


def test_jeden_dziwny_test_nie_psuje_nastepnych_a_stare_przestaja_sie_liczyc():
    zmierz(2.0, 2.0, 50.0)
    assert czas_testu.poprawka_komputera() == 2.0
    zmierz(*[0.5] * 5)
    assert czas_testu.poprawka_komputera() == 0.5


@pytest.mark.parametrize("tresc", ["", "{", "[]", '{"format": 1}', '{"wzor": "inny", "testy": [[100, 900]]}'])
def test_zepsuty_plik_z_czasami_niczego_nie_zatrzymuje(tresc):
    plik = sciezki.dane() / "czasy_testow.json"
    plik.parent.mkdir(parents=True)
    plik.write_text(tresc)
    assert czas_testu.poprawka_komputera() is None
    zmierz(3.0)
    assert czas_testu.poprawka_komputera() == 3.0


def test_plik_z_nowszej_wersji_zostaje_nietkniety():
    plik = sciezki.dane() / "czasy_testow.json"
    plik.parent.mkdir(parents=True)
    plik.write_text(nowszy := json.dumps({"format": 99, "stosunki": {"inna": "budowa"}}))
    assert czas_testu.poprawka_komputera() is None
    zmierz(3.0)
    assert plik.read_text() == nowszy


def test_krotki_test_nie_uczy_bo_mierzy_glownie_start_programu():
    czas_testu.zapamietaj(20.0, 90.0)
    assert czas_testu.poprawka_komputera() is None


# --- which tests teach


@pytest.fixture
def program(monkeypatch):
    """The screen „Test” with the counting replaced: only what is remembered about time is looked at."""

    k, zapisane = klient(probny=True, praca=Praca(1)), []

    def test(wykonaj) -> str:
        monkeypatch.setattr(testy, "wykonaj", lambda *_, **__: wykonaj())
        assert k.post("/api/test", json=ZLECENIE).status_code == 200
        return czekaj(k, 20)["stan"]

    monkeypatch.setattr(czas_testu, "zapamietaj", lambda ile, sekundy: zapisane.append(ile))
    return SimpleNamespace(k=k, test=test, zapisane=zapisane)


def test_uczy_tylko_test_policzony_od_poczatku_do_konca(program):
    def przerwany():
        raise Przerwane("Test przerwany.")

    def zly():
        raise ValueError("coś nie tak")

    assert (program.test(przerwany), program.test(zly), program.zapisane) == ("przerwane", "blad", [])
    assert program.test(lambda: "wynik") == "gotowe"
    assert program.zapisane == [pytest.approx(szacunek())], "bez poprawki, bo to ona ma wyjść z porównania"


def test_nieudany_zapis_czasu_nie_psuje_gotowego_testu(monkeypatch):
    def pelny_dysk(*_, **__):
        raise OSError(28, "Brak miejsca na dysku")

    monkeypatch.setattr(czas_testu.pliki, "zapisz_json", pelny_dysk)
    zmierz(2.0)
    assert czas_testu.poprawka_komputera() is None


def test_dokonczenie_przerwanego_trwa_krocej_i_nie_uczy(program):
    caly = podglad(program.k)["sekund"]
    folder = sciezki.wyniki() / "czesciowe" / testy.przygotuj(ZLECENIE, probny=True).skrot(testy.PROBNE)
    folder.mkdir(parents=True)
    for x in ("a", "b"):
        (folder / f"EURUSD-{x}.pkl").write_bytes(b"")
    assert podglad(program.k)["sekund"] < caly
    assert program.test(lambda: "wynik") == "gotowe" and program.zapisane == []


def test_czas_nie_trafia_do_wyniku_a_ten_sam_test_daje_to_samo(monkeypatch):
    """The whole way once with a computer that has learned something and once with one that has not."""
    monkeypatch.setattr(testy, "PROBNE_DO", "2012-09-01")
    monkeypatch.setattr(czas_testu, "MIN_SEKUND", 0.0)
    p = Praca(1)
    k = klient(probny=True, praca=p)
    z = {"strategie": [SWIECOWA], "pary": ["EURUSD"]}
    wynik = []
    for _ in range(2):
        k.post("/api/test", json=z)
        s = czekaj(k)
        assert s["stan"] == "gotowe", s
        wynik.append(json.loads((sciezki.wyniki() / "program" / s["wynik"] / "wynik.json").read_text()))
    p.zakoncz()
    assert len(json.loads((sciezki.dane() / "czasy_testow.json").read_text())["testy"]) == 2
    a, b = ({x: y for x, y in w.items() if x not in ("kiedy", "przebiegi")} for w in wynik)
    assert a == b


# --- the screen asks after every change


def test_podglad_nie_zwalnia():
    """All the shipped strategies with all their variants: the estimate alone may not be felt."""
    definicje = [json.loads(p.read_text()) for p in sorted(sciezki.wbudowane().glob("[0-9]*.json"))]
    z = testy.przygotuj({"strategie": definicje, "pary": ["EURUSD"], "warianty": True}, probny=True)
    wersje = [d for b in z.badane for d in b.warianty]

    def trwa(co):
        start = time.process_time()
        co()
        return time.process_time() - start

    def szacunek():
        testy._szacunek(z, 4, probny=True)
        czas_testu.poprawka_komputera()

    # Reading the same strategies is the measure: a limit in seconds failed on a slow day of the build machine.
    pary = [(trwa(szacunek), trwa(lambda: [wczytaj(d) for d in wersje])) for _ in range(5)]
    podglad, wczytanie = (min(x) for x in zip(*pary, strict=True))
    assert podglad < 3 * wczytanie, (
        f"{podglad / wczytanie:.1f} razy dłużej niż wczytanie {len(wersje)} strategii"
    )


def test_kazdy_klocek_z_domyslnym_zleceniem_na_poziomie_jest_na_liscie():
    """A new block with such orders takes longer to check, so it has to be added to the list."""
    od = z_ny("2015-01-04 17:00")
    m = z_makro(z_sasiadami(bladzenie(od, 200, 3), lambda p, i: bladzenie(od, 200, 30 + i, para=p)))
    z_poziomem = {
        k.id
        for k in REJESTR.values()
        if "sygnal" in k.role and (~np.isnan(zdarzenia(k, zloz(m, "H1"), m, k.ustawienia({})).limit)).any()
    }
    assert z_poziomem and z_poziomem <= czas_testu.NA_POZIOMIE <= set(REJESTR)
