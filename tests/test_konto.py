"""The account simulator: examples counted by hand, the known odds of a coin game, and the address."""

import ast
import json
import threading
from itertools import product
from pathlib import Path

import numpy as np
import pytest
from program import klient, maly_wynik, ustaw_foldery, zasady

from tester import ocena, sciezki
from tester import statystyka as st
from tester.czas import z_utc
from tester.licznik import Licznik
from tester.web import konto, wyniki
from tester.wersja import wersja_metody

DOBA, GODZINA = 86400, 3600
NIEDZIELA = z_utc("2021-01-10 22:00")  # the market opens
ZLECENIE = {
    "ryzyko": 1, "cel": 10, "dzienny": 5, "calkowity": 10, "podaza": False, "dni_handlu": 0, "termin": None, "doba": "polska",
}  # fmt: skip


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)


@pytest.fixture
def k():
    return klient(probny=True)


def _tygodnie(wzor, ile=30):
    """The same week `ile` times. `wzor`: results of Monday, Tuesday..., closed one hour after another."""
    wej = [
        NIEDZIELA + (7 * w + d) * DOBA + (12 + i) * GODZINA
        for w in range(ile) for d, dzien in enumerate(wzor) for i in range(len(dzien))
    ]  # fmt: skip
    r = [x for _ in range(ile) for dzien in wzor for x in dzien]
    wej = np.array(wej, np.int64)
    return wej, wej + 1800, np.array(r, float), NIEDZIELA, NIEDZIELA + (7 * ile - 2) * DOBA


def _szanse(wzor, *ryzyka, **zmiany):
    z = konto.zasady({**ZLECENIE, "dzienny": None, **zmiany})
    dni = konto.tabela_dni(*_tygodnie(wzor), z.doba)
    x = konto.wylosuj(len(dni.zmiana), konto.ile_tygodni(z.termin), 4, 1, 50)
    return konto.szanse(dni, x, z, ryzyka or (z.ryzyko,))


# --- one attempt, counted by hand: every week is the same, so the order of weeks changes nothing

ZYSK, STRATA, WAHANIE, SRODA = [[1]] * 5, [[-1]] * 5, [[-1, -1, 3]] * 5, [[3], [3], [-4]]


@pytest.mark.parametrize(
    ("wzor", "zmiany", "co", "dzien"),
    [
        (ZYSK, {"cel": 8}, "cel", 10),
        (ZYSK, {"cel": 8, "dni_handlu": 10}, "cel", 12),
        (ZYSK, {"cel": 8, "termin": 9}, "nic", None),
        (ZYSK, {"cel": 8, "termin": 10}, "cel", 10),
        (ZYSK, {"cel": 8, "dni_handlu": 10, "termin": 11}, "nic", None),
        (STRATA, {"calkowity": 5}, "calkowity", None),
        (STRATA, {"calkowity": 5, "termin": 4}, "nic", None),
        (STRATA, {"calkowity": 5, "dzienny": 1}, "dzienny", None),
        (STRATA, {"calkowity": 1, "dzienny": 1}, "dzienny", None),
        (WAHANIE, {"cel": 5, "dzienny": 2}, "dzienny", None),
        (WAHANIE, {"cel": 5, "dzienny": 2.5}, "cel", 5),
        (WAHANIE, {"cel": 5, "calkowity": 2}, "calkowity", None),
        (SRODA, {"cel": 20, "calkowity": 4}, "cel", 51),
        (SRODA, {"cel": 20, "calkowity": 4, "podaza": True}, "calkowity", None),
        (SRODA, {"cel": 20, "calkowity": 4, "podaza": True, "ryzyko": 0.5}, "cel", 121),
        ([[3, -8]], {"cel": 3, "dzienny": 5}, "dzienny", None),
        ([[3, -8]], {"cel": 3, "dzienny": 9}, "cel", 1),
        # The peak inside a day does not move the limit yet: it follows the balance at the end of a day.
        ([[3, -3], [-2]], {"cel": 5, "calkowity": 5, "podaza": True, "termin": 7}, "nic", None),
        # After the target only the days are missing, and what the strategy would lose then does not count.
        ([[8], [-20]], {"cel": 8, "dni_handlu": 2}, "cel", 2),
        ([[], [], [], [], [20]], {"termin": 4}, "nic", None),
        # Many small sums have to touch the target exactly.
        ([[0.1] * 5] * 4, {"cel": 8}, "cel", 7 * 3 + 4),
        ([[-0.1] * 5] * 4, {"calkowity": 8, "termin": 7 * 3 + 4}, "calkowity", None),
    ],
)  # fmt: skip
def test_podejscie_policzone_recznie(wzor, zmiany, co, dzien):
    [w] = _szanse(wzor, **zmiany)
    dni = w.pop("dni")
    assert w == {"cel": 0, "dzienny": 0, "calkowity": 0, "nic": 0} | {co: 1}
    assert dni == (dzien and [dzien] * 3)


