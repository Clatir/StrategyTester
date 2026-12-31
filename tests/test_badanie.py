"""From variants to the verdict, on made-up prices."""

import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie

from tester import badanie, ocena, protokol
from tester import statystyka as st
from tester.badanie import Liczenie, Ustawienia, okna_lat, rozwin, sklej, wybierz, zbadaj
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.licznik import Licznik
from tester.pracownik import policz, skontroluj
from tester.przebieg import Zakres
from tester.przyszlosc import CzytaPrzyszlosc
from tester.sejf import skrot_definicji
from tester.strategia import DO_PIATKU, ZlaStrategia, wczytaj
from tester.swiece import zloz
from tester.wersja import wersja_metody

OD, DO = z_ny("2018-01-07 17:00"), z_ny("2020-01-05 17:00")
STRATEGIE = Path(__file__).parent.parent / "strategie"


def zrodlo(para):
    return bladzenie(OD, (DO - OD) / 86400, 1 + len(para) + ord(para[0]), para, krok=0.0002, w_minucie=4)


def definicja(**zmiany):
    d = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    d["kontekst"] = [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 10, "wolna": 30}}]
    d["sygnal"] = {"klocek": "pin_bar", "interwal": "H1", "ustawienia": {}}
    d["godziny"] = []
    return {**d, **zmiany}


@pytest.fixture(scope="module")
def ustawienia():
    return Ustawienia(
        Zakres(("AUDUSD", "EURUSD"), OD, DO), okna_lat(OD, DO, 2019), ile_losowych=300, straznik=False
    )


@pytest.fixture(scope="module")
def wynik(ustawienia, tmp_path_factory):
    f = tmp_path_factory.mktemp("badanie")
    licz = Liczenie(ustawienia, zrodlo, licznik=Licznik(f), dane="syntetyczne", folder=f / "czesciowe")
    badane = [
        rozwin(definicja(), [{"sygnal.ustawienia.knot": 60}, {"kontekst.0.ustawienia.szybka": 5}]),
        rozwin(definicja(nazwa="druga", kontekst=[], sygnal={"klocek": "donchian", "interwal": "H4"},
                         potwierdzenie=[{"klocek": "objecie", "interwal": "H1"}], waznosc={"swiece": 48, "interwal": "H1"}), []),
    ]  # fmt: skip
    return badane, licz, zbadaj(badane, ustawienia, licz), f


def test_rozwin_zmienia_tylko_wskazane_ustawienia():
    b = rozwin(definicja(), [{"sygnal.ustawienia.knot": 75, "tp": {"typ": "r", "razy": 2}}])
    assert b.warianty[1]["sygnal"]["ustawienia"]["knot"] == 75 and b.warianty[1]["tp"]["razy"] == 2
    assert (
        b.warianty[0]["sygnal"]["ustawienia"]["knot"] < 70
        and b.warianty[0]["kontekst"] == b.warianty[1]["kontekst"]
    )
    with pytest.raises(ValueError, match="Nie ma ustawienia"):
        rozwin(definicja(), [{"sygnal.ustawienia.knott": 25}])
    with pytest.raises(ValueError, match="powtarzają"):
        rozwin(definicja(), [{"kontekst.0.ustawienia.szybka": 10}])
    with pytest.raises(ValueError, match="Najwyżej 20"):
        rozwin(definicja(), [{"sygnal.ustawienia.knot": 70 + i} for i in range(20)])


def test_okna_to_lata_kalendarzowe():
    od, do = z_ny("2009-09-25 12:00"), z_ny("2021-01-07 19:00")
    o = okna_lat(od, do, 2013)
    assert len(o) == 8 and o[0][0] == z_ny("2013-01-01 00:00") and o[-1] == (z_ny("2020-01-01 00:00"), do)
    assert all(a[1] == b[0] for a, b in itertools.pairwise(o))


def tab(wejscia, r, para="EURUSD", trwa=3600):
    t = np.array(wejscia)
    return {"wejscie_t": t, "wyjscie_t": t + trwa, "r": np.array(r, float), "para": np.repeat([para], len(t))}


def test_wybor_widzi_tylko_transakcje_sprzed_okna():
    dzien = 86400
    dawno, tuz_przed, w_oknie = 100 * dzien, 195 * dzien, 210 * dzien
    okna = [(200 * dzien, 300 * dzien)]
    a = tab([dawno + i for i in range(40)], [0.1] * 40)
    # Much better, but only in the gap before the window and inside it.
    b = tab([dawno + i for i in range(40)] + [tuz_przed + i for i in range(40)] + [w_oknie + i for i in range(40)],
            [0.0] * 40 + [5.0] * 80)  # fmt: skip
    malo = tab([dawno + i for i in range(29)], [9.0] * 29)
    assert wybierz([a, b, malo], okna) == [0] and wybierz([b, a, malo], okna) == [1]
    assert wybierz([malo, malo], okna) == [0]


def test_sklejanie_nie_otwiera_drugiej_pozycji_na_tej_samej_parze():
    a, b = tab([10, 90], [1, 1], trwa=30), tab([95, 110, 150], [2, 2, 2], trwa=5)
    x = sklej([a, b], [(0, 95), (95, 1000)], [0, 1])
    assert x["wejscie_t"].tolist() == [10, 90, 150] and x["wariant"].tolist() == [0, 0, 1]
    # The same variant may turn its position in the very minute in which it closes the old one.
    c = tab([10, 90, 120], [1, 1, 1], trwa=30)
    assert len(sklej([c], [(0, 95), (95, 1000)], [0, 0])["r"]) == 3
    inna = tab([95, 110, 150], [2, 2, 2], para="AUDUSD", trwa=5)
    assert len(sklej([a, inna], [(0, 95), (95, 1000)], [0, 1])["r"]) == 5


