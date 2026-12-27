"""Guard against knowledge from the future.

The strategy is built again on data cut at chosen moments. Whatever it claimed to know by then has
to come out the same. A strategy that peeks at an open candle or a later swing fails here, and
no result is produced.
"""

from __future__ import annotations

from dataclasses import fields, replace

import numpy as np

from .czas import tekst_ny
from .silnik import Wyjscia, Zlecenia
from .silnik.zlecenia import NIGDY
from .strategia import Budowniczy, Plan
from .swiece import DaneM1

# A peek at an open candle often guesses right, so one check catches it only about every third
# time. With 24 checks the chance of missing it is below 1 in 1000.
KONTROLE = 24


class CzytaPrzyszlosc(Exception):
    pass


def _znane_od(z: Zlecenia) -> np.ndarray:
    # A touch is a fact only after its minute closes; the level itself is checked separately.
    return z.gotowe + np.where(np.isnan(z.limit), 0, 60)


def _tabela(z: Zlecenia, chwila: int) -> np.ndarray:
    w = z.wybierz(_znane_od(z) <= chwila)
    kol = [getattr(w, p.name).astype(np.float64) for p in fields(w) if p.name != "niewazne_od"]
    kol.append(np.where(w.niewazne_od > chwila, NIGDY, w.niewazne_od).astype(np.float64))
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


def _z_dotykiem(m1: DaneM1, t: int, limit: float, kier: int) -> DaneM1:
    """Data known at `t` plus one made-up minute that only reaches the level."""
    d = m1.do(t)
    o = float(d.c[-1])
    dalej = limit - kier * m1.pip
    h, l = max(o, dalej), min(o, dalej)

    def dopisz(x: np.ndarray, v: float | bool) -> np.ndarray:
        return np.append(x, np.array([v], x.dtype))

    return replace(
        d, t=dopisz(d.t, t), o=dopisz(d.o, o), h=dopisz(d.h, h), l=dopisz(d.l, l), c=dopisz(d.c, o),
        zakaz=dopisz(d.zakaz, False), wiedza_do=t + 60,
    )  # fmt: skip


def sprawdz(buduj: Budowniczy, m1: DaneM1, pelny: Plan, *, ile: int = KONTROLE, ziarno: int = 0) -> None:
    """Raises `CzytaPrzyszlosc`. Checks moments when orders appear, when events appear and random ones."""
    if not len(m1):
        return
    g = np.random.default_rng(ziarno)
    chwile: list[int] = []
    for zrodlo in (_znane_od(pelny.zlecenia), pelny.sygnaly.znane, m1.t):
        x = zrodlo[zrodlo <= m1.wiedza_do]
        if len(x):
            chwile += [int(v) for v in g.choice(x, min(len(x), max(1, ile // 3)), replace=False)]
    for chwila in sorted(set(chwile)):
        _porownaj(pelny, buduj(m1.do(chwila)), chwila)
    z = pelny.zlecenia
    z_poziomu = np.flatnonzero(~np.isnan(z.limit))
    for a in g.choice(z_poziomu, min(len(z_poziomu), max(1, ile // 3)), replace=False):
        t = int(z.gotowe[a])
        proba = buduj(_z_dotykiem(m1, t, float(z.limit[a]), int(z.kier[a]))).zlecenia
        # The order has to follow from the level alone, not from how the real minute went.
        takie = (proba.gotowe == t) & (proba.limit == z.limit[a]) & (proba.kier == z.kier[a])
        takie &= np.isclose(proba.sl, z.sl[a], 0, 1e-12) & np.isclose(
            proba.tp1, z.tp1[a], 0, 1e-12, equal_nan=True
        )
        if not takie.any():
            raise CzytaPrzyszlosc(
                f"Zlecenie na poziomie z {tekst_ny(t)} (NY) używa poziomu, który nie był wcześniej znany. "
                "Wynik nie został policzony."
            )