def test_ryzyka_licza_sie_osobno():
    a, b = _szanse(SRODA, 1, 0.5, cel=20, calkowity=4, podaza=True)
    assert (a["calkowity"], a["dni"]) == (1, None) and (b["cel"], b["dni"]) == (1, [121] * 3)


def _dzien_po_dniu(dni, tygodnie, z, ryzyko):
    """The same rules, written the way a person would check them."""
    saldo = szczyt = handlu = 0.0
    jest_cel = False
    for i, d in enumerate(product(tygodnie, range(7))):
        if z.termin is not None and i > z.termin:
            break
        handlu += dni.wejscia[d]
        if not jest_cel:
            if z.dzienny and dni.dol[d] <= -z.dzienny / ryzyko:
                return "dzienny", None
            if (szczyt if z.podaza else 0) - saldo - dni.dol[d] >= z.calkowity / ryzyko:
                return "calkowity", None
            jest_cel = saldo + dni.gora[d] >= z.cel / ryzyko
            saldo += dni.zmiana[d]
            szczyt = max(szczyt, saldo)
        if jest_cel and handlu >= z.dni_handlu:
            return "cel", max(i, 1)
    return "nic", None


@pytest.mark.parametrize("podaza", [False, True])
@pytest.mark.parametrize("zmiany", [{}, {"dzienny": None, "dni_handlu": 15}, {"termin": 45, "calkowity": 6}])
def test_wynik_jak_przy_liczeniu_dzien_po_dniu(podaza, zmiany):
    g = np.random.default_rng(8)
    wej = np.sort(NIEDZIELA + g.integers(0, 40, 300) * 7 * DOBA + g.integers(0, 4 * DOBA, 300))
    wyj, r = wej + g.integers(60, DOBA, 300), g.choice([2.013, 0.61, -1.027], 300, p=[0.25, 0.15, 0.6])
    z = konto.zasady({**ZLECENIE, "podaza": podaza, **zmiany})
    dni = konto.tabela_dni(wej, wyj, r, NIEDZIELA, NIEDZIELA + 278 * DOBA, z.doba)
    x = konto.wylosuj(40, konto.ile_tygodni(z.termin), 4, 1, 300)
    konce = set()
    for ryzyko, w in zip((0.5, 1, 2), konto.szanse(dni, x, z, (0.5, 1, 2)), strict=True):
        wprost = [_dzien_po_dniu(dni, t, z, ryzyko) for t in x]
        konce |= {a for a, _ in wprost}
        assert {k: w[k] for k in konto.KONCE} == pytest.approx(
            {k: sum(a == k for a, _ in wprost) / 300 for k in konto.KONCE}
        )
        assert w["dni"] == [round(q) for q in np.quantile([b for _, b in wprost if b], [0.25, 0.5, 0.75])]
    assert konce >= {"cel", "calkowity"} | ({"dzienny"} if z.dzienny else set()) | (
        {"nic"} if z.termin else set()
    )


def test_dzien_bez_zmiany_salda_tez_rozstrzyga():
    h = z_utc("2021-01-11 10:00")
    d = konto.tabela_dni(
        np.array([h, h]), h + DOBA + np.array([0, 60]), np.array([3.0, -3.0]), NIEDZIELA, NIEDZIELA + 5 * DOBA, "polska"
    )  # fmt: skip
    [w] = konto.szanse(d, np.zeros((1, 1), int), konto.zasady({**ZLECENIE, "cel": 3}), (1,))
    assert (w["cel"], w["dni"]) == (1, [2] * 3)


