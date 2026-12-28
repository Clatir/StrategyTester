"""Control test of the engine: without an edge the result must equal the costs, nothing more."""

from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie

from tester.czas import z_ny
from tester.silnik import Koszty, Tasma, Wyjscia, Zlecenia, symuluj

OD = z_ny("2023-01-02 17:00")
DYST = 0.0010


def losowe(d, ile, ziarno, dyst=DYST, tp=1.0):
    g = np.random.default_rng(ziarno)
    t = np.sort(g.choice(d.t, ile, replace=False))
    n = np.full(ile, np.nan)
    j = np.ones(ile)
    return Zlecenia(
        t, t, t + 3600, np.full(ile, 2**62), g.choice([-1, 1], ile), n, j, j * dyst, j * 2, j * tp, n, j
    )


@pytest.fixture(scope="module")
def tasmy():
    return [Tasma.z(bladzenie(OD, 560, z)) for z in range(6)]


def srednia(tasmy, koszty, **kw):
    w = [
        symuluj(t, losowe(t.dane, 12000, i), koszty, konflikt="losowo", ziarno=i, **kw)
        for i, t in enumerate(tasmy)
    ]
    r, k = np.concatenate([x.r for x in w]), np.concatenate([x.koszt for x in w])
    return r, k, r.std() / np.sqrt(len(r))


def test_bez_kosztow_srednio_zero(tasmy):
    r, k, blad = srednia(tasmy, Koszty.zero())
    assert len(r) > 15000 and (k == 0).all()
    assert abs(r.mean()) < 3 * blad and blad < 0.01


@pytest.mark.parametrize("wykres", ["bid", "mid"])
def test_z_kosztami_traci_dokladnie_koszty(tasmy, wykres):
    r, k, blad = srednia(tasmy, Koszty(wykres=wykres))
    # Costs are 1.5-2 pips on a 10-pip stop, so the loss is many standard errors away from zero.
    assert k.mean() > 0.15 and r.mean() < -10 * blad
    assert abs(r.mean() + k.mean()) < 3 * blad


def test_konflikt_liczony_jako_strata_zaniza_wynik(tasmy):
    # A half-pip stop is often hit in the same minute as the target.
    w = {}
    for konflikt in ("losowo", "strata"):
        x = [
            symuluj(t, losowe(t.dane, 12000, i, 0.00005), Koszty.zero(), konflikt=konflikt)
            for i, t in enumerate(tasmy)
        ]
        w[konflikt] = np.concatenate([y.r for y in x])
    assert w["strata"].mean() < w["losowo"].mean() - 0.05
    assert abs(w["losowo"].mean()) < 0.02


def test_kierunki_i_godziny_nie_maja_przewagi(tasmy):
    for i, t in enumerate(tasmy[:2]):
        w = symuluj(
            t,
            losowe(t.dane, 20000, i, tp=2.0),
            Koszty.zero(),
            None,
            [(120, 280), (420, 600)],
            konflikt="losowo",
        )
        for k in (-1, 1):
            r = w.r[w.kier == k]
            assert abs(r.mean()) < 3.5 * r.std() / np.sqrt(len(r))
        m = t.minuta[np.searchsorted(t.dane.t, w.wejscie_t)]
        assert (((m >= 120) & (m < 280)) | ((m >= 420) & (m < 600))).all()


@pytest.mark.parametrize("konflikt", ["strata", "losowo"])
def test_przeskok_spokojnych_minut_niczego_nie_zmienia(tasmy, konflikt):
    """The engine may skip a block of minutes only when going through them one by one gives the same."""
    t = tasmy[0]
    gora, dol, spokojny = t.bloki
    assert spokojny.mean() > 0.8
    n = len(t.dane)
    co = np.arange(0, n - 1, 517)
    wy = Wyjscia(
        t.dane.t[co], np.arange(len(co)) % 7 == 0, np.arange(len(co)) % 5 == 0,
        t.dane.l[co] - 0.004, t.dane.h[co] + 0.004,
    )  # fmt: skip
    z = losowe(t.dane, 4000, 1, 0.003, tp=3.0)
    z = replace(z, tp2=np.where(np.arange(len(z)) % 2, z.tp1 + 2, np.nan), udzial1=np.full(len(z), 0.5))
    a, b = (
        symuluj(x, z, Koszty(), wy, konflikt=konflikt, ziarno=1)
        for x in (t, replace(t, bloki=(gora, dol, np.zeros_like(spokojny))))
    )
    assert len(a) > 500 and set(a.powod_tekst(i) for i in range(len(a))) >= {
        "SL",
        "SL kroczący",
        "TP",
        "weekend",
    }
    for nazwa, x in a.kolumny().items():
        assert np.array_equal(x, b.kolumny()[nazwa], equal_nan=x.dtype.kind == "f"), nazwa
