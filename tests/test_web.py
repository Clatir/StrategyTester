"""The local program through its HTTP interface, on made-up prices."""

import json
import os
import pickle
import threading
import time
from dataclasses import replace
from functools import partial

import httpx
import numpy as np
import pytest
from bankowe import odpowiedzi
from fastapi.testclient import TestClient
from pomoc import bladzenie
from program import PROSTA, czekaj, klient, ustaw_foldery

from tester import __version__, czas, klucz, ocena, pliki, protokol, sciezki, zegar
from tester.czas import z_ny, z_utc
from tester.dane import makro
from tester.dane.eodhd import LIMIT_DOBOWY, BladEODHD, KlientEODHD
from tester.dane.magazyn import BrakDanych, Magazyn
from tester.dane.magazyn import Zakres as ZakresDanych
from tester.dane.zrodlo import SwieceSurowe
from tester.klocki import REJESTR
from tester.obok import z_obok
from tester.sejf import SEJF_OD, sejf_programu
from tester.silnik import Koszty
from tester.silnik.realizacja import POWODY, SL_KROCZACY
from tester.swiece import zloz
from tester.web import nowosci, system, testy, wykres, wyniki
from tester.web import praca as modul_pracy
from tester.web.bledy import ZROZUMIALE
from tester.web.praca import Praca, Zajete

SEKRET = "tajny-klucz-123456"


@pytest.fixture(scope="module", autouse=True)
def foldery(tmp_path_factory):
    f = tmp_path_factory.mktemp("program")
    with pytest.MonkeyPatch.context() as m:
        ustaw_foldery(m, f)
        yield f


@pytest.fixture
def k():
    return klient()


# --- only this computer