def test_niedzielny_wieczor_nalezy_do_pierwszego_dnia():
    t = np.array([NIEDZIELA + 600])
    d = konto.tabela_dni(t, t + 60, np.array([3.0]), NIEDZIELA, NIEDZIELA + 5 * DOBA, "polska")
    [w] = konto.szanse(d, np.zeros((1, 1), int), konto.zasady({**ZLECENIE, "cel": 3}), (1,))
    assert np.argwhere(d.zmiana).tolist() == [[0, 0]] and w["dni"] == [1] * 3


def test_znikome_ryzyko_niczego_nie_osiaga():
    [w] = _szanse(ZYSK, ryzyko=1e-300)
    assert w["nic"] == 1


# --- the table of days


def test_transakcja_przez_noc_liczy_sie_w_dniu_zamkniecia():
    wej, wyj = np.array([z_utc("2021-01-11 15:00")]), np.array([z_utc("2021-01-13 15:00")])
    d = konto.tabela_dni(wej, wyj, np.array([-1.0]), NIEDZIELA, NIEDZIELA + 5 * DOBA, "polska")
    assert d.zmiana.tolist() == d.dol.tolist() == [[0, 0, 0, -1, 0, 0, 0]]
    assert d.wejscia.tolist() == [[0, 1, 0, 0, 0, 0, 0]] and not d.gora.any()


def test_saldo_w_ciagu_dnia_idzie_po_zamknieciach():
    h = z_utc("2021-01-12 08:00") + np.arange(9) * GODZINA
    # The first one entered closes last, and two close in the same minute: the loss goes first.
    wej, wyj, r = h[[0, 1, 2, 3]], h[[7, 4, 5, 5]], np.array([3.0, -2.0, 4.0, -1.5])
    poniedzialek = np.array([z_utc("2021-01-11 12:00")])
    d = konto.tabela_dni(
        np.r_[wej, poniedzialek], np.r_[wyj, poniedzialek + 60], np.r_[r, 10.0], NIEDZIELA, NIEDZIELA + 5 * DOBA, "polska"
    )  # fmt: skip
    assert (d.zmiana[0, 1:3].tolist(), d.dol[0, 1:3].tolist()) == ([10, 3.5], [0, -3.5])
    assert d.gora[0, 1:3].tolist() == [10, 3.5]


def test_puste_tygodnie_zostaja_w_tabeli():
    t = z_utc("2021-01-20 12:00")
    d = konto.tabela_dni(
        np.array([t]), np.array([t + 60]), np.array([1.0]), NIEDZIELA, NIEDZIELA + 28 * DOBA, "nowy_jork"
    )
    assert d.zmiana.shape == (4, 7) and np.argwhere(d.zmiana).tolist() == [[1, 3]]
    # A trade may close after the end of the test.
    d = konto.tabela_dni(
        np.array([t]), np.array([t + 14 * DOBA]), np.array([1.0]), NIEDZIELA, NIEDZIELA + 12 * DOBA, "polska"
    )
    assert np.argwhere(d.zmiana).tolist() == [[3, 3]] and np.argwhere(d.wejscia).tolist() == [[1, 3]]
    pusta = konto.tabela_dni(*np.empty((3, 0)), NIEDZIELA, NIEDZIELA + 5 * DOBA, "polska")
    assert pusta.zmiana.shape == (1, 7) and not any(x.any() for x in pusta)


@pytest.mark.parametrize(
    ("chwila", "nowy_jork", "polska"),
    [
        ("2021-01-11 22:30", 2, 1),
        ("2021-03-15 22:30", 2, 1),  # America has already changed the clock and Europe has not
        ("2021-03-15 21:30", 2, 1),
        ("2021-07-12 22:30", 2, 2),
        ("2021-07-12 21:30", 2, 1),
        ("2021-01-10 22:30", 1, 0),
    ],
)
def test_doba_zmienia_sie_o_swojej_godzinie(chwila, nowy_jork, polska):
    t = np.array([z_utc(chwila)])
    for doba, dzien in (("nowy_jork", nowy_jork), ("polska", polska)):
        d = konto.tabela_dni(t - 60, t, np.array([1.0]), int(t[0]) - DOBA * 3, int(t[0]) + DOBA, doba)
        assert np.argwhere(d.zmiana)[0, 1] == dzien, doba


