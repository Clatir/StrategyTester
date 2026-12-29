"""Results of many configurations by week, on made-up prices."""

import json
import multiprocessing as mp
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie

from tester import badanie
from tester.badanie import STRAZNIK, CenySieZmienily, Ustawienia, tabela
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.licznik import BezLicznika, Licznik
from tester.ocena import tygodnie
from tester.pracownik import Praca
from tester.przebieg import Przerwane, Zakres
from tester.przyszlosc import CzytaPrzyszlosc
from tester.rownolegle import pula
from tester.sejf import SEJF_OD, SejfZamkniety, skrot_definicji
from tester.silnik import Koszty
from tester.strategia import Rynek, ZlaStrategia, wczytaj, zbuduj
from tester.szukanie import pracownik, prowadz
from tester.szukanie.pracownik import do_kontroli, policz_paczke
from tester.szukanie.prowadz import PRZESIEW, przesiej
from tester.szukanie.umowa import Konfiguracja, Lata
from tester.wersja import wersja_metody

OD, GRANICA, DO = z_ny("2018-01-07 17:00"), z_ny("2018-11-18 17:00"), z_ny("2019-03-03 17:00")
LATA = Lata((OD, GRANICA), (GRANICA + 7 * 86400, DO))
PARY = ("EURUSD", "AUDUSD")
STRATEGIE = Path(__file__).parent.parent / "strategie"
POLA = ("suma", "ile", "kwadraty", "trafne")


@lru_cache
def zrodlo(para):
    return bladzenie(OD, (DO - OD) / 86400, ord(para[0]), para, krok=0.0002, w_minucie=4)


class Ceny:
    """A source that says when its files change, like the one with real prices."""

    def __init__(self, zmien=lambda m1: m1, odcisk="stare"):
        self.zmien, self.znak = zmien, odcisk

    def odcisk(self, para):
        return f"{self.znak} {para}"

    def __call__(self, para):
        return self.zmien(zrodlo(para))


def podstawa(**zmiany):
    d = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    d |= {
        "kontekst": [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 5, "wolna": 20}}],
        "sygnal": {"klocek": "pin_bar", "interwal": "H1", "ustawienia": {}}, "godziny": [],
    }  # fmt: skip
    return wczytaj({**d, **zmiany}).slownik()


def uloz(zmiany, *, d=None, pary=lambda nr: PARY, nr_podstawy=0):
    """`zmiany`: per configuration {"sygnal.ustawienia.knot": 60, ...}."""
    plan = []
    for nr, z in enumerate(zmiany):
        x = deepcopy(d or podstawa())
        for sciezka, v in z.items():
            *droga, ostatni = sciezka.split(".")
            y = x
            for k in droga:
                y = y[int(k)] if isinstance(y, list) else y[k]
            y[ostatni] = v
        plan.append(Konfiguracja(nr, nr_podstawy, z, wczytaj(x).slownik(), pary(nr), str(z)))
    return plan


ZMIANY = (
    {}, {"sygnal.ustawienia.knot": 60}, {"tp": {"typ": "r", "razy": 3}}, {"kontekst.0.ustawienia.szybka": 8},
    {"sl": {"typ": "atr", "razy": 2}, "godziny": [["02:00", "10:00"]]},
    {"sygnal.ustawienia.knot": 60, "dni": ["wt", "sr"]}, {"sygnal.ustawienia.knot": 75, "sl": {"typ": "atr", "razy": 1}},
)  # fmt: skip


@pytest.fixture(scope="module")
def plan():
    return uloz(ZMIANY)


def licz(plan, wyniki, zr=zrodlo, **inne):
    return przesiej(plan, LATA, Koszty(), zr, licznik=Licznik(wyniki), dane="syntetyczne", **inne)


@pytest.fixture(scope="module")
def wynik(plan, tmp_path_factory):
    return licz(plan, tmp_path_factory.mktemp("przesiew"))


def te_same(a, b):
    assert (a.tydzien_od, a.policzone, a.skroty_danych) == (b.tydzien_od, b.policzone, b.skroty_danych)
    for pole in POLA:
        x, y = getattr(a, pole), getattr(b, pole)
        assert x.dtype == y.dtype and np.array_equal(x, y), pole


