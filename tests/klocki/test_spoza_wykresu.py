"""Blocks on numbers from outside the charts. Everything is made up; expected values are worked out by hand."""

import numpy as np
import pytest
from pomoc import bladzenie, z_makro

from tester import czas
from tester.klocki import REJESTR
from tester.makro import Makro, Szereg
from tester.strategia import Rynek, wczytaj, zbuduj
from tester.swiece import DaneM1, Swiece

OD = czas.z_ny("2024-01-08 17:00")
D = czas.DOBA


def dane(para: str, stopy: dict | None = None, cot: dict | None = None) -> DaneM1:
    p = np.empty(0)
    return DaneM1(para, p, p, p, p, p, 2**62, False, p, makro=Makro(stopy or {}, cot or {}))


def codziennie(x: list[float], co: int = 1) -> Szereg:
    """Number i is about day i and known when candle i closes."""
    t = OD + D * co * np.arange(len(x))
    return Szereg(t, t + D, np.array(x, float))


def swiece(para: str, c: list[float]) -> Swiece:
    c, t = np.array(c, float), OD + D * np.arange(len(c))
    return Swiece(para, "D", t, t + D, c, c, c, c, np.ones(len(c), np.int64), t, t)


def stany(klocek: str, s: Swiece, m1: DaneM1, **p) -> list[int]:
    """Direction of the context at every candle close: 1, -1 or 0."""
    k = REJESTR[klocek]
    z = k.zdarzenia(s, m1, k.ustawienia(p))
    w = np.zeros(len(s), int)
    for a, kier, b in zip(z.znane, z.kier, z.niewazne, strict=True):
        w[(s.znane >= a) & (s.znane < b)] += kier
    return w.tolist()


OKNO1 = {"krotki": 1, "sredni": 1, "dlugi": 1, "zgodnosc": "sredni"}
ROWNO = [1.0] * 5


def test_rosnaca_stopa_pierwszej_waluty_daje_long():
    s = swiece("EURUSD", ROWNO)
    m = dane("EURUSD", {"EUR": codziennie([1, 1.1, 1.1, 1.0, 1.0]), "USD": codziennie([2, 2, 2, 2, 1.5])})
    assert stany("zmiana_stop", s, m, **OKNO1) == [0, 1, 0, -1, 1]
    # The same yields from the other side.
    m = dane("USDCHF", {"CHF": codziennie([1, 1.1, 1.1, 1.0, 1.0]), "USD": codziennie([2, 2, 2, 2, 1.5])})
    assert stany("zmiana_stop", swiece("USDCHF", ROWNO), m, **OKNO1) == [0, -1, 0, 1, -1]


def test_okna_zmian_stop_glosuja():
    eur = codziennie([1, 3, 2, 2.5])
    m = dane("EURUSD", {"EUR": eur, "USD": codziennie([0] * 4)})
    okna = {"krotki": 1, "sredni": 2, "dlugi": 3}
    # Last candle: +0.5 over one day, -0.5 over two, +1.5 over three.
    assert stany("zmiana_stop", swiece("EURUSD", ROWNO[:4]), m, **okna, zgodnosc="wiekszosc") == [0, 0, 0, 1]
    assert stany("zmiana_stop", swiece("EURUSD", ROWNO[:4]), m, **okna, zgodnosc="wszystkie") == [0, 0, 0, 0]
    assert stany("zmiana_stop", swiece("EURUSD", ROWNO[:4]), m, **okna, zgodnosc="sredni") == [0, 0, 1, -1]


def test_poziom_stop_od_progu_wlacznie():
    s = swiece("AUDUSD", ROWNO)
    m = dane("AUDUSD", {"AUD": codziennie([1.49, 1.5, 1.0, 0.5, 0.51]), "USD": codziennie([1] * 5)})
    assert stany("poziom_stop", s, m, prog=0.5) == [0, 1, 0, -1, 0]
    assert stany("poziom_stop", s, m, prog=0) == [1, 1, 0, -1, -1]


def test_stara_stopa_nie_liczy_sie():
    n = 20
    m = dane("EURUSD", {"EUR": codziennie([3, 3]), "USD": codziennie([1] * n)})
    # The last euro yield is about day 1, so it is 12 days old when candle 12 closes.
    assert stany("poziom_stop", swiece("EURUSD", [1.0] * n), m) == [1] * 13 + [0] * (n - 13)


@pytest.mark.parametrize("klocek", ["zmiana_stop", "poziom_stop", "stopy_kurs", "cot"])
def test_waluta_bez_danych_nie_daje_sygnalow(klocek):
    n = 300
    x = codziennie(list(np.linspace(1, 3, n)))
    m = dane("USDJPY", {"USD": x, "EUR": x}, {"EUR": x})
    assert not any(stany(klocek, swiece("USDJPY", [1.0] * n), m))


