"""The plan of a search: which configurations and in which order. Rules: docs/moduly/szukanie.md."""

from __future__ import annotations

import itertools
from collections.abc import Iterable, Iterator, Sequence
from random import Random

from ..badanie import opis_zmian
from ..klocki import REJESTR
from ..strategia import wczytaj
from .bez_skutku import bezczynne, skutek
from .umowa import MAKS, Konfiguracja, Os
from .zakresy import zmien

# Every change more leaves fewer trades and less of the idea, and nothing near it to compare with.
MAKS_ZMIAN = 4
SPIS = 10 * MAKS  # up to this many combinations of one strategy are listed instead of drawn
NOWY = {"kontekst": "dodany kontekst", "potwierdzenie": "dodane potwierdzenie"}


def zestawy_par(pary: Sequence[str], osobno: bool) -> tuple[tuple[str, ...], ...]:
    """What each configuration runs on: all pairs together and, when asked, also each of them alone."""
    return (tuple(pary), *((p,) for p in pary if osobno and len(pary) > 1))


def ile_mozliwych(osie: Iterable[Sequence[Os]], *, pary: int) -> int:
    """At most this many configurations; some combinations turn out not to be valid.

    `osie`: per strategy. `pary`: how many sets of pairs each of them runs on.
    """
    return pary * sum(sum(_ile([len(x) for _, x in _ruchy(o)])) for o in osie)


def opis(d: dict, zmiany: dict, podstawa: dict) -> str:
    """The changes in the words of variants; only new blocks need their own."""
    zwykle, nowe = {}, []
    for sciezka, v in zmiany.items():
        gdzie, _, ostatni = sciezka.rpartition(".")
        if ostatni == "dodaj":
            nowe.append(f"{NOWY[gdzie]}: {REJESTR[v['klocek']].nazwa} na {v['interwal']}")
        elif ostatni == "klocek":
            rola, nr = gdzie.split(".")
            stary, i = REJESTR[podstawa[rola][int(nr)]["klocek"]], d[rola][int(nr)]["interwal"]
            nowe.append(f"{REJESTR[v].nazwa} na {i} zamiast: {stary.nazwa}")
        elif ostatni == "granice":
            zwykle[gdzie] = d[gdzie]
        elif ostatni == "interwal" and f"{gdzie}.klocek" in zmiany:
            continue  # said together with the new block
        else:
            zwykle[sciezka] = d[sciezka] if sciezka in ("sl", "tp") else v
    if d["waznosc"] != podstawa["waznosc"]:  # also when a new confirmation made it longer
        zwykle["waznosc.swiece"] = d["waznosc"]["swiece"]
    return "; ".join(x for x in (opis_zmian(d, zwykle, podstawa), *nowe) if x) or "bez zmian"


def uloz(
    podstawy: Sequence[dict], osie: Sequence[Sequence[Os]], pary: Sequence[str], *,
    pary_osobno: bool, limit: int, ziarno: int,
) -> tuple[Konfiguracja, ...]:  # fmt: skip
    """Strategies take turns. The order does not depend on `limit`: a shorter plan is the start of a longer one."""
    znane: set[str] = set()

    def jednej(nr: int, podstawa: dict, osie: Sequence[Os]) -> Iterator[tuple[int, dict, dict, str]]:
        baza = wczytaj(podstawa).slownik()  # without its own variants
        for zmiany in _kolejnosc(osie, Random(f"{ziarno}/{nr}")):
            d = zmien(baza, zmiany)
            if not d or bezczynne(d) & zmiany.keys():  # the same without that change is in the plan as well
                continue
            if (s := skutek(d)) not in znane:  # by orders, not by words: a repeated trial counts for good
                znane.add(s)
                yield nr, zmiany, d, opis(d, zmiany, baza)

    zestawy = zestawy_par(pary, pary_osobno)
    kolejka = _na_przemian([jednej(i, *x) for i, x in enumerate(zip(podstawy, osie, strict=True))])
    plan = ((*x, z) for x in kolejka for z in zestawy)
    return tuple(
        Konfiguracja(nr, podstawa, zmiany, d, z, slowa)
        for nr, (podstawa, zmiany, d, slowa, z) in enumerate(itertools.islice(plan, limit))
    )


def _ruchy(osie: Sequence[Os]) -> list[tuple[str, list[dict]]]:
    """What can be changed at once, with its group: every axis, but only one block of all the new ones."""
    w = [(o.grupa, [x["zmiany"] for x in o.wartosci]) for o in osie if o.grupa != "klocki"]
    nowe = [x["zmiany"] for o in osie if o.grupa == "klocki" for x in o.wartosci]
    return [*w, ("klocki", nowe)] if nowe else w


def _ile(rozmiary: Iterable[int]) -> list[int]:
    """How many ways there are to change 0, 1, 2... of these."""
    w = [1] + [0] * MAKS_ZMIAN
    for n in rozmiary:
        for k in range(MAKS_ZMIAN, 0, -1):
            w[k] += w[k - 1] * n
    return w


def _kolejnosc(osie: Sequence[Os], los: Random) -> Iterator[dict]:
    """No change, then every single one with the groups taking turns, then combinations in random order."""
    ruchy = _ruchy(osie)
    grupy: dict[str, list[int]] = {}
    for j, (grupa, _) in enumerate(ruchy):
        grupy.setdefault(grupa, []).append(j)
    yield {}
    yield from _na_przemian([
        _na_przemian([los.sample(ruchy[j][1], len(ruchy[j][1])) for j in los.sample(g, len(g))])
        for g in grupy.values()
    ])  # fmt: skip
    for punkt in _polaczenia([len(x) for _, x in ruchy], list(grupy.values()), los):
        yield {k: v for j, n in punkt for k, v in ruchy[j][1][n].items()}


def _polaczenia(
    rozmiary: list[int], grupy: list[list[int]], los: Random
) -> Iterator[tuple[tuple[int, int], ...]]:
    """Sets of 2 to MAKS_ZMIAN changes as (axis, value), every set once and every size as often as the others."""
    ile = _ile(rozmiary)
    if (razem := sum(ile[2:])) <= SPIS:  # drawing would look for the last ones forever
        rozne = ([
            tuple(zip(o, nr, strict=True))
            for o in itertools.combinations(range(len(rozmiary)), k) for nr in itertools.product(*(range(rozmiary[j]) for j in o))
        ] for k in range(2, MAKS_ZMIAN + 1))  # fmt: skip
        yield from _na_przemian([los.sample(x, len(x)) for x in rozne])
        return
    byly: set[tuple] = set()
    while len(byly) < razem:
        k = los.choice([k for k in range(2, MAKS_ZMIAN + 1) if ile[k]])
        wybrane: dict[int, int] = {}
        while len(wybrane) < k:  # the group first, or the one with most settings would take every place
            j = los.choice(los.choice(grupy))
            wybrane[j] = los.randrange(rozmiary[j])
        punkt = tuple(sorted(wybrane.items()))
        if punkt not in byly:
            byly.add(punkt)
            yield punkt


def _na_przemian[T](kolejki: Sequence[Iterable[T]]) -> Iterator[T]:
    """One from each in turn; those that are over drop out."""
    trwaja = [iter(k) for k in kolejki]
    while trwaja:
        zostaly = []
        for k in trwaja:
            for x in itertools.islice(k, 1):
                yield x
                zostaly.append(k)
        trwaja = zostaly
