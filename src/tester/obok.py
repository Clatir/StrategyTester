"""Candles of other pairs next to the traded one, for strategies whose blocks compare pairs."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from .historia import skrot
from .strategia import wczytaj
from .swiece import DaneM1

Zrodlo = Callable[[str], DaneM1]


@dataclass(frozen=True)
class ZObok:
    """Source of candles; can be sent to another process."""

    zrodlo: Zrodlo
    pary: tuple[str, ...]

    def odcisk(self, para: str) -> str:
        jeden = getattr(self.zrodlo, "odcisk", lambda _: "")
        return skrot([jeden(p) for p in (para, *self.pary)])

    def __call__(self, para: str) -> DaneM1:
        return replace(self.zrodlo(para), obok=tuple(self.zrodlo(p) for p in self.pary if p != para))


def z_obok[Z: Zrodlo](zrodlo: Z, definicje: Iterable[dict]) -> Z | ZObok:
    """The same source when no strategy needs other pairs, so their results stay as they were.

    One set of pairs for the whole study: a fingerprint of candles must not depend on the strategy.
    """
    pary = tuple(sorted({p for d in definicje for p in wczytaj(d, ablacja=True).obok}))
    return ZObok(zrodlo, pary) if pary else zrodlo