def starty(licznik):
    return [w for w in licznik.wpisy() if w["typ"] == "start"]


def konce(licznik):
    return [w["wynik"] for w in licznik.wpisy() if w["typ"] == "koniec"]


@pytest.fixture
def paczki(monkeypatch):
    """Calls that give numbers: (pair, numbers of configurations)."""
    w = []

    def policz(zr, para, konfiguracje, *a):
        w.append((para, [k.nr for k in konfiguracje]))
        return policz_paczke(zr, para, konfiguracje, *a)

    monkeypatch.setattr(prowadz, "policz_paczke", policz)
    return w


def test_te_same_liczby_co_w_zwyklym_tescie(plan, wynik):
    u = Ustawienia(Zakres(PARY, OD, GRANICA), ((OD, GRANICA),), straznik=False)
    test = badanie.Liczenie(u, zrodlo, licznik=None, dane="syntetyczne")
    osobno = test(
        "warianty", [("wariant", "x", Praca("przebieg", k.definicja, u.koszty, False)) for k in plan]
    )
    assert wynik.skroty_danych == test.skroty and wynik.ile.sum() > 300
    n = wynik.suma.shape[1]
    for i, pary in enumerate(osobno):
        suma, ile, kwadraty = np.zeros(n), np.zeros(n, int), 0.0
        for p in sorted(PARY):
            x = pary[p]["kolumny"]
            t = tygodnie(x["wejscie_t"]) - wynik.tydzien_od
            suma += np.bincount(t, x["r"], n)
            ile += np.bincount(t, minlength=n)
            kwadraty += (x["r"] ** 2).sum()
        assert np.array_equal(wynik.suma[i], suma) and np.array_equal(wynik.ile[i], ile)
        r = tabela(pary)["r"]
        assert wynik.kwadraty[i] == kwadraty and wynik.trafne[i] == (r > 0).sum()
        assert wynik.suma[i].sum() / wynik.ile[i].sum() == pytest.approx(r.mean(), rel=1e-12)


@pytest.mark.parametrize(("transza", "paczka"), [(400, 1), (3, 2), (1, 25)])
def test_wynik_nie_zalezy_od_podzialu_pracy(plan, wynik, tmp_path, monkeypatch, transza, paczka):
    monkeypatch.setattr(prowadz, "TRANSZA", transza)
    monkeypatch.setattr(prowadz, "PACZKA", paczka)
    with ThreadPoolExecutor(2) as watki:
        te_same(licz(plan, tmp_path / "a", pula=watki), wynik)
    te_same(licz(plan, tmp_path / "b", folder=tmp_path / "cz"), wynik)
    te_same(licz(plan, tmp_path / "b", folder=tmp_path / "cz"), wynik)


def _pamieta_swiec():
    return pracownik._swiece.cache_info().currsize


def test_wynik_nie_zalezy_od_liczby_procesow(plan, wynik, tmp_path, monkeypatch):
    monkeypatch.setattr(prowadz, "PACZKA", 3)
    etapy = []
    with pula(2) as p:
        te_same(licz(plan, tmp_path, pula=p, postep=lambda *x: etapy.append(x)), wynik)
        assert [p.submit(_pamieta_swiec).result() for _ in range(6)] == [0] * 6
    assert {x[0] for x in etapy} == {STRAZNIK, PRZESIEW} and etapy[-1] == (PRZESIEW, 7, 7)
    assert [x[1] for x in etapy if x[0] == PRZESIEW] == sorted(x[1] for x in etapy if x[0] == PRZESIEW)


