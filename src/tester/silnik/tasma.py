"""Per-minute facts about the market that do not depend on a strategy."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import czas
from ..swiece import DaneM1

ROLLOVER_OD, ROLLOVER_DO = 16 * 60 + 45, 18 * 60
PIATEK_KONIEC = 16 * 60
LUKA_MIN, PO_LUCE_MIN = 30, 60


@dataclass(frozen=True)
class Tasma:
    dane: DaneM1
    minuta: np.ndarray  # New York minute of the day
    rollover: np.ndarray
    doba: np.ndarray  # FX day number
    piatek: np.ndarray  # UTC time of Friday 16:00 NY of this FX week
    luka: np.ndarray  # a gap ends at this candle
    wejscie: np.ndarray  # entries allowed, before the strategy's own hours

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
        return Tasma(d, minuta, rollover, doba, piatek, luka, wejscie)

    def dozwolone(self, godziny: list[tuple[int, int]]) -> np.ndarray:
        """Minutes in which this strategy may enter. Empty list: the whole day."""
        if not godziny:
            return self.wejscie
        m = np.zeros(len(self.minuta), bool)
        for od, do in godziny:
            # A window through midnight, for example 20:00-02:00.
            m |= (
                (self.minuta >= od) & (self.minuta < do)
                if od < do
                else (self.minuta >= od) | (self.minuta < do)
            )
        return self.wejscie & m