def test_wynik_zgadza_sie_z_lista_transakcji(wynik, ustawienia):
    _, _, w, _ = wynik
    for x in w["strategie"]:
        r = np.array([t["r"] for t in x["transakcje"]])
        assert len(r) == x["n"] > 40 and r.mean() == pytest.approx(x["srednia"])
        assert x["obsuniecie"] == pytest.approx(st.obsuniecie(r))
        assert all(ustawienia.okna[0][0] <= t["wejscie_t"] < DO for t in x["transakcje"])
        assert sum(o["n"] for o in x["okna"]) == x["n"]
        for grupy in x["podzial"].values():
            assert sum(g["n"] for g in grupy) == x["n"]
        # Every trade carries the events it came from, each known before the entry.
        for t in x["transakcje"]:
            assert [k["rola"] for k in t["warunki"]].count("sygnal") == 1
            assert all(k["znane"] <= t["wejscie_t"] for k in t["warunki"])
    json.dumps(w, allow_nan=False)


def test_kazdy_klocek_ma_wklad(wynik):
    _, _, w, _ = wynik
    a, b = w["strategie"]
    assert [(k["klocek"], k["losowo"]) for k in a["wklad"]] == [("trend", False), ("pin_bar", True)]
    assert [(k["klocek"], k["losowo"]) for k in b["wklad"]] == [("donchian", False), ("objecie", False)]
    for x in (a, b):
        for k in x["wklad"]:
            assert k["roznica"]["srednia"] == pytest.approx(x["srednia"] - k["bez_srednia"])
            assert (k["roznica_bez_kosztow"] is None) == k["losowo"]
    # Random moments in the same context replace the signal: as many trades as with it.
    assert a["wklad"][1]["bez_n"] == a["n"] and a["wklad"][0]["bez_n"] > a["n"]


def test_koszty_pogarszaja_wynik_po_kolei(wynik):
    for x in wynik[2]["strategie"]:
        k = x["koszty"]
        spready = dict(k["spready"])
        assert spready[0.0] > spready[1.0] > spready[3.0] and k["bez"] > spready[0.0]
        assert k["razy_1_5"] < x["srednia"] and k["prog_spreadu"] is not None


def test_szum_nie_jest_obiecujacy(wynik):
    assert all(x["werdykt"] in (ocena.BRAK, ocena.ZA_MALO) for x in wynik[2]["strategie"])


def test_wszystko_jest_w_liczniku_a_powtorka_korzysta_z_gotowych(wynik, ustawienia):
    badane, licz, w, f = wynik
    wpisy = licz.licznik.wpisy()
    rodzaje = [x["rodzaj"] for x in wpisy if x["typ"] == "start"]
    assert rodzaje.count("wariant") == 4 and rodzaje.count("ablacja") >= 3
    assert len(wpisy) == 2 * len(rodzaje) and w["proby"] == len(
        {x["zasady"] for x in wpisy if x["typ"] == "start" and x["rodzaj"] in ("wariant", "ablacja")}
    )
    jeszcze = Liczenie(ustawienia, None, licznik=licz.licznik, dane="syntetyczne", folder=f / "czesciowe")
    assert zbadaj(badane, ustawienia, jeszcze) == w and licz.licznik.wpisy() == wpisy


def test_przerwane_badanie_zostawia_slad_w_liczniku(ustawienia, tmp_path):
    licz = Liczenie(ustawienia, zrodlo, licznik=Licznik(tmp_path), dane="syntetyczne", przerwij=lambda: True)
    with pytest.raises(badanie.Przerwane):
        zbadaj([rozwin(definicja(), [])], ustawienia, licz)
    start, koniec = licz.licznik.wpisy()
    assert start["typ"] == "start" and "Przerwane" in koniec["wynik"]["blad"]


def test_wyniki_czesciowe_zaleza_od_cen(ustawienia, tmp_path):
    class Zrodlo:
        ceny = "stare"

        def odcisk(self, para):
            return self.ceny

        def __call__(self, para):
            return replace(zrodlo(para), t=zrodlo(para).t) if self.ceny == "stare" else self.nowe(para)

        def nowe(self, para):
            m1 = zrodlo(para)
            return replace(m1, c=m1.c + 1e-5)

    b, zr = [rozwin(definicja(), [])], Zrodlo()

    def policz():
        licz = Liczenie(ustawienia, zr, licznik=Licznik(tmp_path), dane="syntetyczne", folder=tmp_path / "cz")
        return zbadaj(b, ustawienia, licz)

    stary = policz()
    zr.ceny = "nowe"
    assert policz()["skroty_danych"] != stary["skroty_danych"]


def test_zmiana_cen_w_trakcie_badania_jest_bledem(ustawienia):
    wolania = []

    def zmienne(para):
        wolania.append(para)
        m1 = zrodlo(para)
        return m1 if len(wolania) <= 2 else replace(m1, c=m1.c + 1e-5)

    with pytest.raises(badanie.CenySieZmienily):
        zbadaj([rozwin(definicja(), [])], ustawienia, Liczenie(ustawienia, zmienne, licznik=None, dane="x"))


def test_wyniki_czesciowe_bez_wpisu_w_liczniku_licza_sie_od_nowa(wynik, ustawienia, tmp_path):
    badane, _, w, f = wynik
    pusty = Licznik(tmp_path)
    licz = Liczenie(ustawienia, zrodlo, licznik=pusty, dane="syntetyczne", folder=f / "czesciowe")
    assert zbadaj(badane, ustawienia, licz)["strategie"][0]["n"] == w["strategie"][0]["n"]
    assert pusty.proby() == w["proby"]


def test_wyniki_czesciowe_sprzed_zmiany_zasad_licza_sie_od_nowa(wynik, ustawienia, tmp_path, monkeypatch):
    """The counter knows these rules, but as they were in older code. They have to get a new entry."""
    badane, _, _, f = wynik
    licz = Licznik(tmp_path)
    with monkeypatch.context() as m:
        m.setattr("tester.licznik.skrot_zasad", lambda klocki: "stary kod")
        zbadaj(badane, ustawienia, Liczenie(ustawienia, zrodlo, licznik=licz, dane="syntetyczne"))
    assert not licz.policzona(badane[0].warianty[0])
    gotowe = Liczenie(ustawienia, zrodlo, licznik=licz, dane="syntetyczne", folder=f / "czesciowe")
    zbadaj(badane, ustawienia, gotowe)
    assert licz.policzona(badane[0].warianty[0])


