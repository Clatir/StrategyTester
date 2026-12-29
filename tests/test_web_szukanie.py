"""The queue of searches, their files and addresses. The search itself is played by short stand-ins that keep to
the interfaces of docs/moduly/szukanie.md, so only the program around it is tested here."""

import csv
import io
import json
import sys
import threading
import time
from collections import namedtuple
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from program import PROSTA, czekaj, klient, maly_wynik, ustaw_foldery

import tester.szukanie
from tester import czas, ocena, pliki, protokol, sciezki
from tester.badanie import przerwa
from tester.klocki import REJESTR
from tester.przebieg import Przerwane
from tester.przyszlosc import CzytaPrzyszlosc
from tester.sejf import Sejf, sejf_programu, skrot_definicji
from tester.strategia import wczytaj
from tester.szukanie import zakresy
from tester.szukanie.umowa import Konfiguracja, Os, Przesiew
from tester.web import start, strategie, szukania, testy, wyniki
from tester.web.praca import Praca
from tester.wersja import wersja_metody

Szablon = namedtuple("Szablon", "id nazwa opis")
DANE = "syntetyczne"
PRAWDZIWE_WYKONAJ = testy.wykonaj
DRUGA = {
    **PROSTA,
    "nazwa": "Druga: średnie",
    "sygnal": {**PROSTA["sygnal"], "ustawienia": {"szybka": 8, "wolna": 30}},
}
FINALISCI = [1, 3]


# --- stand-ins for the other parts of the search


def _zmien(d, zmiany):
    d = deepcopy(d)
    for sciezka, v in zmiany.items():
        *droga, ostatni = sciezka.split(".")
        x = d
        for k in droga:
            x = x[k]
        x[ostatni] = v
    return wczytaj(d).slownik()


def _osie(d, szablon, *, dostepne):
    assert {k["klocek"] for k in d["kontekst"]} <= set(dostepne)
    if szablon.id == "pora":
        return ()
    if szablon.id == "ustawienia":
        w = d["sygnal"]["ustawienia"].get("wolna", 20)
        liczby = tuple({"zmiany": {"sygnal.ustawienia.wolna": v}, "opis": str(v)} for v in (w - 5, w + 5))
        return (Os("sygnal.ustawienia.wolna", "Wolna", "ustawienia", liczby),)
    tp = tuple({"zmiany": {"tp": {"typ": "r", "razy": r}}, "opis": f"TP {r} R"} for r in (2, 3))
    dlugo = {"zmiany": {"trzymanie": {"dni": 20, "weekend": True}}, "opis": "20 dni"}
    return Os("tp", "Take profit", "wyjscia", tp), Os("trzymanie", "Trzymanie", "wyjscia", (dlugo,))


def _uloz(podstawy, osie, pary, *, pary_osobno, limit, ziarno):
    zestawy = [tuple(pary), *((p,) for p in pary if pary_osobno and len(pary) > 1)]
    w = [
        (i, x["zmiany"], x["opis"], z)
        for i, oo in enumerate(osie)
        for x in ({"zmiany": {}, "opis": "bez zmian"}, *(x for o in oo for x in o.wartosci))
        for z in zestawy
    ]
    return tuple(
        Konfiguracja(nr, i, zmiany, _zmien(podstawy[i], zmiany), z, opis)
        for nr, (i, zmiany, opis, z) in enumerate(w[:limit])
    )