# --- another mean


@pytest.mark.parametrize(("m", "zysk"), [(0, 1.5), (0.1, 1.75), (0.2, 2)])
def test_inna_srednia_zmienia_tylko_zyski(m, zysk):
    r = konto.na_srednia(np.array([2.0, -1, -1, -1, 2]), m)
    assert r.tolist() == pytest.approx([zysk, -1, -1, -1, zysk]) and r.mean() == pytest.approx(m)


def test_inna_srednia_bez_zyskow_przesuwa_wszystko():
    assert konto.na_srednia(np.array([-1.0, -2, 0]), 0.5).tolist() == pytest.approx([0.5, -0.5, 1.5])


# --- drawing weeks


def test_tygodnie_ida_seriami():
    x = konto.wylosuj(50, 200, 5, 3, 2000)
    assert x.shape == (2000, 200) and (x.min(), x.max()) == (0, 49)
    dalej = (x[:, 1:] == (x[:, :-1] + 1) % 50).mean()
    assert dalej == pytest.approx(4 / 5 + 1 / 5 / 50, abs=0.005)
    assert np.bincount(x.ravel()) / x.size == pytest.approx(np.full(50, 1 / 50), abs=0.002)
    assert (x == konto.wylosuj(50, 200, 5, 3, 2000)).all() and (x != konto.wylosuj(50, 200, 5, 4, 2000)).any()


def _moneta(p, tygodni=2000):
    r = np.where(np.arange(5 * tygodni) < round(p * 5 * tygodni), 1.0, -1.0)
    np.random.default_rng(1).shuffle(r)
    wej = NIEDZIELA + (np.arange(tygodni)[:, None] * 7 + np.arange(5)).ravel() * DOBA + 12 * GODZINA
    return wej, wej + 60, r, NIEDZIELA, NIEDZIELA + (7 * tygodni - 2) * DOBA


@pytest.mark.parametrize(("p", "cel", "limit"), [(0.5, 10, 10), (0.5, 8, 10), (0.5, 10, 6), (0.55, 10, 10)])
def test_moneta_daje_szanse_ze_wzoru_na_ruine_gracza(p, cel, limit):
    q = (1 - p) / p
    wzor = limit / (cel + limit) if p == 0.5 else (1 - q**limit) / (1 - q ** (cel + limit))
    z = konto.zasady({**ZLECENIE, "dzienny": None, "cel": cel, "calkowity": limit})
    dni = konto.tabela_dni(*_moneta(p), z.doba)
    [w] = konto.szanse(dni, konto.wylosuj(2000, 208, 4, 1, konto.PODEJSC), z, (1,))
    assert w["cel"] == pytest.approx(wzor, abs=0.03) and w["nic"] < 0.01
    assert w["calkowity"] == pytest.approx(1 - wzor, abs=0.03) and w["dzienny"] == 0


# --- a whole result


def _wynik(wzor, tygodni=60, *, n=None, trwa=1800, od=0.0, do=0.2, werdykt=ocena.BRAK, id_=None, **reszta):
    """A result kept by the program with these trades. It has none of the parts added in later versions."""
    wej, _, r, t_od, t_do = _tygodnie(wzor, tygodni)
    w = maly_wynik((20, 0.3), od=t_od)
    s, okno = w["strategie"][0], [t_od, t_do]
    t = s["transakcje"][0]
    s["transakcje"] = [
        {**t, "wejscie_t": int(a), "wyjscie_t": int(a) + trwa, "r": float(x)}
        for a, x in zip(wej[:n], r[:n], strict=True)
    ]
    s |= {
        "n": len(s["transakcje"]),
        "werdykt": werdykt,
        "przedzial": {"srednia": None, "od": od, "do": do, "p": 0.3},
    }
    return {**w, "okna": [okno], **reszta}  # fmt: skip


def _policz(k, w, **zmiany):
    o = k.post(f"/api/wyniki/{wyniki.zapisz(w)}/0/konto", json={**ZLECENIE, **zmiany})
    assert o.status_code == 200, o.text
    return o.json()


