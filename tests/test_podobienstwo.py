"""How alike the compared strategies are: examples counted by hand, the extremes, and the address."""

import json
from copy import deepcopy
from itertools import combinations

import numpy as np
import pytest
from program import klient, maly_wynik, ustaw_foldery

from tester.czas import z_ny, z_utc
from tester.web import podobienstwo as pod
from tester.web import wyniki

GODZINA, DOBA, TYDZIEN = 3600, 86400, 604800
NIEDZIELA = z_utc("2021-01-10 22:00")  # the market opens and a week begins
ADRES = "/api/wyniki/podobienstwo"


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)


@pytest.fixture
def k():
    return klient(probny=True)


def _co_tydzien(wyniki_tygodni, *, dzien=0, godzina=14, para="EURUSD", kier=1, od=NIEDZIELA):
    """One trade a week, entered on Monday at noon UTC. `None`: no trade in this week."""
    return [
        (od + i * TYDZIEN + dzien * DOBA + godzina * GODZINA, para, kier, float(r))
        for i, r in enumerate(wyniki_tygodni)
        if r is not None
    ]


def _zapisz(*strategie, tygodni=40, od=NIEDZIELA, do=None):
    """A result kept by the program, with these trades. Returns what the address asks for."""
    w = maly_wynik(*((20 + i, 0.3) for i in range(len(strategie))), od=od)
    for s, transakcje in zip(w["strategie"], strategie, strict=True):
        [t] = s["transakcje"][:1]
        s["transakcje"] = [
            {**deepcopy(t), "wejscie_t": a, "wyjscie_t": a + GODZINA, "para": para, "kier": kier, "r": r}
            for a, para, kier, r in transakcje
        ]
        s["n"] = len(transakcje)
    # Friday evening: a Sunday after the change of the clock would begin one week more.
    w["okna"] = [[od, do or od + tygodni * TYDZIEN - 2 * DOBA]]
    id_ = wyniki.zapisz(w)
    return [{"wynik": id_, "nr": i} for i in range(len(strategie))]


def _policz(k, *strategie):
    o = k.post(ADRES, json={"strategie": list(strategie)})
    assert o.status_code == 200, o.text
    return o.json()


# --- measures


def test_korelacja_policzona_recznie():
    """Distances from the mean 2.5: -1.5 -0.5 0.5 1.5 and -0.5 -1.5 1.5 0.5, so 3 / sqrt(5 * 5)."""
    x = np.array([1.0, 2, 3, 4])
    assert pod.korelacja(x, np.array([2.0, 1, 4, 3])) == pytest.approx(0.6)
    assert pod.korelacja(x, x) == pytest.approx(1) and pod.korelacja(x, 7 - 2 * x) == pytest.approx(-1)
    assert pod.korelacja(x, np.full(4, 0.1 + 0.2)) is None, "stały wynik nie ma z czym iść w parze"


@pytest.mark.parametrize("n", [2, 3, 5, 12])
def test_identyczne_to_jedna_a_niezalezne_to_n(n):
    assert pod.ile_roznych(np.ones((n, n))) == pytest.approx(1)
    assert pod.ile_roznych(np.eye(n)) == pytest.approx(n)
    assert pod.ile_roznych(2 * np.eye(n) - np.ones((n, n))) == pytest.approx(n), (
        "odwrotne to nie więcej niż n"
    )


def test_dwie_grupy_po_dwie_takie_same_to_dwie():
    assert pod.ile_roznych(np.kron(np.eye(2), np.ones((2, 2)))) == pytest.approx(2)


def test_wzor_zgadza_sie_z_wahaniem_portfela():
    """Averaged with equal weight, n strategies swing like that many independent ones."""
    g = np.random.default_rng(3)
    x = g.normal(size=(200_000, 1)) * 0.7 + g.normal(size=(200_000, 4))
    x /= x.std(axis=0)
    assert pod.ile_roznych(np.corrcoef(x.T)) == pytest.approx(1 / x.mean(axis=1).var(), rel=1e-6)


# --- whole answers