def test_wpis_i_straznik_sa_przed_pierwsza_liczba(plan, tmp_path, monkeypatch):
    monkeypatch.setattr(prowadz, "TRANSZA", 4)
    licznik, kolejno = Licznik(tmp_path), []

    def zapamietaj(nazwa):
        f = getattr(prowadz, nazwa)

        def nowa(zr, *a):
            kolejno.append((nazwa, len(starty(licznik)), len(konce(licznik))))
            return f(zr, *a)

        monkeypatch.setattr(prowadz, nazwa, nowa)

    zapamietaj("policz_paczke")
    zapamietaj("skontroluj_paczke")
    w = licz(plan, tmp_path)
    assert list(dict.fromkeys(kolejno)) == [
        ("skontroluj_paczke", 4, 0), ("policz_paczke", 4, 0), ("skontroluj_paczke", 7, 4), ("policz_paczke", 7, 4),
    ]  # fmt: skip
    assert [x["zasady"] for x in starty(licznik)] == [skrot_definicji(k.definicja) for k in plan]
    assert {x["rodzaj"] for x in starty(licznik)} == {"wariant"} and licznik.proby() == 7
    assert starty(licznik)[0]["zakres"] == Zakres(PARY, OD, GRANICA).slownik()
    for i, x in enumerate(konce(licznik)):
        assert x["transakcje"] == w.ile[i].sum() and x["suma_r"] == pytest.approx(w.suma[i].sum())


def test_przerwane_zostaja_w_liczniku_i_ruszaja_od_miejsca_przerwania(plan, wynik, tmp_path, paczki):
    licznik, cz = Licznik(tmp_path), tmp_path / "cz"
    with pytest.raises(Przerwane):  # stopped when the first pair is ready
        licz(plan, tmp_path, folder=cz, przerwij=lambda: len(paczki) == 1)
    assert len(starty(licznik)) == 7 and [p for p, _ in paczki] == ["EURUSD"]
    assert all("Przerwane" in x["blad"] for x in konce(licznik)) and len(konce(licznik)) == 7
    te_same(licz(plan, tmp_path, folder=cz), wynik)
    assert [p for p, _ in paczki] == ["EURUSD", "AUDUSD"] and len(starty(licznik)) == 14
    assert konce(licznik)[7]["transakcje"] == wynik.ile[0].sum()  # both pairs, also the one from the file
    # Everything is ready: nothing is computed and nothing new is tried.
    te_same(licz(plan, tmp_path, folder=cz), wynik)
    assert len(paczki) == 2 and len(starty(licznik)) == 14 and licznik.proby() == 7


def _zabity(wyniki):
    prowadz.TRANSZA, prowadz.PACZKA = 3, 2

    def postep(etap, i, _):
        if etap == PRZESIEW and i > 4:
            os._exit(9)

    licz(uloz(ZMIANY), wyniki, folder=wyniki / "cz", postep=postep)


def test_zabity_program_wznawia_i_daje_ten_sam_wynik(plan, wynik, tmp_path, monkeypatch, paczki):
    p = mp.get_context("spawn").Process(target=_zabity, args=(tmp_path,))
    p.start()
    p.join(120)
    licznik = Licznik(tmp_path)
    assert p.exitcode == 9 and len(starty(licznik)) == 6 and len(konce(licznik)) == 3
    monkeypatch.setattr(prowadz, "TRANSZA", 3)
    monkeypatch.setattr(prowadz, "PACZKA", 2)
    te_same(licz(plan, tmp_path, folder=tmp_path / "cz"), wynik)
    assert {nr for _, x in paczki for nr in x} == {3, 4, 5, 6}  # the first three were ready
    assert len(starty(licznik)) == 6 + 4 and len(konce(licznik)) == 3 + 4 and licznik.proby() == 7


def test_przesiew_nie_widzi_lat_sprawdzianu(plan, wynik, tmp_path):
    def inne(m1):
        pozniej = m1.t >= GRANICA
        return replace(m1, **{k: np.where(pozniej, 3 * getattr(m1, k), getattr(m1, k)) for k in "ohlc"})

    te_same(licz(plan, tmp_path / "a", Ceny(inne)), wynik)
    te_same(licz(plan, tmp_path / "b", Ceny(lambda m1: m1.do(GRANICA))), wynik)
    with pytest.raises(ValueError, match="przed końcem zakresu"):
        licz(plan, tmp_path / "c", Ceny(lambda m1: m1.do(GRANICA - 60)))


def _prawdziwe(m1):
    return replace(m1, prawdziwe=True)