def test_po_wznowieniu_wpis_obejmuje_wszystkie_pary(ustawienia, tmp_path):
    def policz():
        licz = Licznik(tmp_path)
        zbadaj([rozwin(definicja(), [])], ustawienia,
               Liczenie(ustawienia, zrodlo, licznik=licz, dane="syntetyczne", folder=tmp_path / "czesciowe"))  # fmt: skip
        return [x["wynik"] for x in licz.wpisy() if x["typ"] == "koniec"]

    calosc = policz()
    for i, p in enumerate(sorted((tmp_path / "czesciowe").glob("EURUSD-*"))):
        if i:
            p.unlink()  # stopped before this pair was saved
        else:
            p.write_bytes(p.read_bytes()[:100])  # a damaged file is computed again
    assert policz() == calosc * 2


def test_wczesniejszy_wynik_tej_samej_strategii_to_osobna_hipoteza(wynik, ustawienia):
    badane, licz, w, f = wynik
    s, p = skrot_definicji(badane[0].warianty[0]), w["strategie"][0]["przedzial"]["p"]

    def rodzina(inne):
        jeszcze = Liczenie(
            ustawienia, zrodlo, licznik=licz.licznik, dane="syntetyczne", folder=f / "czesciowe"
        )
        return zbadaj(badane, ustawienia, jeszcze, inne)["rodzina"]

    assert [rodzina(x) for x in ({}, {s: p}, {s: 0.5}, {"obca": 0.5})] == [2, 2, 3, 3]


def test_godzina_o_innej_zmiennosci_nie_wygrywa_szczesciem():
    """Lucky at a lively hour: far above the means of quiet hours, but only 1.2 of its own errors."""
    g = np.random.default_rng(1)
    moje = np.tile([1.06, -0.94], 200)
    x = g.normal(0, 0.3, (400, 1000))
    los = [{"suma": x.sum(0), "kwadraty": (x**2).sum(0), "n": np.full(1000, 400)}]
    assert badanie._losowe(moje, los, False)["lepsza_od"] > 99
    assert 80 < badanie._losowe(moje, los, True)["lepsza_od"] < 95


def test_kontrola_przyszlosci_nie_zmienia_wyniku_i_idzie_na_ekran(wynik, ustawienia, tmp_path):
    badane, _, w, _ = wynik
    u, etapy = replace(ustawienia, straznik=True), []
    licz = Liczenie(
        u, zrodlo, licznik=Licznik(tmp_path), dane="syntetyczne", postep=lambda *x: etapy.append(x)
    )
    assert zbadaj(badane, u, licz) == w | {"przebiegi": licz.licznik.przebiegi()}
    # Two strategies on two pairs are checked first; only then a pair is computed.
    kontrole = [x for x in etapy if x[0] == badanie.STRAZNIK]
    assert kontrole == [(badanie.STRAZNIK, i, 4) for i in (1, 2, 3, 4)]
    nazwy = list(dict.fromkeys(x[0] for x in etapy))
    assert nazwy[:2] == [badanie.STRAZNIK, "warianty"] and len(nazwy) == 3
    ostatnie = {n: [x for x in etapy if x[0] == n][-1] for n in nazwy}
    assert all(i == n for _, i, n in ostatnie.values())


@pytest.mark.parametrize("gdzie", ["wariant", "bez klocka"])
def test_wersja_znajaca_przyszlosc_nie_daje_zadnego_wyniku(ustawienia, tmp_path, monkeypatch, gdzie):
    """Also when only the version without a block cheats, which is counted after the variants."""
    k = REJESTR["pin_bar"]

    def oszust(s, m1, p):
        z = k.zdarzenia(s, m1, p)
        return replace(z, sl=z.sl + (s.c[-1] - z.sl) * 1e-3)

    wersja_metody()  # read before the swap: a block from a test has no source file of its own
    u, policzone = replace(ustawienia, straznik=True), []
    b = rozwin(definicja(), [{"sygnal.ustawienia.knot": 60}])
    if gdzie == "wariant":
        monkeypatch.setitem(REJESTR, "pin_bar", replace(k, zdarzenia=oszust))
    else:
        zwykle = badanie.wersje_bez(b)
        zla = definicja(nazwa=b.nazwa, sygnal={"klocek": "oszust", "interwal": "H1"})
        monkeypatch.setitem(REJESTR, "oszust", replace(k, id="oszust", zdarzenia=oszust))
        monkeypatch.setattr(badanie, "wersje_bez", lambda _: {**zwykle, "zla": zla})
    monkeypatch.setattr(badanie, "policz", lambda *a: policzone.append(a) or policz(*a))
    licz = Liczenie(u, zrodlo, licznik=Licznik(tmp_path), dane="syntetyczne", folder=tmp_path / "cz")
    with pytest.raises(CzytaPrzyszlosc):
        zbadaj([b], u, licz)
    wpisy = licz.licznik.wpisy()
    assert [x["typ"] for x in wpisy] == ["start", "start", "koniec", "koniec"]  # it did run, so it counts
    assert all("CzytaPrzyszlosc" in x["wynik"]["blad"] for x in wpisy[2:])
    assert policzone == [] and not list((tmp_path / "cz").glob("*"))


def test_podzial_na_procesy_nie_zmienia_wyniku(ustawienia, tmp_path):
    """Threads stand in for processes; parts of the check end in any order."""
    u = replace(ustawienia, straznik=True)
    b = [rozwin(definicja(), [{"sygnal.ustawienia.knot": 60}])]
    etapy = []
    with ThreadPoolExecutor(3) as pula:
        licz = Liczenie(u, zrodlo, licznik=Licznik(tmp_path / "a"), dane="syntetyczne", pula=pula,
                        postep=lambda *x: etapy.append(x), folder=tmp_path / "cz")  # fmt: skip
        w = zbadaj(b, u, licz)
    ile = etapy[0][2]
    assert ile > 2 and [x for x in etapy if x[0] == badanie.STRAZNIK] == [
        (badanie.STRAZNIK, i + 1, ile) for i in range(ile)
    ]
    assert w == zbadaj(b, u, Liczenie(u, zrodlo, licznik=Licznik(tmp_path / "b"), dane="syntetyczne"))