def test_odpowiedz_policzona_recznie(k):
    """Weeks 1 2 3 4 against 2 1 4 3, ten times over. Every other entry goes the other way, so half are shared."""
    a = _co_tydzien([1, 2, 3, 4] * 10)
    b = [(t, para, 1 if i % 2 else -1, r) for i, (t, para, _, r) in enumerate(_co_tydzien([2, 1, 4, 3] * 10))]
    x = _policz(k, *_zapisz(a, b))
    [para] = x.pop("pary")
    assert para.pop("korelacja") == 0.6 and x.pop("roznych") == pytest.approx(4 / (2 + 2 * 0.6))
    assert x.pop("razem")["n"] == 80, "resztę sprawdza test_razem.py"
    assert x == {"strategii": 2, "policzone": [0, 1], "min_tygodni": 30}
    assert para == {
        "a": 0,
        "b": 1,
        "tygodni": 40,
        "razem": 40,
        "jak": "podobne",
        "powod": None,
        "wspolne": 0.5,
    }


def test_tydzien_bez_transakcji_liczy_sie_jako_zero(k):
    a, b = [1, -1, None, 2] * 15, [2, -1, 1, None] * 15
    [para] = _policz(k, *_zapisz(_co_tydzien(a), _co_tydzien(b), tygodni=60))["pary"]
    wzor = np.corrcoef(*(np.array([x or 0 for x in y], float) for y in (a, b)))[0, 1]
    assert para["korelacja"] == round(wzor, 2) and (para["tygodni"], para["razem"]) == (60, 30)


def test_kilka_transakcji_tygodnia_sumuje_sie(k):
    g = np.random.default_rng(1).normal(size=40)
    a = _co_tydzien(g)
    b = _co_tydzien(g - 1, dzien=1) + _co_tydzien([1] * 40, dzien=3)
    [para] = _policz(k, *_zapisz(a, b))["pary"]
    assert para["korelacja"] == 1 and para["jak"] == "prawie" and para["wspolne"] == 0


def test_identyczne_i_odwrotne(k):
    g = np.random.default_rng(2).normal(size=40)
    x = _policz(k, *_zapisz(_co_tydzien(g), _co_tydzien(-g, kier=-1), _co_tydzien(g)))
    assert [(p["a"], p["b"], p["korelacja"], p["jak"], p["wspolne"]) for p in x["pary"]] == [
        (0, 2, 1, "prawie", 1), (0, 1, -1, "odwrotne", 0), (1, 2, -1, "odwrotne", 0),
    ]  # fmt: skip
    assert x["roznych"] == pytest.approx(9 / 5), "odwrotna nie dodaje, a dwie takie same to jedna"
    te_same = _zapisz(*[_co_tydzien(g)] * 5)
    assert _policz(k, *te_same)["roznych"] == pytest.approx(1)


def test_niezalezne_to_prawie_tyle_ile_jest(k):
    g = np.random.default_rng(4).normal(size=(6, 900))
    x = _policz(k, *_zapisz(*(_co_tydzien(y) for y in g), tygodni=900))
    assert len(x["pary"]) == 15 and all(abs(p["korelacja"]) < 0.12 and p["jak"] == "rozne" for p in x["pary"])
    assert 5 < x["roznych"] <= 6


def test_najbardziej_podobne_pary_sa_na_gorze_a_bez_liczby_na_dole(k):
    g = np.random.default_rng(5).normal(size=(4, 60))
    g[1] = g[0] + g[1] / 2
    s = _zapisz(*(_co_tydzien(y) for y in g), _co_tydzien([1, -1]), tygodni=60)
    pary = _policz(k, *s)["pary"]
    liczby = [p["korelacja"] for p in pary]
    assert (pary[0]["a"], pary[0]["b"]) == (0, 1) and liczby[-4:] == [None] * 4
    assert liczby[:6] == sorted(liczby[:6], reverse=True)
    assert sorted((p["a"], p["b"]) for p in pary) == list(combinations(range(5), 2))


@pytest.mark.parametrize(
    ("ile", "jak"),
    [(0.7, "prawie"), (0.696, "prawie"), (0.694, "podobne"), (0.296, "podobne"), (0.294, "rozne"),
     (0.0, "rozne"), (-0.294, "rozne"), (-0.296, "odwrotne"), (-1.0, "odwrotne")],
)  # fmt: skip
def test_slowo_pasuje_do_liczby_na_ekranie(ile, jak):
    """The word goes by the rounded number, so that „0,70” never stands next to „podobne”."""
    assert pod.slowo(round(ile, 2)) == jak


# --- the common period


