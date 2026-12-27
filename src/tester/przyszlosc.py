"""Guard against knowledge from the future.

The strategy is built again on data cut at chosen moments. Whatever it claimed to know by then has
to come out the same. A strategy that peeks at an open candle or a later swing fails here, and
no result is produced.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import fields, replace

import numpy as np

from .czas import poczatek_swiecy, tekst_ny
from .silnik import Wyjscia, Zlecenia
from .silnik.stale import NIGDY
from .strategia import Budowniczy, Plan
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


def _z_dotykiem(m1: DaneM1, t: int, limit: float, kier: int, gleboko: float, wraca: bool) -> DaneM1:
    """Data known at `t` plus one made-up minute that touches the level."""
    d = m1.do(t)
    o = float(d.c[-1])
    dalej = limit - kier * max(m1.pip, gleboko * limit)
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


def sprawdz(
    buduj: Budowniczy,
    m1: DaneM1,
    pelny: Plan,
    *,
    szybko: Callable[[int], Plan] | None = None,
    ile: int = KONTROLE,
    gesto: int = GESTO,
    kroki: Collection[int] = (3600,),
    ziarno: int = 0,
) -> None:
    """Raises `CzytaPrzyszlosc`. `szybko`: the same plan at a moment, built from ready candles.

    `kroki`: candle lengths used by the strategy, in seconds.
    """
    if not len(m1):
        return
    g = np.random.default_rng(ziarno)
    chwile: set[int] = set()
    for zrodlo in _chwile(pelny):
        x = np.unique(zrodlo[(zrodlo <= m1.wiedza_do) & (zrodlo > m1.t[0])])
        chwile |= {int(v) for v in g.choice(x, min(len(x), ile), replace=False)}
    chwile |= {int(v) for v in m1.t[g.integers(0, len(m1), ile)]}
    # Besides its own candles also every hour, to see inside H4 and D.
    for krok in {*kroki, min(*kroki, 3600)}:
        zamkniecia = np.unique(poczatek_swiecy(m1.t, krok))
        od = int(g.integers(0, max(1, len(zamkniecia) - gesto)))
        chwile |= {int(v) for v in zamkniecia[od : od + gesto]}
    kolejne = g.permutation(sorted(chwile))
    for i, chwila in enumerate(int(v) for v in kolejne):
        plan = szybko(chwila) if szybko and i >= PELNE else buduj(m1.do(chwila))
        _porownaj(pelny, plan, chwila)
    z = pelny.zlecenia
    z_poziomu = np.flatnonzero(~np.isnan(z.limit))
    for a in g.choice(z_poziomu, min(len(z_poziomu), ile), replace=False):
        t = int(z.gotowe[a])
        # Every field has to follow from what was known before the minute, not from how it went.
        # An invalidation that comes later is not known yet in either version.
        wzor = _tabela(z.wybierz(np.array([a])), t + 60, od_kiedy=t)
        for gleboko, wraca in DOTYKI:
            proba = buduj(_z_dotykiem(m1, t, float(z.limit[a]), int(z.kier[a]), gleboko, wraca)).zlecenia
            inne = _tabela(proba, t + 60, od_kiedy=t)
            if np.isclose(inne, wzor, 0, 1e-12, equal_nan=True).all(axis=1).any():
                continue
            raise CzytaPrzyszlosc(
                f"Zlecenie na poziomie z {tekst_ny(t)} (NY) używa czegoś, co nie było wcześniej znane. "
                "Wynik nie został policzony."
            )
