"""The only door to real M1 data for the engine and the study. It guards the vault."""

from __future__ import annotations

import datetime as dt

from .. import sejf
from ..swiece import DaneM1, oczysc
from . import jakosc
from .magazyn import DZIEN, POCZATEK_HISTORII, BrakDanych, Magazyn, Zakres


def wczytaj(
    magazyn: Magazyn,
    para: str,
    od: int,
    do: int,
    przepustka: sejf.Przepustka | None = None,
    skrot: str | None = None,
) -> DaneM1:
    """M1 with od <= t < do. A range that reaches the vault needs a pass for this strategy."""
    sejf.pilnuj(do, True, przepustka, skrot)
    # Old stamps run up to 5 hours behind UTC and false ticks are judged against the
    # preceding candles, so read a margin and cut after correcting.
    surowe_od = max(od - 4 * DZIEN, POCZATEK_HISTORII)
    braki = list(magazyn.braki(para, max(surowe_od, magazyn.poczatek(para)), do, 3650))
    if braki:
        raise BrakDanych(
            f"Brakuje świec M1 dla {para}: {', '.join(_opis(z) for z in braki)}. "
            "Pobierz je na ekranie „Dane”."
        )
    s = jakosc.popraw_zegar(magazyn.czytaj_surowe(para, "M1", surowe_od, do))
    s = s.wybierz(s.t < do)
    if not (s.t >= od).any():
        raise BrakDanych(f"Brak świec M1 dla {para} w tym zakresie. Pobierz je na ekranie „Dane”.")
    return oczysc(para, s, do, zle_dni=magazyn.zle_dni(para, do), od=od)


def _opis(z: Zakres) -> str:
    return " – ".join(dt.datetime.fromtimestamp(x, dt.UTC).strftime("%d.%m.%Y") for x in (z.od, z.do))
