"""Guard against knowledge from the future.

The strategy is built again on data cut at chosen moments. Whatever it claimed to know by then has
to come out the same. A strategy that peeks at an open candle or a later swing fails here, and
no result is produced.
"""

from __future__ import annotations

import hashlib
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
PELNE = 3  # cuts and touches of every version built from raw M1, to check the shortcut itself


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
    elif not _te_same_wyjscia(
        pelny.za_swingiem or Wyjscia.brak(), uciety.za_swingiem or Wyjscia.brak(), chwila
    ):
        co = "poziomy SL za swingiem"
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


# Made-up touch minutes: how far beyond the level they go (part of the price, 0 = one pip), whether they
# close back where they began and how far they run the other way first (a new high before a long fills).
DOTYKI = ((0.0, True, 0.0), (0.0, False, 0.0), (0.02, True, 0.0), (0.0, True, 0.02))


def _z_dotykiem(
    d: DaneM1, t: int, limit: float, kier: int, gleboko: float, wraca: bool, przeciw: float
) -> DaneM1:
    """`d`: data known at `t`; adds one made-up minute that touches the level."""
    o = float(d.c[-1])
    dalej = limit - kier * max(d.pip, gleboko * limit)
    wprzod = o + kier * przeciw * limit
    h, l, c = max(o, dalej, wprzod), min(o, dalej, wprzod), o if wraca else dalej

    def dopisz(x: np.ndarray, v: float | bool) -> np.ndarray:
        return np.append(x, np.array([v], x.dtype))

    return replace(
        d, t=dopisz(d.t, t), o=dopisz(d.o, o), h=dopisz(d.h, h), l=dopisz(d.l, l), c=dopisz(d.c, c),
        zakaz=dopisz(d.zakaz, False), wiedza_do=t + 60,
    )  # fmt: skip


def _chwile(p: Plan) -> dict[str, np.ndarray]:
    """Moments when something claims to become known: the places where a peek has to show."""
    zdarzenia = {"sygnal": p.sygnaly}
    zdarzenia |= {f"kontekst {i}": z for i, z in enumerate(p.konteksty)}
    zdarzenia |= {f"potwierdzenie {i}": z for i, z in enumerate(p.potwierdzenia)}
    w = p.wyjscia
    zmiana = np.zeros(len(w.znane), bool)
    for x in (w.long, w.short, np.nan_to_num(w.sl_long, nan=-1.0), np.nan_to_num(w.sl_short, nan=-1.0)):
        zmiana |= np.diff(x.astype(float), prepend=x[:1].astype(float)) != 0
    return {
        "zlecenia": _znane_od(p.zlecenia),
        **{k: z.znane for k, z in zdarzenia.items()},
        **{f"{k}, koniec": z.niewazne[z.niewazne < NIGDY] for k, z in zdarzenia.items()},
        "wyjscia": w.znane[zmiana],
        **({"za swingiem": p.za_swingiem.znane} if p.za_swingiem else {}),
    }


def _kolejnosc(ziarno: int, nazwa: str, *klucze: np.ndarray) -> np.ndarray:
    """Random order of the rows of `klucze`, the same for a row whatever stands next to it.

    Taking the first n is a fair draw from any set, and versions that have a row in common usually draw
    it together. That saves work and takes no check away from what only one of them has.
    """
    x = np.frombuffer(hashlib.blake2b(f"{ziarno}|{nazwa}".encode(), digest_size=8).digest(), np.uint64)
    for k in klucze:  # splitmix64
        x = (x ^ np.ascontiguousarray(k).view(np.uint64)) + np.uint64(0x9E3779B97F4A7C15)
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return np.argsort(x, kind="stable")


@dataclass(frozen=True)
class Wersja:
    """One version of a strategy: its plan on all data and the way to build it again."""

    plan: Plan
    buduj: Callable[[Rynek], Plan]
    kroki: Collection[int] = (3600,)  # candle lengths it uses, in seconds


def wersje(strategie: Iterable[Strategia], rynek: Rynek) -> list[Wersja]:
    return [Wersja(zbuduj(s, rynek), partial(zbuduj, s), s.kroki) for s in strategie]