def test_cala_odpowiedz_policzona_recznie(k):
    """Mondays lose 1R and Tuesdays earn 2R: the balance before week w is w, and w + 1 after Tuesday.

    At the lower limit (mean -0.5R) gains vanish, at the upper one (1R) they are 3R, at 0R they are 1R.
    """
    x = _policz(k, _wynik([[-1], [2]], od=-0.5, do=1.0), cel=5, dzienny=None, calkowity=3, ryzyko=3)
    nic, limit = (
        {"cel": 0, "dzienny": 0, "calkowity": 0, "nic": 0, "dni": None} | {y: 1} for y in ("nic", "calkowity")
    )

    def wiersz(ryzyko, dzien, **y):
        test = {**nic, "cel": 1, "nic": 0, "dni": [dzien] * 3}
        zwykly = {"ryzyko": ryzyko, "twoje": False, "test": test, "dol": 0, "gora": 1, "zero": nic}
        return {**zwykly, "mniej_dokladne": ryzyko * 3 >= 3, **y}

    assert x == {
        "tryb": "szczescie", "n": 120, "srednia": 0.5, "naraz": 1, "seria": 4, "podejsc": 4000, "dni_najdalej": 728,
        "wiersze": [
            wiersz(0.25, 7 * 19 + 2), wiersz(0.5, 7 * 9 + 2), wiersz(1, 7 * 4 + 2), wiersz(2, 7 * 2 + 2),
            wiersz(3, 0, twoje=True, test=limit, gora=0, zero=limit),
        ],
    }  # fmt: skip


def _losowy_wynik(**y):
    r = np.random.default_rng(5).choice([2.0, -1.03], (60, 5), p=[0.4, 0.6])
    w = _wynik([[1]] * 5, od=0.02, do=0.3, **y)
    for t, x in zip(w["strategie"][0]["transakcje"], r.ravel().tolist(), strict=True):
        t["r"] = x
    return w


def test_szanse_sumuja_sie_i_powtarzaja(k):
    w = _losowy_wynik()
    a = _policz(k, w, ryzyko=1.5, dni_handlu=4, termin=60)
    assert a == _policz(k, w, ryzyko=1.5, dni_handlu=4, termin=60)
    assert [(x["ryzyko"], x["twoje"]) for x in a["wiersze"]] == [
        (0.25, False), (0.5, False), (1, False), (1.5, True), (2, False),
    ]  # fmt: skip
    assert a["dni_najdalej"] == 60 and a["podejsc"] == konto.PODEJSC
    for x in a["wiersze"]:
        for y in (x["test"], x["zero"]):
            assert sum(y[c] for c in ("cel", "dzienny", "calkowity", "nic")) == pytest.approx(1, abs=1e-12)
            assert y["dni"] is None or (4 <= y["dni"][0] <= y["dni"][1] <= y["dni"][2] <= 60)
        assert x["dol"] <= x["test"]["cel"] <= x["gora"] and x["zero"]["cel"] <= x["test"]["cel"]
    assert 0.05 < a["wiersze"][3]["test"]["cel"] < 0.95, "przykład ma być losowy"
    assert a["wiersze"] != _policz(k, {**w, "ziarno": -7}, ryzyko=1.5, dni_handlu=4, termin=60)["wiersze"]


def test_wlasne_ryzyko_z_listy_nie_dubluje_wiersza(k):
    x = _policz(k, _losowy_wynik(), ryzyko=2)
    assert [(y["ryzyko"], y["twoje"]) for y in x["wiersze"]] == [(0.25, False), (0.5, False), (1, False), (2, True)]  # fmt: skip