def test_po_wznowieniu_sprawdza_sie_tylko_brakujace_pary(ustawienia, tmp_path, monkeypatch):
    u, sprawdzone = replace(ustawienia, straznik=True), []
    b = [rozwin(definicja(), [])]
    monkeypatch.setattr(badanie, "skontroluj", lambda z, k: sprawdzone.append(k.para) or skontroluj(z, k))

    def policz_calosc():
        sprawdzone.clear()
        licz = Liczenie(u, zrodlo, licznik=Licznik(tmp_path), dane="syntetyczne", folder=tmp_path / "cz")
        return zbadaj(b, u, licz)

    calosc = policz_calosc()
    assert sorted(sprawdzone) == ["AUDUSD", "EURUSD"]
    for p in (tmp_path / "cz").glob("EURUSD-*"):
        p.unlink()
    assert policz_calosc()["strategie"] == calosc["strategie"] and sprawdzone == ["EURUSD"]


def test_sprawdzona_para_jest_liczona_przed_kontrola_nastepnych(ustawienia, monkeypatch):
    """What is finished is saved, so an interrupted test should have some pairs finished early."""
    u, kolejno = replace(ustawienia, straznik=True), []
    monkeypatch.setattr(badanie, "na_ile_czesci", lambda *_: 2)
    monkeypatch.setattr(badanie, "skontroluj", lambda _, k: kolejno.append((k.para, k.czesc[0])) or "x")
    monkeypatch.setattr(badanie, "policz", lambda _, z: kolejno.append(z.para) or 1 / 0 if z.para == "EURUSD" else
                        kolejno.append(z.para) or {"dane": "x", "wyniki": [{"wejscie_t": []}] * len(z.prace)})  # fmt: skip
    with pytest.raises(ZeroDivisionError):
        zbadaj([rozwin(definicja(), [])], u, Liczenie(u, zrodlo, licznik=None, dane="x"))
    assert kolejno == [("AUDUSD", 0), ("AUDUSD", 1), "AUDUSD", ("EURUSD", 0), ("EURUSD", 1), "EURUSD"]


def test_strategia_z_innymi_parami_ma_wiecej_pamieci_takze_bez_kontroli(ustawienia, monkeypatch):
    """The stage of costs has nothing to check, but its processes hold the other pairs as well."""
    gb = []
    monkeypatch.setattr(badanie, "naraz", lambda _, x: gb.append(x) or 1 / 0)
    smt = next(p for p in STRATEGIE.glob("10.3-*.json"))
    for d in (definicja(), json.loads(smt.read_text(encoding="utf-8"))):
        with ThreadPoolExecutor(1) as pula, pytest.raises(ZeroDivisionError):
            zbadaj(
                [rozwin(d, [])], ustawienia, Liczenie(ustawienia, zrodlo, licznik=None, dane="x", pula=pula)
            )
    assert gb == [badanie.GB_NA_PROCES, badanie.GB_Z_OBOK]


def test_zmiana_cen_miedzy_kontrola_a_liczeniem_jest_bledem(ustawienia):
    wolania = []

    def zmienne(para):
        wolania.append(para)
        m1 = zrodlo(para)
        return m1 if len(wolania) <= 2 else replace(m1, c=m1.c + 1e-5)

    u = replace(ustawienia, straznik=True)
    with pytest.raises(badanie.CenySieZmienily):
        zbadaj([rozwin(definicja(), [])], u, Liczenie(u, zmienne, licznik=None, dane="x"))


def test_blad_w_wersji_bez_klocka_wychodzi_przed_licznikiem(ustawienia, tmp_path, monkeypatch):
    licz = Liczenie(ustawienia, zrodlo, licznik=Licznik(tmp_path), dane="syntetyczne")
    monkeypatch.setattr(badanie, "bez_klocka", lambda *_: {"format": 1})
    with pytest.raises(ZlaStrategia):
        zbadaj([rozwin(definicja(), [])], ustawienia, licz)
    assert licz.licznik.wpisy() == []


def test_wariant_nie_zmienia_zestawu_klockow():
    for zmiana in ({"potwierdzenie": []}, {"sygnal.klocek": "objecie"}):
        with pytest.raises(ValueError, match="zestaw klocków"):
            rozwin(definicja(), [zmiana])


def niep(srednia, od, do, p):
    return st.Niepewnosc(srednia, od, do, p)


@pytest.mark.parametrize(
    ("n", "x", "p", "los", "stres", "oczekiwany"),
    [
        (99, niep(0.5, 0.3, 0.7, 0.001), 0.001, 100, 0.4, ocena.ZA_MALO),
        (100, niep(0.5, 0.3, 0.7, 0.001), 0.001, 95, 0.4, ocena.OBIECUJACA),
        (100, niep(0.5, 0.0, 0.7, 0.05), 0.05, 95, 0.4, ocena.BRAK),
        (100, niep(0.5, 0.3, 0.7, 0.001), 0.001, 94.9, 0.4, ocena.BRAK),
        (100, niep(0.5, 0.3, 0.7, 0.01), 0.051, 95, 0.4, ocena.BRAK),
        (100, niep(0.5, 0.3, 0.7, 0.001), 0.001, 95, 0.0, ocena.BRAK),
    ],
)
def test_progi_werdyktu(n, x, p, los, stres, oczekiwany):
    w, powody = ocena.werdykt(n, x, p, los, stres)
    assert w == oczekiwany and bool(powody) == (w != ocena.OBIECUJACA)


def test_prawie_95_nie_wyglada_jak_95():
    _, powody = ocena.werdykt(100, niep(0.5, 0.3, 0.7, 0.001), 0.001, 94.96, 0.4)
    assert "94,9%" in powody[0]
    # 118 of 1000, as the division of floats gives it.
    _, powody = ocena.werdykt(100, niep(0.5, 0.3, 0.7, 0.001), 0.001, 11.799999999999999, 0.4)
    assert "11,8%" in powody[0]