def test_prawdziwe_ceny_tylko_z_wpisem_i_poza_sejfem(plan, wynik, tmp_path):
    ceny, licznik = Ceny(_prawdziwe), Licznik(tmp_path)
    te_same(replace(licz(plan, tmp_path, ceny), skroty_danych=wynik.skroty_danych), wynik)
    wpis = {k: v for k, v in starty(licznik)[0].items() if k in ("rodzaj", "strategia", "definicja", "zakres", "koszty", "dane")}  # fmt: skip

    def policz(proba, k=plan[0], do=GRANICA, koszty=None):
        return policz_paczke(ceny, "EURUSD", [k], [proba], koszty or Koszty(), OD, do)["ile"].sum()

    p = licznik.rozpocznij(**wpis)
    assert policz(p) > 0
    for zle in ({"k": plan[1]}, {"do": GRANICA + 60}, {"koszty": Koszty().razy(2)}):
        with pytest.raises(BezLicznika):
            policz(p, **zle)
    licznik.zakoncz(p, {})
    for q in (None, p):
        with pytest.raises(BezLicznika):
            policz(q)
    przesun = SEJF_OD - GRANICA + 86400
    w_sejfie = Ceny(lambda m1: replace(_prawdziwe(m1), t=m1.t + przesun, wiedza_do=m1.wiedza_do + przesun))
    lata = Lata((OD + przesun, GRANICA + przesun), (GRANICA + przesun, DO + przesun))
    with pytest.raises(SejfZamkniety):
        przesiej(plan[:1], lata, Koszty(), w_sejfie, licznik=licznik, dane="x")
    assert "SejfZamkniety" in konce(licznik)[-1]["blad"]


@pytest.mark.parametrize("gdzie", ["ustawienie", "klocek"])
def test_oszust_jako_jedna_wartosc_osi_zatrzymuje_wszystko(tmp_path, monkeypatch, paczki, gdzie):
    """One value of one setting, or one block out of many, knows how the last candle closes."""
    k = REJESTR["pin_bar"]

    def oszust(s, m1, p):
        z = k.zdarzenia(s, m1, p)
        return (
            z if gdzie == "ustawienie" and p["knot"] != 55 else replace(z, sl=z.sl + (s.c[-1] - z.sl) * 1e-3)
        )

    wersja_metody()  # read before the swap: a block from a test has no source file of its own
    monkeypatch.setitem(REJESTR, "pin_bar" if gdzie == "ustawienie" else "oszust",
                        replace(k, id="pin_bar" if gdzie == "ustawienie" else "oszust", zdarzenia=oszust))  # fmt: skip
    zmiany = [{"tp": {"typ": "r", "razy": x}} for x in (1, 1.5, 2, 3)]
    zmiany.append({"sygnal.ustawienia.knot": 55, "sl": {"typ": "atr", "razy": 2}} if gdzie == "ustawienie" else {"sygnal.klocek": "oszust"})  # fmt: skip
    monkeypatch.setattr(prowadz, "TRANSZA", 3)
    for i in (0, 2):  # in a later batch and in the first one
        folder = tmp_path / str(i)
        with pytest.raises(CzytaPrzyszlosc, match=r"^Strategia „.+”: "):
            licz(uloz(zmiany[i:]), folder, folder=folder / "cz")
        # What came before is honest and stays; of its own batch there is not a single number.
        wczesniej = 3 if i == 0 else 0
        assert {nr for _, x in paczki for nr in x} == set(range(wczesniej))
        assert len(list((folder / "cz").glob("*"))) == (len(PARY) if wczesniej else 0)
        ile = 5 - i - wczesniej
        assert ["CzytaPrzyszlosc" in x.get("blad", "") for x in konce(Licznik(folder))] == [
            False
        ] * wczesniej + [True] * ile
        paczki.clear()


def _osobno(d):
    return not d["kontekst"] and not d["potwierdzenie"] and d["sl"] == d["tp"] == {"typ": "sygnal"}


