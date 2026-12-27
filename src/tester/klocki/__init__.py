"""Blocks. Importing a module registers its blocks; the engine knows nothing about them."""

from . import trend
from .baza import REJESTR, Klocek, Parametr, Zdarzenia

__all__ = ["REJESTR", "Klocek", "Parametr", "Zdarzenia", "trend"]
