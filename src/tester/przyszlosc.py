"""Guard against knowledge from the future.

The strategy is built again on data cut at chosen moments. Whatever it claimed to know by then has
to come out the same. A strategy that peeks at an open candle or a later swing fails here, and
no result is produced.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, fields, replace
from functools import partial

import numpy as np

from .czas import poczatek_swiecy, tekst_ny
from .silnik import Wyjscia, Zlecenia
from .silnik.stale import NIGDY
from .strategia import Plan, Rynek, Strategia, zbuduj
from .swiece import DaneM1

# Checks per source of moments. A peek at an open candle guesses right about two times in three,
# so 24 checks miss it less than once in 10 000 runs. A slow state (daily trend read a few hours
# early) guesses right in 90% of cases: 8% per pair, below 1 in 100 000 for five pairs together.
KONTROLE = 24
# Consecutive candle closes checked one after another, for every interval of the strategy. A signal that later disappears is missing from the
# full plan, so only cuts right after it can show it. Every block is also tested this way at every
# single candle in tests/klocki/test_wiedza.py.
GESTO = 48
PELNE = 3  # cuts repeated from raw M1, to check the shortcut itself


class CzytaPrzyszlosc(Exception):
    pass


def _znane_od(z: Zlecenia) -> np.ndarray:
    # A touch is a fact only after its minute closes; the level itself is checked separately.
    return z.gotowe + np.where(np.isnan(z.limit), 0, 60)


def _tabela(z: Zlecenia, chwila: int, od_kiedy: int | None = None) -> np.ndarray:
    """Orders known at `chwila`; invalidations later than `od_kiedy` are treated as unknown."""
    kres = chwila if od_kiedy is None else od_kiedy
    w = z.wybierz(_znane_od(z) <= chwila)
    kol = [getattr(w, p.name).astype(np.float64) for p in fields(w) if p.name != "niewazne_od"]
    kol.append(np.where(w.niewazne_od > kres, NIGDY, w.niewazne_od).astype(np.float64))
    t = np.stack(kol, 1)
    return t[np.lexsort(np.nan_to_num(t, nan=-1.0).T[::-1])]


def _te_same_wyjscia(a: Wyjscia, b: Wyjscia, chwila: int) -> bool:
    x, y = a.znane <= chwila, b.znane <= chwila
    return all(
        np.array_equal(u[x], v[y], equal_nan=u.dtype.kind == "f")
        for u, v in ((getattr(a, p.name), getattr(b, p.name)) for p in fields(Wyjscia))
    )


def _porownaj(pelny: Plan, uciety: Plan, chwila: int) -> None:
    if not np.array_equal(_tabela(pelny.zlecenia, chwila), _tabela(uciety.zlecenia, chwila), equal_nan=True):
        co = "zlecenia"
    elif not _te_same_wyjscia(pelny.wyjscia, uciety.wyjscia, chwila):
        co = "wyjścia"
    elif not all(
        a.rowne_do(b, chwila)
        for a, b in zip(
            (pelny.sygnaly, *pelny.konteksty, *pelny.potwierdzenia),
            (uciety.sygnaly, *uciety.konteksty, *uciety.potwierdzenia),
            strict=True,
        )
    ):
        co = "zdarzenia klocków"
    else:
        return
    raise CzytaPrzyszlosc(
        f"Strategia korzysta z wiedzy z przyszłości: {co} znane do {tekst_ny(chwila)} (NY) wyglądają inaczej, "
        "gdy dane kończą się w tej chwili. Wynik nie został policzony."
    )


# Made-up touch minutes: how far beyond the level they go (part of the price, 0 = one pip) and
# whether they close back where they began.
DOTYKI = ((0.0, True), (0.0, False), (0.02, True))


def _z_dotykiem(d: DaneM1, t: int, limit: float, kier: int, gleboko: float, wraca: bool) -> DaneM1:
    """`d`: data known at `t`; adds one made-up minute that touches the level."""
    o = float(d.c[-1])
    dalej = limit - kier * max(d.pip, gleboko * limit)
    h, l, c = max(o, dalej), min(o, dalej), o if wraca else dalej

    def dopisz(x: np.ndarray, v: float | bool) -> np.ndarray:
        return np.append(x, np.array([v], x.dtype))

    return replace(
        d, t=dopisz(d.t, t), o=dopisz(d.o, o), h=dopisz(d.h, h), l=dopisz(d.l, l), c=dopisz(d.c, c),
        zakaz=dopisz(d.zakaz, False), wiedza_do=t + 60,
    )  # fmt: skip


def _chwile(p: Plan) -> list[np.ndarray]:
    """Moments when something claims to become known: the places where a peek has to show."""
    zdarzenia = (p.sygnaly, *p.konteksty, *p.potwierdzenia)
    w = p.wyjscia
    zmiana = np.zeros(len(w.znane), bool)
    for x in (w.long, w.short, np.nan_to_num(w.sl_long, nan=-1.0), np.nan_to_num(w.sl_short, nan=-1.0)):
        zmiana |= np.diff(x.astype(float), prepend=x[:1].astype(float)) != 0
    return [
        _znane_od(p.zlecenia), *(z.znane for z in zdarzenia), *(z.niewazne[z.niewazne < NIGDY] for z in zdarzenia),
        w.znane[zmiana],
    ]  # fmt: skip


@dataclass(frozen=True)
class Wersja:
    """One version of a strategy: its plan on all data and the way to build it again."""

    plan: Plan
    buduj: Callable[[Rynek], Plan]
    kroki: Collection[int] = (3600,)  # candle lengths it uses, in seconds


def wersje(strategie: Iterable[Strategia], rynek: Rynek) -> list[Wersja]:
    return [Wersja(zbuduj(s, rynek), partial(zbuduj, s), s.kroki) for s in strategie]


def _losuj(kogo: dict[int, set[int]], nr: int, skad: np.ndarray, ile: int, g: np.random.Generator) -> None:
    """Gives version `nr` its `ile` moments from `skad`, first those that only other versions have.

    What it has already drawn elsewhere is not counted again, so it gets as many as if it were alone.
    """
    cudze = np.isin(skad, [t for t, x in kogo.items() if nr not in x])
    stare = g.choice(skad[cudze], min(int(cudze.sum()), ile), replace=False)
    nowe = g.choice(skad[~cudze], min(int((~cudze).sum()), ile - len(stare)), replace=False)
    for t in (*stare, *nowe):
        kogo[int(t)].add(nr)


def _chwile_wersji(
    w: Sequence[Wersja], m1: DaneM1, ile: int, gesto: int, g: np.random.Generator
) -> dict[int, set[int]]:
    """Moment -> versions checked then."""
    kogo: dict[int, set[int]] = defaultdict(set)
    for i, x in enumerate(w):
        for zrodlo in _chwile(x.plan):
            _losuj(kogo, i, np.unique(zrodlo[(zrodlo <= m1.wiedza_do) & (zrodlo > m1.t[0])]), ile, g)
    for t in m1.t[g.integers(0, len(m1), ile)]:
        kogo[int(t)] |= set(range(len(w)))
    # Besides its own candles also every hour, to see inside H4 and D.
    kroki = [{*x.kroki, min(*x.kroki, 3600)} for x in w]
    for krok in sorted(set().union(*kroki)):
        zamkniecia = np.unique(poczatek_swiecy(m1.t, krok))
        od = int(g.integers(0, max(1, len(zamkniecia) - gesto)))
        for t in zamkniecia[od : od + gesto]:
            kogo[int(t)] |= {i for i, k in enumerate(kroki) if krok in k}
    return kogo


def sprawdz(
    w: Sequence[Wersja],
    rynek: Rynek,
    *,
    ile: int = KONTROLE,
    gesto: int = GESTO,
    ziarno: int = 0,
    czesc: tuple[int, int] = (0, 1),
) -> None:
    """Raises `CzytaPrzyszlosc` when any of the versions knows the future.

    Versions of one strategy share most of their blocks, so they are checked at the same moments and
    every block is computed there once. Each version still gets as many checks as if it were alone.
    `czesc`: (i, n) does every n-th check, starting from the i-th. All n parts together are the whole.
    """
    m1 = rynek.m1
    if not len(m1) or not w:
        return
    nr, z_ilu = czesc
    g = np.random.default_rng(ziarno)
    kogo = _chwile_wersji(w, m1, ile, gesto, g)
    for i, chwila in list(enumerate(int(v) for v in g.permutation(sorted(kogo))))[nr::z_ilu]:
        r = rynek.do(chwila) if i >= PELNE else Rynek(m1.do(chwila))
        for x in sorted(kogo[chwila]):
            _porownaj(w[x].plan, w[x].buduj(r), chwila)
    dotyki = _dotyki(w, ile, g)
    for i, ((t, limit, kier), zlecenia) in list(enumerate(dotyki.items()))[nr::z_ilu]:
        znane = rynek.do(t).m1 if i >= PELNE else m1.do(t)
        for gleboko, wraca in DOTYKI:
            r = Rynek(_z_dotykiem(znane, t, limit, kier, gleboko, wraca))
            for x, a in zlecenia.items():
                _porownaj_dotyk(w[x], r, a, t)


def _dotyki(
    w: Sequence[Wersja], ile: int, g: np.random.Generator
) -> dict[tuple[int, float, int], dict[int, int]]:
    """Order at a level (minute, level, direction) -> its number in every version checked there."""
    kogo: dict[tuple[int, float, int], dict[int, int]] = {}
    for i, x in enumerate(w):
        z = x.plan.zlecenia
        moje = {(int(z.gotowe[a]), float(z.limit[a]), int(z.kier[a])): int(a) for a in np.flatnonzero(~np.isnan(z.limit))}  # fmt: skip
        stare = [k for k in kogo if k in moje]
        nowe = [k for k in moje if k not in kogo]
        for k in stare[:ile]:
            kogo[k][i] = moje[k]
        for j in g.choice(len(nowe), min(len(nowe), max(0, ile - len(stare))), replace=False):
            kogo[nowe[j]] = {i: moje[nowe[j]]}
    return kogo


def _porownaj_dotyk(w: Wersja, r: Rynek, a: int, t: int) -> None:
    # Every field has to follow from what was known before the minute, not from how it went.
    # An invalidation that comes later is not known yet in either version.
    wzor = _tabela(w.plan.zlecenia.wybierz(np.array([a])), t + 60, od_kiedy=t)
    inne = _tabela(w.buduj(r).zlecenia, t + 60, od_kiedy=t)
    if not np.isclose(inne, wzor, 0, 1e-12, equal_nan=True).all(axis=1).any():
        raise CzytaPrzyszlosc(
            f"Zlecenie na poziomie z {tekst_ny(t)} (NY) używa czegoś, co nie było wcześniej znane. "
            "Wynik nie został policzony."
        )