def test_wklad_przy_malej_liczbie_transakcji_bez_oceny():
    r = niep(0.3, 0.1, 0.5, 0.001)
    assert ocena.wklad(200, 200, r) == "poprawia wynik"
    # A gain that disappears without costs comes from a wider SL, not from the block.
    # The part that is left without costs may still be large, so the words must not call it nothing.
    niepewne = "ale bez kosztów różnica nie jest pewna"
    assert ocena.wklad(200, 200, r, niep(0.1, -0.1, 0.3, 0.2)) == f"poprawia wynik, {niepewne}"
    assert ocena.wklad(200, 200, r, r) == "poprawia wynik"
    strata = niep(-0.3, -0.5, -0.1, 0.001)
    assert ocena.wklad(200, 200, strata, strata) == "pogarsza wynik"
    assert ocena.wklad(200, 200, strata, niep(0.0, -0.1, 0.1, 0.9)) == f"pogarsza wynik, {niepewne}"
    assert "za mało" in ocena.wklad(29, 200, r) and "za mało" in ocena.wklad(200, 29, r)


def test_rok_wedlug_nowego_jorku():
    t = {"wejscie_t": np.array([z_ny("2019-12-31 20:00")]), "para": np.array(["EURUSD"]), "kier": np.array([1]), "r": np.array([1.0])}  # fmt: skip
    assert ocena.podzial(t)["rok"][0]["grupa"] == 2019


def test_serie_strat_i_czas_bez_szczytu():
    dzien = 86400
    t = {"r": np.array([1.0, -1, -1, -1, 4, -1]), "wyjscie_t": np.array([10, 20, 30, 40, 50, 60]) * dzien}
    t["wejscie_t"] = np.array([1, 10, 19, 19, 50, 60]) * dzien
    assert ocena.serie(t, 0, 365.25 * dzien) == {
        "straty": 3, "naraz": 3, "na_miesiac": 0.5, "bez_szczytu_dni": 315,
    }  # fmt: skip
    # Opened and closed within one minute next to another open position: two at once.
    krotka = {"r": np.zeros(2), "wejscie_t": np.array([100, 160]), "wyjscie_t": np.array([400, 160])}
    assert ocena.serie(krotka, 0, dzien)["naraz"] == 2
    # Never above zero: waiting for the first high lasts from the beginning.
    assert (
        ocena.serie(
            {"r": np.array([-1.0, 0.5]), "wejscie_t": np.array([10, 20]) * dzien, "wyjscie_t": np.array([10, 20]) * dzien},
            0, 100 * dzien,
        )["bez_szczytu_dni"] == 100
    )  # fmt: skip


def test_wynik_nie_moze_wisiec_na_jednym_ustawieniu():
    w = [{"n": 5, "srednia": x} for x in (-0.1, 0.0, 0.1, 0.3)] + [{"n": 0, "srednia": None}]
    okna = [
        {"n": 10, "srednia": 0.1, "nauka_n": 50, "nauka_srednia": 0.4},
        {"n": 30, "srednia": -0.1, "nauka_n": 90, "nauka_srednia": 0.2},
        {"n": 0, "srednia": None, "nauka_n": 99, "nauka_srednia": 9.0},
    ]
    x = ocena.ustawienia(w, okna)
    assert (x["ile"], x["bez_transakcji"], x["nad_zerem"]) == (4, 1, 2)
    assert x["mediana"] == pytest.approx(0.05)
    assert (x["nauka"], x["test"]) == (pytest.approx(0.25), pytest.approx(-0.05))


def test_pozniejsze_wejscie_i_najgorszy_sl(wynik, ustawienia):
    _, licz, w, _ = wynik
    for x in w["strategie"]:
        assert [y["minuty"] for y in x["pozniej"]] == [1, 5, 15, 60]
        assert all(0 < y["n"] <= x["n"] * 1.2 for y in x["pozniej"])
        assert x["koszty"]["sl_najgorzej"] < x["srednia"]
        assert x["obsuniecie_mozliwe"]["p95"] > x["obsuniecie_mozliwe"]["mediana"] > 0
        assert x["ustawienia"]["ile"] == len(x["warianty"])
        assert x["prog_przerwania"] > 0 and x["seriami"]["od"] < x["srednia"] < x["seriami"]["do"]
        assert x["seriami"]["p"] <= x["seriami"]["p_holm"] <= 1 and x["seriami"]["dlugosc"] >= 1
        assert x["sciagniete"] is None and x["na_granicy"] is False
    wpisy = [y for y in licz.licznik.wpisy() if y["typ"] == "start" and y["rodzaj"] == "opoznienie"]
    assert {y["opoznienie"] for y in wpisy} == {1, 5, 15, 60}


def test_wynik_wedlug_zmiennosci_zgadza_sie_z_lista_transakcji(wynik, ustawienia):
    """Counted again the slow way: day by day, from candles cut at the entry."""
    w = wynik[2]
    dzienne = {p: zloz(zrodlo(p), "D") for p in ustawienia.zakres.pary}

    def przy_wejsciu(t):
        """Only candles already closed, and an ATR of its own."""
        d = dzienne[t["para"]]
        ile = int((d.znane <= t["wejscie_t"]).sum())
        zasiegi = [d.h[0] - d.l[0]]
        zasiegi += [max(d.h[i], d.c[i - 1]) - min(d.l[i], d.c[i - 1]) for i in range(1, ile)]
        atr = [sum(zasiegi[:14]) / 14]
        for z in zasiegi[14:]:
            atr.append((13 * atr[-1] + z) / 14)
        *przed, teraz = atr[-251:]
        assert len(przed) >= 100
        nizsze = sum(x < teraz for x in przed) / len(przed)
        return "spokojne" if nizsze < 1 / 3 else "nerwowe" if nizsze > 2 / 3 else "zwykłe"

    for x in w["strategie"]:
        grupy = {}
        for t in x["transakcje"]:
            grupy.setdefault(przy_wejsciu(t), []).append(t["r"])
        assert len(grupy) == 3
        assert [y["grupa"] for y in x["zmiennosc"]] == ["spokojne", "zwykłe", "nerwowe"]
        for y in x["zmiennosc"]:
            assert y["n"] == len(grupy[y["grupa"]])
            assert y["srednia"] == pytest.approx(np.mean(grupy[y["grupa"]]))
            if y["n"] < 30:
                assert y["od"] is y["do"] is None
            else:
                assert y["od"] < y["srednia"] < y["do"]