def test_liczy_sie_tylko_wspolny_okres(k):
    """In the first half they go against each other, but the second one was not tested then."""
    g = np.random.default_rng(6).normal(size=80)
    [a] = _zapisz(_co_tydzien(np.r_[-g[:40], g[40:]]), tygodni=80)
    srodek = NIEDZIELA + 40 * TYDZIEN
    [b] = _zapisz(_co_tydzien(g[40:], od=srodek), od=srodek, tygodni=60)
    [para] = _policz(k, a, b)["pary"]
    assert (para["korelacja"], para["wspolne"], para["tygodni"], para["razem"]) == (1, 1, 40, 40)


def test_tydzien_na_granicy_okresu_ma_te_same_dni(k):
    """The second test starts on a Wednesday, so the Monday trade of the first one is outside too."""
    g = np.random.default_rng(7).normal(size=41)
    sroda = NIEDZIELA + 2 * DOBA + 3 * GODZINA
    [a] = _zapisz([(NIEDZIELA + 14 * GODZINA, "EURUSD", 1, 500.0), *_co_tydzien(g, dzien=3)], tygodni=41)
    [b] = _zapisz(_co_tydzien(g, dzien=3), od=sroda, do=NIEDZIELA + 41 * TYDZIEN - 2 * DOBA)
    [para] = _policz(k, a, b)["pary"]
    assert (para["korelacja"], para["wspolne"], para["tygodni"]) == (1, 1, 41)


def test_bez_wspolnego_okresu_nie_ma_liczby(k):
    g = np.random.default_rng(8).normal(size=40)
    [a] = _zapisz(_co_tydzien(g))
    koniec = NIEDZIELA + 40 * TYDZIEN - 2 * DOBA  # the second test begins where the first one ends
    [b] = _zapisz(_co_tydzien(g, od=koniec), od=koniec)
    x = _policz(k, a, b)
    assert x["roznych"] is None and x["policzone"] == []
    assert x["pary"] == [
        {"a": 0, "b": 1, "tygodni": 0, "razem": 0, "korelacja": None, "jak": None, "powod": "okres", "wspolne": None}
    ]  # fmt: skip


@pytest.mark.parametrize(("razem", "powod"), [(0, "malo"), (29, "malo"), (30, None)])
def test_za_malo_wspolnych_tygodni_z_transakcjami(k, razem, powod):
    g = np.random.default_rng(9).normal(size=60)
    b = [y if i < razem else None for i, y in enumerate(g)]
    x = _policz(k, *_zapisz(_co_tydzien(g), _co_tydzien(b), tygodni=60))
    [para] = x["pary"]
    assert (para["razem"], para["powod"], para["tygodni"]) == (razem, powod, 60)
    for co in (para["korelacja"], para["jak"], para["wspolne"], x["roznych"]):
        assert (co is None) == (powod is not None)


def test_staly_wynik_nie_ma_liczby(k):
    g = np.random.default_rng(10).normal(size=40)
    [para] = _policz(k, *_zapisz(_co_tydzien(g), _co_tydzien([0.1] * 40)))["pary"]
    assert (para["korelacja"], para["powod"]) == (None, "stale")


def test_strategia_bez_danych_nie_psuje_odpowiedzi_o_reszcie(k):
    g = np.random.default_rng(11).normal(size=40)
    x = _policz(k, *_zapisz(_co_tydzien(g), [], _co_tydzien(g), _co_tydzien(g[:9])))
    assert x["policzone"] == [0, 2] and x["roznych"] == pytest.approx(1) and x["strategii"] == 4
    assert sum(p["powod"] == "malo" for p in x["pary"]) == 5


# --- shared entries


@pytest.mark.parametrize(
    ("para", "kier", "wejscie", "wspolne"),
    [
        ("EURUSD", 1, "2021-01-11 07:00", 1),
        ("AUDUSD", 1, "2021-01-11 07:00", 0),
        ("EURUSD", -1, "2021-01-11 07:00", 0),
        ("EURUSD", 1, "2021-01-10 17:00", 1),
        ("EURUSD", 1, "2021-01-11 16:59", 1),
        ("EURUSD", 1, "2021-01-11 17:00", 0),
    ],
)
def test_wspolne_wejscie_to_para_kierunek_i_doba_od_1700(k, para, kier, wejscie, wspolne):
    """The first strategy enters on Mondays at 7:00 in New York, also after the change of the clock."""
    g = np.random.default_rng(12).normal(size=40)

    def co_tydzien(pierwsze, para, kier):
        t = np.datetime64(pierwsze.replace(" ", "T"))
        return [(z_ny(str(t + np.timedelta64(7 * i, "D"))), para, kier, float(r)) for i, r in enumerate(g)]

    x = _policz(k, *_zapisz(co_tydzien("2021-01-11 07:00", "EURUSD", 1), co_tydzien(wejscie, para, kier)))
    assert (x["pary"][0]["wspolne"], x["pary"][0]["korelacja"]) == (wspolne, 1)


