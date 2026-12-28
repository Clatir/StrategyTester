"""What one process does for the search: the future guard for chosen configurations and results by week."""

from __future__ import annotations

import time
from collections.abc import Sequence
from functools import lru_cache

import numpy as np

from ..licznik import Proba
from ..ocena import tygodnie
from ..pracownik import Kontrola, Zrodlo, _dane, skontroluj
from ..przebieg import policz_pare, skrot_danych
from ..przyszlosc import CzytaPrzyszlosc
from ..silnik import Koszty, Tasma
from ..strategia import Rynek, Strategia, wczytaj
from ..swiece import DaneM1
from .umowa import Konfiguracja


def _cechy(s: Strategia) -> set[tuple]:
    """Everything that decides about the orders of a strategy, piece by piece.

    Hours, days and holding are missing on purpose: only the engine reads them, minute by minute, so the
    guard would compare the very same orders again.
    """
    w: set[tuple] = {("waznosc", s.waznosc)}
    for nazwa, poziom in (("sl", s.sl), ("tp", s.tp)):
        w |= {(nazwa, k, v) for k, v in poziom.items()}
    for rola, warunki in (("k", s.kontekst), ("s", (s.sygnal,)), ("p", s.potwierdzenie)):
        w.add((rola, len(warunki)))
        for x in warunki:
            w |= {(rola, x.klocek.id, x.interwal)}
            w |= {(rola, x.klocek.id, k, repr(v)) for k, v in x.ustawienia.items()}
    return w


def przedstawiciele(
    plan: Sequence[Konfiguracja], wczesniej: Sequence[Konfiguracja] = ()
) -> list[tuple[Konfiguracja, str]]:
    """A few configurations in which every value of every setting and every block comes up, each with a pair.

    Counted separately for every basic strategy. `wczesniej`: configurations checked before, together with
    their representatives; what came up there does not need another check.
    """
    grupy = []
    for nr in dict.fromkeys(k.podstawa for k in plan):
        moje, dawne = (
            [(k, _cechy(wczytaj(k.definicja))) for k in x if k.podstawa == nr] for x in (plan, wczesniej)
        )
        if brak := set().union(*(c for _, c in moje)).difference(*(c for _, c in dawne)):
            grupy.append(_pokryj(moje, brak))

    def para(k: Konfiguracja, grupa: int, i: int) -> str:
        # Versions of one strategy have most blocks in common, and on one pair these are computed once. Only
        # when there are fewer strategies than pairs, each of them goes to several.
        na_ile = max(1, len(k.pary) // len(grupy))
        return k.pary[(grupa * na_ile + i % na_ile) % len(k.pary)]

    return [(k, para(k, nr, i)) for nr, g in enumerate(grupy) for i, k in enumerate(g)]


def _pokryj(z_czego: list[tuple[Konfiguracja, set]], brak: set) -> list[Konfiguracja]:
    w = []
    while brak:
        k, cechy = max(z_czego, key=lambda x: len(x[1] & brak))  # of equal ones the first
        brak = brak - cechy
        w.append(k)
    return w


def skontroluj_paczke(zrodlo: Zrodlo, k: Kontrola) -> str:
    """Raises `CzytaPrzyszlosc` with the name of the strategy. Returns the fingerprint of the candles."""
    try:
        return skontroluj(zrodlo, k)
    except CzytaPrzyszlosc as e:
        raise CzytaPrzyszlosc(f"Strategia „{k.definicje[0]['nazwa']}”: {e}") from e


@lru_cache(1)  # one pair takes hundreds of megabytes
def _swiece(zrodlo: Zrodlo, para: str, do: int, odcisk: str) -> tuple[DaneM1, Tasma, str]:
    """Kept between tasks. `odcisk`: of the files, because the same source may read newer prices later."""
    m1 = _dane(zrodlo, para, do)
    return m1, Tasma.z(m1), skrot_danych(m1)


def zwolnij() -> None:
    _swiece.cache_clear()
    time.sleep(0.05)  # nobody can address one process, so a busy one leaves the next such task to the others


def policz_paczke(
    zrodlo: Zrodlo, para: str, konfiguracje: Sequence[Konfiguracja], proby: Sequence[Proba], koszty: Koszty,
    od: int, do: int, odcisk: str = "",
) -> dict:  # fmt: skip
    """Results of configurations on one pair, in rows. The guard has passed their representatives.

    Blocks with the same settings are computed once per call, so similar configurations should come together.
    """
    m1, tasma, dane = _swiece(zrodlo, para, do, odcisk)
    rynek = Rynek(m1)
    od_tyg, do_tyg = (int(x) for x in tygodnie(np.array([od, do - 1])))
    ile_k, ile_t = len(konfiguracje), do_tyg - od_tyg + 1
    suma, ile = np.zeros((ile_k, ile_t)), np.zeros((ile_k, ile_t), np.int32)
    kwadraty, trafne = np.zeros(ile_k), np.zeros(ile_k, np.int64)
    for i, (k, q) in enumerate(zip(konfiguracje, proby, strict=True)):
        x = policz_pare(
            wczytaj(k.definicja), m1, koszty, proba=q, rynek=rynek, tasma=tasma, od=od, dane=dane, straznik=False,
        ).transakcje  # fmt: skip
        t = tygodnie(x.wejscie_t) - od_tyg
        suma[i], ile[i] = np.bincount(t, x.r, ile_t), np.bincount(t, minlength=ile_t)
        kwadraty[i], trafne[i] = (x.r**2).sum(), (x.r > 0).sum()
    return {"dane": dane, "suma": suma, "ile": ile, "kwadraty": kwadraty, "trafne": trafne}
