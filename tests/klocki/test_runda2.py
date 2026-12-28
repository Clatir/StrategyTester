"""Blocks that compare pairs against a second version, written by someone who saw only docs/runda-2.md."""

import numpy as np
import pytest
from drugie_pary import sila_walut, smt
from pomoc import bladzenie, z_sasiadami

from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.silnik.stale import NIGDY
from tester.swiece import zloz

OD = z_ny("2024-01-15 03:00")


def zaokraglone(ziarno, para, krok, miejsca):
    # Real prices have five digits, and both versions must agree on what is equal.
    d = bladzenie(OD, 80, ziarno, para, krok)
    return type(d)(**{**d.__dict__, **{x: np.round(getattr(d, x), miejsca) for x in "ohlc"}})


@pytest.fixture(
    scope="module",
    params=[("EURUSD", 0.0002, 5), ("AUDUSD", 0.0002, 4), ("EURAUD", 0.0002, 5), ("EURGBP", 0.0003, 4)],
    ids=str,
)
def swiece(request):
    para, krok, miejsca = request.param
    d = zaokraglone(1, para, krok, miejsca)
    d = z_sasiadami(d, lambda p, i: zaokraglone(2 + i, p, krok, miejsca))
    m1 = {x.para: x for x in (d, *d.obok)}
    return para, m1, {iv: {p: zloz(x, iv) for p, x in m1.items()} for iv in ("M15", "H1", "H4")}


def policz(klocek, swiece, iv, **ustawienia):
    para, m1, s = swiece
    k = REJESTR[klocek]
    obok = {p: x for p, x in s[iv].items() if p != para}
    return k.zdarzenia(s[iv][para], m1[para], k.ustawienia(ustawienia), obok)


def koniec(x):
    return NIGDY if x is None else int(x)


@pytest.mark.parametrize("zgodnosc", ["wiekszosc", "wszystkie", "sredni", "dlugi"])
@pytest.mark.parametrize("iv", ["H1", "H4"])
def test_sila_walut_jak_w_drugiej_wersji(swiece, iv, zgodnosc):
    okna = (5, 21, 63)
    z = policz("sila_walut", swiece, iv, krotki=5, sredni=21, dlugi=63, zgodnosc=zgodnosc)
    drugie = sila_walut(swiece[0], swiece[2][iv], okna, zgodnosc)
    assert len(z) >= 2
    assert sorted(zip(z.znane.tolist(), z.kier.tolist(), z.niewazne.tolist(), strict=True)) == sorted(
        (int(a), k, koniec(b)) for a, k, b in drugie
    )


@pytest.mark.parametrize(("kto", "aktywne", "swing", "okno"), [("obie", 24, 5, 60), ("ta", 16, 3, 20)])
@pytest.mark.parametrize("iv", ["M15", "H1", "H4"])
def test_smt_jak_w_drugiej_wersji(swiece, iv, kto, aktywne, swing, okno):
    z = policz("smt", swiece, iv, kto=kto, aktywne=aktywne, swing=swing, okno=okno, min_sl=0)
    drugie = smt(swiece[0], swiece[2][iv], swiece[1], okno, kto, aktywne, swing)
    assert len(z) >= 5
    pierwsze = sorted(
        zip(
            z.znane.tolist(),
            z.kier.tolist(),
            z.niewazne.tolist(),
            z.sl.tolist(),
            z.pkt_c.tolist(),
            strict=True,
        )
    )
    assert [x[:3] for x in pierwsze] == [(a, k, koniec(b)) for a, k, b, *_ in drugie]
    assert np.allclose(
        [(sl, c[1], c[0]) for *_, sl, c in pierwsze], [x[3:] for x in drugie], rtol=0, atol=1e-9
    )
