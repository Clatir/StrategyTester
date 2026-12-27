"""Data source interface: the rest of the program does not know where candles come from."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class SwieceSurowe:
    """Candles exactly as the source returned them. `t` is the open time, UTC epoch seconds."""

    t: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray  # noqa: E741
    c: np.ndarray

    def __len__(self) -> int:
        return len(self.t)

    @staticmethod
    def puste() -> SwieceSurowe:
        z = np.empty(0)
        return SwieceSurowe(np.empty(0, np.int64), z, z, z, z)


class ZrodloDanych(Protocol):
    nazwa: str
    maks_dni_m1: int

    def pobierz(self, para: str, interwal: str, od: int, do: int) -> SwieceSurowe:
        """Candles with od <= t < do."""
        ...
