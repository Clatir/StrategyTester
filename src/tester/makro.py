"""Numbers from outside the charts, each with the moment it became known: two-year yields and futures positions."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np

from .czas import DOBA

DNI_STOPY = 12  # an older yield is no longer today's; holidays leave gaps of up to a week
DNI_COT = 21
DOLAR = "USD"


@dataclass(frozen=True)
class Szereg:
    """`dzien`: start of the day the number is about, `znane`: known_at. Both grow."""

    dzien: np.ndarray
    znane: np.ndarray
    wartosc: np.ndarray

    def __len__(self) -> int:
        return len(self.znane)

    def do(self, chwila: int) -> Szereg:
        n = int(np.searchsorted(self.znane, chwila, side="right"))
        return Szereg(self.dzien[:n], self.znane[:n], self.wartosc[:n])

    def ostatni(self, chwile: np.ndarray, dni: int) -> np.ndarray:
        """Index of the last number known at each moment and not older than `dni`; -1: none."""
        i = np.searchsorted(self.znane, chwile, side="right") - 1
        if not len(self):
            return i
        return np.where((i >= 0) & (chwile - self.dzien[np.maximum(i, 0)] <= dni * DOBA), i, -1)

    def na(self, chwile: np.ndarray, dni: int) -> np.ndarray:
        i = self.ostatni(chwile, dni)
        return (
            np.where(i >= 0, self.wartosc[np.maximum(i, 0)], np.nan) if len(self) else np.full(len(i), np.nan)
        )


@dataclass(frozen=True)
class Makro:
    """`stopy`: two-year yields in percent, `cot`: net position of large speculators as a share of open interest."""

    stopy: dict[str, Szereg] = field(default_factory=dict)
    cot: dict[str, Szereg] = field(default_factory=dict)

    def do(self, chwila: int) -> Makro:
        return Makro(*({k: x.do(chwila) for k, x in d.items()} for d in (self.stopy, self.cot)))

    def odcisk(self) -> str:
        h = hashlib.blake2b(digest_size=8)
        for d in (self.stopy, self.cot):
            for k in sorted(d):
                h.update(k.encode() + b"".join(x.tobytes() for x in (d[k].dzien, d[k].znane, d[k].wartosc)))
            h.update(b"|")
        return h.hexdigest()
