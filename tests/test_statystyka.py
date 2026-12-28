import numpy as np
import pytest

from tester import statystyka as st


def test_bootstrap_ma_srednia_z_transakcji_i_przedzial_zgodny_z_teoria():
    g = np.random.default_rng(1)
    r = g.normal(0.2, 1.0, 2000)
    tydzien = np.repeat(np.arange(500), 4) + 100
    x = st.bootstrap(r, tydzien, 100, 599)
    blad = r.std() / np.sqrt(2000)
    assert x.srednia == pytest.approx(r.mean())
    assert x.od == pytest.approx(r.mean() - 1.96 * blad, abs=0.15 * blad)
    assert x.do == pytest.approx(r.mean() + 1.96 * blad, abs=0.15 * blad)
    assert x.p < 0.001 and x == st.bootstrap(r, tydzien, 100, 599)


def test_transakcje_z_jednego_tygodnia_nie_sa_niezalezne():
    # Ten copies of the same trade in a week carry no more information than one.
    g = np.random.default_rng(2)
    jedna = g.normal(0, 1, 300)
    a = st.bootstrap(jedna, np.arange(300), 0, 299)
    b = st.bootstrap(np.repeat(jedna, 10), np.repeat(np.arange(300), 10), 0, 299)
    assert (a.od, a.do) == pytest.approx((b.od, b.do))


def test_przedzial_i_p_mowia_to_samo():
    g = np.random.default_rng(3)
    zgodne = 0
    for i in range(60):
        r = g.normal(0.12, 1.0, 300)
        x = st.bootstrap(r, np.arange(300), 0, 299, ziarno=i, probki=4000)
        zgodne += (x.od > 0) == (x.p <= 0.05)
    assert zgodne >= 59


def test_za_malo_transakcji_nie_daje_przedzialu():
    assert st.bootstrap(np.array([]), np.array([], int), 0, 9) == st.Niepewnosc(None, None, None, 1.0)
    assert st.bootstrap(np.array([1.0]), np.array([3]), 0, 9).p == 1.0
    with pytest.raises(ValueError):
        st.bootstrap(np.ones(3), np.array([1, 2, 12]), 0, 9)


def test_roznica_na_tych_samych_tygodniach():
    g = np.random.default_rng(4)
    wspolne, t = g.normal(0, 2, 400), np.arange(400)
    # Identical weeks: the difference is exactly 0.3 although each mean alone is very uncertain.
    x = st.roznica((wspolne + 0.3, t), (wspolne, t), 0, 399)
    assert (x.srednia, x.od, x.do) == pytest.approx((0.3, 0.3, 0.3))


def test_wyrazna_strata_tez_ma_male_p_roznicy():
    t = np.arange(200)
    a, b = np.full(200, -0.5) + 0.01 * (t % 7), np.zeros(200) + 0.01 * (t % 5)
    x = st.roznica((a, t), (b, t), 0, 199)
    assert x.do < 0 and x.p < 0.01 and x.p == st.roznica((b, t), (a, t), 0, 199).p


def test_holm():
    # Worked example: 0.01 x 4, 0.02 x 3, then never smaller than the previous one.
    w = st.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.02})
    assert w == pytest.approx({"a": 0.04, "d": 0.06, "c": 0.06, "b": 0.06})
    assert st.holm({"a": 0.7, "b": 0.9}) == {"a": 1.0, "b": 1.0} and st.holm({}) == {}


def test_dsr_zgodny_z_przykladem_z_publikacji():
    """Bailey, López de Prado (2014): annual Sharpe 2.5, 5 years of days, 100 trials, variance 0.5."""
    g = np.random.default_rng(5)
    x = g.normal(0, 1, 1250)
    sr, wariancja = 2.5 / np.sqrt(250), 0.5 / 250
    assert st.dsr_z_momentow(sr, 0.1132, 1250, -3, 10) == pytest.approx(0.9004, abs=2e-4)
    # The threshold itself, from trials with exactly that variance.
    proby = np.array([-1.0, 1.0]) * np.sqrt(wariancja / 2)
    x = (x - x.mean()) / x.std(ddof=1) + sr
    z = (x - x.mean()) / x.std()
    oczekiwane = st.dsr_z_momentow(sr, 0.1132, 1250, (z**3).mean(), (z**4).mean())
    assert st.dsr(x, proby, 100) == pytest.approx(oczekiwane, abs=1e-3)
    # More trials, higher bar.
    assert st.dsr(x, proby, 1000) < st.dsr(x, proby, 100) < st.dsr(x, proby, 10)


