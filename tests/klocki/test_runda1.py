"""Blocks of the first round against a second version, written by someone who saw only docs/runda-1.md."""

import numpy as np
import pytest
from drugie_klocki import cel_wolno, kierunek_dnia_wolno, korekta_wolno, sekwencja_wolno
from pomoc import bladzenie

from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.baza import zdarzenia
from tester.klocki.plynnosc import _spokojne, _z_celem, _zegar
from tester.silnik.stale import NIGDY
from tester.swiece import zloz

UKLADY = ("pedzaca", "prosta", "zloty_srodek")
OD = z_ny("2024-01-15 03:00")


@pytest.fixture(
    scope="module", params=[(1, "EURUSD", 0.0001), (2, "EURGBP", 0.0002), (3, "USDCHF", 0.0003)], ids=str
)
def dane(request):
    ziarno, para, krok = request.param
    d = bladzenie(OD, 90, ziarno, para, krok)
    # Prices of one pip make equal highs and lows common.
    return d if ziarno != 3 else type(d)(**{**d.__dict__, **{x: np.round(getattr(d, x), 4) for x in "ohlc"}})


def lista(s):
    pola = ("t", "znane", "o", "h", "l", "c", "h_t", "l_t")
    return [
        dict(zip(pola, w, strict=True)) for w in zip(*(getattr(s, x).tolist() for x in pola), strict=True)
    ]


def minuty(d):
    return list(zip(*(getattr(d, x).tolist() for x in "tohlc"), strict=True))


def stany(z):
    return sorted(
        (int(a), int(k), None if b == NIGDY else int(b))
        for a, k, b in zip(z.znane, z.kier, z.niewazne, strict=True)
    )


@pytest.mark.parametrize("interwal", ["M15", "H1", "H4"])
def test_sekwencja_jak_w_drugiej_wersji(dane, interwal):
    s = zloz(dane, interwal)
    z = REJESTR["sekwencja"].zdarzenia(s, dane, {"swing": 5})
    assert len(z) >= 5 and stany(z) == sorted(sekwencja_wolno(lista(s)))


def test_kierunek_dnia_jak_w_drugiej_wersji(dane):
    s = zloz(dane, "D")
    z = REJESTR["kierunek_dnia"].zdarzenia(s, dane, {})
    assert len(z) >= 5 and stany(z) == sorted(kierunek_dnia_wolno(lista(s), minuty(dane)))


@pytest.mark.parametrize("wejscie", ["zamkniecie", "dotyk"])
@pytest.mark.parametrize("uklad", UKLADY)
@pytest.mark.parametrize(
    "zmiany",
    [
        {},
        {"poziomy": "nie", "polowa": 33.3, "klaster": 15, "min_rr": 1},
        {"tolerancja": 25, "sl": 2, "czekaj": 12, "impuls": 40},
    ],
    ids=["zwykle", "luzne", "krotkie"],
)
def test_korekta_jak_w_drugiej_wersji(dane, uklad, wejscie, zmiany):
    k = REJESTR["korekta"]
    p = k.ustawienia({"uklad": uklad, "wejscie": wejscie, **zmiany})
    s = zloz(dane, "M15")
    z = k.zdarzenia(s, dane, p)
    w = korekta_wolno(lista(s), minuty(dane), dane.wiedza_do, dane.pip, p)
    assert len(z) == len(w)
    if zmiany.get("poziomy"):
        assert len(z) > 5
    # Several patterns may end in the same minute; their order means nothing.
    kolej = np.lexsort((z.tp1, z.sl, -z.kier, z.znane))
    w = sorted(w, key=lambda x: (x["znane"], -x["kier"], x["sl"], x["tp1"]))
    for i, x in zip(kolej, w, strict=True):
        assert (z.znane[i], z.kier[i], z.niewazne[i]) == (x["znane"], x["kier"], x["niewazne"] or NIGDY)
        assert (z.udzial1[i], z.na_zero[i]) == (x["udzial1"], x["na_zero"])
        for pole in ("limit", "sl", "tp1", "tp2", "strefa_od", "strefa_do"):
            assert getattr(z, pole)[i] == pytest.approx(
                np.nan if x[pole] is None else x[pole], abs=1e-9, nan_ok=True
            ), pole


def test_cel_na_plynnosci_jak_w_drugiej_wersji(dane):
    g = np.random.default_rng(5)
    n = 150
    i = np.sort(g.integers(len(dane) // 3, len(dane), n))
    kier, zlecenie = g.choice([-1, 1], n), g.random(n) < 0.5
    cena = dane.c[i]
    sl = cena - kier * g.choice([3, 10, 40], n) * dane.pip
    z = zdarzenia(
        dane.t[i] + 60,
        kier,
        sl=sl,
        limit=np.where(zlecenie, cena, np.nan),
        punkty={"wejście": (dane.t[i], cena)},
    )
    w = _z_celem(z, z.pkt_c[:, 0], dane, _spokojne(_zegar(dane)[0]), 2.0)
    dni, h4, m1 = lista(zloz(dane, "D")), lista(zloz(dane, "H4")), minuty(dane)
    inne = [
        cel_wolno(
            int(z.znane[a]) - (0 if np.isnan(z.limit[a]) else 60),
            int(z.kier[a]),
            z.pkt_c[a, 0],
            z.sl[a],
            m1,
            dni,
            h4,
            2.0,
        )
        for a in range(n)
    ]
    assert w.tp1.tolist() == [x for x in inne if x is not None]
    assert w.pominiete["bez celu na płynności"] == inne.count(None) > 0 and len(w) > 30


def test_zlecenie_na_d_liczy_sie_choc_ta_sama_minuta_wyszla_ponad_c():
    """The order was filled before anyone could see how far that minute would go."""
    from pomoc import sciezka

    od = z_ny("2024-01-16 03:00")
    d = sciezka(od, [(0, 1.0950), (4, 1.1000), (6, 1.0970), (9, 1.1010), (10.5, 1.0990), (12, 1.0985)])
    p = REJESTR["korekta"].ustawienia({"wejscie": "dotyk", "poziomy": "nie", "min_rr": 1})
    s = zloz(d, "M15")
    assert not len(REJESTR["korekta"].zdarzenia(s, d, p))
    m = np.searchsorted(d.t, od + (11 * 3600))
    for wysoko in (False, True):
        h, l = d.h.copy(), d.l.copy()
        l[m] = 1.0979
        if wysoko:
            h[m] = 1.1020
        e = type(d)(**{**d.__dict__, "h": h, "l": l})
        z = REJESTR["korekta"].zdarzenia(zloz(e, "M15"), e, p)
        assert z.znane.tolist() == [d.t[m] + 60] and z.limit[0] == pytest.approx(1.0980)