@pytest.mark.parametrize(
    ("n", "wzor", "werdykt", "tryb"),
    [
        (0, ZYSK, ocena.ZA_MALO, "brak"),
        (29, ZYSK, ocena.ZA_MALO, "brak"),
        (30, ZYSK, ocena.ZA_MALO, "malo"),
        (99, STRATA, ocena.ZA_MALO, "malo"),
        (100, ZYSK, ocena.BRAK, "szczescie"),
        (100, ZYSK, ocena.OBIECUJACA, "przewaga"),
        (100, ZYSK, ocena.POTWIERDZONA, "przewaga"),
        (100, STRATA, ocena.BRAK, "strata"),
        (100, [[1], [-1]], ocena.BRAK, "strata"),
    ],
)
def test_tryb_zalezy_od_liczby_transakcji_i_werdyktu(k, n, wzor, werdykt, tryb):
    x = _policz(k, _wynik(wzor, n=n, werdykt=werdykt))
    assert (x["tryb"], x["n"]) == (tryb, n)
    if tryb == "brak":
        assert (x["wiersze"], x["srednia"], x["naraz"]) == ([], 1 if n else None, 1 if n else 0)
        return
    for w in x["wiersze"]:
        assert set(w) == {"ryzyko", "twoje", "mniej_dokladne", "test", "dol", "gora", "zero"}
        assert w["zero"] is not None
        assert [w[y] is None for y in ("test", "dol", "gora")] == [tryb == "malo"] * 3


def test_sejf_ktory_nie_potwierdzil_przewagi_zmienia_tryb(k):
    for werdykt, n, tryb in (
        (ocena.OBIECUJACA, 100, "sejf"),
        (ocena.POTWIERDZONA, 100, "przewaga"),
        (ocena.ZA_MALO, 99, "malo"),
    ):
        w = _wynik(ZYSK, n=n, werdykt=werdykt)
        w["strategie"][0]["sejf"] = {
            "n": 45,
            "srednia": -0.2,
            "od": None,
            "do": None,
            "obsuniecie": 9.0,
            "suma": -9.0,
        }
        assert _policz(k, w)["tryb"] == tryb


@pytest.mark.parametrize(
    ("naraz", "limity", "oznaczone"),
    [
        (1, {"dzienny": 5}, [2]),
        (5, {"dzienny": 5}, [1, 2]),
        (1, {"dzienny": None}, []),
        (1, {"dzienny": 5, "calkowity": 3}, [1, 2]),
        (1, {"dzienny": 1.5}, [0.5, 1, 2]),
    ],
)
def test_wiersz_z_duzym_ryzykiem_jest_oznaczony(k, naraz, limity, oznaczone):
    w = _wynik([[1] * naraz] * 5, trwa=naraz * GODZINA)  # one enters every hour, so the first closes last
    x = _policz(k, w, **limity)
    assert x["naraz"] == naraz
    assert [y["ryzyko"] for y in x["wiersze"] if y["mniej_dokladne"]] == oznaczone