class Przesiewanie:
    """Counts nothing, only does what the program can see: writes trials, reports progress, stops when asked."""

    def __init__(self):
        self.wolno = threading.Event()  # until it is set, a search stays in the middle
        self.wolno.set()
        self.trwa = threading.Event()
        self.wolania = []
        self.finalisci = FINALISCI
        self.policzyc = None
        self.blad = None
        self.reczne = ()

    def przesiej(
        self, plan, lata, koszty, zrodlo, *, licznik, dane, pula, folder, postep, przerwij, do_kiedy=None
    ):
        self.wolania.append(
            SimpleNamespace(plan=plan, lata=lata, koszty=koszty, dane=dane, folder=folder, do_kiedy=do_kiedy)
        )
        if self.blad:
            raise self.blad
        zakres = {"od": lata.przesiew[0], "do": lata.przesiew[1]}
        for k in plan:
            p = licznik.rozpocznij(
                "wariant", k.definicja["nazwa"], k.definicja, zakres={"pary": list(k.pary), **zakres}, koszty=koszty.slownik(), dane=dane,
            )  # fmt: skip
            licznik.zakoncz(p, {"transakcje": 0})
        pliki.zapisz_bajty(folder / "0-EURUSD.npz", b"x")
        postep("strażnik przyszłości", 2, 2)
        postep("przesiew", len(plan) // 2, len(plan))
        self.trwa.set()
        while not self.wolno.wait(0.01):
            if przerwij():
                raise Przerwane("x")
        n = self.policzyc or len(plan)
        zera = np.zeros((n, 3))
        return Przesiew(zera, zera.astype(int), zera[:, 0], zera[:, 0], 1, n, {"EURUSD": "a"})

    def podsumuj(self, x, plan, lata, *, ziarno, ile):
        nry = [k.nr for k in plan if k.nr in self.finalisci][:ile]
        m = {"n": 610, "srednia": 0.09, "dol": 0.01, "gora": 0.17, "trafnosc": 0.31}
        return {
            "przypadek": {"p": 0.34, "na_100": 34},
            "finalisci": [
                {"nr": k.nr, "opis": k.opis, "przesiew": m, "sciagnieta": 0.02, "sasiedzi": {"na_plusie": 1, "wszystkich": 2},
                 "lata": {"na_plusie": 2, "wszystkich": 3}}
                for k in plan if k.nr in nry
            ],
            "konfiguracje": {
                "nr": [k.nr for k in plan], "podstawa": [k.podstawa for k in plan], "opis": [k.opis for k in plan],
                "pary": [list(k.pary) for k in plan], "n": [610 * (k.nr != 0) for k in plan],
                **{pole: [m[pole] if k.nr else None for k in plan] for pole in ("srednia", "dol", "gora", "trafnosc")},
                "powod": [None if k.nr in nry else "strata po kosztach" for k in plan],
            },
        }  # fmt: skip


def _sprawdzian(p=0.01):
    """A stand-in for the full test: a small result of exactly what was ordered."""
    wolania = []

    def wykonaj(z, praca, *, probny, inne=None, szukanie=None):
        wolania.append(SimpleNamespace(z=z, inne=inne, szukanie=szukanie, rodzina=wyniki.rodzina(DANE)))
        praca.postep("Koszty", 0.5)
        if praca.przerwana():
            raise Przerwane("x")
        u, w = z.ustawienia, maly_wynik(*((20 + i, p) for i in range(len(z.badane))))
        for s, b in zip(w["strategie"], z.badane, strict=True):
            s |= {"nazwa": b.nazwa, "definicja": b.warianty[0]}
        return wyniki.zapisz({
            **w, "zakres": u.zakres.slownik(), "okna": [list(o) for o in u.okna], "koszty": u.koszty.slownik(), "ziarno": u.ziarno,
            "ile_losowych": u.ile_losowych, "metoda": wersja_metody(), "szukanie": szukanie,
            "badane": [{"nazwa": b.nazwa, "warianty": list(b.warianty), "opisy": list(b.opisy)} for b in z.badane],
        })  # fmt: skip

    return wykonaj, wolania


@pytest.fixture
def szukanie(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)
    x = Przesiewanie()
    szablony = {
        i: Szablon(i, n, "Opis.")
        for i, n in (("wszystko", "Po trochu wszystkiego"), ("ustawienia", "Dostrój"), ("pora", "Pora"))
    }
    atrapy = {
        "zakresy": SimpleNamespace(SZABLONY=szablony, osie=_osie, reczne=lambda d, s, *, dostepne: x.reczne, wlasne=zakresy.wlasne),
        "siatka": SimpleNamespace(uloz=_uloz, ile_mozliwych=lambda osie, *, pary: 41 * pary),
        "prowadz": SimpleNamespace(przesiej=x.przesiej),
        "wybor": SimpleNamespace(
            podsumuj=x.podsumuj,
            slownie=lambda zakres: "–".join(czas.tekst_ny(t)[:4] for t in zakres),
            werdykt=lambda w, *, planowano, policzono, lata: f"{w.count(ocena.OBIECUJACA)} z {len(w)}, {policzono} z {planowano}.",
        ),
    }  # fmt: skip
    for nazwa, atrapa in atrapy.items():
        monkeypatch.setitem(sys.modules, f"tester.szukanie.{nazwa}", atrapa)
        monkeypatch.setattr(tester.szukanie, nazwa, atrapa, raising=False)
    x.wykonaj, x.sprawdziany = _sprawdzian()
    monkeypatch.setattr(testy, "wykonaj", x.wykonaj)
    monkeypatch.setattr(szukania, "CO_ILE_S", 0.02)
    monkeypatch.setattr(szukania, "TRANSZA", 2)
    szukania._osie.cache_clear()  # what the stand-ins say is only for this file
    yield x
    x.wolno.set()
    szukania._osie.cache_clear()


@pytest.fixture
def k(szukanie):
    p = Praca(1)
    k = klient(probny=True, praca=p)
    yield k
    k.app.state.kolejka.zakoncz()
    p.zakoncz()


def dodaj_strategie(k, d=PROSTA):
    znane = {x["definicja"]["nazwa"]: x["id"] for x in k.get("/api/strategie").json() if x["definicja"]}
    return (
        znane.get(d["nazwa"])
        or k.post("/api/strategie", json={"definicja": {**d, "warianty": []}}).json()["id"]
    )


def zamow(k, **z):
    z = {"strategie": [z.pop("id", None) or dodaj_strategie(k)], "pary": ["EURUSD", "USDCHF"], **z}
    o = k.post("/api/szukanie", json=z)
    assert o.status_code == 200, o.text
    return o.json()["id"]


def pozycja(k, id_):
    return next(p for p in k.get("/api/szukanie").json()["pozycje"] if p["id"] == id_)


def az(warunek, sekundy=60):
    koniec = time.monotonic() + sekundy
    while time.monotonic() < koniec:
        if x := warunek():
            return x
        time.sleep(0.02)
    raise TimeoutError


def az_stan(k, id_, stan):
    return az(lambda: (p := pozycja(k, id_))["stan"] == stan and p)


def folder(id_):
    return sciezki.wyniki() / "szukania" / id_


def nowe(p=None):
    """The program started again on the same folders."""
    return klient(probny=True, praca=p or Praca(1))


# --- the order


def test_domyslne_zlecenie_przechodzi_bez_wyboru_czegokolwiek(k, szukanie):
    x = k.get("/api/szukanie").json()
    assert (
        x["limity"] == {"konfiguracje": [500, 2000], "maks": 5000} and x["pozycje"] == [] == x["nieczytelne"]
    )
    assert [s["id"] for s in x["szablony"]] == ["wszystko", "ustawienia", "pora"] and not x["szablony"][0][
        "wlasny"
    ]
    assert x["domyslne"]["strategie"] == "wszystkie" and x["domyslne"]["szablon"] == "wszystko"
    ile = len(k.get("/api/strategie").json())
    for z in ({}, x["domyslne"]):
        p = k.post("/api/szukanie/podglad", json=z).json()
        assert p["konfiguracji"] == 4 * ile and p["osie"] == [] and p["mozliwych"] >= p["konfiguracji"], p
    id_ = k.post("/api/szukanie", json={}).json()["id"]
    assert az_stan(k, id_, "gotowe")["nazwa"] == "Wszystkie strategie"
    assert len(k.get(f"/api/szukanie/{id_}").json()["podstawy"]) == ile


def test_podglad_mowi_wszystko_i_niczego_nie_wpisuje(k, szukanie):
    id_ = dodaj_strategie(k)
    z = {"strategie": [id_], "pary": ["EURUSD", "USDCHF"], "pary_osobno": True}
    p = k.post("/api/szukanie/podglad", json=z).json()
    # The count of combinations is only an upper bound; a plan shorter than the limit is all there is.
    assert (p["konfiguracji"], p["mozliwych"]) == (12, 12)
    maly = k.post("/api/szukanie/podglad", json={**z, "limit": {"konfiguracje": 5}}).json()
    assert (maly["konfiguracji"], maly["mozliwych"], maly["lata"]) == (5, 123, p["lata"])
    assert p["sekund"] > 0 and p["ostrzezenia"] == []
    assert p["osie"][0] == {
        "klucz": "tp",
        "nazwa": "Take profit",
        "grupa": "wyjscia",
        "wartosci": ["TP 2 R", "TP 3 R"],
        "domyslnie": True,
        "pole": None,
    }
    granica = czas.z_ny("2015-01-01 00:00")
    # Positions may be held for 20 days, so the break between the two parts is longer than a week.
    assert p["lata"] == {
        "przesiew": [czas.z_utc("2012-01-02"), granica - (7 + 15) * 86400], "sprawdzian": [granica, czas.z_utc("2018-01-01")],
    }  # fmt: skip
    assert k.get("/api/stan").json()["proby"] == 0 and not szukanie.wolania
    assert not (sciezki.wyniki() / "szukania").exists() and not (sciezki.wyniki() / "probne").exists()
    bez_finalistow = p["nowych_prob"] - 12
    assert bez_finalistow == 3 * 2, "każdy finalista i jego wersja bez jedynego klocka kontekstu"
    az_stan(k, zamow(k, id=id_, pary_osobno=True), "gotowe")
    assert k.get("/api/stan").json()["proby"] == 12
    assert k.post("/api/szukanie/podglad", json=z).json()["nowych_prob"] == bez_finalistow


@pytest.mark.parametrize(
    ("zmiana", "czego", "pole"),
    [
        ({"strategie": []}, "strategię", "strategie"), ({"strategie": ["nie-ma"]}, "Nie ma takiej", "strategie"),
        ({"strategie": [{}]}, "Nie ma takiej", "strategie"), ({"strategie": None}, "Nie ma takiej", "strategie"),
        ({"pary": []}, "parę", "pary"), ({"od": "wczoraj"}, "postaci", "od"), ({"od": "2015-01-01"}, "4 lat", None),
        ({"koszty": {"poslizg": -1}}, "pipsów", "koszty.poslizg"), ({"szablon": "inny"}, "szablonu", "szablon"),
        ({"szablon": ["x"]}, "szablonu", "szablon"), ({"szablon": "pora"}, "nie ma czego zmieniać", "szablon"),
        ({"limit": {"konfiguracje": 0}}, "od 1 do 5000", "limit.konfiguracje"), ({"limit": 5}, "zapis", "limit.konfiguracje"),
        ({"limit": {"konfiguracje": 5001}}, "od 1 do 5000", "limit.konfiguracje"), ({"limit": {"minuty": 0}}, "minutach", "limit.minuty"),
        ({"limit": {"minuty": 1.5}}, "całkowitą", "limit.minuty"), ({"finalistow": 6}, "od 1 do 5", "finalistow"),
        ({"finalistow": True}, "od 1 do 5", "finalistow"), ({"ziarno": -1}, "Ziarno", "ziarno"),
        ({"osie": {}}, "co najmniej jedną", "osie"), ({"osie": {"tp": []}}, "co najmniej jedną", "osie"),
        ({"osie": {"tp": [2]}}, "już inna", "osie"), ({"osie": {"sl": [0]}}, "już inna", "osie"), ({"osie": [1]}, "już inna", "osie"),
        ({"osie": {"tp": [0]}, "strategie": "wszystkie"}, "jedną strategię", "osie"),
    ],
)  # fmt: skip
def test_zle_zlecenie_jest_odrzucone_zanim_cokolwiek_powstanie(k, szukanie, zmiana, czego, pole):
    z = {"strategie": [dodaj_strategie(k)], "pary": ["EURUSD"], **zmiana}
    for adres in ("/api/szukanie/podglad", "/api/szukanie"):
        o = k.post(adres, json=z)
        assert o.status_code == 422 and czego in o.json()["blad"] and o.json()["pole"] == pole, o.text
    assert k.get("/api/szukanie").json()["pozycje"] == [] and k.get("/api/stan").json()["proby"] == 0


def test_os_wylaczona_na_poczatku_dziala_dopiero_po_wybraniu(k, szukanie):
    dni = {"dni": ["wt"]}
    szukanie.reczne = (Os("dni", "Dni wejścia", "pora", ({"zmiany": dni, "opis": "tylko wtorek"},)),)
    szukania._osie.cache_clear()
    z = {"strategie": [dodaj_strategie(k)], "pary": ["EURUSD"]}
    p = k.post("/api/szukanie/podglad", json=z).json()
    assert [(o["klucz"], o["domyslnie"]) for o in p["osie"]][-1] == ("dni", False)
    assert all(o["domyslnie"] for o in p["osie"][:-1]) and p["konfiguracji"] == 1 + sum(
        len(o["wartosci"]) for o in p["osie"][:-1]
    )
    id_ = zamow(k, id=z["strategie"][0], osie={"dni": [0]})
    az_stan(k, id_, "gotowe")
    assert [x.opis for x in szukanie.wolania[-1].plan] == ["bez zmian", "tylko wtorek"]
    assert k.get(f"/api/szukanie/{id_}").json()["zlecenie"]["osie"] == {"dni": [0]}


def test_wybrane_wartosci_trafiaja_do_planu_i_do_wyniku(k, szukanie):
    id_ = zamow(k, osie={"tp": [1]}, limit={"konfiguracje": 500})
    az_stan(k, id_, "gotowe")
    assert [x.opis for x in szukanie.wolania[0].plan] == ["bez zmian", "TP 3 R"]
    w = k.get(f"/api/szukanie/{id_}").json()
    assert w["zlecenie"]["osie"] == {"tp": [1]} and w["zlecenie"]["limit"] == {
        "konfiguracje": 500,
        "minuty": None,
    }
    assert (
        w["lata"]["przesiew"][1]
        == czas.z_ny("2015-01-01 00:00") - przerwa_zwykla()
    ), "bez długiego trzymania przerwa jest zwykła"  # fmt: skip


def przerwa_zwykla():
    x = testy.przygotuj({"strategie": [PROSTA], "pary": ["EURUSD"]}, probny=True)
    return przerwa(x.badane[0], x.ustawienia)


def test_rzadka_strategia_i_brak_danych_sa_nazwane(k, szukanie, monkeypatch):
    id_ = dodaj_strategie(k)
    s = strategie.pelna({**PROSTA, "warianty": []})[1].warianty[0]
    w = maly_wynik((20, 0.5), n=10)
    w["strategie"][0]["definicja"] = s
    wyniki.zapisz(w)
    o = k.post("/api/szukanie/podglad", json={"strategie": [id_], "pary": ["EURUSD"]}).json()["ostrzezenia"]
    assert len(o) == 1 and "Za mało transakcji" in o[0] and PROSTA["nazwa"] in o[0]

    bez_trendu = frozenset(REJESTR) - {"trend"}
    monkeypatch.setattr(szukania, "_dostepne", lambda _: bez_trendu)
    o = k.post("/api/szukanie/podglad", json={"strategie": [id_]})
    assert o.status_code == 422 and "Brakuje danych" in o.json()["blad"] and o.json()["pole"] == "strategie"
    o = k.post("/api/szukanie/podglad", json={}).json()
    assert "Pominięte" in o["ostrzezenia"][0] and o["konfiguracji"] < 4 * len(k.get("/api/strategie").json())


def test_prawdziwe_przeszukiwanie_potrzebuje_cen(szukanie):
    k = klient(praca=Praca(1))
    id_ = dodaj_strategie(k)
    for pary in (None, ["EURUSD"]):
        o = k.post("/api/szukanie", json={"strategie": [id_], "pary": pary})
        assert o.status_code == 422 and "ekranie „Dane”" in o.json()["blad"] and o.json()["pole"] == "pary"
    dostepne = szukania._dostepne(False)
    assert "trend" in dostepne and not any(REJESTR[x].makro or REJESTR[x].obok for x in dostepne)


# --- templates of the user


def test_wlasny_szablon_pamieta_wartosci_slowami(k, szukanie):
    a, b = dodaj_strategie(k), dodaj_strategie(k, DRUGA)
    z = {
        "strategie": [a],
        "szablon": "ustawienia",
        "osie": {"sygnal.ustawienia.wolna": [1]},
        "pary": ["EURUSD"],
        "finalistow": 2,
    }
    id_ = k.post("/api/szukanie/szablony", json={"nazwa": "Mój: wolniej", "zlecenie": z}).json()["id"]
    s = k.get("/api/szukanie").json()["szablony"][-1]
    assert (s["id"], s["nazwa"], s["wlasny"]) == (id_, "Mój: wolniej", True) and "Dostrój" in s["opis"]
    # The size stays also when it is the usual one: for a single strategy the screen starts with a smaller.
    assert s["zlecenie"] == {
        "strategie": [a], "szablon": "ustawienia", "pary": ["EURUSD"], "finalistow": 2,
        "limit": {"konfiguracje": 2000, "minuty": None},
    }  # fmt: skip
    p = k.post("/api/szukanie/podglad", json={"strategie": [a], "szablon": id_}).json()
    assert p["konfiguracji"] == 2 and p["osie"][0]["wartosci"] == ["25"]
    # The slow average of the other strategy is 30, so the same number would mean another value there.
    o = k.post("/api/szukanie/podglad", json={"strategie": [b], "szablon": id_})
    assert o.json()["konfiguracji"] == 2 and o.json()["osie"][0]["wartosci"] == ["25"]
    w = zamow(k, id=b, szablon=id_)
    az_stan(k, w, "gotowe")
    z = k.get(f"/api/szukanie/{w}").json()["zlecenie"]
    assert (z["szablon"], z["osie"]) == ("ustawienia", {"sygnal.ustawienia.wolna": [0]}), (
        "da się powtórzyć bez szablonu"
    )

    for zly in (
        {"nazwa": " "},
        {"nazwa": 5},
        {"nazwa": "Mój: wolniej"},
        {"nazwa": "Dostrój"},
        {"zlecenie": {"od": "x"}},
    ):
        o = k.post("/api/szukanie/szablony", json={"nazwa": "Inny", "zlecenie": {}, **zly})
        assert o.status_code == 422 and o.json()["pole"] in ("nazwa", "od"), o.text
    assert k.delete(f"/api/szukanie/szablony/{id_}").status_code == 200
    assert k.delete(f"/api/szukanie/szablony/{id_}").status_code == 422
    assert [s for s in k.get("/api/szukanie").json()["szablony"] if s["wlasny"]] == []


def test_wlasne_wartosci_w_zleceniu_i_w_szablonie(k, szukanie):
    a, b, os_ = dodaj_strategie(k), dodaj_strategie(k, DRUGA), "sygnal.ustawienia.wolna"
    z = {"strategie": [a], "szablon": "ustawienia", "pary": ["EURUSD"], "wlasne": {os_: [25, 60, 33]}}

    def plan(**x):
        o = k.post("/api/szukanie/podglad", json={**z, **x})
        assert o.status_code == 200, o.text
        return o.json()["konfiguracji"]

    assert plan() == 1 + 2 + 2, "25 jest też na liście programu"
    assert plan(osie={os_: [0]}) == 1 + 1 + 3 and plan(osie={}) == 1 + 3
    w = zamow(k, **{x: v for x, v in z.items() if x != "strategie"}, osie={})
    az_stan(k, w, "gotowe")
    assert [x.definicja["sygnal"]["ustawienia"]["wolna"] for x in szukanie.wolania[-1].plan] == [
        20,
        25,
        60,
        33,
    ]
    zapisane = k.get(f"/api/szukanie/{w}").json()["zlecenie"]
    assert (zapisane["osie"], zapisane["wlasne"]) == ({}, z["wlasne"]) and plan(**zapisane) == 4

    for zle, czego, pole in (
        ({os_: [1.5]}, "co 1", f"wlasne.{os_}"), ({os_: ["9"]}, "co 1", f"wlasne.{os_}"), ({os_: 5}, "zapis", "wlasne"), ([], "zapis", "wlasne"),
        ({"tp": [3]}, "nie zmienia", "wlasne"), ({os_: list(range(2, 200))}, "najwyżej 100", "wlasne"),
    ):  # fmt: skip
        o = k.post("/api/szukanie/podglad", json={**z, "wlasne": zle})
        assert o.status_code == 422 and czego in o.json()["blad"] and o.json()["pole"] == pole, o.text
    assert k.post("/api/szukanie/podglad", json={**z, "wlasne": {}, "osie": {}}).status_code == 422

    id_ = k.post("/api/szukanie/szablony", json={"nazwa": "Moje liczby", "zlecenie": z}).json()["id"]
    s = k.get("/api/szukanie").json()["szablony"][-1]
    assert s["zlecenie"]["wlasne"] == z["wlasne"] and "własne wartości" in s["opis"]
    # Two strategies at once: the numbers go where there is such an axis, and never stop the order.
    z = {"strategie": [a, b], "szablon": id_, "wlasne": {**z["wlasne"], "tp": [3]}}
    assert plan() == 2 * (1 + 2 + 2), "25 jest na obu listach programu"


def test_wlasne_liczby_widac_zawsze_gdy_sa_liczone(k, szukanie):
    """Nothing chosen from the list of an axis, only the user's own numbers: from the screen, the template and again."""
    a, b, os_ = dodaj_strategie(k), dodaj_strategie(k, DRUGA), "sygnal.ustawienia.wolna"

    def podglad(**x):
        o = k.post("/api/szukanie/podglad", json={"pary": ["EURUSD"], **x})
        assert o.status_code == 200, o.text
        w = o.json()
        return {o["klucz"]: o["wartosci"] for o in w["osie"]}, w["konfiguracji"], w["ostrzezenia"]

    def zapisz(nazwa, **x):
        return k.post("/api/szukanie/szablony", json={"nazwa": nazwa, "zlecenie": x}).json()["id"]

    moje = {"tp": [1.25, 1.75]}
    ekran = {"strategie": [a], "szablon": "wszystko", "osie": {"trzymanie": [0]}, "wlasne": moje}
    assert podglad(**ekran)[1] == 1 + 1 + 2
    z = {"strategie": [a], "szablon": zapisz("Moje TP", **ekran)}
    assert podglad(**z, wlasne=moje) == ({"tp": [], "trzymanie": ["20 dni"]}, 1 + 1 + 2, [])
    assert podglad(**z)[:2] == ({"tp": [], "trzymanie": ["20 dni"]}, 1 + 1), (
        "puste na chwilę pole nie znika spod palców"
    )
    zlecenia = []
    for x in (ekran, {**z, "wlasne": moje}):
        id_ = zamow(k, id=a, **{pole: v for pole, v in x.items() if pole != "strategie"})
        az_stan(k, id_, "gotowe")
        zlecenia.append(k.get(f"/api/szukanie/{id_}").json()["zlecenie"])
    assert zlecenia[0] == zlecenia[1], "z szablonu powstaje to samo zlecenie co z ekranu"

    same = {"strategie": [a], "szablon": zapisz("Tylko TP", **{**ekran, "osie": {}})}
    assert podglad(**same, wlasne=moje)[:2] == ({"tp": []}, 1 + 2)
    bez = {"strategie": [a], "szablon": zapisz("Bez TP", **{**ekran, "wlasne": {}})}
    assert podglad(**bez, wlasne=moje)[:2] == ({"tp": [], "trzymanie": ["20 dni"]}, 1 + 1 + 2)
    # The value kept in words, 15, is not on the list of the other strategy, but 60 fits there.
    liczby = {"szablon": "ustawienia", "osie": {os_: [0]}, "wlasne": {os_: [60]}}
    z = {"szablon": zapisz("Wolna", strategie=[a], **liczby), "wlasne": {os_: [60]}}
    assert podglad(strategie=[a], **z)[:2] == ({os_: ["15"]}, 1 + 1 + 1)
    assert podglad(strategie=[b], **z)[:2] == ({os_: []}, 1 + 1)

    # There are no fields for many strategies at once, so a sentence says what the template adds.
    osie, ile, uwagi = podglad(strategie=[a, b], szablon=same["szablon"], wlasne=moje)
    assert (osie, ile) == ({}, 2 * (1 + 2)) and uwagi == [
        "Własne liczby z szablonu, użyte tam, gdzie pasują: Take profit 1,25 × ryzyko, 1,75 × ryzyko."
    ]
    assert podglad(strategie=[a, b], szablon="wszystko")[2] == []


def test_blad_wartosci_mowi_tez_co_jest_do_wyboru(k, szukanie):
    """Without the axes the screen could not draw the field with the wrong number."""
    z = {"strategie": [dodaj_strategie(k)], "szablon": "wszystko", "pary": ["EURUSD"]}
    osie = k.post("/api/szukanie/podglad", json=z).json()["osie"]
    for zle, pole in (
        ({"wlasne": {"tp": [1.07]}}, "wlasne.tp"),
        ({"wlasne": {"tp": [1.07]}, "osie": {"trzymanie": [0]}}, "wlasne.tp"),
        ({"osie": {}}, "osie"),
        ({"osie": {}, "wlasne": {"tp": []}}, "osie"),
    ):
        o = k.post("/api/szukanie/podglad", json={**z, **zle})
        assert (o.status_code, o.json()["pole"], o.json()["osie"]) == (422, pole, osie) and o.json()["blad"]


def test_uszkodzone_szablony_nie_sa_nadpisane(k, szukanie):
    plik = sciezki.wyniki() / "szukania" / "szablony.json"
    for tresc, czego in (("{", "uszkodzony"), ('{"format": 2, "szablony": []}', "nowsza wersja programu")):
        pliki.zapisz_tekst(plik, tresc)
        x = k.get("/api/szukanie").json()
        assert len(x["szablony"]) == 3 and czego in x["nieczytelne"][0]["powod"]
        o = k.post("/api/szukanie/szablony", json={"nazwa": "Nowy", "zlecenie": {}})
        assert (
            o.status_code == 422 and czego in o.json()["blad"] and plik.read_text(encoding="utf-8") == tresc
        )
        assert k.post("/api/szukanie/podglad", json={}).status_code == 200


# --- the queue


def test_kolejka_idzie_po_kolei(k, szukanie):
    szukanie.wolno.clear()
    a, b = zamow(k), zamow(k, id=dodaj_strategie(k, DRUGA))
    assert szukanie.trwa.wait(20)
    assert [p["id"] for p in k.get("/api/szukanie").json()["pozycje"]] == [a, b], "najnowsze na końcu"
    pa, pb = pozycja(k, a), pozycja(k, b)
    assert (pa["stan"], pa["policzone"], pa["wszystkich"], pa["etap"]) == ("trwa", 2, 4, "Przesiew")
    assert (pb["stan"], pb["policzone"], pb["nazwa"]) == ("czeka", 0, DRUGA["nazwa"]) and len(
        szukanie.wolania
    ) == 1
    s = k.get("/api/stan").json()["praca"]
    assert (s["stan"], s["rodzaj"], s["etap"]) == ("trwa", "szukanie", "Przesiew: 2 z 4 konfiguracji")
    assert 0 < s["udzial"] < 1 and k.get(f"/api/szukanie/{a}").json() == {"pozycja": pa}
    szukanie.wolno.set()
    pb = az_stan(k, b, "gotowe")
    pa = pozycja(k, a)
    assert (pa["stan"], pa["policzone"], pa["naglowek"], pa["komunikat"]) == (
        "gotowe",
        4,
        "0 z 2, 4 z 4.",
        None,
    )
    assert [w.plan[0].definicja["nazwa"] for w in szukanie.wolania] == [PROSTA["nazwa"], DRUGA["nazwa"]]
    assert k.get("/api/stan").json()["praca"]["wynik"] == b and not (folder(a) / "czesci").exists()


def test_kolejka_czeka_na_zwykly_test(k, szukanie, monkeypatch):
    monkeypatch.setattr(szukania, "ODDECH_S", 0.0)
    p, dalej, prosby = k.app.state.praca, threading.Event(), []
    p.zacznij("test", "Test: długi", lambda _: dalej.wait(30) and None)
    stan = p.stan
    p.stan = lambda: prosby.append(1) or stan()
    id_ = zamow(k)
    az(lambda: len(prosby) > 2)  # it keeps looking, and each time the test is still there
    assert (
        pozycja(k, id_)["stan"] == "czeka"
        and not szukanie.wolania
        and k.get("/api/stan").json()["praca"]["rodzaj"] == "test"
    )
    dalej.set()
    az_stan(k, id_, "gotowe")


def test_zajety_program_proponuje_wstrzymanie_i_po_nim_przyjmuje_test(k, szukanie, monkeypatch):
    szukanie.wolno.clear()
    a, b = zamow(k), zamow(k, id=dodaj_strategie(k, DRUGA))
    assert szukanie.trwa.wait(20)
    z = {"strategie": [PROSTA], "pary": ["EURUSD"]}
    o = k.post("/api/test", json=z)
    assert (
        o.status_code == 409
        and "Kliknij „Wstrzymaj” na pasku" in o.json()["blad"]
        and o.json()["pole"] is None
    )
    assert k.post(f"/api/szukanie/{a}/wstrzymaj").json() == {"ok": True}
    # The next search does not take the place at once, so there is time for the test.
    assert pozycja(k, a)["stan"] == "wstrzymane" and pozycja(k, b)["stan"] == "czeka"
    dalej = threading.Event()
    monkeypatch.setattr(testy, "wykonaj", lambda *_, **__: dalej.wait(30) and None)
    assert k.post("/api/test", json=z).status_code == 200
    dalej.set()
    assert czekaj(k)["rodzaj"] == "test"
    monkeypatch.setattr(testy, "wykonaj", szukanie.wykonaj)
    szukanie.wolno.set()
    assert k.post(f"/api/szukanie/{a}/wznow").json() == {"ok": True}
    for x in (a, b):
        az_stan(k, x, "gotowe")


def test_dwa_zlecenia_z_tej_samej_sekundy_sa_osobne(k, szukanie, monkeypatch):
    """With the same random ending the second order took the place of the first one, which was already counted."""
    szukanie.wolno.clear()
    druga, koncowki = dodaj_strategie(k, DRUGA), iter(["abcd", "abcd", "abcd", "0123"])
    zegar, losowa = szukania.zegar.teraz(), wyniki.secrets.token_hex
    monkeypatch.setattr(szukania.zegar, "teraz", lambda: zegar)
    monkeypatch.setattr(wyniki.secrets, "token_hex", lambda n: next(koncowki) if n == 2 else losowa(n))
    a, b = zamow(k), zamow(k, id=druga)
    assert szukanie.trwa.wait(20)
    k.post(f"/api/szukanie/{a}/wstrzymaj")
    assert pozycja(k, a)["stan"] == "wstrzymane" and pozycja(k, b)["stan"] == "czeka"
    assert [pozycja(k, x)["nazwa"] for x in (a, b)] == [PROSTA["nazwa"], DRUGA["nazwa"]]


def test_wstrzymanie_z_paska_pracy_i_czekajacego(k, szukanie):
    szukanie.wolno.clear()
    a, b = zamow(k), zamow(k, id=dodaj_strategie(k, DRUGA))
    assert szukanie.trwa.wait(20)
    k.post(f"/api/szukanie/{b}/wstrzymaj")
    k.post("/api/praca/przerwij")
    assert az_stan(k, a, "wstrzymane")["policzone"] == 2 and pozycja(k, b)["stan"] == "wstrzymane"
    assert k.post(f"/api/szukanie/{a}/wstrzymaj").status_code == 422
    szukanie.wolno.set()
    k.post(f"/api/szukanie/{b}/wznow")
    az_stan(k, b, "gotowe")
    assert pozycja(k, a)["stan"] == "wstrzymane" and k.post(f"/api/szukanie/{b}/wznow").status_code == 422


def test_usunac_mozna_tylko_nierozpoczete_a_reszte_ukryc(k, szukanie):
    szukanie.wolno.clear()
    a, b = zamow(k), zamow(k, id=dodaj_strategie(k, DRUGA))
    assert szukanie.trwa.wait(20)
    assert k.post(f"/api/szukanie/{a}/ukryj").status_code == 422
    assert k.delete(f"/api/szukanie/{b}").status_code == 200 and not folder(b).exists()
    assert k.get(f"/api/szukanie/{b}").status_code == 404
    k.post(f"/api/szukanie/{a}/wstrzymaj")
    o = k.delete(f"/api/szukanie/{a}")
    assert o.status_code == 422 and "ukryć" in o.json()["blad"] and folder(a).exists()
    assert k.post(f"/api/szukanie/{a}/ukryj").json() == {"ok": True}
    assert [x["ukryty"] for x in k.get("/api/szukanie").json()["pozycje"]] == [True]
    assert k.get(f"/api/szukanie/{a}").status_code == 200
    k.post(f"/api/szukanie/{a}/ukryj", json={"ukryty": False})
    assert [x["ukryty"] for x in k.get("/api/szukanie").json()["pozycje"]] == [False]
    assert pozycja(k, a)["stan"] == "wstrzymane" and k.get("/api/stan").json()["proby"] == 4
    for adres in ("x", "..%2F..%2Fx", "20200101-000000-abcd"):
        assert k.get(f"/api/szukanie/{adres}").status_code == 404
        assert k.delete(f"/api/szukanie/{adres}").status_code in (404, 405)


def test_blad_jednego_nie_zatrzymuje_nastepnych_i_da_sie_ponowic(k, szukanie, monkeypatch):
    szukanie.blad = MemoryError()
    a = zamow(k)
    assert "pamięci" in az_stan(k, a, "blad")["komunikat"]
    szukanie.blad = None
    b = zamow(k, id=dodaj_strategie(k, DRUGA))
    az_stan(k, b, "gotowe")
    assert pozycja(k, a)["stan"] == "blad"
    k.post(f"/api/szukanie/{a}/wznow")
    assert az_stan(k, a, "gotowe")["komunikat"] is None

    # With a full disk even the failure cannot be written down. It must not start again and again.
    zapisz = pliki.zapisz_bajty

    def pelny(plik, *x, **y):
        if plik.parent.parent.name == "szukania" and szukanie.blad:
            raise OSError(28, "No space left on device")
        zapisz(plik, *x, **y)

    monkeypatch.setattr(pliki, "zapisz_bajty", pelny)
    szukanie.wolno.clear()
    szukanie.trwa.clear()
    c = zamow(k, finalistow=1)
    assert szukanie.trwa.wait(20)
    szukanie.blad, ile = OSError(28, "No space left on device"), len(szukanie.wolania)
    szukanie.wolno.set()
    assert "miejsca" in az_stan(k, c, "blad")["komunikat"]
    az(lambda: k.app.state.kolejka._watek is None)  # nothing more to do
    assert len(szukanie.wolania) == ile


def test_koniec_zwyklego_testu_widac_zanim_ruszy_kolejka(k, szukanie, monkeypatch):
    """The page asks once a second, so a queue that starts at once would hide what the test has said."""
    dalej = threading.Event()

    def zepsuty(*_, **__):
        dalej.wait(30)
        raise MemoryError

    monkeypatch.setattr(testy, "wykonaj", zepsuty)
    z = {"strategie": [PROSTA], "pary": ["EURUSD"]}
    assert k.post("/api/test", json=z).status_code == 200
    a = zamow(k, id=dodaj_strategie(k, DRUGA))
    monkeypatch.setattr(szukania, "ODDECH_S", 1.5)
    time.sleep(2.0)  # the pause counts from the end of the test, however long it takes
    dalej.set()
    s = czekaj(k)
    assert (s["rodzaj"], s["stan"]) == ("test", "blad")
    time.sleep(1.0)
    s = k.get("/api/stan").json()["praca"]
    assert (s["rodzaj"], s["stan"]) == ("test", "blad") and pozycja(k, a)["stan"] == "czeka"
    monkeypatch.setattr(testy, "wykonaj", szukanie.wykonaj)
    az_stan(k, a, "gotowe")


def test_strategia_z_przyszlosci_w_sprawdzianie_jest_nazwana(k, szukanie, monkeypatch):
    def oszust(*_, **__):
        raise CzytaPrzyszlosc("Strategia korzysta z wiedzy z przyszłości: zlecenia.")

    monkeypatch.setattr(testy, "wykonaj", oszust)
    komunikat = az_stan(k, zamow(k), "blad")["komunikat"]
    assert "z przyszłości" in komunikat and PROSTA["nazwa"] in komunikat


def test_zajety_plik_postepu_nie_konczy_nocnego_liczenia(k, szukanie, monkeypatch):
    podmien, odmowy = pliki.podmien, []

    def zajety(skad, dokad):
        if dokad.name == "stan.json" and szukanie.trwa.is_set() and not odmowy:
            odmowy.append(dokad)
            raise pliki.PlikZajety("Nie udało się zapisać pliku.")
        podmien(skad, dokad)

    monkeypatch.setattr(szukania, "ZAPIS_CO_S", 0.0)
    szukanie.wolno.clear()
    a = zamow(k)
    assert szukanie.trwa.wait(20)
    monkeypatch.setattr(pliki, "podmien", zajety)
    szukanie.wolno.set()
    az_stan(k, a, "gotowe")
    assert odmowy


# --- the program starts again


def test_po_ponownym_starcie_rusza_to_co_trwalo_i_czekalo(k, szukanie):
    szukanie.wolno.clear()
    a, b, c = zamow(k), zamow(k, id=dodaj_strategie(k, DRUGA)), zamow(k, finalistow=1)
    assert szukanie.trwa.wait(20)
    k.post(f"/api/szukanie/{c}/wstrzymaj")
    k.app.state.kolejka.zakoncz()  # as when the server closes; the job is stopped after that
    k.app.state.praca.zakoncz()
    assert json.loads((folder(a) / "stan.json").read_text(encoding="utf-8"))["stan"] == "trwa"

    drugi = nowe()
    assert [pozycja(drugi, x)["stan"] for x in (a, b, c)] == ["czeka", "czeka", "wstrzymane"]
    assert drugi.delete(f"/api/szukanie/{a}").status_code == 422, "już ruszyło"
    szukanie.wolno.set()
    szukanie.wolania.clear()
    with drugi:  # the server starts, and nobody clicks anything
        for x in (a, b):
            az_stan(drugi, x, "gotowe")
        assert [w.plan[0].definicja["nazwa"] for w in szukanie.wolania] == [PROSTA["nazwa"], DRUGA["nazwa"]]
        assert pozycja(drugi, c)["stan"] == "wstrzymane"
        assert drugi.post(f"/api/szukanie/{c}/wznow").status_code == 200
        az_stan(drugi, c, "gotowe")
    drugi.app.state.praca.zakoncz()


def test_wstrzymane_tuz_przed_zamknieciem_nie_rusza_samo(k, szukanie):
    szukanie.wolno.clear()
    a = zamow(k)
    assert szukanie.trwa.wait(20)
    praca = k.app.state.praca
    zamek = k.app.state.kolejka._zamek
    with zamek:  # the search cannot say that it has stopped before the program closes
        praca.przerwij()
        k.app.state.kolejka.zakoncz()
    praca.zakoncz()
    assert json.loads((folder(a) / "stan.json").read_text(encoding="utf-8"))["stan"] == "wstrzymane"
    drugi = nowe()
    assert pozycja(drugi, a)["stan"] == "wstrzymane"
    drugi.app.state.praca.zakoncz()


@pytest.mark.parametrize(("transza", "zapisane"), [(2, 2), (400, 0)])
def test_pasek_po_wznowieniu_pokazuje_tylko_to_co_zostalo(k, szukanie, monkeypatch, transza, zapisane):
    """Otherwise what was counted before the break would look like the work of one second. What was not
    saved yet will be counted again, so the user must not see it as done."""
    monkeypatch.setattr(szukania, "TRANSZA", transza)
    szukanie.wolno.clear()
    id_ = zamow(k)
    assert szukanie.trwa.wait(20)
    kontrola, przesiew = szukania.zlecenie(id_)["udzialy"]
    udzial = lambda: k.get("/api/stan").json()["praca"]["udzial"]  # noqa: E731
    assert (
        udzial() == pytest.approx(kontrola + (przesiew - kontrola) / 2) and pozycja(k, id_)["policzone"] == 2
    )
    k.post(f"/api/szukanie/{id_}/wstrzymaj")
    assert pozycja(k, id_)["policzone"] == zapisane
    szukanie.trwa.clear()
    k.post(f"/api/szukanie/{id_}/wznow")
    assert szukanie.trwa.wait(20)
    zostalo = (przesiew - kontrola) * (4 - zapisane) / 4
    policzone_teraz = (przesiew - kontrola) * (2 - zapisane) / 4
    assert udzial() == pytest.approx((kontrola + policzone_teraz) / (kontrola + zostalo + 1 - przesiew))


def test_zmiana_cen_w_przerwie_zaczyna_od_nowa(k, szukanie, monkeypatch):
    class Ceny:
        odcisk_cen = "a"

        def odcisk(self, para):
            return self.odcisk_cen

    monkeypatch.setattr(testy, "zrodlo", lambda *_, **__: Ceny())
    szukanie.wolno.clear()
    id_ = zamow(k)
    assert szukanie.trwa.wait(20)
    k.post(f"/api/szukanie/{id_}/wstrzymaj")
    assert list((folder(id_) / "czesci").iterdir())
    szukanie.trwa.clear()
    k.post(f"/api/szukanie/{id_}/wznow")
    assert szukanie.trwa.wait(20) and pozycja(k, id_)["komunikat"] is None, "te same ceny"
    k.post(f"/api/szukanie/{id_}/wstrzymaj")
    Ceny.odcisk_cen = "b"
    szukanie.trwa.clear()
    k.post(f"/api/szukanie/{id_}/wznow")
    assert szukanie.trwa.wait(20) and "od nowa" in pozycja(k, id_)["komunikat"]
    szukanie.wolno.set()
    assert az_stan(k, id_, "gotowe")["komunikat"] is None


def test_limit_czasu_liczy_sie_razem_z_przerwami_i_zostaje_w_wyniku(k, szukanie):
    szukanie.wolno.clear()
    id_ = zamow(k, limit={"minuty": 30})
    assert szukanie.trwa.wait(20)
    k.post(f"/api/szukanie/{id_}/wstrzymaj")
    kolejka = k.app.state.kolejka
    assert 0 < kolejka._stan(id_)["sekundy"] < 60
    kolejka._zmien(id_, sekundy=29 * 60)
    szukanie.wolno.set()
    szukanie.policzyc = 2
    k.post(f"/api/szukanie/{id_}/wznow")
    assert az_stan(k, id_, "gotowe")["policzone"] == 2
    pierwszy, drugi = (w.do_kiedy - time.time() for w in szukanie.wolania)
    assert 28 * 60 < pierwszy <= 30 * 60 and 0 < drugi <= 60
    w = k.get(f"/api/szukanie/{id_}").json()
    assert (w["planowano"], w["policzono"], w["werdykt"]["naglowek"]) == (4, 2, "0 z 1, 2 z 4.")


# --- finalists and the result


def test_finalisci_sa_zwyklymi_wynikami_i_wchodza_do_rodziny(k, szukanie):
    id_ = zamow(k, ziarno=7, koszty={"poslizg": 0.7})
    az_stan(k, id_, "gotowe")
    w = k.get(f"/api/szukanie/{id_}").json()
    assert (w["format"], w["id"], w["dane"], w["planowano"], w["policzono"]) == (1, id_, DANE, 4, 4)
    assert w["podstawy"] == [{"id": w["zlecenie"]["strategie"][0], "nazwa": PROSTA["nazwa"]}] and w[
        "skroty_danych"
    ] == {"EURUSD": "a"}
    assert w["zlecenie"]["koszty"]["poslizg"] == 0.7 and set(w["zlecenie"]["koszty"]) == {
        "spread",
        "poslizg",
        "swap",
    }
    lista = k.get("/api/wyniki").json()["wyniki"]
    assert len(lista) == 1, "finaliści na tych samych parach to jeden test"
    plan = {x.nr: x for x in szukanie.wolania[0].plan}
    for f in w["finalisci"]:
        x = wyniki.wczytaj(f["wynik_id"])
        s = x["strategie"][f["wynik_nr"]]
        assert skrot_definicji(s["definicja"]) == skrot_definicji(plan[f["nr"]].definicja)
        assert (
            s["nazwa"] == f"{PROSTA['nazwa']}, nr {f['nr']}"
            and f["werdykt"] == s["werdykt"] == "Brak przewagi"
        )
        assert f["sprawdzian"] == {"n": 120, "srednia": 0.1, "dol": 0.0, "gora": 0.2, "trafnosc": 0.5}
        assert (x["zakres"]["od"], x["zakres"]["do"]) == tuple(w["lata"]["sprawdzian"]) == tuple(x["okna"][0])
        assert (
            x["zakres"]["pary"] == ["EURUSD", "USDCHF"] and x["ziarno"] == 7 and x["koszty"]["poslizg"] == 0.7
        )
    assert [f["nr"] for f in w["finalisci"]] == FINALISCI
    assert set(wyniki.rodzina(DANE)) == {skrot_definicji(plan[nr].definicja) for nr in FINALISCI}
    x = k.get(f"/api/wyniki/{lista[0]['id']}").json()
    assert x["szukanie"] == {"id": id_, "konfiguracji": 4} and x["sejf_mozliwy"]


def test_niepoliczeni_finalisci_licza_sie_w_holmie_jako_jeden(k, szukanie):
    """Finalists on other pairs are counted later, but the first of them already has to know about them."""
    szukanie.finalisci = [3, 4, 8]  # each on another set of pairs
    id_ = zamow(k, pary_osobno=True)
    az_stan(k, id_, "gotowe")
    plan = {x.nr: x for x in szukanie.wolania[0].plan}
    s = {nr: skrot_definicji(plan[nr].definicja) for nr in szukanie.finalisci}
    assert len({plan[nr].pary for nr in szukanie.finalisci}) == 3
    assert [x.inne for x in szukanie.sprawdziany] == [{s[4]: 1.0, s[8]: 1.0}, {s[8]: 1.0}, {}]
    assert [len(x.rodzina) for x in szukanie.sprawdziany] == [0, 1, len({s[3], s[4]})]
    w = k.get(f"/api/szukanie/{id_}").json()
    assert len({f["wynik_id"] for f in w["finalisci"]}) == 3


def test_prawdziwy_sprawdzian_finalistow(k, szukanie, monkeypatch):
    """The only one with the real full test: on made-up prices, from the order to the result that opens."""
    przygotuj, zbadaj, rodziny = testy.przygotuj, testy.zbadaj, []

    def malo_losowych(*a, **x):
        z = przygotuj(*a, **x)
        return replace(z, ustawienia=replace(z.ustawienia, ile_losowych=20))

    def podgladany(badane, u, licz, rodzina):
        rodziny.append(dict(rodzina))
        return zbadaj(badane, u, licz, rodzina)

    monkeypatch.setattr(testy, "wykonaj", PRAWDZIWE_WYKONAJ)
    monkeypatch.setattr(testy, "przygotuj", malo_losowych)
    monkeypatch.setattr(testy, "zbadaj", podgladany)
    szukanie.finalisci = [1, 3]  # the first on EURUSD alone, the second on both pairs
    z = {
        "pary": ["EURUSD", "USDCHF"],
        "od": "2014-01-02",
        "finalistow": 2,
        "osie": {"tp": [0]},
        "pary_osobno": True,
    }
    podglad = k.post("/api/szukanie/podglad", json={"strategie": [dodaj_strategie(k)], **z}).json()
    id_ = zamow(k, **z)
    p = az(lambda: (p := pozycja(k, id_))["stan"] in ("gotowe", "blad") and p, 400)
    assert p["stan"] == "gotowe", p
    w = k.get(f"/api/szukanie/{id_}").json()
    plan = {x.nr: x for x in szukania.plan(id_)}
    assert [f["nr"] for f in w["finalisci"]] == [1, 3] and [len(plan[nr].pary) for nr in (1, 3)] == [1, 2]
    for f in w["finalisci"]:
        x = k.get(f"/api/wyniki/{f['wynik_id']}").json()
        s = x["strategie"][f["wynik_nr"]]
        assert (s["werdykt"], s["n"]) == (f["werdykt"], f["sprawdzian"]["n"]) and s["n"] > 0
        assert x["szukanie"] == {"id": id_, "konfiguracji": w["policzono"]}
        assert [x["zakres"]["od"], x["zakres"]["do"]] == w["lata"]["sprawdzian"]
    pierwszy, drugi = (skrot_definicji(plan[nr].definicja) for nr in (1, 3))
    assert rodziny[0] == {drugi: 1.0} and set(rodziny[1]) == {pierwszy}
    assert k.get("/api/stan").json()["proby"] == podglad["nowych_prob"], "podgląd mówi prawdę o liczniku"


def test_przerwa_w_sprawdzianie_nie_powtarza_policzonych(k, szukanie, monkeypatch):
    szukanie.finalisci = [3, 4]
    prawdziwy, stoi = szukanie.wykonaj, threading.Event()

    def drugi_stoi(z, praca, **x):
        if szukanie.sprawdziany:
            stoi.set()
            while not praca.przerwana():
                time.sleep(0.01)
            raise Przerwane("x")
        return prawdziwy(z, praca, **x)

    monkeypatch.setattr(testy, "wykonaj", drugi_stoi)
    id_ = zamow(k, pary_osobno=True)
    assert stoi.wait(20) and pozycja(k, id_)["etap"] == "Sprawdzian finalistów"
    k.post(f"/api/szukanie/{id_}/wstrzymaj")
    monkeypatch.setattr(testy, "wykonaj", prawdziwy)
    k.post(f"/api/szukanie/{id_}/wznow")
    az_stan(k, id_, "gotowe")
    assert len(szukanie.sprawdziany) == 2 and len(k.get("/api/wyniki").json()["wyniki"]) == 2
    assert k.get(f"/api/szukanie/{id_}").json()["werdykt"]["notatka"] is None, (
        "jego własny finalista nie jest dawnym"
    )


def test_notatka_o_latach_ktore_ktos_juz_ogladal(k, szukanie):
    id_ = dodaj_strategie(k)
    notatka = lambda x: k.get(f"/api/szukanie/{x}").json()["werdykt"]["notatka"]  # noqa: E731
    a = zamow(k, id=id_)
    az_stan(k, a, "gotowe")
    assert notatka(a) is None
    b = zamow(k, id=id_, finalistow=1)
    az_stan(k, b, "gotowe")
    assert notatka(b) == (
        "Lata sprawdzianu nie są całkiem świeże: sprawdzano na nich 2 finalistów. "
        "Traktuj werdykt ostrożniej, rozstrzyga sejf."
    )
    # An ordinary test of the same strategy that reaches into these years.
    d = strategie.pelna(PROSTA, [])[1].warianty[0]
    zakres = {"pary": ["EURUSD"], "od": czas.z_utc("2016-01-01"), "do": czas.z_utc("2017-01-01")}
    l = testy._licznik(True)
    p = l.rozpocznij("wariant", "x", d, zakres=zakres, koszty={}, dane=DANE)
    c = zamow(k, id=id_, finalistow=2)
    az_stan(k, c, "gotowe")
    assert "sprawdzano na nich 3 finalistów" in notatka(c) and "testowano" not in notatka(c), (
        "przerwany test nic nie pokazał"
    )
    l.zakoncz(p, {"transakcje": 1})
    c = zamow(k, id=id_, finalistow=2)
    az_stan(k, c, "gotowe")
    assert "tę strategię testowano na nich już wcześniej i sprawdzano na nich 5 finalistów" in notatka(c)
    szukanie.finalisci = []
    d = zamow(k, id=id_)
    az_stan(k, d, "gotowe")
    assert notatka(d) is None and k.get(f"/api/szukanie/{d}").json()["finalisci"] == []


def test_finalista_zapisany_jako_strategia_ma_te_same_zasady(k, szukanie):
    id_ = zamow(k)
    o = k.post(f"/api/szukanie/{id_}/zapisz-strategie", json={"nr": 1})
    if o.status_code != 200:
        assert "nie skończyło" in o.json()["blad"]
    az_stan(k, id_, "gotowe")
    nowa = k.post(f"/api/szukanie/{id_}/zapisz-strategie", json={"nr": 1}).json()["id"]
    assert k.post(f"/api/szukanie/{id_}/zapisz-strategie", json={"nr": 1}).json()["id"] == nowa, (
        "drugie kliknięcie"
    )
    s = next(x for x in k.get("/api/strategie").json() if x["id"] == nowa)
    f = k.get(f"/api/szukanie/{id_}").json()["finalisci"][0]
    d = wyniki.wczytaj(f["wynik_id"])["strategie"][f["wynik_nr"]]["definicja"]
    assert skrot_definicji(strategie.pelna(s["definicja"], [])[1].warianty[0]) == skrot_definicji(d)
    assert s["definicja"]["nazwa"] == f"{PROSTA['nazwa']}, nr 1" and s["definicja"]["tp"] == {
        "typ": "r",
        "razy": 2,
    }
    assert s["ostatni"] == {
        "wynik": f["wynik_id"],
        "nr": 0,
        "kiedy": s["ostatni"]["kiedy"],
        "werdykt": "Brak przewagi",
    }
    u = s["definicja"]["uzasadnienie"]
    assert u.startswith("Test programu. Znaleziona przez przeszukiwanie ")
    assert u.endswith(": nr 1 z 4, sprawdzian 2015–2017: Brak przewagi.")
    for nr in (0, 99, None, "1", True):
        o = k.post(f"/api/szukanie/{id_}/zapisz-strategie", json={"nr": nr})
        assert o.status_code == 422 and "finalistę" in o.json()["blad"]
    inne = zamow(k, id=dodaj_strategie(k, DRUGA) and nowa, finalistow=1)  # the same number in another search
    az_stan(k, inne, "gotowe")


def test_lista_konfiguracji_do_arkusza(k, szukanie):
    id_ = zamow(k, id=dodaj_strategie(k, {**PROSTA, "nazwa": '=1+1; „x"'}))
    az_stan(k, id_, "gotowe")
    o = k.get(f"/api/szukanie/{id_}/konfiguracje.csv")
    assert (
        o.status_code == 200
        and "attachment" in o.headers["content-disposition"]
        and o.text.startswith("\ufeff")
    )
    w = list(csv.reader(io.StringIO(o.text[1:]), delimiter=";"))
    assert w[0] == list(szukania.KOLUMNY) and len(w) == 5
    assert w[1] == [
        "0",
        "'=1+1; „x\"",
        "bez zmian",
        "EURUSD, USDCHF",
        "0",
        "",
        "",
        "",
        "",
        "strata po kosztach",
    ]
    assert w[2][4:] == ["610", "0,09000", "0,01000", "0,17000", "0,31000", ""]


# --- files


def test_plik_z_nowszej_wersji_i_uszkodzony(k, szukanie):
    a, b = zamow(k), zamow(k, id=dodaj_strategie(k, DRUGA))
    for x in (a, b):
        az_stan(k, x, "gotowe")
    plik = folder(a) / "wynik.json"
    pliki.zapisz_json(plik, {**json.loads(plik.read_text(encoding="utf-8")), "format": 2})
    o = k.get(f"/api/szukanie/{a}")
    assert o.status_code == 422 and "nowsza wersja programu" in o.json()["blad"]
    for id_, tresc, czego in ((a, '{"format": 2}', "nowsza wersja programu"), (b, "{", "uszkodzony")):
        pliki.zapisz_tekst(folder(id_) / "zlecenie.json", tresc)
        x = next(x for x in k.get("/api/szukanie").json()["nieczytelne"] if id_ in x["folder"])
        assert czego in x["powod"] and czego in k.get(f"/api/szukanie/{id_}").json()["blad"]
    c = zamow(k, id=dodaj_strategie(k, {**PROSTA, "nazwa": "Trzecia"}))
    assert az_stan(k, c, "gotowe"), "jeden zły plik nie zatrzymuje kolejki"


def test_uszkodzony_stan_nie_gubi_przeszukiwania(k, szukanie):
    szukanie.wolno.clear()
    id_ = zamow(k)
    assert szukanie.trwa.wait(20)
    k.post(f"/api/szukanie/{id_}/wstrzymaj")
    pliki.zapisz_tekst(folder(id_) / "stan.json", "{")
    szukanie.wolno.set()
    drugi = nowe()
    with drugi:
        p = pozycja(drugi, id_)
        assert p["stan"] == "wstrzymane" and "uszkodzony" in p["komunikat"]
        drugi.post(f"/api/szukanie/{id_}/wznow")
        az_stan(drugi, id_, "gotowe")


def test_tryb_probny_i_prawdziwy_maja_osobne_listy(k, szukanie):
    id_ = zamow(k)
    az_stan(k, id_, "gotowe")
    prawdziwy = klient(praca=Praca(1))
    assert prawdziwy.get("/api/szukanie").json()["pozycje"] == []
    for adres in ("", "/konfiguracje.csv"):
        assert prawdziwy.get(f"/api/szukanie/{id_}{adres}").status_code == 404
    assert prawdziwy.post(f"/api/szukanie/{id_}/wznow").status_code == 404


def test_stare_wyniki_i_strategie_wczytuja_sie_bez_zmian(k, szukanie):
    stary = maly_wynik((20, 0.01))
    id_ = wyniki.zapisz(stary)
    w = k.get(f"/api/wyniki/{id_}").json()
    assert "szukanie" not in w and wyniki.wczytaj(id_)["strategie"] == stary["strategie"]
    assert (
        k.get("/api/wyniki").json()["nieczytelne"] == [] and k.get("/api/strategie/nieczytelne").json() == []
    )
    # A result of a search opened on another computer, where that search is not known.
    tresc = {**maly_wynik((30, 0.01)), "szukanie": {"id": "20261228-000000-abcd", "konfiguracji": 500}}
    nowy = k.post("/api/wyniki/plik", content=json.dumps(tresc)).json()["id"]
    assert k.get(f"/api/wyniki/{nowy}").json()["szukanie"]["konfiguracji"] == 500
    tresc["szukanie"] = {"id": 5}
    assert "szukanie" in k.post("/api/wyniki/plik", content=json.dumps(tresc)).json()["blad"]


def test_zadna_trasa_nie_otwiera_sejfu(k, szukanie, monkeypatch):
    def nie(*_, **__):
        raise AssertionError("sejf")

    for nazwa in ("otworz", "powtorz", "zamroz", "_dopisz"):
        monkeypatch.setattr(Sejf, nazwa, nie)
    monkeypatch.setattr(protokol, "sejf_raz", nie)
    prawdziwy = szukanie.wykonaj

    def obiecujacy(*a, **x):
        id_ = prawdziwy(*a, **x)
        w = json.loads(json.dumps(wyniki.wczytaj(id_)))
        for s in w["strategie"]:
            s.update(werdykt=ocena.OBIECUJACA, powody=[])
        return wyniki.zapisz(w, id_)

    monkeypatch.setattr(testy, "wykonaj", obiecujacy)
    id_ = zamow(k)
    assert az_stan(k, id_, "gotowe")["naglowek"].startswith("2 z 2"), (
        "nawet dobry finalista czeka na użytkownika"
    )
    trasy = [
        (m, r.path) for r in k.app.routes for m in getattr(r, "methods", None) or () if "/szukanie" in r.path
    ]
    assert len(trasy) == 12
    for metoda, sciezka in sorted(trasy, reverse=True):
        o = k.request(metoda, sciezka.replace("{id_}", id_), json={"nr": 1} if metoda == "POST" else None)
        assert o.status_code < 500, (metoda, sciezka, o.text)
    czekaj(k)
    assert not sejf_programu().otwarcia() and not (sciezki.wyniki() / "sejf.jsonl").exists()
    # The later years are never in the order either.
    prawdziwe = klient(praca=Praca(1))
    o = prawdziwe.post("/api/szukanie", json={"strategie": [dodaj_strategie(k, DRUGA)], "do": "2025-06-01"})
    assert o.status_code == 422


def test_samosprawdzenie_da_sie_powtorzyc_i_nie_zostawia_strategii(k, szukanie):
    """The installer check runs it twice in one folder of data: after the installation and after an update."""
    tester.szukanie.zakresy.SZABLONY["wyjscia"] = Szablon("wyjscia", "SL i TP", "Opis.")
    s = dodaj_strategie(k)
    byly = {x["id"] for x in k.get("/api/strategie").json()}
    for _ in range(2):
        assert start._przeszukaj(k, s) > 1
    assert {x["id"] for x in k.get("/api/strategie").json()} == byly