def _chwile_wersji(w: Sequence[Wersja], m1: DaneM1, ile: int, gesto: int, ziarno: int) -> dict[int, set[int]]:
    """Moment -> versions checked then. A version gets the same moments as if it were alone."""
    kogo: dict[int, set[int]] = defaultdict(set)
    for i, x in enumerate(w):
        for nazwa, zrodlo in _chwile(x.plan).items():
            z = np.unique(zrodlo[(zrodlo <= m1.wiedza_do) & (zrodlo > m1.t[0])])
            for t in z[_kolejnosc(ziarno, nazwa, z)[:ile]]:
                kogo[int(t)].add(i)
    para = list(m1.para.encode())  # each pair looks elsewhere, so that five pairs see more than one
    for t in m1.t[np.random.default_rng([ziarno, *para]).integers(0, len(m1), ile)]:
        kogo[int(t)] |= set(range(len(w)))
    # Besides its own candles also every hour, to see inside H4 and D.
    kroki = [{*x.kroki, min(*x.kroki, 3600)} for x in w]
    for krok in sorted(set().union(*kroki)):
        zamkniecia = np.unique(poczatek_swiecy(m1.t, krok))
        od = int(np.random.default_rng([ziarno, krok, *para]).integers(0, max(1, len(zamkniecia) - gesto)))
        for t in zamkniecia[od : od + gesto]:
            kogo[int(t)] |= {i for i, k in enumerate(kroki) if krok in k}
    return kogo


def _dotyki(w: Sequence[Wersja], ile: int, ziarno: int) -> dict[tuple[int, float, int], dict[int, int]]:
    """Order at a level (minute, level, direction) -> its number in every version checked there."""
    kogo: dict[tuple[int, float, int], dict[int, int]] = defaultdict(dict)
    for i, x in enumerate(w):
        z = x.plan.zlecenia
        nr = np.flatnonzero(~np.isnan(z.limit))
        for a in nr[_kolejnosc(ziarno, "dotyk", z.gotowe[nr], z.limit[nr], z.kier[nr])[:ile]]:
            kogo[int(z.gotowe[a]), float(z.limit[a]), int(z.kier[a])][i] = int(a)
    return kogo


def _z_surowych(kto: Sequence[Collection[int]]) -> list[bool]:
    """Which checks start from raw minutes: every version needs `PELNE` of them."""
    mial: dict[int, int] = defaultdict(int)
    w = []
    for wersje_tu in kto:
        w.append(any(mial[i] < PELNE for i in wersje_tu))
        for i in wersje_tu:
            mial[i] += w[-1]
    return w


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

    Versions of one strategy share most of their blocks, so moments that several of them have drawn are
    checked together and every block is computed there once.
    `czesc`: (i, n) does every n-th check, starting from the i-th. All n parts together are the whole.
    """
    m1 = rynek.m1
    if not len(m1) or not w:
        return
    nr, z_ilu = czesc
    kogo = _chwile_wersji(w, m1, ile, gesto, ziarno)
    chwile = np.array(sorted(kogo), np.int64)
    kolej = [int(t) for t in chwile[_kolejnosc(ziarno, "kolej", chwile)]]
    for t, surowe in list(zip(kolej, _z_surowych([kogo[t] for t in kolej]), strict=True))[nr::z_ilu]:
        r = Rynek(m1.do(t)) if surowe else rynek.do(t)
        for i in sorted(kogo[t]):
            _porownaj(w[i].plan, w[i].buduj(r), t)
    dotyki = _dotyki(w, ile, ziarno)
    for ((t, limit, kier), zlecenia), surowe in list(
        zip(dotyki.items(), _z_surowych([*dotyki.values()]), strict=True)
    )[nr::z_ilu]:
        znane = m1.do(t) if surowe else rynek.do(t).m1
        for dotyk in DOTYKI:
            r = Rynek(_z_dotykiem(znane, t, limit, kier, *dotyk))
            for i, a in zlecenia.items():
                _porownaj_dotyk(w[i], r, a, t)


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