def test_wspolne_wejscia_licza_kazde_wejscie_obu_strategii(k):
    """Three entries of one day against one: all four have a counterpart. The other 39 days are not shared."""
    g = np.random.default_rng(13).normal(size=40)
    a = _co_tydzien(g) + _co_tydzien([0.5], godzina=15) + _co_tydzien([0.5], godzina=16)
    b = _co_tydzien(g[:1]) + _co_tydzien([None, *g[1:]], para="USDCHF")
    [para] = _policz(k, *_zapisz(a, b))["pary"]
    assert para["wspolne"] == pytest.approx(4 / 82)


# --- the address


JEDNA = {"wynik": "20200101-000000-abcd", "nr": 0}


@pytest.mark.parametrize(
    ("tresc", "tekst"),
    [
        ({}, "co najmniej dwie"),
        ({"strategie": None}, "co najmniej dwie"),
        ({"strategie": "ab"}, "co najmniej dwie"),
        ({"strategie": [JEDNA]}, "co najmniej dwie"),
        ({"strategie": [JEDNA, JEDNA]}, "dwa razy"),
        (
            {"strategie": [{**JEDNA, "nr": i} for i in range(61)]},
            "najwyżej dla 60 strategii naraz. Zaznaczono 61.",
        ),
        ({"strategie": [JEDNA, "x"]}, "Odśwież"),
        ({"strategie": [JEDNA, {"wynik": "20200101-000000-abcd"}]}, "Odśwież"),
        ({"strategie": [JEDNA, {**JEDNA, "nr": True}]}, "Odśwież"),
        ({"strategie": [JEDNA, {**JEDNA, "nr": 1.0}]}, "Odśwież"),
        ({"strategie": [JEDNA, {**JEDNA, "wynik": ["a"]}]}, "Odśwież"),
    ],
)
def test_zle_zapytanie_ma_powod(k, tresc, tekst):
    o = k.post(ADRES, json=tresc)
    assert (o.status_code, o.json()["pole"]) == (422, "strategie") and tekst in o.json()["blad"]


def test_nieznany_wynik_i_strategia(k):
    [dobra] = _zapisz(_co_tydzien([1] * 40))
    for zla in (JEDNA, {**dobra, "nr": 1}, {**dobra, "nr": -1}, {"wynik": "../x", "nr": 0}):
        assert k.post(ADRES, json={"strategie": [dobra, zla]}).status_code == 404, zla


def test_najwiecej_strategii_naraz(k):
    g = np.random.default_rng(14).normal(size=(60, 40))
    x = _policz(k, *_zapisz(*(_co_tydzien(y) for y in g)))
    assert len(x["pary"]) == 60 * 59 // 2 and len(x["policzone"]) == 60


def test_liczenie_powtarza_sie_i_niczego_nie_zapisuje(k, tmp_path):
    g = np.random.default_rng(15).normal(size=(3, 40))
    s = _zapisz(*(_co_tydzien(y) for y in g))

    def pliki():
        return {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    przed, stan = pliki(), k.get("/api/stan").json()
    a = _policz(k, *s)
    assert a == _policz(k, *s) and pliki() == przed and k.get("/api/stan").json() == stan
    b = _policz(k, *s[::-1])
    assert b["roznych"] == pytest.approx(a["roznych"])
    assert [p["korelacja"] for p in b["pary"]] == [p["korelacja"] for p in a["pary"]]


def test_wynik_z_pliku_liczy_sie_tak_samo(k):
    g = np.random.default_rng(16).normal(size=(2, 40))
    s = _zapisz(*(_co_tydzien(y) for y in g))
    w = {**wyniki.wczytaj(s[0]["wynik"]), "strategie": wyniki.wczytaj(s[0]["wynik"])["strategie"][::-1]}
    o = k.post("/api/wyniki/plik", content=json.dumps(w))
    assert o.status_code == 200, o.text
    z_pliku = [{"wynik": o.json()["id"], "nr": i} for i in (1, 0)]
    assert z_pliku[0]["wynik"] != s[0]["wynik"] and _policz(k, *z_pliku) == _policz(k, *s)
