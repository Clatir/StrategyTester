"""When a signal stops being valid: compared with the rule from the table in docs/moduly/klocki.md."""

import numpy as np
import pytest
from pomoc import bladzenie
from test_harmoniczne import OD

from tester.klocki import REJESTR
from tester.klocki.narzedzia import NIGDY, rsi, swingi
from tester.swiece import zloz


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 150, 5, krok=0.0002)


@pytest.mark.parametrize("klocek", ["harmoniczne", "fibo", "rsi", "dywergencja", "pin_bar", "objecie"])
def test_sygnal_ginie_po_pierwszym_zamknieciu_za_swoim_poziomem(dane, klocek):
    k = REJESTR[klocek]
    p = k.ustawienia({})
    s = zloz(dane, "H1")
    z = k.zdarzenia(s, dane, p)
    x = rsi(s.c, 14) if klocek == "rsi" else s.c
    assert len(z) > 5
    for e in range(len(z)):
        kier = int(z.kier[e])
        if klocek in ("harmoniczne", "fibo"):  # far edge of the zone
            poziom = z.strefa_od[e] if kier > 0 else z.strefa_do[e]
        elif klocek == "rsi":
            poziom = 30 if kier > 0 else 70
        else:  # the wick, or the extreme of the second swing
            poziom = z.pkt_c[e, 1 if klocek == "dywergencja" else 0]
        # For a touch inside a candle also the close of that very candle counts.
        po = s.znane >= z.znane[e] if klocek == "harmoniczne" else s.znane > z.znane[e]
        za = np.flatnonzero(po & (kier * (x - poziom) < -1e-9))
        assert z.niewazne[e] == (s.znane[za[0]] if len(za) else NIGDY), e
    assert (z.niewazne < NIGDY).sum() > 3


def test_odbicia_sa_szukane_250_swiec_wstecz():
    # Two bounces 200 candles apart make a level; 260 candles apart they do not.
    from pomoc import sciezka

    for odstep, jest in ((240, True), (260, False)):
        n = odstep // 20
        srodek = [(6 + 20 * i, 1.112 + 0.001 * (i % 2)) for i in range(1, n)]
        m1 = sciezka(OD, [(0, 1.106), (6, 1.1), *srodek, (6 + odstep, 1.1001), (20 + odstep, 1.107)])
        s = zloz(m1, "H1")
        dolki = [i for i, t in swingi(s.h, s.l, 5) if t < 0 and s.l[i] < 1.101]
        assert len(dolki) == 2 and (dolki[1] - dolki[0] <= 250) == jest
        k = REJESTR["poziom"]
        z = k.zdarzenia(s, m1, k.ustawienia({}))
        assert ((z.kier == 1) & (z.strefa_do < 1.103)).any() == jest
