"""Figures computed from trade results in R. Definitions: docs/protokol.md."""

from __future__ import annotations

from dataclasses import dataclass
from math import e, sqrt
from statistics import NormalDist

import numpy as np

PROBKI = 10_000
UFNOSC = 0.95
ALFA = 1 - UFNOSC
GAMMA = 0.5772156649015329  # Euler-Mascheroni, from the expected maximum of N normal draws


def krzywa(r: np.ndarray) -> np.ndarray:
    return np.cumsum(r)


def obsuniecie(r: np.ndarray) -> float:
    """Largest fall of the cumulated result below its earlier peak, in R. Starts from 0R."""
    k = np.r_[0.0, np.cumsum(r)]
    return float((np.maximum.accumulate(k) - k).max())


def mozliwe_obsuniecie(
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, *, ziarno: int = 0, probki: int = PROBKI
) -> dict[str, float]:
    """Falls that the same weeks would give in another order: the median and the 95th percentile, in R.

    History shows one order of many. Whole weeks are drawn, trades inside a week keep their order.
    """
    n = do - od + 1
    kolej = np.argsort(tydzien, kind="stable")
    r, granice = r[kolej], np.searchsorted(tydzien[kolej], np.arange(od, do + 2))
    suma, dol, gora, wewnatrz = np.zeros((4, n))
    for i in range(n):
        k = np.r_[0.0, np.cumsum(r[granice[i] : granice[i + 1]])]
        suma[i], dol[i], gora[i], wewnatrz[i] = k[-1], k.min(), k.max(), obsuniecie(np.diff(k))
    g = np.random.default_rng(ziarno)
    wynik = []
    for ile in [500] * (probki // 500) + [probki % 500] * (probki % 500 > 0):
        x = g.integers(0, n, (ile, n))
        przed = np.cumsum(suma[x], axis=1) - suma[x]
        szczyt = np.maximum.accumulate(np.c_[np.zeros(ile), przed + gora[x]], axis=1)[:, :-1]
        wynik.append(np.maximum(szczyt - (przed + dol[x]), wewnatrz[x]).max(axis=1))
    return {k: float(v) for k, v in zip(("mediana", "p95"), np.quantile(np.concatenate(wynik), [0.5, 0.95]), strict=True)}  # fmt: skip


@dataclass(frozen=True)
class Niepewnosc:
    srednia: float | None
    od: float | None
    do: float | None
    p: float  # p <= 5% means the same as an interval above 0; for a difference: on either side of 0


def _losuj_tygodnie(tygodnie: int, probki: int, ziarno: int) -> np.ndarray:
    """How many times each week comes up in each sample. Weeks without trades are drawn too."""
    g = np.random.default_rng(ziarno)
    return g.multinomial(tygodnie, np.full(tygodnie, 1 / tygodnie), size=probki)


def _sumy(r: np.ndarray, tydzien: np.ndarray, od: int, do: int) -> tuple[np.ndarray, np.ndarray]:
    if len(tydzien) and (tydzien.min() < od or tydzien.max() > do):
        raise ValueError("Transakcja spoza okresu testu.")
    n = do - od + 1
    return np.bincount(tydzien - od, r, n), np.bincount(tydzien - od, minlength=n).astype(float)


def _przedzial(srednie: np.ndarray, *, obie_strony: bool = False) -> tuple[float, float, float]:
    x = srednie[~np.isnan(srednie)]
    od, do = np.quantile(x, [ALFA / 2, 1 - ALFA / 2])
    przeciw = int((x <= 0).sum())
    if obie_strony:
        przeciw = min(przeciw, int((x >= 0).sum()))
    return float(od), float(do), min(1.0, 2 * (1 + przeciw) / (1 + len(x)))


def bootstrap(
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, *, ziarno: int = 0, probki: int = PROBKI
) -> Niepewnosc:
    """Mean R with an interval from whole weeks drawn with all pairs together, weeks `od`..`do`."""
    if len(r) < 2:
        return Niepewnosc(float(r[0]) if len(r) else None, None, None, 1.0)
    suma, ile = _sumy(r, tydzien, od, do)
    w = _losuj_tygodnie(len(suma), probki, ziarno)
    with np.errstate(invalid="ignore"):
        srednie = (w @ suma) / (w @ ile)
    return Niepewnosc(float(r.mean()), *_przedzial(srednie))


def roznica(
    a: tuple[np.ndarray, np.ndarray], b: tuple[np.ndarray, np.ndarray], od: int, do: int, *, ziarno: int = 0,
    probki: int = PROBKI,
) -> Niepewnosc:  # fmt: skip
    """Mean of `a` minus mean of `b`, both (results, weeks), drawn with the same weeks."""
    if len(a[0]) < 2 or len(b[0]) < 2:
        return Niepewnosc(None, None, None, 1.0)
    (sa, na), (sb, nb) = _sumy(*a, od, do), _sumy(*b, od, do)
    w = _losuj_tygodnie(len(sa), probki, ziarno)
    with np.errstate(invalid="ignore"):
        d = (w @ sa) / (w @ na) - (w @ sb) / (w @ nb)
    return Niepewnosc(float(a[0].mean() - b[0].mean()), *_przedzial(d, obie_strony=True))


def holm(p: dict[str, float]) -> dict[str, float]:
    """Adjusted p-values: compare each with 5%."""
    w, biezace = {}, 0.0
    for i, k in enumerate(sorted(p, key=lambda k: (p[k], k))):
        biezace = max(biezace, min(1.0, (len(p) - i) * p[k]))
        w[k] = biezace
    return w


def tygodniowe(r: np.ndarray, tydzien: np.ndarray, od: int, do: int) -> np.ndarray:
    """Sum of R in every week of the period, zero in weeks without trades."""
    return _sumy(r, tydzien, od, do)[0]


def sharpe(x: np.ndarray) -> float:
    """Per observation, not annualised."""
    s = float(x.std(ddof=1)) if len(x) > 1 else 0.0
    return float(x.mean()) / s if s > 0 else 0.0


def dsr(x: np.ndarray, sharpe_prob: np.ndarray, proby: int) -> float | None:
    """Deflated Sharpe Ratio (Bailey, López de Prado 2014).

    Probability that the true Sharpe is above what the best of `proby` worthless trials would show.
    `sharpe_prob`: Sharpe ratios of the trials made, per observation.
    """
    if len(x) < 3 or len(sharpe_prob) < 2 or proby < 2 or x.std() == 0:
        return None
    n = NormalDist()
    prog = float(np.std(sharpe_prob, ddof=1)) * (
        (1 - GAMMA) * n.inv_cdf(1 - 1 / proby) + GAMMA * n.inv_cdf(1 - 1 / (proby * e))
    )
    z = (x - x.mean()) / x.std()
    return dsr_z_momentow(sharpe(x), prog, len(x), float((z**3).mean()), float((z**4).mean()))


def dsr_z_momentow(sr: float, prog: float, n: int, skosnosc: float, kurtoza: float) -> float:
    mianownik = 1 - skosnosc * sr + (kurtoza - 1) / 4 * sr**2
    return NormalDist().cdf((sr - prog) * sqrt(n - 1) / sqrt(max(mianownik, 1e-12)))
