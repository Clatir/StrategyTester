"""Per-minute facts about the market that do not depend on a strategy."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import czas
from ..swiece import DaneM1
from .stale import BLOK

ROLLOVER_OD, ROLLOVER_DO = 16 * 60 + 45, 18 * 60
PIATEK_KONIEC = 16 * 60
LUKA_MIN, PO_LUCE_MIN = 30, 60


def _bloki(
    d: DaneM1, rollover: np.ndarray, doba: np.ndarray, luka: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Calm: no gap, no new FX day and one spread, so only the price could end a position there."""
    n = len(d) // BLOK

    def po(x: np.ndarray) -> np.ndarray:
        return x[: n * BLOK].reshape(n, BLOK)

    zmiana = luka | (np.diff(doba, prepend=doba[:1]) != 0) | (np.diff(rollover, prepend=rollover[:1]) != 0)
    return po(np.maximum(d.o, d.h)).max(1), po(np.minimum(d.o, d.l)).min(1), ~po(zmiana).any(1)


@dataclass(frozen=True)
class Tasma:
    dane: DaneM1
    minuta: np.ndarray  # New York minute of the day
    rollover: np.ndarray
    doba: np.ndarray  # FX day number
    piatek: np.ndarray  # UTC time of Friday 16:00 NY of this FX week
    luka: np.ndarray  # a gap ends at this candle
    wejscie: np.ndarray  # entries allowed, before the strategy's own hours
    # Highest and lowest price of every BLOK minutes, and is the block calm.
    bloki: tuple[np.ndarray, np.ndarray, np.ndarray]

    @staticmethod
    def z(d: DaneM1) -> Tasma:
        l = czas.lokalny(d.t)
        minuta = (l % czas.DOBA) // 60
        doba = (l + czas.PRZESUNIECIE_DOBY) // czas.DOBA
        # Within one FX week the New York offset is constant, so shifting by local seconds is exact.
        w_tygodniu = (l + czas.PRZESUNIECIE_DOBY + 3 * czas.DOBA) % czas.TYDZIEN
        piatek = d.t - w_tygodniu + 5 * czas.DOBA - (17 * 60 - PIATEK_KONIEC) * 60
        rollover = (minuta >= ROLLOVER_OD) & (minuta < ROLLOVER_DO)
        luka = czas.braki_minut(d.t) >= LUKA_MIN if len(d) else np.empty(0, bool)
        poz = np.flatnonzero(luka)
        ostatnia = np.full(len(d), -(2**62), np.int64)
        if len(poz):
            i = np.searchsorted(poz, np.arange(len(d)), side="right") - 1
            ostatnia[i >= 0] = d.t[poz[i[i >= 0]]]
        wejscie = ~rollover & (d.t < piatek) & ~d.zakaz & (d.t - ostatnia >= PO_LUCE_MIN * 60)
        return Tasma(d, minuta, rollover, doba, piatek, luka, wejscie, _bloki(d, rollover, doba, luka))

    def dozwolone(self, godziny: list[tuple[int, int]], dni: tuple[int, ...] = ()) -> np.ndarray:
        """Minutes in which this strategy may enter. Empty list: the whole day, no `dni`: every day."""
        wejscie = self.wejscie & np.isin(czas.dzien_tygodnia(self.dane.t), dni) if dni else self.wejscie
        if not godziny:
            return wejscie
        m = np.zeros(len(self.minuta), bool)
        for od, do in godziny:
            # A window through midnight, for example 20:00-02:00.
            m |= (
                (self.minuta >= od) & (self.minuta < do)
                if od < do
                else (self.minuta >= od) | (self.minuta < do)
            )
        return wejscie & m
