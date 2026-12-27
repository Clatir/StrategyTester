"""The only door to real M1 data for the engine and the study. It guards the vault."""

from __future__ import annotations

import numpy as np

from .. import sejf
from ..swiece import DaneM1, oczysc
from . import jakosc
from .magazyn import Magazyn
from .zrodlo import SwieceSurowe


class BrakDanych(Exception):
    pass


def wczytaj(
    magazyn: Magazyn,
    para: str,
    od: int,
    do: int,
    przepustka: sejf.Przepustka | None = None,
    skrot: str | None = None,
) -> DaneM1:
    """M1 with od <= t < do. A range that reaches the vault needs a pass for this strategy."""
    sejf.pilnuj(do - 60, True, przepustka, skrot)
    # Old stamps run up to 5 hours behind UTC, so read a margin and cut after correcting them.
    s = jakosc.popraw_zegar(magazyn.czytaj_surowe(para, "M1", od - 6 * 3600, do + 6 * 3600))
    a, b = np.searchsorted(s.t, [od, do])
    s = SwieceSurowe(*(x[a:b] for x in (s.t, s.o, s.h, s.l, s.c)))
    if not len(s):
        raise BrakDanych(f"Brak świec M1 dla {para} w tym zakresie. Pobierz je na ekranie „Dane”.")
    return oczysc(para, s, do, zle_dni=magazyn.zle_dni(para))