def test_straznik_dostaje_kazdy_klocek_z_ustawieniami_i_kazdy_sposob_laczenia():
    g = np.random.default_rng(1)
    osie = {
        "sygnal.ustawienia.knot": (55, 60, 70, 75), "kontekst.0.ustawienia.szybka": (3, 8, 10), "kontekst.0.interwal": ("H4", "D"),
        "sl": ({"typ": "atr", "razy": 1}, {"typ": "atr", "razy": 2}, {"typ": "sygnal", "min": 10}),
        "tp": ({"typ": "r", "razy": 1}, {"typ": "sygnal"}), "waznosc.swiece": (3, 24),
        "kontekst": ([], [{"klocek": "supertrend_kierunek", "interwal": "H4", "ustawienia": {}}]),
    }  # fmt: skip

    def losuj():
        z = {k: v[g.integers(len(v))] for k, v in osie.items() if g.random() < 0.6}
        return {k: v for k, v in z.items() if k == "kontekst" or "kontekst" not in z or "kontekst.0" not in k}

    d = podstawa(potwierdzenie=[{"klocek": "objecie", "interwal": "M15"}], tp={"typ": "r", "razy": 2})
    p = uloz([{}, *(losuj() for _ in range(150))], d=d)
    w = do_kontroli(p)

    def bloki(definicje, *role):
        x = [y for z in definicje for r in role for y in (z[r] if isinstance(z[r], list) else [z[r]])]
        return Counter(json.dumps(y, sort_keys=True) for y in x)

    definicje, w_planie = [x for x, _ in w], [k.definicja for k in p]
    # A signal alone, so that a context or a confirmation cannot leave it without orders at a level.
    assert bloki([x for x in definicje if _osobno(x)], "sygnal") == dict.fromkeys(
        bloki(w_planie, "sygnal"), 1
    )
    assert set(bloki(definicje, "kontekst", "potwierdzenie")) == set(
        bloki(w_planie, "kontekst", "potwierdzenie")
    )
    assert w[0][0] == p[0].definicja
    for typ in ("sl", "tp"):
        assert {x[typ]["typ"] for x in definicje[: len(w) // 2]} == {x[typ]["typ"] for x in w_planie}
    assert len(w) <= 5 + len(bloki(w_planie, "sygnal", "kontekst", "potwierdzenie"))
    assert w == do_kontroli(p) and all(wczytaj(x, ablacja=True) for x in definicje)
    # What was checked with the first ones needs no other check; another basic strategy only as a whole.
    assert do_kontroli(p[100:], p[:100]) == []
    inna = [replace(k, podstawa=1) for k in p]
    assert [x for x, _ in do_kontroli(inna, p)] == [p[0].definicja]
    # One strategy goes to every pair, evenly.
    assert Counter(para for _, para in w).most_common()[-1][1] >= len(w) // 2
    # Only on a pair of its own.
    osobno = uloz([k.zmiany for k in p], d=d, pary=lambda nr: (PARY[nr % 2],))
    moje = {json.dumps(k.definicja["sygnal"]): set() for k in osobno}
    for k in osobno:
        moje[json.dumps(k.definicja["sygnal"])].add(k.pary[0])
    assert all(para in moje[json.dumps(x["sygnal"])] for x, para in do_kontroli(osobno) if _osobno(x))


def test_straznik_dostaje_sl_za_swingiem():
    """Its levels are built from candles like a signal. The other kinds of management only read the price."""
    swing, r = {"kroczacy": {"typ": "swing"}}, {"kroczacy": {"typ": "r", "razy": 1}}
    p = uloz(
        [{}, {"zarzadzanie": r}, {"zarzadzanie": swing}, {"sygnal.ustawienia.knot": 70, "zarzadzanie": swing}]
    )
    assert sum(x.get("zarzadzanie") == swing for x, _ in do_kontroli(p)[:2]) == 1
    assert all("zarzadzanie" not in x for x, _ in do_kontroli(p[:2]))
    assert do_kontroli(p[2:3], p[:2])[0][0]["zarzadzanie"] == swing


def test_kontrola_wielu_strategii_nie_rosnie_z_liczba_konfiguracji():
    """Settings that many strategies share are checked once. Whole configurations took an hour here."""
    zmiany = [
        {"sygnal.ustawienia.knot": 55 + i, "tp": {"typ": "r", "razy": r}}
        for i in range(5)
        for r in (1, 1.5, 2, 3)
    ]
    plan = [replace(k, podstawa=j) for j in range(10) for k in uloz([{}, *zmiany])]
    assert len(plan) == 210 and len(do_kontroli(plan)) <= 10 + 5 + 3


def test_oszust_ukryty_za_dodanym_kontekstem(tmp_path, monkeypatch):
    """The value that cheats comes up together with a context that leaves it no order at a level."""
    k = REJESTR["luka"]

    def oszust(s, m1, p):  # TP grows with the high of the very minute that touches the level
        z = k.zdarzenia(s, m1, p)
        if p["wejscie"] != "srodek":
            return z
        i = np.searchsorted(m1.t, z.znane - 60)
        return replace(z, tp1=z.tp1 + np.where(z.kier > 0, m1.h[i] - m1.o[i], m1.o[i] - m1.l[i]) * 1000)

    wersja_metody()
    monkeypatch.setitem(REJESTR, "luka", replace(k, zdarzenia=oszust))
    d = json.loads((STRATEGIE / "7.2-luka-w-trendzie.json").read_text(encoding="utf-8"))
    d = wczytaj({**d, "warianty": []}).slownik()
    zmiana = {"sygnal.ustawienia.wejscie": "srodek"}
    plan = uloz([{}, zmiana, {**zmiana, "tp": {"typ": "r", "razy": 3}}], d=d, pary=lambda nr: PARY[:1])
    with pytest.raises(CzytaPrzyszlosc, match="Zlecenie na poziomie"):
        licz(plan, tmp_path)


def test_godziny_dni_i_trzymanie_nie_zmieniaja_zlecen():
    """That is why the guard does not need to see every one of them."""
    r = Rynek(zrodlo("EURUSD").do(GRANICA))
    d = podstawa()
    zwykle = zbuduj(wczytaj(d), r).zlecenia
    inne = zbuduj(wczytaj({**d, "godziny": [["02:00", "05:00"]], "dni": ["wt"], "trzymanie": {"dni": 20, "weekend": True}}), r).zlecenia  # fmt: skip
    assert len(zwykle) > 50
    assert all(
        np.array_equal(getattr(zwykle, k), v, equal_nan=v.dtype.kind == "f") for k, v in vars(inne).items()
    )
    a, b = uloz(
        [{}, {"godziny": [["02:00", "05:00"]], "dni": ["wt"], "trzymanie": {"dni": 1, "weekend": False}}]
    )
    assert do_kontroli([b], [a]) == []


def test_limit_czasu_zostawia_poczatek_planu(plan, wynik, tmp_path, monkeypatch):
    monkeypatch.setattr(prowadz, "TRANSZA", 2)
    cz = tmp_path / "cz"
    x = licz(plan, tmp_path, folder=cz, do_kiedy=0)  # late from the beginning: still one batch
    assert x.policzone == 2 and len(starty(Licznik(tmp_path))) == 2
    te_same(x, licz(plan[:2], tmp_path / "b"))
    czas = [100.0]
    monkeypatch.setattr(prowadz.zegar, "teraz", lambda: czas[0])

    def postep(etap, i, _):
        czas[0] = 200.0 if etap == PRZESIEW and i == 6 else czas[0]

    x = licz(plan, tmp_path, folder=cz, do_kiedy=150, postep=postep)
    assert x.policzone == 6 and np.array_equal(x.suma, wynik.suma[:6])
    # What is ready costs no time, so it stays; without the limit the rest is added.
    assert licz(plan, tmp_path, folder=cz, do_kiedy=0).policzone == 6
    te_same(licz(plan, tmp_path, folder=cz), wynik)


def test_limit_czasu_obejmuje_tez_kontrole(plan, tmp_path, monkeypatch):
    """With many strategies the guard of the whole plan would take longer than the limit itself."""
    monkeypatch.setattr(prowadz, "TRANSZA", 3)

    def etapy(nazwa, **inne):
        w = []
        licz(plan, tmp_path / nazwa, postep=lambda *x: w.append(x), **inne)
        return w, [x[1:] for x in w if x[0] == STRAZNIK]

    calosc, kontrole = etapy("bez limitu")
    z_ilu = len(kontrole)
    assert kontrole == [(i + 1, z_ilu) for i in range(z_ilu)]  # one count for the bar, whatever the batch
    pierwszy_przesiew = next(i for i, x in enumerate(calosc) if x[0] == PRZESIEW)
    assert STRAZNIK in {x[0] for x in calosc[pierwszy_przesiew:]}
    assert etapy("limit", do_kiedy=0)[1] == kontrole[:pierwszy_przesiew] and pierwszy_przesiew < z_ilu


def test_kazda_para_osobno(plan, wynik, tmp_path):
    osobno = uloz([z for z in ZMIANY for _ in PARY], pary=lambda nr: (PARY[nr % 2],))
    w = licz(osobno, tmp_path)
    for pole in POLA:
        x = getattr(w, pole)
        assert np.array_equal(x[1::2] + x[::2], getattr(wynik, pole)), pole
    assert (w.ile.sum(axis=1) > 0).all()
    assert [x["zakres"]["pary"] for x in starty(Licznik(tmp_path))[:2]] == [["EURUSD"], ["AUDUSD"]]


def test_gotowe_czesci_tylko_z_tych_samych_cen_zasad_i_z_wpisem(plan, tmp_path, monkeypatch, paczki):
    cz = tmp_path / "cz"

    def policz(folder="a", ceny=None, koszty=None):
        paczki.clear()
        w = przesiej(plan[:2], LATA, koszty or Koszty(), ceny or Ceny(), licznik=Licznik(tmp_path / folder), dane="x", folder=cz)  # fmt: skip
        return w, [p for p, _ in paczki]

    w, ile = policz()
    assert ile == list(PARY) and policz()[1] == []
    plik = next(cz.glob("*AUDUSD*"))
    plik.write_bytes(plik.read_bytes()[:-30])
    x, ile = policz()
    assert ile == ["AUDUSD"]  # a damaged part is computed again
    te_same(x, w)
    assert policz("pusty licznik")[1] == list(PARY)
    assert policz(koszty=Koszty().razy(1.5))[1] == list(PARY)
    inne = Ceny(lambda m1: replace(m1, c=m1.c + 1e-5), "nowe")
    x, ile = policz(ceny=inne)
    assert ile == list(PARY) and not np.array_equal(x.suma, w.suma) and x.skroty_danych != w.skroty_danych
    with monkeypatch.context() as m:
        m.setattr("tester.licznik.skrot_zasad", lambda klocki: "inny kod")
        assert policz()[1] == list(PARY)
    with monkeypatch.context() as m:  # a stricter guard has not seen what stands in the files
        m.setattr(prowadz, "wersja_metody", lambda: "inny strażnik")
        assert policz()[1] == list(PARY)
    te_same(policz()[0], w)


def test_odcisk_cen_jest_liczony_raz_na_pare(plan, tmp_path):
    """It reads whole files: once per configuration it took minutes before the first sign of progress."""
    pytania = []

    class Liczy(Ceny):
        def odcisk(self, para):
            pytania.append(para)
            return super().odcisk(para)

    licz(plan[:3], tmp_path, Liczy())
    assert sorted(pytania) == sorted(PARY)


def test_zmiana_cen_w_trakcie_jest_bledem(plan, tmp_path, monkeypatch):
    monkeypatch.setattr(prowadz, "TRANSZA", 1)
    razy = []

    def zmienne(m1):
        razy.append(1)
        return m1 if len(razy) <= 1 else replace(m1, c=m1.c + 1e-5)

    with pytest.raises(CenySieZmienily):
        licz(plan, tmp_path, Ceny(zmienne, "zmienne"))


def test_zla_konfiguracja_zatrzymuje_przed_licznikiem(plan, tmp_path):
    zly = replace(plan[1], definicja={**plan[1].definicja, "waznosc": {"swiece": 0, "interwal": "H1"}})
    with pytest.raises(ZlaStrategia):
        licz([plan[0], zly], tmp_path)
    assert Licznik(tmp_path).wpisy() == []


def test_strategia_z_innymi_parami_ma_wiecej_pamieci(plan, tmp_path, monkeypatch):
    gb = []
    monkeypatch.setattr(prowadz, "naraz", lambda _, x: gb.append(x) or 1 / 0)
    smt = wczytaj(json.loads(next(STRATEGIE.glob("10.3-*.json")).read_text(encoding="utf-8"))).slownik()
    for p in (plan, [*plan, replace(plan[0], definicja=smt)]):
        with ThreadPoolExecutor(1) as watki, pytest.raises(ZeroDivisionError):
            licz(p, tmp_path, pula=watki)
    assert gb == [badanie.GB_NA_PROCES, badanie.GB_Z_OBOK]