def test_obca_strona_nie_steruje_programem(k):
    assert k.get("/api/stan").status_code == 200
    assert k.get("/api/stan", headers={"Host": "zla-strona.pl"}).status_code == 403
    assert k.get("/api/stan", headers={"Host": "testserver"}).status_code == 403
    for adres in ("/", "/api/stan"):  # a click in a hidden frame of another page comes from our own page
        o = k.get(adres).headers
        assert o["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in o["content-security-policy"]
    obca = TestClient(k.app, "http://127.0.0.1")
    for metoda, adres in (
        ("POST", "/api/zamknij"),
        ("POST", "/api/klucz"),
        ("DELETE", "/api/klucz"),
        ("DELETE", "/api/strategie/x"),
    ):
        assert obca.request(metoda, adres).status_code == 403
    # No permission for other origins is ever given.
    o = k.options(
        "/api/klucz", headers={"Origin": "http://zla-strona.pl", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in o.headers


def test_uszkodzony_licznik_nie_zabiera_calego_programu(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)
    k = klient(probny=True)
    assert k.get("/api/stan").json()["proby"] == 0
    (sciezki.wyniki() / "probne").mkdir(parents=True)
    (sciezki.wyniki() / "probne" / "licznik_prob.jsonl").write_text("to nie jest wpis\n")
    s = k.get("/api/stan")
    assert s.status_code == 200 and (s.json()["wersja"], s.json()["proby"]) == (__version__, None)
    assert s.json()["blad_licznika"] and s.json()["praca"]["stan"] == "brak"


# --- strategies


def test_strategie_startowe_sa_na_liscie_z_opisem(k):
    s = k.get("/api/strategie").json()
    assert len(s) >= 10 and all(x["opis"] and len(x["warianty"]) >= 1 for x in s)
    assert s[0]["definicja"]["nazwa"].startswith("5.1") and s[0]["ostatni"] is None
    numery = [tuple(map(int, x["definicja"]["nazwa"].split()[0].split("."))) for x in s]
    assert numery == sorted(numery) and numery[-1][0] == 12


def test_zapis_zmiana_i_usuniecie_strategii(k):
    id_ = k.post("/api/strategie", json={"definicja": PROSTA}).json()["id"]
    assert id_ == "zazolc-srednie-1"
    x = next(x for x in k.get("/api/strategie").json() if x["id"] == id_)
    assert x["definicja"]["warianty"] == PROSTA["warianty"]
    assert x["definicja"]["sl"] == {"typ": "sygnal"}, "wszystkie ustawienia są zapisane wprost"
    o = k.post("/api/strategie", json={"definicja": PROSTA})
    assert o.status_code == 422 and "już istnieje" in o.json()["blad"]
    zmieniona = {**PROSTA, "uzasadnienie": "Inne."}
    assert k.post("/api/strategie", json={"id": id_, "definicja": zmieniona}).json()["id"] == id_
    assert json.loads(k.get(f"/api/strategie/{id_}/plik").text)["uzasadnienie"] == "Inne."
    k.delete(f"/api/strategie/{id_}")
    assert id_ not in {x["id"] for x in k.get("/api/strategie").json()}


@pytest.mark.parametrize("id_", ["..%2F..%2Fx", "../../etc/passwd", "A", "a/b", ""])
def test_nazwa_pliku_nie_wychodzi_z_folderu(k, id_):
    assert k.delete(f"/api/strategie/{id_}").status_code in (404, 405, 422)
    assert k.post("/api/strategie", json={"id": id_ or "/", "definicja": PROSTA}).status_code == 422


@pytest.mark.parametrize(
    ("zmiana", "czego"),
    [
        ({"sygnal": {"klocek": "nie-ma", "interwal": "H1"}}, "nie-ma"),
        ({"sygnal": None}, ""),
        ({"nazwa": ""}, ""),
        ({"warianty": [{"sygnal.ustawienia.wolna": 100000}]}, ""),
        ({"warianty": [{"sygnal.ustawienia.wolna": 21 + i} for i in range(21)]}, "20"),
    ],
)
def test_zla_strategia_ma_zrozumialy_blad(k, zmiana, czego):
    o = k.post("/api/opis", json={**PROSTA, **zmiana})
    assert o.status_code == 200 and czego in o.json()["blad"]
    o = k.post("/api/strategie", json={"definicja": {**PROSTA, **zmiana}})
    assert o.status_code == 422 and "Traceback" not in o.text


def test_edytor_dostaje_kazdy_klocek_z_granicami(k):
    x = k.get("/api/klocki").json()
    assert {y["id"] for y in x["klocki"]} == set(REJESTR)
    assert all({"min", "maks", "opcje", "nazwa"} <= set(p) for y in x["klocki"] for p in y["parametry"])


# --- the key


def test_klucz_jest_zapisany_po_probie_i_nigdy_nie_wraca(k, monkeypatch):
    uzyte = []
    monkeypatch.setattr(KlientEODHD, "pobierz", lambda self, *a: uzyte.append(a))
    assert k.get("/api/dane").json()["klucz"] is False
    o = k.post("/api/klucz", json={"klucz": f"  {SEKRET} "})
    assert o.json() == {"klucz": True} and len(uzyte) == 1 and klucz.odczytaj() == SEKRET
    for adres in ("/api/dane", "/api/stan", "/api/test"):
        assert SEKRET not in k.get(adres).text
    assert k.delete("/api/klucz").json() == {"klucz": False} and klucz.odczytaj() is None


def test_odrzucony_klucz_nie_jest_zapisany_ani_pokazany(k, monkeypatch):
    def odmowa(self, *a):
        raise BladEODHD(f"401 https://eodhd.com/api/intraday?api_token={SEKRET}")

    monkeypatch.setattr(KlientEODHD, "pobierz", odmowa)
    o = k.post("/api/klucz", json={"klucz": SEKRET})
    assert o.status_code == 422 and SEKRET not in o.text and klucz.odczytaj() is None
    assert k.post("/api/klucz", json={"klucz": "krótki klucz"}).status_code == 422


# --- the screen „Dane”


def test_ekran_danych_sklada_sie_z_czesci(k, monkeypatch):
    """A damaged counter or a key from another computer spoils one line, not the whole screen."""
    monkeypatch.setattr(zegar, "teraz", lambda: z_ny("2026-12-23 18:00"))
    m = Magazyn(sciezki.dane())
    od, do = z_utc("2009-09-01"), z_ny("2026-12-21 17:00")
    m.zapisz("USDCHF", "M1", ZakresDanych(od, do), SwieceSurowe.puste())
    limit, stan = sciezki.dane() / "limit_eodhd.json", sciezki.dane() / "stan_danych.json"
    x = k.get("/api/dane").json()
    assert not any(x[b] for b in ("blad_klucza", "blad_limitu", "blad_stanu")) and x["wywolania"] == 0
    p = {y["para"]: y for y in x["pary"]}["USDCHF"]
    assert p["pobrane"] == [["2009-09-01", "2026-12-21"]] and p["brakuje"] == [["2026-12-21", "2026-12-23"]]
    assert p["brakuje_dni"] == 2
    pliki.zapisz_tekst(limit, "{")
    pliki.zapisz_tekst(stan, "{")
    os.utime(limit, (zegar.teraz(), zegar.teraz()))
    pliki.zapisz_bajty(sciezki.dane() / klucz.NAZWA, b"\xff\xfe\x00")
    x = k.get("/api/dane").json()
    assert "Wklej klucz" in x["blad_klucza"] and "limit_eodhd.json" in x["blad_limitu"]
    assert (x["klucz"], x["wywolania"]) == (True, LIMIT_DOBOWY) and len(x["pary"]) == 5
    assert {y["para"]: y["sa_dane"] for y in k.get("/api/test").json()["pary"]}["USDCHF"] is True
    o = k.post("/api/dane/pobierz", json={"pary": ["USDCHF"]})
    assert o.status_code == 200 and "Wklej klucz" in czekaj(k)["komunikat"]
    k.delete("/api/klucz")
    limit.unlink()
    assert k.get("/api/dane").json()["blad_klucza"] is None
    assert k.post("/api/dane/pobierz", json={"pary": []}).json()["pole"] == "pary"


def test_stopy_i_cot_pobieraja_sie_bez_klucza(k, monkeypatch):
    x = k.get("/api/dane").json()
    assert (x["makro"], x["blad_makro"], x["klucz"]) == ({}, None, False)
    monkeypatch.setattr(makro, "pobierz", partial(makro.pobierz, transport=odpowiedzi("cftc")))
    assert k.post("/api/dane/pobierz-makro", json={}).json()["rodzaj"] == "dane"
    x = czekaj(k)
    assert x["stan"] == "blad" and "publicreporting.cftc.gov" in x["komunikat"]
    assert k.get("/api/dane").json()["makro"] == {}
    monkeypatch.setattr(makro, "pobierz", partial(makro.pobierz.func, transport=odpowiedzi()))
    k.post("/api/dane/pobierz-makro", json={})
    assert czekaj(k)["stan"] == "gotowe"
    assert k.get("/api/dane").json()["makro"] == dict.fromkeys(makro.NAZWY, "2020-05-29")
    for n in makro.NAZWY:
        (sciezki.dane() / "makro" / f"{n}.csv").unlink()


def test_strategia_ze_stopami_bez_danych_mowi_gdzie_je_pobrac(k):
    d = {**PROSTA, "kontekst": [{"klocek": "poziom_stop", "interwal": "D", "ustawienia": {}}]}
    with pytest.raises(BrakDanych, match="na ekranie „Dane”"):
        z_obok(testy.zrodlo(0, 1, probny=False), [d]).odcisk("EURUSD")
    assert BrakDanych in ZROZUMIALE


# --- the order for a test


@pytest.mark.parametrize(
    ("zmiana", "czego", "pole"),
    [
        ({"strategie": []}, "strategii", None),
        ({"strategie": "x"}, "strategii", None),
        ({"pary": []}, "parę", "pary"),
        ({"pary": ["XAUUSD"]}, "parę", "pary"),
        ({"od": "2009-01-01"}, "25.09.2009", "od"),
        ({"do": "2025-06-01"}, "sejfie", "do"),
        ({"od": "2025-05-01", "do": "2025-06-01"}, "sejfie", "od"),
        ({"od": "2015-01-01", "do": "2015-03-01"}, "pół roku", "do"),
        ({"od": "2016-01-01", "do": "2015-03-01"}, "późniejsza", "do"),
        ({"od": "wczoraj"}, "postaci", "od"),
        ({"od": ""}, "pusta", "od"),
        ({"do": None}, "pusta", "do"),
        ({"do": "2015-02-30"}, "kalendarzu", "do"),
        ({"do": 20150101}, "pusta", "do"),
        ({"od": "2015-01-01", "do": "2017-01-01", "warianty": True}, "od 01.01.2018", "do"),
        ({"od": "2012-01-02", "do": "2015-01-01", "warianty": True}, "od 01.01.2015", "do"),
        ({"od": "2012-02-01", "do": "2015-06-01", "warianty": True}, "od 01.01.2016", "do"),
        ({"koszty": {"spread": {"EURUSD": -1}}}, "Spread EURUSD", "koszty.spread.EURUSD"),
        ({"koszty": {"spread": {"EURUSD": 0}}}, "od 0,1 do 50", "koszty.spread.EURUSD"),
        ({"koszty": {"spread": {"EURUSD": "1,2"}}}, "liczbę", "koszty.spread.EURUSD"),
        ({"koszty": {"spread": {"EURUSD": None}}}, "liczbę", "koszty.spread.EURUSD"),
        ({"koszty": {"spread": {"XAUUSD": 1}}}, "XAUUSD", "pary"),
        ({"koszty": {"poslizg": 1000}}, "pipsów", "koszty.poslizg"),
        ({"koszty": {"swap": True}}, "liczbę", "koszty.swap"),
        ({"koszty": {"swap": 10**400}}, "liczbę", "koszty.swap"),
        ({"koszty": 5}, "Koszty", None),
        ({"strategie": [PROSTA, PROSTA]}, "nazwę", None),
        ({"strategie": [{**PROSTA, "nazwa": ""}]}, "nazwę", "definicja.nazwa"),
        ({"strategie": [None]}, "plik strategii", None),
    ],
)
def test_zle_zlecenie_nie_zuzywa_proby(k, zmiana, czego, pole):
    przed = k.get("/api/stan").json()
    for adres in ("/api/test", "/api/test/podglad"):
        o = k.post(adres, json={"strategie": [PROSTA], "pary": ["EURUSD"], **zmiana})
        assert o.status_code == 422 and czego in o.json()["blad"], o.text
        assert o.json()["pole"] == pole
    assert k.get("/api/stan").json() == przed


@pytest.mark.parametrize("x", ["NaN", "Infinity", "-Infinity"])
def test_nieskonczony_koszt_nie_przechodzi(k, x):
    tresc = json.dumps({"strategie": [PROSTA], "pary": ["EURUSD"], "koszty": {"poslizg": "X"}}).replace(
        '"X"', x
    )
    o = k.post("/api/test", content=tresc, headers={"Content-Type": "application/json"})
    assert o.status_code == 422 and o.json()["blad"], o.text


def test_data_moze_byc_wpisana_po_polsku():
    z = testy.przygotuj(
        {"strategie": [PROSTA], "pary": ["EURUSD"], "od": "5.1.2015", "do": "05.01.2017"}, probny=False
    )
    assert (z.ustawienia.zakres.od, z.ustawienia.zakres.do) == (z_utc("2015-01-05"), z_utc("2017-01-05"))


def test_kazdy_blad_ma_jedna_postac(k):
    for o in (
        k.get("/api/nie-ma"), k.post("/api/stan"), k.get("/api/wyniki/20200101-000000-abcd"), k.get("/api/wyniki/x/y/transakcje"),
        k.post("/api/test", content=b"{"), k.post("/api/test", json=[1]), k.get("/api/stan", headers={"Host": "x.pl"}),
        TestClient(k.app).post("/api/test"), k.post("/api/otworz-folder", json={"co": "windows"}), k.post("/api/klucz", json={"klucz": "x"}),
    ):  # fmt: skip
        x = o.json()
        assert o.status_code >= 400 and set(x) == {"blad", "pole"} and x["blad"].endswith("."), o.text


def test_blad_programu_nie_pokazuje_wnetrza(k, monkeypatch, caplog):
    def zepsute(*_):
        raise ValueError(f"list index out of range api_token={SEKRET}")

    monkeypatch.setattr(testy, "zakres_mozliwy", zepsute)
    o = k.get("/api/test")
    assert o.status_code == 500 and "tester.log" in o.json()["blad"]
    assert "index" not in o.text and SEKRET not in o.text


def test_brak_danych_nie_zuzywa_proby(k):
    przed = k.get("/api/stan").json()
    assert k.post("/api/test", json={"strategie": [PROSTA], "pary": ["EURUSD"]}).status_code == 200
    s = czekaj(k)
    assert s["stan"] == "blad" and s["komunikat"]
    assert {x: v for x, v in k.get("/api/stan").json().items() if x != "praca"} == {
        x: v for x, v in przed.items() if x != "praca"
    }


def test_podzial_na_nauke_i_test():
    z = testy.przygotuj({"strategie": [PROSTA], "pary": ["EURUSD"], "warianty": True}, probny=False)
    okna = z.ustawienia.okna
    assert okna[0][0] - z.ustawienia.zakres.od > 3 * 365 * 86400 and okna[-1][1] == z.ustawienia.zakres.do
    z = testy.przygotuj({"strategie": [PROSTA], "pary": ["EURUSD"]}, probny=False)
    assert len(z.badane[0].warianty) == 1 and z.ustawienia.okna == (
        (z.ustawienia.zakres.od, z.ustawienia.zakres.do),
    )


# --- one job at a time


def test_jedna_praca_naraz_z_przerwaniem(monkeypatch):
    p, stoi = Praca(1), threading.Event()

    def dluga(x):
        x.postep("Liczę", 0.5)
        stoi.set()
        while not x.przerwana():
            time.sleep(0.01)
        raise modul_pracy.Przerwane("x")

    k = klient(praca=p)
    p.zacznij("test", "długa", dluga)
    assert stoi.wait(5)
    s = k.get("/api/stan").json()["praca"]
    assert (s["stan"], s["etap"], s["udzial"]) == ("trwa", "Liczę", 0.5)
    assert (s["mozna_przerwac"], s["zostalo_s"]) == (True, None), "po chwili nie da się jeszcze nic oszacować"
    monkeypatch.setattr(modul_pracy.time, "monotonic", lambda m=time.monotonic: m() + 100)
    p.postep("Liczę", 0.8)
    assert 23 <= k.get("/api/stan").json()["praca"]["zostalo_s"] <= 26
    with pytest.raises(Zajete):
        p.zacznij("test", "druga", dluga)
    k.post("/api/praca/przerwij")
    assert czekaj(k, 5)["stan"] == "przerwane"
    p.zacznij("test", "z błędem", lambda x: 1 / 0)
    s = czekaj(k, 5)
    assert s["stan"] == "blad" and "tester.log" in s["komunikat"] and "division" not in s["komunikat"]


def test_pracy_nie_do_przerwania_nie_da_sie_przerwac():
    p, dalej = Praca(1), threading.Event()
    k = klient(praca=p)
    p.zacznij("sejf", "Sejf", lambda _: dalej.wait(10) and None, mozna_przerwac=False)
    assert k.get("/api/stan").json()["praca"]["mozna_przerwac"] is False
    assert k.post("/api/praca/przerwij").status_code == 409
    assert k.post("/api/zamknij", json={"gdy_bezczynny": True}).status_code == 409
    dalej.set()
    assert czekaj(k, 5)["stan"] == "gotowe"


def test_czekanie_konczy_sie_od_razu_po_przerwaniu():
    p = Praca(1)
    k = klient(praca=p)
    p.zacznij("dane", "Pobieranie", lambda x: x.czekaj(600))
    k.post("/api/praca/przerwij")
    assert czekaj(k, 5)["stan"] == "przerwane"


# --- the whole way: order, count, look at the result


KROCZACA = {
    **PROSTA, "nazwa": "Kanał z kroczącym SL", "warianty": [],
    "sygnal": {"klocek": "donchian", "interwal": "H1", "ustawienia": {}},
}  # fmt: skip
ZLECENIE = {
    "strategie": [{**PROSTA, "sl": {"typ": "atr", "razy": 3}, "tp": {"typ": "r", "razy": 1}}, KROCZACA],
    "pary": ["USDCHF", "EURUSD"],
}


@pytest.fixture(scope="module")
def policzone(foldery):
    with pytest.MonkeyPatch.context() as m:
        m.setattr(testy, "PROBNE_DO", "2013-07-01")
        p = Praca(2)
        k = klient(probny=True, praca=p)
        k.podglad = k.post("/api/test/podglad", json=ZLECENIE).json()
        assert k.get("/api/stan").json()["proby"] == 0, "podgląd niczego nie liczy"
        o = k.post("/api/test", json=ZLECENIE)
        assert o.status_code == 200, o.text
        s = czekaj(k)
        assert s["stan"] == "gotowe", s
        yield k, s["wynik"]
        p.zakoncz()


def test_podglad_mowi_dokladnie_ile_przybedzie_prob(policzone):
    k, id_ = policzone
    x = {**k.podglad}
    assert x == {
        "nowe_proby": k.get("/api/stan").json()["proby"],
        "najmniej": x["nowe_proby"],
        "warianty": 2,
        "strategie": 2,
        "juz_liczony": None,
        "sekund": x["sekund"],
        "pierwszy_szacunek": True,
        "uwagi": [],
    }
    assert x["sekund"] > 0
    po = k.post("/api/test/podglad", json=ZLECENIE).json()
    assert (po["nowe_proby"], po["juz_liczony"]) == (0, id_)
    inne = k.post("/api/test/podglad", json={**ZLECENIE, "koszty": {"poslizg": 1}}).json()
    assert (inne["nowe_proby"], inne["juz_liczony"]) == (0, None), (
        "te same zasady z innym kosztem to nie nowy pomysł"
    )
    inne = k.post("/api/test/podglad", json={**ZLECENIE, "pary": ["EURUSD"]}).json()
    assert inne["nowe_proby"] == x["nowe_proby"]
    zle = {**PROSTA, "nazwa": "Po zamknięciu", "godziny": [["16:45", "18:00"]]}
    inne = k.post("/api/test/podglad", json={**ZLECENIE, "strategie": [PROSTA, zle]}).json()
    assert len(inne["uwagi"]) == 1 and inne["uwagi"][0].startswith("Po zamknięciu: W tych godzinach")


def test_czesciowe_wyniki_znikaja_po_zapisaniu_wyniku(policzone):
    czesciowe = sciezki.wyniki() / "czesciowe"
    assert policzone and czesciowe.exists() and not list(czesciowe.iterdir())


def test_wynik_ma_wszystko_co_pokazuje_ekran(policzone):
    k, id_ = policzone
    lista = k.get("/api/wyniki").json()["wyniki"]
    assert [x["id"] for x in lista] == [id_] and lista[0]["dane"] == "syntetyczne"
    w = k.get(f"/api/wyniki/{id_}").json()
    s = w["strategie"][0]
    assert s["n"] > 50 and s["werdykt"] and "transakcje" not in s and w["sejf_mozliwy"]
    assert {"obsuniecie", "przedzial", "losowe", "wklad", "p_holm", "dsr", "powody"} <= set(s)
    assert k.get("/api/stan").json()["proby"] == w["proby"] >= 1
    t = k.get(f"/api/wyniki/{id_}/0/transakcje").json()
    assert len(t["r"]) == s["n"]
    csv = k.get(f"/api/wyniki/{id_}/0/transakcje.csv")
    assert csv.text.count("\n") == s["n"] + 1 and "attachment" in csv.headers["content-disposition"]
    assert json.loads(k.get(f"/api/wyniki/{id_}/0/strategia.json").text)["nazwa"] == PROSTA["nazwa"]


def _wykres(k, id_, i, nr=0, **param):
    o = k.get(f"/api/wyniki/{id_}/{nr}/transakcje/{i}/wykres", params=param)
    assert o.status_code == 200, o.text
    return o.json()


def test_wykres_transakcji_obejmuje_cala_transakcje(policzone):
    k, id_ = policzone
    for i, interwal in ((0, ""), (3, "M5"), (3, "D")):
        w = _wykres(k, id_, i, interwal=interwal)
        s, t = w["swiece"], w["transakcja"]
        assert s["t"][0] <= t["wejscie_t"] < s["znane"][-1] and t["wyjscie_t"] <= s["znane"][-1] + 86400
        assert len({len(s[x]) for x in s}) == 1 and all(a <= b for a, b in zip(s["l"], s["h"], strict=True))
        assert len(w["strefa_pl"]) == len(s["t"]) and set(w["strefa_pl"]) <= {5 * 3600, 6 * 3600}
        assert w["kroczacy"] == []
    assert k.get(f"/api/wyniki/{id_}/0/transakcje/99999/wykres").status_code == 404
    assert k.get(f"/api/wyniki/{id_}/7/transakcje").status_code == 404
    assert k.get("/api/wyniki/..%2Fx").status_code == 404


@pytest.mark.parametrize(
    ("interwal", "przed", "po"),
    [("M1", 0, 0), ("M5", 300, 40), ("H1", 200, 100), ("D", 60, 10), ("W1", 12, 4)],
)
def test_wykres_oddaje_tyle_swiec_ile_trzeba(policzone, interwal, przed, po):
    k, id_ = policzone
    n = len(k.get(f"/api/wyniki/{id_}/0/transakcje").json()["r"])
    w = _wykres(k, id_, n // 2, interwal=interwal, przed=przed, po=po)
    t, x = w["swiece"]["t"], w["transakcja"]
    assert len([y for y in t if y <= x["wejscie_t"]]) == przed + 1
    assert len([y for y in t if y > x["wyjscie_t"]]) == po
    assert t == sorted(set(t))


def test_zly_zakres_wykresu(policzone):
    k, id_ = policzone
    for param, pole in (({"przed": -1}, "przed"), ({"po": 2001}, "po"), ({"interwal": "H9"}, "interwal")):
        o = k.get(f"/api/wyniki/{id_}/0/transakcje/0/wykres", params=param)
        assert o.status_code == 422 and o.json()["pole"] == pole


def test_swieca_tygodnia_sklada_sie_z_dni_i_nie_wybiega_w_przyszlosc():
    m1 = replace(testy.PROBNE_CENY("EURUSD").do(z_ny("2012-03-21 12:00")), wiedza_od=z_ny("2012-01-04 12:00"))
    w, d = wykres.tygodniowe(m1), zloz(m1, "D")
    assert czas.tekst_ny(w.t[0]) == "2012-01-08 17:00", "tydzień ucięty na początku danych nie jest świecą"
    assert czas.tekst_ny(w.t[-1]) == "2012-03-11 17:00", "trwający tydzień nie jest jeszcze znany"
    assert (w.znane <= m1.wiedza_do).all() and (np.diff(w.t) > 0).all()
    for i in range(len(w)):
        m = (d.t >= w.t[i]) & (d.t < w.t[i] + 5 * 86400)
        assert m.sum() == 5
        assert (w.o[i], w.h[i], w.l[i], w.c[i]) == (d.o[m][0], d.h[m].max(), d.l[m].min(), d.c[m][-1])


def test_kroczacy_sl_na_wykresie_jest_tym_z_silnika(policzone):
    """The level at the exit is the price at which the engine closed the trade."""
    k, id_ = policzone
    t = k.get(f"/api/wyniki/{id_}/1/transakcje").json()
    sprawdzone, ruch = 0, 0
    for i, powod in enumerate(t["powod"]):
        if powod != POWODY[SL_KROCZACY] or sprawdzone == 25:
            continue
        x = _wykres(k, id_, i, nr=1)
        l, kier = x["kroczacy"], t["kier"][i]
        chwile = [c for c, _ in l]
        assert (
            chwile == sorted(set(chwile))
            and chwile[0] == t["wejscie_t"][i]
            and chwile[-1] <= t["wyjscie_t"][i]
        )
        assert all(kier * (c - t["sl"][i]) >= -1e-6 for _, c in l), "silnik nigdy nie oddala SL poza pierwszy"
        # Slippage makes it worse; a jump over the level too, and then the price is not the level.
        roznica = kier * (l[-1][1] - t["wyjscie"][i]) / x["pip"]
        assert roznica > 0
        ruch += abs(roznica - Koszty().poslizg) < 0.011
        sprawdzone += 1
    assert sprawdzone > 5 and ruch >= 0.8 * sprawdzone


def test_wyniki_na_sztucznych_cenach_nie_mieszaja_sie_z_prawdziwymi(policzone):
    assert policzone
    prawdziwy = klient()
    assert prawdziwy.get("/api/wyniki").json()["wyniki"] == []
    assert prawdziwy.get("/api/stan").json()["proby"] == 0
    assert wyniki.rodzina("EODHD M1") == {} and len(wyniki.rodzina("syntetyczne")) == 2


def test_wynik_z_pliku_wraca_taki_sam_i_nie_otwiera_sejfu(policzone):
    k, id_ = policzone
    tresc = k.get(f"/api/wyniki/{id_}/plik").content
    assert k.post("/api/wyniki/plik", content=tresc).json()["id"] == id_, "ten sam wynik nie dubluje się"
    w = json.loads(tresc)
    del w["badane"]
    w["strategie"][0]["nazwa"] = "z innego komputera"
    nowy = k.post("/api/wyniki/plik", content=json.dumps(w)).json()["id"]
    x = k.get(f"/api/wyniki/{nowy}").json()
    assert x["sejf_mozliwy"] is False and "z pliku" in x["bez_sejfu"]
    w = json.loads(tresc)
    w["strategie"][0].update(nazwa="z poprawionym werdyktem", werdykt=ocena.OBIECUJACA)
    nowy = k.post("/api/wyniki/plik", content=json.dumps(w)).json()["id"]
    assert k.get(f"/api/wyniki/{nowy}").json()["sejf_mozliwy"] is False
    for zly in (b"", b"{}", b"[1]", b'{"strategie": []}', b"\xff\xfe"):
        o = k.post("/api/wyniki/plik", content=zly)
        assert o.status_code == 422 and "plik" in o.json()["blad"].lower()
    assert klient().post(f"/api/wyniki/{id_}/sejf").status_code == 422


def test_przerwany_test_rusza_od_policzonych_par(monkeypatch):
    monkeypatch.setattr(testy, "PROBNE_DO", "2012-10-01")
    z = {
        "strategie": [{**PROSTA, "nazwa": "Przerwana", "warianty": []}],
        "pary": ["USDCHF", "EURUSD", "AUDUSD"],
    }
    p = Praca(1)
    k = klient(probny=True, praca=p)
    zlecony = testy.przygotuj(z, probny=True)
    folder = sciezki.wyniki() / "czesciowe" / zlecony.skrot("syntetyczne")
    k.post("/api/test", json=z)
    koniec = time.monotonic() + 60
    while not list(folder.glob("*.pkl")) and time.monotonic() < koniec:
        time.sleep(0.02)
    k.post("/api/praca/przerwij")
    assert czekaj(k)["stan"] == "przerwane"
    gotowe = {q.name: q.stat().st_mtime_ns for q in folder.glob("*.pkl")}
    proby = k.get("/api/stan").json()["proby"]
    assert len(gotowe) >= 1
    czasy = {}
    zapisz = wyniki.zapisz

    def zapisz_i_zapamietaj(w):
        czasy.update({q.name: q.stat().st_mtime_ns for q in folder.glob("*.pkl")})
        return zapisz(w)

    monkeypatch.setattr(wyniki, "zapisz", zapisz_i_zapamietaj)
    k.post("/api/test", json=z)
    assert czekaj(k)["stan"] == "gotowe"
    assert {n: czasy[n] for n in gotowe} == gotowe, "policzone pary nie liczą się drugi raz"
    assert not folder.exists() and k.get("/api/stan").json()["proby"] >= proby
    p.zakoncz()


def test_uszkodzona_czesc_testu_nie_zatrzymuje_go_na_zawsze(monkeypatch):
    monkeypatch.setattr(testy, "zbadaj", lambda *_: pickle.loads(b"x"))
    z = testy.przygotuj({"strategie": [PROSTA], "pary": ["EURUSD"]}, probny=True)
    folder = sciezki.wyniki() / "czesciowe" / z.skrot("syntetyczne")
    pliki.zapisz_bajty(folder / "x.pkl", b"x")
    with pytest.raises(testy.ZlyTest, match="jeszcze raz"):
        testy.wykonaj(z, Praca(1), probny=True)
    assert not folder.exists()


def test_stare_czesci_przerwanych_testow_znikaja(monkeypatch):
    f = sciezki.wyniki() / "czesciowe"
    for nazwa, dni in (("stary", 15), ("swiezy", 1)):
        pliki.zapisz_bajty(f / nazwa / "x.pkl", b"x")
        os.utime(f / nazwa, (time.time() - dni * 86400,) * 2)
    testy._czesciowe("nowy")
    assert not (f / "stary").exists() and (f / "swiezy").exists()
    testy.shutil.rmtree(f / "swiezy")


# --- the vault through the program


class Udawane:
    """Made-up prices marked as real, so that every gate is passed the real way."""

    OD, DO = z_ny("2022-10-02 17:00"), z_utc("2024-04-06")

    def __init__(self, *_, **__):
        pass

    def odcisk(self, para):
        return para

    def __call__(self, para):
        m1 = bladzenie(
            self.OD, (self.DO - self.OD) / 86400, len(para) + ord(para[0]), para, krok=0.0002, w_minucie=2
        )
        return replace(m1, prawdziwe=True)


def test_sejf_w_programie_otwiera_sie_raz_i_oddaje_wynik_mimo_awarii(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)
    monkeypatch.setattr(protokol, "Prawdziwe", Udawane)
    monkeypatch.setattr(protokol, "SEJF_DO", Udawane.DO)
    monkeypatch.setattr(protokol, "sprawdz_dane_sejfu", lambda p: None)
    p = Praca(2)
    k = klient(praca=p)
    z = {"strategie": [KROCZACA], "pary": ["EURUSD", "USDCHF"], "od": "2022-10-03", "do": "2023-12-23"}
    k.post("/api/test", json=z)
    s = czekaj(k)
    assert s["stan"] == "gotowe", s
    id_ = s["wynik"]
    o = k.post(f"/api/wyniki/{id_}/sejf")
    assert o.status_code == 422 and "Obiecująca" in o.json()["blad"] and not sejf_programu().otwarcia()

    w = json.loads(json.dumps(wyniki.wczytaj(id_)))
    w["strategie"][0].update(werdykt=ocena.OBIECUJACA, powody=[])
    wyniki.zapisz({**w, "metoda": "stara"}, id_)
    x = k.get(f"/api/wyniki/{id_}").json()
    assert not x["sejf_mozliwy"] and "inna wersja" in x["bez_sejfu"]
    assert k.post(f"/api/wyniki/{id_}/sejf").status_code == 422
    wyniki.zapisz({**w, "skroty_danych": w["skroty_danych"] | {"EURUSD": "inne"}}, id_)
    k.post(f"/api/wyniki/{id_}/sejf")
    s = czekaj(k)
    assert s["stan"] == "blad" and "Ceny zmieniły się" in s["komunikat"]
    assert not list(sejf_programu().historia.wpisy()), "nic nie zostało zamrożone ani otwarte"
    wyniki.zapisz(w, id_)
    with monkeypatch.context() as m:
        zapisz = pliki.zapisz_bajty

        def pelny_dysk(plik, *x, **y):
            if plik.name == "wynik.json":
                raise OSError(28, "No space left on device")
            zapisz(plik, *x, **y)

        m.setattr(pliki, "zapisz_bajty", pelny_dysk)
        assert k.post(f"/api/wyniki/{id_}/sejf").json()["mozna_przerwac"] is False
        s = czekaj(k)
        assert s["stan"] == "blad" and "miejsca" in s["komunikat"]
    assert len(sejf_programu().otwarcia()) == 1 and k.get(f"/api/wyniki/{id_}").json()["sejf_mozliwy"]

    k.post(f"/api/wyniki/{id_}/sejf")
    s = czekaj(k)
    assert (s["stan"], s["wynik"]) == ("gotowe", id_), s
    x = k.get(f"/api/wyniki/{id_}").json()
    assert x["strategie"][0]["sejf"]["n"] > 10 and x["sejf"]["od"] == SEJF_OD and not x["sejf_mozliwy"]
    assert [y["typ"] for y in sejf_programu().historia.wpisy()] == ["zamrozenie", "otwarcie", "powtorka"]
    o = k.post(f"/api/wyniki/{id_}/sejf")
    assert o.status_code == 422 and "już otwarty" in o.json()["blad"]
    assert len(sejf_programu().otwarcia()) == 1 and k.get("/api/wyniki").json()["wyniki"][0]["sejf"] is True
    p.zakoncz()


# --- what the screens remember, news, errors of the page, folders


def test_ustawienia_ekranow(k):
    assert k.get("/api/ustawienia").json() == {}
    k.put("/api/ustawienia", json={"test": {"od": None, "pary": ["EURUSD"]}, "szkic": "ż"})
    assert k.put("/api/ustawienia", json={"interwal": "H1", "szkic": None}).json() == {
        "test": {"od": None, "pary": ["EURUSD"]}, "interwal": "H1",
    }  # fmt: skip
    assert klient().get("/api/ustawienia").json()["interwal"] == "H1", "zostają po ponownym starcie"
    assert klient(probny=True).get("/api/ustawienia").json() == {}
    o = k.put("/api/ustawienia", json={"duze": "x" * 70_000})
    assert o.status_code == 422 and "za duże" in o.json()["blad"]
    plik = sciezki.dane() / "ustawienia_ekranow.json"
    plik.write_text("{", encoding="utf-8")
    assert k.get("/api/ustawienia").json() == {} and plik.with_suffix(".uszkodzone").exists()
    assert k.put("/api/ustawienia", json={"a": 1}).json() == {"a": 1}


def test_nowosci_z_changelogu(k, tmp_path, monkeypatch):
    x = k.get("/api/nowosci").json()
    assert x["wersja"] == __version__ and x["tekst"]
    plik = tmp_path / "CHANGELOG.md"
    plik.write_text(
        "# Zmiany\n\n## 1.1.0 (2027-01-05)\n- **Jedno** i [drugie](x).\n  dalszy ciąg\n- `Trzecie`.\n\n## 1.0.0\n- Stare.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sciezki, "zmiany", lambda: plik)
    assert nowosci.nowosci("1.1.0")["tekst"] == ["Jedno i drugie. dalszy ciąg", "Trzecie."]
    assert nowosci.nowosci("1.0.0")["tekst"] == ["Stare."] and nowosci.nowosci("2.0.0")["tekst"] == []
    monkeypatch.setattr(sciezki, "zmiany", lambda: tmp_path / "nie-ma")
    assert nowosci.nowosci("1.0.0")["tekst"] == []


def test_blad_strony_trafia_do_dziennika_bez_klucza_i_bez_zalewu(caplog):
    k = klient()
    klucz.zapisz(SEKRET)
    zapisane = [
        k.post(
            "/api/blad-strony",
            json={"tekst": f"TypeError {SEKRET} api_token=abc {'x' * 9000}", "gdzie": "#/test"},
        ).json()["zapisany"]
        for _ in range(25)
    ]
    klucz.usun()
    wpisy = [r.getMessage() for r in caplog.records if "Błąd strony" in r.getMessage()]
    assert zapisane == [True] * 20 + [False] * 5 and len(wpisy) == 20
    assert "#/test" in wpisy[0] and "TypeError" in wpisy[0] and len(wpisy[0]) < 4500
    assert SEKRET not in caplog.text and "token=abc" not in caplog.text


def test_otwieranie_folderow(k, monkeypatch):
    otwarte = []
    monkeypatch.setattr(system, "otworz", lambda f, zaznacz=None: otwarte.append((f, zaznacz)))
    for co, f in (
        ("dane", sciezki.dane()),
        ("wyniki", sciezki.wyniki()),
        ("strategie", sciezki.strategie()),
        ("dziennik", sciezki.dane()),
    ):
        assert k.post("/api/otworz-folder", json={"co": co}).json() == {"sciezka": str(f)} and f.is_dir()
    assert otwarte[0] == (sciezki.dane(), None) and otwarte[3][1].name == "tester.log"


# --- start and stop


def test_program_wstaje_i_zamyka_sie_przyciskiem():
    from tester.web.start import Program, _stan

    p = Program(port=0, probny=True, procesy=1)
    w = threading.Thread(target=p.dzialaj, daemon=True)
    w.start()
    port = int(p.adres.rsplit(":", 1)[1].strip("/"))
    koniec = time.monotonic() + 20
    while not _stan(port) and time.monotonic() < koniec:
        time.sleep(0.05)
    assert p.adres.startswith("http://127.0.0.1:") and _stan(port)
    httpx.post(p.adres + "api/zamknij", headers={"X-Tester": "1"}, trust_env=False)
    w.join(20)
    assert not w.is_alive() and not _stan(port)


def test_nieuzywany_program_zamyka_sie_ale_nie_w_trakcie_liczenia():
    from tester.web.start import Program

    p, dalej = Program(port=0, probny=True, procesy=1), threading.Event()
    p.praca.zacznij("test", "długa", lambda x: dalej.wait(20) and None)
    w = threading.Thread(target=p.dzialaj, daemon=True)
    w.start()
    p.zamknij_gdy_nieuzywany(minuty=0.005, co=0.05)
    w.join(1.5)
    assert w.is_alive()
    dalej.set()
    w.join(20)
    assert not w.is_alive()


def test_zajety_port_nie_przeszkadza():
    import socket

    from tester.web.start import _gniazdo

    with socket.socket() as zajety:
        zajety.bind(("127.0.0.1", 0))
        zajety.listen()
        port = zajety.getsockname()[1]
        with _gniazdo(port) as g:
            assert g.getsockname()[1] != port