def test_kurs_nie_nadaza_za_stopami():
    # The gap between yields moves by +-0.1 a day, so the usual two-day move is 0.1 * sqrt(2) = 0.141.
    n = 200
    r = np.where(np.arange(n) % 2, 0.1, 0.0)
    r[-2:] = [0.3, 0.6]
    kurs = np.full(n, 1.1)
    m = dane("EURUSD", {"EUR": codziennie(r), "USD": codziennie([0] * n)})

    def ostatni(kurs, **p) -> int:
        return stany("stopy_kurs", swiece("EURUSD", kurs), m, okno=2, **p)[-1]

    # Two days: +0.5. With the last changes the deviation is a little above 0.1.
    zwykly = np.diff(r).std() * np.sqrt(2)
    assert 0.14 < zwykly < 0.16
    assert ostatni(kurs, prog=1) == 1 and ostatni(kurs, prog=3) == 1 and ostatni(kurs, prog=3.75) == 0
    kurs[-1] = 1.2  # the price has already followed
    assert ostatni(kurs, prog=1) == 0
    kurs[-1] = 1.0  # the price went the other way
    assert ostatni(kurs, prog=1) == 1
    m = dane("EURUSD", {"EUR": codziennie([0] * n), "USD": codziennie(r)})
    assert ostatni(kurs, prog=1) == 0
    kurs[-1] = 1.2
    assert ostatni(kurs, prog=1) == -1


def test_zwykly_ruch_potrzebuje_126_zmian():
    n = 130
    m = dane("EURUSD", {"EUR": codziennie(list(np.arange(n) ** 1.5)), "USD": codziennie([0] * n)})
    # Change number 126 is known at candle 126; earlier nothing says what is usual.
    x = stany("stopy_kurs", swiece("EURUSD", [1.0] * n), m, okno=2, prog=0)
    assert x == [0] * 126 + [1] * 4


def test_tlum_kupil_gdy_prawie_nikt_nie_mial_wiecej():
    n = 12
    x = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.5, 0.0]
    m = dane("EURUSD", cot={"EUR": codziennie(x, 7)})
    s = swiece("EURUSD", [1.0] * 7 * n)
    p = {"raporty": 10, "skrajne": 15}
    w = stany("cot", s, m, **p)
    # The tenth report is the first with ten to compare: nobody was higher, so against the crowd it is a short.
    assert not any(w[: 9 * 7]) and w[9 * 7 : 10 * 7] == [-1] * 7
    assert w[10 * 7 : 11 * 7] == [0] * 7 and w[11 * 7 :] == [1] * 7
    assert stany("cot", s, m, **p, strona="za") == [-k for k in w]
    # The dollar's side: the crowd that holds francs is a crowd that sold USDCHF.
    m = dane("USDCHF", cot={"CHF": codziennie(x, 7)})
    assert stany("cot", swiece("USDCHF", [1.0] * 7 * n), m, **p) == [-k for k in w]


def test_pozycja_krzyza_to_roznica_i_liczy_sie_gdy_znane_sa_oba_raporty():
    n = 11
    eur, gbp = codziennie([0.5] * n, 7), codziennie([*np.linspace(0.5, 0.41, 10), 0.6], 7)
    pozno = Szereg(gbp.dzien, gbp.znane + 2 * D, gbp.wartosc)
    s = swiece("EURGBP", [1.0] * 7 * n)
    p = {"raporty": 10, "skrajne": 15}
    # The pound's position falls, so the pair's rises: the crowd bought EURGBP.
    w = stany("cot", s, dane("EURGBP", cot={"EUR": eur, "GBP": gbp}), **p)
    assert w[9 * 7 : 10 * 7] == [-1] * 7 and w[10 * 7 :] == [1] * 7
    w = stany("cot", s, dane("EURGBP", cot={"EUR": eur, "GBP": pozno}), **p)
    assert w[9 * 7 : 9 * 7 + 3] == [0, 0, -1]


def test_same_rowne_pozycje_nie_daja_kierunku():
    m = dane("EURUSD", cot={"EUR": codziennie([0.3] * 12, 7)})
    assert not any(stany("cot", swiece("EURUSD", [1.0] * 84), m, raporty=10))


def test_drugi_raport_w_tygodniu_nie_przyspiesza_historii():
    x = codziennie(list(np.linspace(0, 1, 12)), 7)
    dzien = np.sort(np.r_[x.dzien, x.dzien + 2 * D])
    podwojne = Szereg(dzien, dzien + D, np.repeat(x.wartosc, 2))
    s, p = swiece("EURUSD", [1.0] * 84), {"raporty": 10}
    assert stany("cot", s, dane("EURUSD", cot={"EUR": podwojne}), **p) == stany(
        "cot", s, dane("EURUSD", cot={"EUR": x}), **p
    )


def test_stary_raport_nie_liczy_sie():
    x = codziennie(list(np.linspace(0, 1, 10)), 7)
    w = stany("cot", swiece("EURUSD", [1.0] * 100), dane("EURUSD", cot={"EUR": x}), raporty=10)
    # The last report is about day 63; 21 days later candle 83 closes.
    assert w[63:84] == [-1] * 21 and not any(w[84:])


def test_strategia_bez_danych_mowi_czego_brakuje():
    m = bladzenie(OD, 10, 1)
    s = wczytaj({
        "format": 1, "nazwa": "x", "kontekst": [{"klocek": "poziom_stop", "interwal": "D", "ustawienia": {}}],
        "sygnal": {"klocek": "donchian", "interwal": "H1", "ustawienia": {}}, "potwierdzenie": [],
        "waznosc": {"swiece": 1, "interwal": "H1"}, "godziny": [], "sl": {"typ": "sygnal"}, "tp": {"typ": "sygnal"},
    })  # fmt: skip
    with pytest.raises(ValueError, match="stopy procentowe"):
        zbuduj(s, Rynek(m))
    assert len(zbuduj(s, Rynek(z_makro(m))).zlecenia) >= 0
