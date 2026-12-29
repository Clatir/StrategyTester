"""The compared strategies on one account: examples counted by hand, a slow second version, and the reasons for no answer."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from program import klient, ustaw_foldery
from test_podobienstwo import DOBA, GODZINA, NIEDZIELA, TYDZIEN, _co_tydzien, _policz, _zapisz

from tester.web import razem
from tester.web.podobienstwo import Handel


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)


@pytest.fixture
def k():
    return klient(probny=True)


def test_zestaw_policzony_recznie(k):
    """Shares of a half: +1 -1 on Monday against -0.5 +0.5 on Tuesday, week after week.

    The first alone falls by 2 and has a worst week of -2, the second by 1 and -1. Together: 1 0.5 -0.5 0, so
    from 1 to -0.5 and a worst week of -0.5.
    """
    a, b = _co_tydzien([2, -2] * 20), _co_tydzien([-1, 1] * 20, dzien=1)
    x = _policz(k, *_zapisz(a, b))["razem"]
    assert x["powod"] is None and x["n"] == 80 and x["tygodni"] == 40
    assert x["razem"]["obsuniecie"] == pytest.approx(1.5) and x["razem"]["suma"] == pytest.approx(0)
    assert x["razem"]["najgorszy_tydzien"] == pytest.approx(-0.5)
    assert x["osobno"] == pytest.approx({"obsuniecie": 1.5, "najplytsze": 1, "najgorszy_tydzien": -1.5})
    assert x["razem"]["krzywa"]["r"][:4] == [1, -0.5, -1, 0.5]
    assert x["naraz"] == {"ile": 1, "kiedy": a[0][0]}


def test_kopie_tej_samej_strategii_niczego_nie_zmieniaja(k):
    a = _co_tydzien([1, -1, -1, 2, -1] * 8)
    x = _policz(k, *_zapisz(a, a, a))["razem"]
    for pole in ("obsuniecie", "najgorszy_tydzien"):
        assert x["razem"][pole] == pytest.approx(x["osobno"][pole])
    assert x["razem"]["suma"] == pytest.approx(0) and x["naraz"]["ile"] == x["takie_same"]["ile"] == 3
    assert x["takie_same"] == {"ile": 3, "kiedy": a[0][0], "para": "EURUSD", "kier": 1}


def test_ta_sama_strona_liczy_sie_osobno_od_wszystkich_pozycji(k):
    a, b, c = (
        _co_tydzien([1] * 40, para=p, kier=x) for p, x in (("EURUSD", 1), ("EURUSD", -1), ("AUDUSD", -1))
    )
    x = _policz(k, *_zapisz(a, b, [*c, (c[-1][0] + 60, "AUDUSD", -1, 1.0)]))["razem"]
    assert x["naraz"] == {"ile": 4, "kiedy": c[-1][0] + 60}
    assert x["takie_same"] == {"ile": 2, "kiedy": c[-1][0] + 60, "para": "AUDUSD", "kier": -1}


def test_liczy_sie_tylko_wspolny_okres(k):
    """The second test began 5 weeks later, so the great loss of the first one before it stays out."""
    [a] = _zapisz(_co_tydzien([-50, *[1] * 44]), tygodni=45)
    [b] = _zapisz(_co_tydzien([1] * 40, od=NIEDZIELA + 5 * TYDZIEN), od=NIEDZIELA + 5 * TYDZIEN)
    x = _policz(k, a, b)["razem"]
    assert x["od"] == NIEDZIELA + 5 * TYDZIEN and x["tygodni"] == 40 and x["n"] == 80
    assert x["razem"]["obsuniecie"] == x["osobno"]["obsuniecie"] == 0


def test_zamkniecie_po_koncu_testu_ma_swoj_tydzien():
    """-1 in the last week of the test and -1 a week later are two bad weeks, not one of -2."""
    do = NIEDZIELA + 40 * TYDZIEN - 2 * DOBA
    wej = np.array([do - 2 * DOBA, do - DOBA])
    a = Handel(NIEDZIELA, do, wej, np.array([wej[0] + GODZINA, do + 7 * DOBA]), wej, wej * 0, wej, np.array([-1.0, -1]))  # fmt: skip
    x = razem.policz([a, a])
    assert x["razem"]["najgorszy_tydzien"] == x["osobno"]["najgorszy_tydzien"] == -1
    assert x["razem"]["obsuniecie"] == 2


def test_powody_braku_odpowiedzi(k):
    [a] = _zapisz(_co_tydzien([1] * 40))
    [pozniej] = _zapisz(_co_tydzien([1] * 40, od=NIEDZIELA + 50 * TYDZIEN), od=NIEDZIELA + 50 * TYDZIEN)
    [krotko] = _zapisz(_co_tydzien([1] * 29), tygodni=29)
    [dosc] = _zapisz(_co_tydzien([1] * 30), tygodni=30)
    pusta, druga = _zapisz([], [])
    assert _policz(k, a, pozniej)["razem"] == {"powod": "okres", "zawezaja": [0, 1]}
    x = _policz(k, a, dosc, krotko)["razem"]
    assert (x["powod"], x["tygodni"], x["min_tygodni"], x["zawezaja"]) == ("krotko", 29, 30, [2])
    assert _policz(k, a, dosc)["razem"]["powod"] is None, "30 tygodni wystarcza"
    x = _policz(k, krotko, *_zapisz(_co_tydzien([2] * 29), tygodni=29))["razem"]
    assert (x["powod"], x["zawezaja"]) == ("krotko", []), "przy równych testach żaden nie zawęża"
    assert _policz(k, pusta, a, druga)["razem"]["puste"] == [0, 2]


def _tydzien(t):
    """From Sunday 17:00 in New York, counted without the code of the program."""
    return (
        (datetime.fromtimestamp(t, ZoneInfo("America/New_York")).replace(tzinfo=None) + timedelta(hours=7))
        .date()
        .toordinal()
        - 1
    ) // 7


def _wolno(transakcje, od, do):
    """Sum, fall and worst week of (closing time, result), one trade after another."""
    saldo = szczyt = spadek = 0.0
    tygodnie = dict.fromkeys(range(_tydzien(od), _tydzien(do - 1) + 1), 0.0)
    for t, r in sorted(transakcje):
        saldo += r
        szczyt = max(szczyt, saldo)
        spadek = max(spadek, szczyt - saldo)
        for tydzien in range(max(tygodnie) + 1, _tydzien(t) + 1):
            tygodnie[tydzien] = 0.0
        tygodnie[_tydzien(t)] += r
    return {"suma": saldo, "obsuniecie": spadek, "najgorszy_tydzien": min(tygodnie.values())}


def test_zgadza_sie_z_liczeniem_transakcja_po_transakcji():
    g = np.random.default_rng(5)
    for proba in range(60):
        badane = []
        for _ in range(int(g.integers(2, 6))):
            od, do = (NIEDZIELA + TYDZIEN * int(x) for x in (g.integers(0, 3), g.integers(38, 45)))
            n = int(g.integers(20, 90))
            # Every other set is crowded into a few days, so that many positions are open at once.
            srodek = NIEDZIELA + 20 * TYDZIEN
            a, b = (srodek, srodek + 3 * DOBA) if proba % 2 else (od, do)
            wej = np.sort(g.integers(a // 60, b // 60, n)) * 60
            wyj = wej + 60 * g.integers(0, 12000, n)
            strona = g.integers(0, 4, n)
            r = g.choice([-1.0, -1.0, 0.5, 2.0], n)
            badane.append(Handel(od, do, wej, wyj, wej, strona, strona, r))
        x = razem.policz(badane)
        od, do = max(b.od for b in badane), min(b.do for b in badane)
        osobno = [
            [t for t in zip(b.wejscie_t.tolist(), b.wyjscie_t.tolist(), b.strona.tolist(), b.r.tolist(), strict=True) if od <= t[0] < do]
            for b in badane
        ]  # fmt: skip
        wszystkie = [t for s in osobno for t in s]
        wzor = _wolno([(t[1], t[3] / len(badane)) for t in wszystkie], od, do)
        assert {p: x["razem"][p] for p in wzor} == pytest.approx(wzor), proba
        kazda = [_wolno([(t[1], t[3]) for t in s], od, do) for s in osobno]
        assert x["osobno"] == pytest.approx(
            {p: sum(w[p] for w in kazda) / len(kazda) for p in ("obsuniecie", "najgorszy_tydzien")}
            | {"najplytsze": min(w["obsuniecie"] for w in kazda)}
        ), proba
        naraz = takie = (0, 0, 0)
        for t in sorted({t[0] for t in wszystkie}):
            otwarte = [y[2] for y in wszystkie if y[0] == t or y[0] < t < y[1]]
            naraz = max(naraz, (len(otwarte), 0, -t))
            takie = max(takie, *((otwarte.count(s), -t, -s) for s in set(otwarte)))
        assert x["naraz"] == {"ile": naraz[0], "kiedy": -naraz[2]}
        assert (x["takie_same"]["ile"], x["takie_same"]["kiedy"]) == (takie[0], -takie[1]), proba


def test_pozycja_zamknieta_w_minucie_nowego_wejscia_juz_nie_jest_otwarta():
    t = np.array([0, GODZINA])
    assert razem._naraz(t, t + GODZINA) == (1, 0)
    assert razem._naraz(t, t + GODZINA + 60) == (2, GODZINA)
    assert razem._naraz(np.array([DOBA]), np.array([DOBA])) == (1, DOBA), "zamknięta w minucie wejścia"
