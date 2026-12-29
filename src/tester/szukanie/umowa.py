"""What the parts of the search pass to each other. The rules are in docs/moduly/szukanie.md."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import czas
from ..bledy import BladUzytkownika

WERSJA_SZUKANIA = 1  # changes when the same order would give another result
TRANSZA, PACZKA, MAKS = 400, 25, 5000  # configurations: between two saves, in one task, in one search
NAJKROCEJ = 4 * 365 * 86400


@dataclass(frozen=True)
class Os:
    """One thing that may change in one of the basic strategies."""

    klucz: str
    nazwa: str
    grupa: str  # "ustawienia", "interwaly", "wyjscia", "pora" or "klocki"
    wartosci: tuple[dict, ...]  # {"zmiany": {path: value}, "opis": str}; never the present value
    # Limits for numbers of the user's own: {"min", "maks", "krok", "jednostka"}. None: only the list above.
    pole: dict | None = None


@dataclass(frozen=True)
class Konfiguracja:
    nr: int
    podstawa: int  # which of the basic strategies it comes from
    zmiany: dict  # {path: value}; empty for the basic strategy itself
    definicja: dict  # full, as from `Strategia.slownik`
    pary: tuple[str, ...]
    opis: str


@dataclass(frozen=True)
class Lata:
    """The years of the choice and, after a break, the years of the test. UTC seconds, [od, do)."""

    przesiew: tuple[int, int]
    sprawdzian: tuple[int, int]


@dataclass(frozen=True)
class Przesiew:
    """Results of the first `policzone` configurations of a plan. Row: configuration, column: FX week of entry."""

    suma: np.ndarray  # R, float64
    ile: np.ndarray  # trades, int32
    kwadraty: np.ndarray  # sum of squared R, one per configuration
    trafne: np.ndarray  # trades above zero, one per configuration
    tydzien_od: int  # `czas.numer_tygodnia_fx` of the first column
    policzone: int
    skroty_danych: dict[str, str]  # pair: fingerprint of its prices


def podziel_lata(od: int, do: int, przerwa: int) -> Lata:
    """Splits at the New Year (New York) nearest to the middle. A fixed rule, so nobody can pick a lucky split.

    `przerwa`: seconds before the later part in which a trade of the earlier one may still be open.
    """
    if do - od < NAJKROCEJ:
        raise BladUzytkownika(
            "Przeszukiwanie potrzebuje co najmniej 4 lat: na jednych wybiera, na drugich sprawdza."
        )
    srodek = (od + do) // 2
    lata = (czas.z_ny(f"{r}-01-01 00:00") for r in range(1990, 2200))
    granica = min((g for g in lata if od < g < do), key=lambda g: (abs(g - srodek), g))
    return Lata((od, granica - przerwa), (granica, do))