def test_obsuniecie_i_tygodniowe():
    assert st.obsuniecie(np.array([1.0, -2, 1, -2, 5])) == 3 and st.obsuniecie(np.array([-1.0, -1])) == 2
    assert list(st.tygodniowe(np.array([1.0, 2, -1]), np.array([5, 5, 7]), 4, 7)) == [0, 3, 0, -1]


def test_mozliwe_obsuniecie_na_prostych_przypadkach():
    r = np.array([1.0, -2, 1])
    assert st.mozliwe_obsuniecie(r, np.array([7, 7, 7]), 7, 7) == {"mediana": 2.0, "p95": 2.0}
    assert st.mozliwe_obsuniecie(np.ones(5), np.arange(5), 0, 4) == {"mediana": 0.0, "p95": 0.0}
    assert st.mozliwe_obsuniecie(-np.ones(5), np.arange(5), 0, 4) == {"mediana": 5.0, "p95": 5.0}
    # Two years with a single losing week: no order of weeks makes the fall any deeper.
    assert st.mozliwe_obsuniecie(np.array([-1.0]), np.array([50]), 0, 103) == {"mediana": 1.0, "p95": 1.0}


def test_kiedy_przestac():
    assert st.prog_przerwania(-np.ones(3), np.arange(3), 0, 2, tygodni=4) == 4.0
    # The test had one bad week; the year ahead may have two of them in a row.
    assert st.prog_przerwania(np.array([-1.0]), np.array([5]), 0, 9, tygodni=10) > 1.0


def test_dlugosc_serii_jak_w_pakiecie_arch():
    x = np.random.default_rng(0).standard_normal(418)
    y = x.copy()
    for i in range(1, 418):
        y[i] = 0.4 * y[i - 1] + x[i]
    assert st.dlugosc_serii(y) == pytest.approx(5.8124, abs=1e-4)
    assert st.dlugosc_serii(x) == pytest.approx(1.0452, abs=1e-4)
    assert st.dlugosc_serii(np.zeros(418)) == 1.0


def test_przedzial_z_serii_tygodni():
    """Chains of one week are the usual bootstrap; with a memory between weeks the interval has to widen."""
    x = np.random.default_rng(0).standard_normal(418)
    y = x.copy()
    for i in range(1, 418):
        y[i] = 0.4 * y[i - 1] + x[i]
    t = np.arange(418)

    def szer(n):
        return n.do - n.od

    zwykly = szer(st.bootstrap(y, t, 0, 417, probki=10_000))
    assert szer(st.bootstrap_seriami(y, t, 0, 417, dlugosc=1)) == pytest.approx(zwykly, rel=0.05)
    assert szer(st.bootstrap_seriami(y, t, 0, 417)) > 1.2 * zwykly


def test_p_nie_zalezy_od_ziarna():
    """With 10,000 samples the corrected p of this result went from below 5% to above it."""
    g = np.random.default_rng(3)
    r = g.standard_normal(418)
    r += 0.153 - r.mean()
    p = [27 * st.bootstrap(r, np.arange(418), 0, 417, ziarno=z).p for z in range(4)]
    assert min(p) > 0.005 and max(p) - min(p) < 2 * st.blad_p(np.mean(p), 27) < 0.03
    assert st.blad_p(27 * 0.00185, 27, 10_000) == pytest.approx(0.032, abs=0.001)


def test_sciagniecie_do_pozostalych():
    w = st.sciagnij(np.array([0.0, 0.1, 0.2, 0.5]), np.full(4, 0.1))
    assert w == pytest.approx([0.0429, 0.1214, 0.2, 0.4357], abs=1e-4)
    assert st.sciagnij(np.full(5, 0.1), np.full(5, 0.1)) == pytest.approx(np.full(5, 0.1))


def test_mozliwe_obsuniecie_zgadza_sie_z_liczeniem_transakcja_po_transakcji():
    g = np.random.default_rng(4)
    tydzien = np.sort(g.integers(0, 30, 80))
    r = np.where(g.random(80) < 0.4, 1.7, -1.0)
    los = np.random.default_rng(9).permuted(np.tile(np.arange(30), (400, 1)), axis=1)
    wprost = [st.obsuniecie(np.concatenate([r[tydzien == t] for t in x])) for x in los]
    w = st.mozliwe_obsuniecie(r, tydzien, 0, 29, ziarno=9, probki=400)
    assert (w["mediana"], w["p95"]) == pytest.approx(tuple(np.quantile(wprost, [0.5, 0.95])))
