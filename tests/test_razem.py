"""The compared strategies on one account: examples counted by hand, a slow second version, and the reasons for no answer."""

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
    assert x["osobno"] == {"obsuniecie": pytest.approx(1.5), "najgorszy_tydzien": pytest.approx(-1.5)}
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


def test_powody_braku_odpowiedzi(k):
    [a] = _zapisz(_co_tydzien([1] * 40))
    [pozniej] = _zapisz(_co_tydzien([1] * 40, od=NIEDZIELA + 50 * TYDZIEN), od=NIEDZIELA + 50 * TYDZIEN)
    [krotko] = _zapisz(_co_tydzien([1] * 29), tygodni=29)
    [pusta] = _zapisz([])
    assert _policz(k, a, pozniej)["razem"] == {"powod": "okres"}
    x = _policz(k, a, krotko)["razem"]
    assert (x["powod"], x["tygodni"], x["min_tygodni"]) == ("krotko", 29, 30)
    assert _policz(k, a, pusta)["razem"]["puste"] == [1]


def test_zgadza_sie_z_liczeniem_minuta_po_minucie():
    g = np.random.default_rng(5)
    for proba in range(40):
        badane = []
        for _ in range(int(g.integers(2, 6))):
            n = int(g.integers(1, 60))
            wej = NIEDZIELA + 60 * np.sort(g.integers(0, 35 * 7 * 1440 // (1 + 200 * (proba % 2)), n))
            wyj = wej + 60 * g.integers(0, 3000, n)
            strona = g.integers(0, 4, n)
            badane.append(Handel(NIEDZIELA, NIEDZIELA + 35 * TYDZIEN, wej, wyj, wej, strona, strona, g.choice([-1.0, 0.5, 2.0], n)))  # fmt: skip
        x = razem.policz(badane)
        wej, wyj, r, strona = (np.concatenate([getattr(b, p) for b in badane]) for p in ("wejscie_t", "wyjscie_t", "r", "strona"))  # fmt: skip
        otwarte = [((wej <= t) & ((wyj > t) | (wej == t))) for t in np.sort(wej)]
        ile = [int(m.sum()) for m in otwarte]
        assert x["naraz"] == {"ile": max(ile), "kiedy": int(np.sort(wej)[int(np.argmax(ile))])}
        assert x["takie_same"]["ile"] == max(int(np.bincount(strona[m]).max()) for m in otwarte)
        saldo, szczyt, spadek = 0.0, 0.0, 0.0
        for _, wynik in sorted(zip(wyj.tolist(), r.tolist(), strict=True)):
            saldo += wynik / len(badane)
            szczyt = max(szczyt, saldo)
            spadek = max(spadek, szczyt - saldo)
        assert x["razem"]["obsuniecie"] == pytest.approx(spadek) and x["razem"]["suma"] == pytest.approx(
            saldo
        )


def test_pozycja_zamknieta_w_minucie_nowego_wejscia_juz_nie_jest_otwarta():
    t = np.array([0, GODZINA])
    assert razem._naraz(t, t + GODZINA) == (1, 0)
    assert razem._naraz(t, t + GODZINA + 60) == (2, GODZINA)
    assert razem._naraz(np.array([DOBA]), np.array([DOBA])) == (1, DOBA), "zamknięta w minucie wejścia"
