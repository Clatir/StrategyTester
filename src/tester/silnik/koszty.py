"""Cost assumptions. They are always on; a run without costs has to be asked for by name."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field, replace

SPREADY = {"EURUSD": 1.0, "AUDUSD": 1.4, "EURAUD": 2.5, "EURGBP": 1.6, "USDCHF": 1.6}
# Pairs that only a separate study uses. Kept apart, so that the costs of the first study stay as frozen.
DODATKOWE = {"GBPUSD": 1.5}


@dataclass(frozen=True)
class Koszty:
    spread: dict[str, float] = field(default_factory=lambda: dict(SPREADY))  # pips
    poslizg: float = 0.5
    swap: float = 0.5
    mnoznik_1700: float = 3.0
    wykres: str = "bid"  # what the M1 prices are: "bid" or "mid"

    def __post_init__(self) -> None:
        if self.wykres not in ("bid", "mid"):
            raise ValueError("wykres: „bid” albo „mid”")
        if min([self.poslizg, self.swap, *self.spread.values()]) < 0 or self.mnoznik_1700 < 1:
            raise ValueError("Koszty nie mogą być ujemne.")

    @staticmethod
    def dla(pary: Collection[str]) -> Koszty:
        """Default costs, with the spread of every pair that is not among the default ones."""
        return Koszty(SPREADY | {p: DODATKOWE[p] for p in pary if p not in SPREADY})

    def razy(self, k: float) -> Koszty:
        """All costs multiplied, for the stress test."""
        return replace(
            self,
            spread={p: v * k for p, v in self.spread.items()},
            poslizg=self.poslizg * k,
            swap=self.swap * k,
        )

    def ze_spreadem_razy(self, k: float) -> Koszty:
        return replace(self, spread={p: v * k for p, v in self.spread.items()})

    @staticmethod
    def zero(wykres: str = "bid") -> Koszty:
        """Only for control tests and for a figure shown next to the result with costs."""
        return Koszty(dict.fromkeys(SPREADY | DODATKOWE, 0.0), 0.0, 0.0, 1.0, wykres)

    def slownik(self) -> dict:
        return {
            "spread": dict(sorted(self.spread.items())), "poslizg": self.poslizg, "swap": self.swap,
            "mnoznik_1700": self.mnoznik_1700, "wykres": self.wykres,
        }  # fmt: skip