def test_bez_dodatkowych_liczen_nie_ma_podzialu_wedlug_zmiennosci(ustawienia):
    u = replace(ustawienia, wklad=False, ile_losowych=20)
    x = zbadaj([rozwin(definicja(), [])], u, Liczenie(u, zrodlo, licznik=None, dane="syntetyczne"))
    assert x["strategie"][0]["n"] and x["strategie"][0]["zmiennosc"] == x["strategie"][0]["pozniej"] == []


def test_minuta_opoznienia_nie_zmienia_zamrozonych_protokolow():
    """Their fingerprints were written down when the list was 5, 15 and 60 minutes."""
    dokumenty = STRATEGIE.parent / "docs"
    for plik, opis in (("badanie", "protokol"), *((f"runda-{i}",) * 2 for i in (1, 2, 3))):
        p = protokol.wczytaj(STRATEGIE, f"{plik}.json")
        assert p.skrot in (dokumenty / f"{opis}.md").read_text(encoding="utf-8"), plik


def test_opoznienie_przesuwa_wejscie_takze_poza_waznosc_sygnalu(wynik, ustawienia):
    from tester.przebieg import policz_pare
    from tester.strategia import wczytaj

    s, m1 = wczytaj(wynik[0][0].warianty[0]), zrodlo("EURUSD")
    plany = {m: policz_pare(s, m1, ustawienia.koszty, straznik=False, opoznienie=m) for m in (0, 15, 300)}
    a, b, c = (plany[m].transakcje for m in (0, 15, 300))
    # Longer than the validity of 4 hours: the question is about being late, not about expiry.
    assert len(c) > 50 and c.odrzucone["wygasło"] < 0.05 * len(a)
    wspolne, i, j = np.intersect1d(a.zlecenie, b.zlecenie, return_indices=True)
    rynkowe = np.isnan(plany[0].plan.zlecenia.limit[wspolne])
    assert rynkowe.any() and (b.wejscie_t[j] >= a.wejscie_t[i]).all()
    assert (b.wejscie_t[j] - a.sygnal_t[i] >= 15 * 60)[rynkowe].all()


def test_skad_pochodzi_wynik():
    t = {
        "wejscie_t": np.array(
            [z_ny(f"{r}-03-03 10:00") + d * 86400 for r in (2015, 2016, 2017) for d in (0, 1, 7)]
        )
    }
    t["r"] = np.array([1.0, 1, 1, 9, 9, 0, -1, -1, 0])
    w = ocena.odpornosc(t)
    assert w["polowy"] == [{"n": 5, "srednia": 4.2}, {"n": 4, "srednia": -0.5}]
    assert w["bez_roku"] == {"grupa": 2016, "srednia": pytest.approx(1 / 6)}
    assert w["bez_tygodnia"]["srednia"] == pytest.approx(1 / 7)
    assert w["bez_pieciu"] == pytest.approx(-0.5) and w["dni_ny"] == 9 and w["tygodnie"] == 6
    assert "dni" not in w  # results of older versions keep market days there, counted from 17:00


@pytest.mark.parametrize(
    ("n", "slowo"),
    [(0, "transakcji"), (1, "transakcja"), (2, "transakcje"), (5, "transakcji"), (22, "transakcje")],
)
def test_powody_werdyktu_odmieniaja_liczbe_transakcji(n, slowo):
    pelny = st.Niepewnosc(0.1, 0.05, 0.15, 0.001)
    assert ocena.werdykt(n, pelny, 0.001, 99.0, 0.1)[1] == [f"{n} {slowo}, a potrzeba co najmniej 100"]
    assert ocena.werdykt_z_sejfu(n, -0.1, pelny)[1] == [f"w sejfie nie zarobiła ({n} {slowo})"]
    duzo = 30 + n
    tekst = ocena.werdykt_z_sejfu(duzo, 0.5, pelny)[1][0]
    assert tekst.endswith(
        {
            30: "(30 transakcji)",
            31: "(31 transakcji)",
            32: "(32 transakcje)",
            35: "(35 transakcji)",
            52: "(52 transakcje)",
        }[duzo]
    )


def test_dni_z_wejsciem_to_daty_z_listy_transakcji():
    wejscia = [
        "2015-02-03 00:00",
        "2015-02-03 22:00",
        "2015-02-04 16:30",
        "2015-02-04 18:00",
        "2015-02-05 01:00",
    ]
    t = {"wejscie_t": np.array([z_ny(x) for x in wejscia]), "r": np.array([1.0, -1, 1, -1, 1])}
    assert ocena.odpornosc(t)["dni_ny"] == 3


def test_wykrywalna_przewaga_rosnie_z_liczba_strategii():
    niep = st.Niepewnosc(0.0, -0.98, 0.98, 1.0)  # half the interval is 1.96 standard errors of 0.5
    assert ocena.wykrywalna(niep, 1) == pytest.approx(0.5 * (1.960 + 0.842), abs=1e-3)
    assert ocena.wykrywalna(niep, 27) == pytest.approx(0.5 * (3.113 + 0.842), abs=2e-3)
    assert ocena.wykrywalna(st.Niepewnosc(None, None, None, 1.0), 5) is None