def test_dlugosc_serii_rosnie_z_pamiecia_tygodni_i_dluga_transakcja(k):
    assert _policz(k, _wynik(ZYSK, trwa=4 * DOBA))["seria"] == 4
    assert _policz(k, _wynik(ZYSK, trwa=15 * DOBA))["seria"] == 6
    w = _wynik(ZYSK, 200)
    for i, t in enumerate(w["strategie"][0]["transakcje"]):  # ten good weeks, then ten bad ones
        t["r"] = 1.0 if i // 50 % 2 else -1.0
    sumy = np.where(np.arange(200) // 10 % 2, 5.0, -5.0)
    assert _policz(k, w)["seria"] == pytest.approx(st.dlugosc_serii(sumy)) and st.dlugosc_serii(sumy) > 4


# --- the address


LICZBA, OD_DO = "większą od 0 i nie większą niż 10", "Wpisz liczbę od 0,1 do 100"
ZLE = [
    *product(["ryzyko"], [0, -1, 10.01, None, True, "1", "", 10**400], [LICZBA]),
    *product(["cel", "calkowity"], [0.09, 100.1, None, False, "5", [5]], [OD_DO + "."]),
    *product(["dzienny"], [0, 100.1, "", "5", True], [OD_DO + " albo zostaw puste."]),
    *product(["dni_handlu"], [-1, 61, 1.5, "", True], ["Wpisz całą liczbę od 0 do 60."]),
    *product(["termin"], [0, 731, 30.5, "", True], ["Wpisz całą liczbę dni od 1 do 730 albo zostaw puste."]),
    *product(["podaza"], [None, 0, "tak"], ["Wybierz jedną z możliwości."]),
    *product(["doba"], [None, "", "londyn", ["polska"]], ["Wybierz jedną z możliwości."]),
]


def test_zle_pole_jest_nazwane(k):
    adres = f"/api/wyniki/{wyniki.zapisz(maly_wynik((20, 0.1)))}/0/konto"
    for pole, x, tekst in ZLE:
        o = k.post(adres, json={**ZLECENIE, pole: x})
        assert (o.status_code, o.json()["pole"]) == (422, pole) and tekst in o.json()["blad"], (pole, x)
    for x in ("NaN", "Infinity", "-Infinity"):
        tresc = json.dumps({**ZLECENIE, "cel": 77}).replace("77", x)
        o = k.post(adres, content=tresc, headers={"Content-Type": "application/json"})
        assert (o.status_code, o.json()["pole"]) == (422, "cel"), x
    assert k.post(adres, json={}).json()["pole"] == "ryzyko"


@pytest.mark.parametrize(
    "zmiany",
    [
        {"ryzyko": 10, "cel": 100, "dzienny": 100, "calkowity": 100, "dni_handlu": 60, "termin": 730},
        {"ryzyko": 0.01, "cel": 0.1, "dzienny": 0.1, "calkowity": 0.1, "dni_handlu": None, "termin": 1, "doba": "nowy_jork"},
    ],
)  # fmt: skip
def test_skrajne_dozwolone_wartosci(k, zmiany):
    x = _policz(k, _losowy_wynik(), **zmiany)
    assert x["dni_najdalej"] == zmiany["termin"] and sum(y["twoje"] for y in x["wiersze"]) == 1


def test_nieznany_wynik_i_strategia(k):
    id_ = wyniki.zapisz(maly_wynik((20, 0.1)))
    for adres in ("20200101-000000-abcd/0", f"{id_}/1", f"{id_}/-1"):
        assert k.post(f"/api/wyniki/{adres}/konto", json=ZLECENIE).status_code == 404, adres


def test_wynik_z_pliku_liczy_sie_tak_samo(k):
    w = _losowy_wynik()
    assert not {"serie", "seriami", "seria"} & set(w["strategie"][0]), "przykład udaje stary wynik"
    id_ = k.post("/api/wyniki/plik", content=json.dumps(w)).json()["id"]
    assert k.post(f"/api/wyniki/{id_}/0/konto", json=ZLECENIE).json() == _policz(k, w)


def test_symulacja_nie_jest_proba_i_niczego_nie_zapisuje(k, tmp_path):
    id_ = wyniki.zapisz(_losowy_wynik())
    Licznik(sciezki.wyniki() / "probne").rozpocznij(
        "wariant", "x", zasady(), zakres={"od": 1, "do": 2}, koszty={}, dane=wyniki.PROBNE
    )

    def pliki():
        return {
            p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()
        }

    przed, stan = pliki(), k.get("/api/stan").json()
    assert {"wyniki/probne/licznik_prob.jsonl", "wyniki/probne/wartosci_p.jsonl"} <= set(przed)
    for r in (1, 3):
        assert k.post(f"/api/wyniki/{id_}/0/konto", json={**ZLECENIE, "ryzyko": r}).status_code == 200
    assert pliki() == przed and k.get("/api/stan").json() == stan and stan["proby"] == 1


def test_liczy_sie_takze_w_trakcie_testu(k):
    w, koniec = _losowy_wynik(), threading.Event()
    k.app.state.praca.zacznij("test", "Test", lambda _: koniec.wait(60) and None)
    try:
        assert _policz(k, w)["tryb"] == "szczescie" and k.get("/api/stan").json()["praca"]["stan"] == "trwa"
    finally:
        koniec.set()


def test_symulator_nie_siega_po_ceny_ani_licznik():
    zrodlo = ast.parse(Path(konto.__file__).read_text(encoding="utf-8"))
    uzyte = set()
    for n in ast.walk(zrodlo):
        if isinstance(n, ast.Import | ast.ImportFrom):
            uzyte |= {*(getattr(n, "module", None) or "").split("."), *(a.name for a in n.names)}
    assert {"ocena", "statystyka"} <= uzyte and not uzyte & {"dane", "silnik", "licznik", "wyniki", "badanie"}


def test_stan_podaje_metode_obok_kodu(k):
    """Results are compared by the method: a new screen changes the code and no result."""
    s = k.get("/api/stan").json()
    assert s["metoda"] == wersja_metody() and s["kod"] != s["metoda"]
