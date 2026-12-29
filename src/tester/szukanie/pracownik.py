"""What one process does for the search: the future guard for chosen configurations and results by week."""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import replace
from functools import lru_cache

import numpy as np

from ..klocki import REJESTR
from ..licznik import Proba
from ..ocena import tygodnie
from ..pracownik import Kontrola, Zrodlo, _dane, skontroluj
from ..przebieg import policz_pare, skrot_danych
from ..przyszlosc import CzytaPrzyszlosc
from ..silnik import Koszty, Tasma
from ..strategia import Rynek, wczytaj
from ..swiece import DaneM1
from .umowa import Konfiguracja


def _klucz(warunek: dict) -> str:
    return json.dumps(warunek, sort_keys=True)


def _osobno(d: dict, rola: str) -> Iterator[tuple[str, dict]]:
    """(key, definition) for every block that `d` has in this role: the block with all its settings, alone.

    Blocks do not see each other, so one that is right alone is right in every configuration. The other way
    round it does not work: an added context may leave the signal without a single order at a level, and the
    guard would have nothing to look at.
    """
    sam = {**d, "kontekst": [], "potwierdzenie": [], "sl": {"typ": "sygnal"}, "tp": {"typ": "sygnal"}}
    if rola == "sygnal":
        yield _klucz(d["sygnal"]), sam
        return
    for x in d[rola]:
        ze_sygnalem = rola == "potwierdzenie" and REJESTR[x["klocek"]].wzgledem_sygnalu
        yield _klucz(x) + (d["sygnal"]["klocek"] if ze_sygnalem else ""), {**sam, rola: [x]}


def _laczenie(d: dict) -> set[tuple]:
    """Ways in which the pieces are put together. The code that does it is the same for all strategies."""
    kroczacy = d.get("zarzadzanie", {}).get("kroczacy", {})
    return {
        *((x, d[x]["typ"]) for x in ("sl", "tp")), *((x, len(d[x])) for x in ("kontekst", "potwierdzenie")),
        ("kroczacy", kroczacy.get("typ") == "swing"),  # its levels come from candles, the rest only from the price
    }  # fmt: skip


def do_kontroli(
    plan: Sequence[Konfiguracja], wczesniej: Sequence[Konfiguracja] = ()
) -> list[tuple[dict, str]]:
    """Definitions that the guard has to pass before the plan is counted, each with a pair.

    First whole strategies: the basic ones and as many as every way of putting the blocks together needs.
    Then every block with its settings alone. Hours, days and holding are missing on purpose: only the
    engine reads them, minute by minute. `wczesniej`: configurations checked before.
    """
    byly = {k.podstawa for k in wczesniej}
    pierwsze = {k.podstawa: k for k in reversed(plan) if k.podstawa not in byly}
    cale = [pierwsze[nr] for nr in sorted(pierwsze)]
    brak = set().union(*(_laczenie(k.definicja) for k in plan))
    brak = brak.difference(*(_laczenie(k.definicja) for k in (*wczesniej, *cale)))
    while brak:
        cale.append(max(plan, key=lambda k: len(_laczenie(k.definicja) & brak)))  # of equal ones the first
        brak = brak - _laczenie(cale[-1].definicja)
    w = [(k, k.definicja) for k in cale]
    znane: set[str] = set()
    for rola in ("sygnal", "kontekst", "potwierdzenie"):  # the same block as a context needs no second look
        znane |= {klucz for k in wczesniej for klucz, _ in _osobno(k.definicja, rola)}
        for k in plan:
            for klucz, d in _osobno(k.definicja, rola):
                if klucz not in znane:
                    znane.add(klucz)
                    w.append((k, d))
    ile: Counter[int] = Counter()
    pary = []
    for k, d in w:
        pary.append((d, k.pary[(k.podstawa + ile[k.podstawa]) % len(k.pary)]))
        ile[k.podstawa] += 1
    return pary


def skontroluj_paczke(zrodlo: Zrodlo, k: Kontrola) -> str:
    """Raises `CzytaPrzyszlosc` with the name of the strategy. Returns the fingerprint of the candles."""
    try:
        return skontroluj(zrodlo, k)
    except CzytaPrzyszlosc as e:
        raise CzytaPrzyszlosc(f"Strategia „{_ktora(zrodlo, k)}”: {e}") from e


def _ktora(zrodlo: Zrodlo, k: Kontrola) -> str:
    """Name of the strategy that knows the future. Slow, but nobody waits for it when all is well."""
    for d in k.definicje:
        try:
            skontroluj(zrodlo, replace(k, definicje=(d,), czesc=(0, 1)))
        except CzytaPrzyszlosc:
            return d["nazwa"]
    return k.definicje[0]["nazwa"]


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
    """Results of configurations on one pair, in rows. The guard has passed all their blocks.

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
