"""Blocks on yields and COT against a second version, written by someone who saw only docs/runda-3.md."""

import datetime as dt
from dataclasses import replace

import drugie_makro as drugie
import numpy as np
import pytest
from pomoc import bladzenie, z_makro

from tester.czas import z_ny
from tester.dane.makro import znane_cot, znane_stopy
from tester.klocki import REJESTR
from tester.makro import Makro, Szereg
from tester.silnik.stale import NIGDY
from tester.swiece import zloz

OD = z_ny("2024-01-15 03:00")
PARY = ("EURUSD", "USDCHF", "EURGBP", "USDJPY")


def dziurawy(x: Szereg, ziarno: int) -> Szereg:
    """Holidays and one longer gap, as the publishers have them."""
    jest = np.random.default_rng(ziarno).random(len(x)) > 0.03
    jest[len(x) // 2 : len(x) // 2 + 15] = False
    return Szereg(x.dzien[jest], x.znane[jest], x.wartosc[jest])


@pytest.fixture(scope="module", params=PARY)
def dane(request):
    m = z_makro(bladzenie(OD, 90, 1, request.param, krok=0.0002), 5)
    stopy = {w: dziurawy(x, i) for i, (w, x) in enumerate(m.makro.stopy.items())}
    return replace(m, c=np.round(m.c, 4), makro=Makro(stopy, m.makro.cot))


def wiersze(szeregi: dict[str, Szereg]) -> dict[str, list]:
    return {
        w: list(zip(x.dzien.tolist(), x.znane.tolist(), x.wartosc.tolist(), strict=True))
        for w, x in szeregi.items()
    }


def porownaj(klocek: str, m, iv: str, drugi, **ustawienia) -> int:
    k, s = REJESTR[klocek], zloz(m, iv)
    z = k.zdarzenia(s, m, k.ustawienia(ustawienia))
    x = [(int(a), kier, NIGDY if b is None else int(b)) for a, kier, b in drugi(s)]
    assert sorted(zip(z.znane.tolist(), z.kier.tolist(), z.niewazne.tolist(), strict=True)) == sorted(x)
    return len(x)


@pytest.mark.parametrize("zgodnosc", ["wiekszosc", "wszystkie", "sredni", "dlugi"])
def test_zmiana_stop_jak_w_drugiej_wersji(dane, zgodnosc):
    okna, stopy = (6, 30, 90), wiersze(dane.makro.stopy)
    ile = porownaj(
        "zmiana_stop", dane, "H4", lambda s: drugie.zmiana_stop(dane.para, s.znane, stopy, okna, zgodnosc),
        krotki=6, sredni=30, dlugi=90, zgodnosc=zgodnosc,
    )  # fmt: skip
    assert ile >= 3 or dane.para == "USDJPY"


@pytest.mark.parametrize("prog", [0, 0.5, 1.0])
def test_poziom_stop_jak_w_drugiej_wersji(dane, prog):
    stopy = wiersze(dane.makro.stopy)
    porownaj("poziom_stop", dane, "D", lambda s: drugie.poziom_stop(dane.para, s.znane, stopy, prog), prog=prog)  # fmt: skip


@pytest.mark.parametrize(("okno", "prog"), [(6, 0), (20, 0.5), (60, 1)])
def test_stopy_kurs_jak_w_drugiej_wersji(dane, okno, prog):
    stopy = wiersze(dane.makro.stopy)
    ile = porownaj(
        "stopy_kurs", dane, "H4", lambda s: drugie.stopy_kurs(dane.para, s.znane, s.c, stopy, okno, prog),
        okno=okno, prog=prog,
    )  # fmt: skip
    assert ile >= 3 or dane.para == "USDJPY"


@pytest.mark.parametrize("strona", ["przeciw", "za"])
@pytest.mark.parametrize(("raporty", "skrajne"), [(52, 20), (156, 10), (10, 45)])
def test_cot_jak_w_drugiej_wersji(dane, raporty, skrajne, strona):
    pozycje = wiersze(dane.makro.cot)
    porownaj(
        "cot", dane, "D", lambda s: drugie.cot(dane.para, s.znane, pozycje, raporty, skrajne, strona),
        raporty=raporty, skrajne=skrajne, strona=strona,
    )  # fmt: skip


def test_chwile_publikacji_jak_w_drugiej_wersji():
    dni = [dt.date(2012, 12, 31) + dt.timedelta(k) for k in range(5200)]
    robocze = [d for i, d in enumerate(dni) if d.weekday() < 5 and i % 37]
    a = znane_stopy(np.array(robocze, "datetime64[D]")).tolist()
    assert a[:-1] == drugie.znane_stopy(robocze)[:-1]
    wtorki = [d for d in dni if d.weekday() == 1]
    assert znane_cot(np.array(wtorki, "datetime64[D]")).tolist() == drugie.znane_cot(wtorki)