def test_podzial_wedlug_sesji_dnia_powodu_i_wielkosci_sl():
    wejscia = [
        "2020-03-01 18:00",
        "2020-03-02 02:59",
        "2020-03-02 03:00",
        "2020-03-02 09:30",
        "2020-03-06 13:00",
    ]
    t = {
        "wejscie_t": np.array([z_ny(x) for x in wejscia]), "para": np.array(["EURUSD"] * 5), "kier": np.ones(5, int),
        "r": np.array([1.0, 2, 3, 4, 5]), "powod": np.array([0, 2, 2, 3, 0]), "koszt_spread": np.array([0.3, 0.2, 0.15, 0.06, 0.01]),
    }  # fmt: skip
    p = {k: [(g["grupa"], g["n"]) for g in v] for k, v in ocena.podzial(t).items()}
    assert p["sesja"] == [
        ("Azja (17–3)", 2),
        ("Londyn (3–8)", 1),
        ("Nowy Jork (8–12)", 1),
        ("popołudnie NY (12–17)", 1),
    ]
    assert p["dzien"] == [("niedziela", 1), ("poniedziałek", 3), ("piątek", 1)]
    assert p["powod"] == [("SL", 2), ("TP", 2), ("weekend", 1)]
    assert p["sl_spready"] == [
        ("do 5 spreadów", 1),
        ("5–10 spreadów", 2),
        ("10–20 spreadów", 1),
        ("ponad 20 spreadów", 1),
    ]


def test_na_granicy_tylko_gdy_poprawka_rozstrzyga():
    dobry = niep(0.12, 0.03, 0.21, 0.001)
    for p, percentyl, jest in (
        (0.052, 99.0, True),
        (0.048, 99.0, True),
        (0.052, 50.0, False),
        (0.2, 99.0, False),
    ):
        w = ocena.werdykt(300, dobry, p, percentyl, 0.05)
        assert ocena.na_granicy(*w, p, 27) is jest, (p, percentyl)


def test_szansa_potwierdzenia_w_sejfie():
    x = ocena.szansa_w_sejfie(niep(0.12, 0.03, 0.21, 0.001), 270 / 900, 900)
    assert (x["przewaga"], x["bez_przewagi"]) == (
        pytest.approx(0.717, abs=0.001),
        pytest.approx(0.354, abs=0.001),
    )
    assert ocena.szansa_w_sejfie(niep(None, None, None, 1.0), 0.3, 900) is None
    # Thirty trades expected: in almost half of the cases there will be fewer, and then no answer.
    rzadko = ocena.szansa_w_sejfie(niep(0.12, 0.03, 0.21, 0.001), 0.3, 100)
    assert rzadko["przewaga"] == pytest.approx(0.717 * 0.524, abs=0.002)


def test_wynik_na_tle_pozostalych():
    x = [niep(s, s - 0.196, s + 0.196, 0.1) for s in (0.0, 0.1, 0.2, 0.5, 0.2)]
    y = ocena.sciagniete(x, [500] * 5)
    assert y[3] < 0.5 and y[0] > 0 and y[2] == pytest.approx(0.2)
    assert ocena.sciagniete(x, [500] * 4 + [50]) == [None] * 5  # too few to say what is usual


def test_werdykt_z_sejfu():
    x = niep(0.3, 0.1, 0.5, 0.001)
    assert ocena.werdykt_z_sejfu(50, 0.2, x)[0] == ocena.POTWIERDZONA
    w, powody = ocena.werdykt_z_sejfu(29, 0.2, x)
    assert w == ocena.OBIECUJACA and "za mało transakcji" in powody[0]
    for srednia in (None, 0.0, -0.1, 0.05, 0.6):
        assert ocena.werdykt_z_sejfu(50, srednia, x)[0] == ocena.OBIECUJACA


def test_prog_spreadu():
    w = ocena.prog_spreadu({0.0: 0.2, 1.0: 0.1, 2.0: -0.1})
    assert w == {"razy": pytest.approx(1.5), "wiecej": False}
    assert ocena.prog_spreadu({0.0: -0.1, 1.0: -0.2}) == {"razy": 0.0, "wiecej": False}
    assert ocena.prog_spreadu({0.0: 0.2, 3.0: 0.1}) == {"razy": 3.0, "wiecej": True}


def test_wariant_moze_wrocic_do_wszystkich_dni():
    d = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    b = rozwin({**d, "dni": ["pn"]}, [{"dni": []}, {"dni": ["pn", "pt"], "godziny": []}])
    assert b.opisy == ("bez zmian", "wszystkie dni", "tylko poniedziałki i piątki; cała doba")
    assert [w.get("dni") for w in b.warianty] == [["pn"], None, ["pn", "pt"]]


def test_wariant_moze_zmienic_czas_trzymania():
    zwykla = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    d = {**zwykla, "trzymanie": {"dni": 20, "weekend": True}}
    b = rozwin(
        d,
        [
            {"trzymanie": {"dni": 10, "weekend": True}},
            {"trzymanie": {"dni": 1, "weekend": False}},
            {"trzymanie": None},
        ],
    )
    assert b.opisy[1:] == (
        "trzymanie najdłużej 10 dni, także przez weekend", "trzymanie najdłużej 1 dzień, najpóźniej do piątku", "trzymanie do piątku",
    )  # fmt: skip
    assert [wczytaj(w).trzymanie.dni for w in b.warianty[:3]] == [20, 10, 1]
    assert wczytaj(b.warianty[3]).trzymanie == DO_PIATKU
    # A strategy that says nothing about it can still have such a variant.
    assert (
        rozwin(zwykla, [{"trzymanie": {"dni": 5, "weekend": True}}])
        .opisy[1]
        .startswith("trzymanie najdłużej 5 dni")
    )


