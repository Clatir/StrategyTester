"""What a strategy reads besides its own pair: candles of other pairs, yields and COT reports."""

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
    z_makro: bool = False

    def makro(self):
        return self.zrodlo.makro() if self.z_makro else None  # type: ignore[attr-defined]

    def odcisk(self, para: str) -> str:
        jeden = getattr(self.zrodlo, "odcisk", lambda _: "")
        x = self.makro()
        return skrot([jeden(p) for p in (para, *self.pary)] + ([x.odcisk()] if x else []))

    def __call__(self, para: str) -> DaneM1:
        obok = tuple(self.zrodlo(p) for p in self.pary if p != para)
        return replace(self.zrodlo(para), obok=obok, makro=self.makro())


def z_obok[Z: Zrodlo](zrodlo: Z, definicje: Iterable[dict]) -> Z | ZObok:
    """The same source when no strategy needs anything more, so their results stay as they were.

    One set for the whole study: a fingerprint of candles must not depend on the strategy.
    """
    s = [wczytaj(d, ablacja=True) for d in definicje]
    pary, makro = tuple(sorted({p for x in s for p in x.obok})), any(x.makro for x in s)
    return ZObok(zrodlo, pary, makro) if pary or makro else zrodlo
