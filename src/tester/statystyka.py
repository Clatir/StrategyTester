"""Figures computed from trade results in R. Definitions: docs/protokol.md."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, e, log10, sqrt
from statistics import NormalDist

import numpy as np

# With 27 strategies the first one is judged by about 0.1% of the samples. Of 10,000 that is so few that
# the verdict would depend on the seed.
PROBKI = 100_000
PROBKI_OBOK = 10_000  # for figures next to the verdict
KROTKA_SERIA = 4.0  # weeks
PORCJA = 5000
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
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, *, ziarno: int = 0, probki: int = PROBKI_OBOK
) -> dict[str, float]:
    """Falls that the same weeks would give in another order: the median and the 95th percentile, in R.

    History shows one order of many. Whole weeks are shuffled, trades inside a week keep their order.
    """
    n = do - od + 1
    g = np.random.default_rng(ziarno)
    return _spadki(
        r, tydzien, od, do, lambda ile: g.permuted(np.broadcast_to(np.arange(n), (ile, n)), axis=1), probki
    )


def prog_przerwania(
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, *, ziarno: int = 0, probki: int = PROBKI_OBOK, tygodni: int = 52
) -> float:  # fmt: skip
    """Fall in R that the strategy, as it was in the test, goes beyond in one year of 20.

    Weeks are drawn with repetition: a year ahead may be worse than any year of the test.
    """
    g = np.random.default_rng(ziarno)
    return _spadki(r, tydzien, od, do, lambda ile: g.integers(0, do - od + 1, (ile, tygodni)), probki)["p95"]


def _spadki(
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, losuj: Callable[[int], np.ndarray], probki: int
) -> dict[str, float]:
    """Largest falls along sequences of weeks given by `losuj`."""
    n = do - od + 1
    kolej = np.argsort(tydzien, kind="stable")
    r, granice = r[kolej], np.searchsorted(tydzien[kolej], np.arange(od, do + 2))
    suma, dol, gora, wewnatrz = np.zeros((4, n))
    for i in range(n):
        k = np.r_[0.0, np.cumsum(r[granice[i] : granice[i + 1]])]
        suma[i], dol[i], gora[i], wewnatrz[i] = k[-1], k.min(), k.max(), obsuniecie(np.diff(k))
    wynik = []
    for ile in [500] * (probki // 500) + [probki % 500] * (probki % 500 > 0):
        x = losuj(ile)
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


@lru_cache(2)
def _losuj_tygodnie(tygodnie: int, probki: int, ziarno: int) -> np.ndarray:
    """How many times each week comes up in each sample. Weeks without trades are drawn too.

    Kept, because every strategy of a study is judged on the same weeks.
    """
    g = np.random.default_rng(ziarno)
    porcje = [min(PORCJA, probki - i) for i in range(0, probki, PORCJA)]
    w = [g.multinomial(tygodnie, np.full(tygodnie, 1 / tygodnie), size=k).astype(np.int16) for k in porcje]
    return np.concatenate(w)


@lru_cache(3)
def _losuj_seriami(tygodnie: int, probki: int, ziarno: int, seria: float) -> np.ndarray:
    """As above, but weeks come in runs of random length, `seria` on average (Politis, Romano 1994)."""
    g = np.random.default_rng(ziarno)
    n, w = tygodnie, []
    for i in range(0, probki, PROBKI_OBOK):
        k = min(PROBKI_OBOK, probki - i)
        nowa = g.random((k, n)) < 1 / seria
        nowa[:, 0] = True
        start = np.maximum.accumulate(np.where(nowa, np.arange(n), 0), axis=1)  # where the current run began
        x = (np.take_along_axis(g.integers(0, n, (k, n)), start, axis=1) + np.arange(n) - start) % n
        w.append(
            np.bincount((x + n * np.arange(k)[:, None]).ravel(), minlength=k * n)
            .reshape(k, n)
            .astype(np.int16)
        )
    return np.concatenate(w)


def _wagi(tygodnie: int, probki: int, ziarno: int, seria: float) -> np.ndarray:
    return (
        _losuj_seriami(tygodnie, probki, ziarno, seria)
        if seria > 1
        else _losuj_tygodnie(tygodnie, probki, ziarno)
    )


def _srednie(wagi: np.ndarray, suma: np.ndarray, ile: np.ndarray) -> np.ndarray:
    """Mean R in every sample; NaN when no trade came up."""
    x = np.c_[suma, ile]
    s, n = np.concatenate([wagi[i : i + PORCJA].astype(float) @ x for i in range(0, len(wagi), PORCJA)]).T
    return np.divide(s, n, out=np.full(len(s), np.nan), where=n > 0)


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
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, *, ziarno: int = 0, probki: int = PROBKI, seria: float = 1,
) -> Niepewnosc:  # fmt: skip
    """Mean R with an interval from whole weeks drawn with all pairs together, weeks `od`..`do`.

    `seria`: weeks drawn as one run, for trades that last longer than a week. A few long runs understate
    how far the mean can fall, and short ones cut the trades, so the more careful of both is taken.
    """
    if len(r) < 2:
        return Niepewnosc(float(r[0]) if len(r) else None, None, None, 1.0)
    suma, ile = _sumy(r, tydzien, od, do)
    return Niepewnosc(
        float(r.mean()),
        *_ostrozniej(
            _przedzial(_srednie(_wagi(len(suma), probki, ziarno, s), suma, ile)) for s in _serie(seria)
        ),
    )


def _serie(seria: float) -> tuple[float, ...]:
    return (seria, KROTKA_SERIA) if seria > KROTKA_SERIA else (seria,)


def _ostrozniej(przedzialy: Iterable[tuple[float, float, float]]) -> tuple[float, float, float]:
    od, do, p = zip(*przedzialy, strict=True)
    return min(od), max(do), max(p)


def dlugosc_serii(x: np.ndarray) -> float:
    """How many weeks to keep together when weeks may remember each other (Politis, White 2004)."""
    n, y = len(x), x - x.mean()
    k_n = max(5, int(log10(n)))
    maks = ceil(sqrt(n)) + k_n
    if n < maks + 2 or not y.any():
        return 1.0
    gamma = np.array([y[k:] @ y[: n - k] / n for k in range(maks + 1)])
    skala = [sqrt((y[k + 1 :] @ y[k + 1 :]) * (y[: n - k - 1] @ y[: n - k - 1])) for k in range(maks)]
    ro = np.abs(gamma[:maks] * n) / np.maximum(skala, 1e-12)
    male = ro < 2 * sqrt(log10(n) / n)
    m = next((k for k in range(maks - k_n + 1) if male[k : k + k_n].all()), None)
    ile = maks if m is None else min(2 * max(m, 1), maks)
    k = np.arange(1, ile + 1)
    h = np.where(k / ile <= 0.5, 1, 2 * (1 - k / ile))
    s2, g = gamma[0] + 2 * (h * gamma[k]).sum(), 2 * (h * k * gamma[k]).sum()
    return float(np.clip((g**2 / s2**2 * n) ** (1 / 3), 1, ceil(min(3 * sqrt(n), n / 3)))) if s2 else 1.0


def bootstrap_seriami(
    r: np.ndarray, tydzien: np.ndarray, od: int, do: int, *, ziarno: int = 0, probki: int = PROBKI_OBOK,
    dlugosc: float | None = None,
) -> Niepewnosc:  # fmt: skip
    """The same interval from chains of consecutive weeks (Politis, Romano 1994).

    Single weeks are drawn as if one said nothing about the next. When good and bad weeks come in runs,
    this interval is wider and the usual one was too narrow.
    """
    if len(r) < 2:
        return bootstrap(r, tydzien, od, do)
    suma, ile = _sumy(r, tydzien, od, do)
    wagi = _losuj_seriami(len(suma), probki, ziarno, dlugosc or max(4.0, dlugosc_serii(suma)))
    return Niepewnosc(float(r.mean()), *_przedzial(_srednie(wagi, suma, ile)))


def sciagnij(x: np.ndarray, blad: np.ndarray) -> np.ndarray:
    """Every mean pulled towards the rest, the more the less certain it is.

    The best of many results is partly luck. Random effects with the variance between strategies by
    DerSimonian and Laird (1986).
    """
    w = 1 / blad**2
    m = (w * x).sum() / w.sum()
    tau2 = max(0.0, ((w * (x - m) ** 2).sum() - (len(x) - 1)) / (w.sum() - (w**2).sum() / w.sum()))
    u = 1 / (blad**2 + tau2)
    srodek = (u * x).sum() / u.sum()
    return srodek + tau2 / (tau2 + blad**2) * (x - srodek)


def roznica(
    a: tuple[np.ndarray, np.ndarray], b: tuple[np.ndarray, np.ndarray], od: int, do: int, *, ziarno: int = 0,
    probki: int = PROBKI, seria: float = 1,
) -> Niepewnosc:  # fmt: skip
    """Mean of `a` minus mean of `b`, both (results, weeks), drawn with the same weeks."""
    if len(a[0]) < 2 or len(b[0]) < 2:
        return Niepewnosc(None, None, None, 1.0)
    (sa, na), (sb, nb) = _sumy(*a, od, do), _sumy(*b, od, do)

    def jeden(s: float) -> tuple[float, float, float]:
        w = _wagi(len(sa), probki, ziarno, s)
        return _przedzial(_srednie(w, sa, na) - _srednie(w, sb, nb), obie_strony=True)

    return Niepewnosc(float(a[0].mean() - b[0].mean()), *_ostrozniej(map(jeden, _serie(seria))))


def blad_p(p: float, rodzina: int, probki: int = PROBKI) -> float:
    """How far a p-value corrected for `rodzina` strategies may move only because other weeks were drawn."""
    q = p / rodzina / 2
    return NormalDist().inv_cdf(1 - ALFA / 2) * rodzina * 2 * sqrt(q * (1 - q) / probki)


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