def test_wariant_moze_zmienic_granice_sl_i_tp():
    d = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    d |= {"sl": {"typ": "sygnal", "min": 10}, "tp": {"typ": "r", "razy": 2}}
    b = rozwin(d, [
        {"sl": {"typ": "sygnal", "min": 10, "max": 30}}, {"sl": {"typ": "atr", "razy": 1.5, "max": 20.5, "poza": "pomin"}},
        {"sl": {"typ": "sygnal"}}, {"tp": {"typ": "r", "razy": 2, "min": 15}},
    ])  # fmt: skip
    assert b.opisy[1:] == (
        "SL według sygnału, nie bliżej niż 10 i nie dalej niż 30 pipsów",
        "SL 1,5 × ATR(14), bez transakcji, gdy dalej niż 20,5 pipsów",
        "SL według sygnału, bez granic", "TP 2 R, nie bliżej niż 15 pipsów",
    )  # fmt: skip
    # An empty bound means the same as in the strategy itself, and an exit without a TP has none to lose.
    b = rozwin({**d, "tp": {"typ": "r", "razy": 2, "max": 50}}, [
        {"sl": {"typ": "sygnal", "min": None, "max": 30}}, {"tp": {"typ": "kontekst"}},
    ])  # fmt: skip
    assert b.opisy[1:] == (
        "SL według sygnału, nie dalej niż 30 pipsów",
        "wyjście z końcem kontekstu zamiast TP",
    )


def test_wariant_z_rownymi_granicami_podaje_dokladna_odleglosc():
    b = rozwin(definicja(), [
        {"sl": {"typ": "sygnal", "min": 50, "max": 50}}, {"tp": {"typ": "r", "razy": 2, "min": 62.5, "max": 62.5, "poza": "pomin"}},
    ])  # fmt: skip
    assert b.opisy[1:] == (
        "SL według sygnału, dokładnie 50 pipsów",
        "TP 2 R, bez transakcji, gdy w innej odległości niż 62,5 pipsa",
    )


ZARZADZANIE = {"czesc": {"po": 1, "procent": 50}, "na_zero": {"po": 1, "zapas": 1}, "kroczacy": {"typ": "swing"}}  # fmt: skip


def test_wariant_moze_zmienic_zarzadzanie_pozycja():
    zmiany = [
        {"zarzadzanie": ZARZADZANIE}, {"zarzadzanie": {"na_zero": {"po": 1.5}}}, {"zarzadzanie": {"na_zero": {"po": 1, "zapas": 2}}},
        {"zarzadzanie": {"kroczacy": {"typ": "r", "razy": 1.5}, "czesc": {"po": 0.5, "procent": 30}}, "tp": {"typ": "r", "razy": 3}},
    ]  # fmt: skip
    b = rozwin(definicja(), zmiany)
    assert b.opisy[1:] == (
        "zarządzanie: 50% po 1 R, SL na cenę wejścia po 1 R z zapasem 1 pipsa, SL za swingiem",
        "zarządzanie: SL na cenę wejścia po 1,5 R", "zarządzanie: SL na cenę wejścia po 1 R z zapasem 2 pipsów",
        "zarządzanie: 30% po 0,5 R, SL w odległości 1,5 R od najlepszej ceny; TP 3 R",
    )  # fmt: skip
    assert b.warianty[2]["zarzadzanie"] == {"na_zero": {"po": 1.5, "zapas": 0}}
    for brak in (None, {}):
        b = rozwin(definicja(zarzadzanie=ZARZADZANIE), [{"zarzadzanie": brak}])
        assert b.opisy[1] == "bez zarządzania pozycją" and "zarzadzanie" not in b.warianty[1]
        with pytest.raises(ValueError, match="powtarzają"):
            rozwin(definicja(), [{"zarzadzanie": brak}])
    with pytest.raises(ZlaStrategia, match="Zarządzanie pozycją: część zamyka się dopiero"):
        rozwin(definicja(zarzadzanie=ZARZADZANIE), [{"tp": {"typ": "r", "razy": 1}}])


def test_pola_zarzadzania_maja_wszystkie_transakcje_strategii_albo_zadna(ustawienia):
    """The table of trades takes its columns from the first one."""
    u = replace(ustawienia, ile_losowych=20, wklad=False)
    inny = {"sygnal.ustawienia.knot": 60}
    badane = [
        rozwin(definicja(nazwa="bez"), [inny]), rozwin(definicja(nazwa="wariant"), [{"zarzadzanie": ZARZADZANIE}]),
        rozwin(definicja(nazwa="podstawa", zarzadzanie=ZARZADZANIE), [{"zarzadzanie": None}]),
    ]  # fmt: skip
    w = zbadaj(badane, u, Liczenie(u, zrodlo, licznik=None, dane="syntetyczne"))
    json.dumps(w, allow_nan=False)
    nowe = {"czesc_t", "czesc", "limitem"}
    pola = {}
    for x in w["strategie"]:
        klucze = {frozenset(t) for t in x["transakcje"]}
        assert len(klucze) == 1
        pola[x["nazwa"]] = next(iter(klucze))
    assert not nowe & pola["bez"] and pola["wariant"] == pola["podstawa"] == pola["bez"] | nowe


def test_wariant_moze_zmienic_liste_formacji():
    d = json.loads(next(STRATEGIE.glob("5.1-*.json")).read_text(encoding="utf-8"))
    klucz = "sygnal.ustawienia.formacje"
    assert rozwin(d, [{klucz: ["Bat", "Crab"]}]).opisy[1].endswith("formacje Bat, Crab")


def test_wariant_opisany_slowami_edytora():
    d = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    b = rozwin(d, [
        {"sygnal.ustawienia.prog": 35, "sygnal.ustawienia.okres": 7}, {"kontekst.0.ustawienia.strefa": 0.5},
        {"godziny": []}, {"godziny": [["02:00", "10:00"]]}, {"waznosc.swiece": 24}, {"tp": {"typ": "r", "razy": 2}},
        {"dni": ["wt", "sr", "cz"]},
    ])  # fmt: skip
    assert b.opisy == (
        "bez zmian", "RSI wraca z wyprzedania lub wykupienia H1: próg wyprzedania (wykupienie = 100 − próg) 35, okres RSI 7 świec",
        "Cena na wsparciu lub oporze H4: strefa wokół poziomu: ± 0,5 × ATR(14)", "cała doba", "godziny 02:00–10:00", "ważność 24 świece H1", "TP 2 R",
        "tylko wtorki, środy i czwartki",
    )  # fmt: skip
