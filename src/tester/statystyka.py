"""Figures computed from trade results in R."""

from __future__ import annotations

import numpy as np


def krzywa(r: np.ndarray) -> np.ndarray:
    return np.cumsum(r)


def obsuniecie(r: np.ndarray) -> float:
    """Largest fall of the cumulated result below its earlier peak, in R. Starts from 0R."""
    k = np.r_[0.0, np.cumsum(r)]
    return float((np.maximum.accumulate(k) - k).max())
