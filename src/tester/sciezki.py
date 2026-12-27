"""Folders outside the repository: raw market data and private results."""

import os
import sys
from pathlib import Path


def _baza() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "TesterStrategii"
    return Path.home() / ".local/share/tester-strategii"


def _folder(zmienna: str, domyslny: str) -> Path:
    p = Path(os.environ.get(zmienna) or _baza() / domyslny).expanduser()
    if not p.is_absolute():
        raise ValueError(f"{zmienna} musi być pełną ścieżką, a jest: {p}")
    p = p.resolve()
    if any((k / ".git").exists() for k in (p, *p.parents)):
        raise ValueError(f"{zmienna} wskazuje do repozytorium ({p}). Dane i wyniki muszą leżeć poza nim.")
    return p


def dane() -> Path:
    return _folder("TESTER_DANE", "dane")


def wyniki() -> Path:
    return _folder("TESTER_WYNIKI", "wyniki")


def strategie() -> Path:
    return _folder("TESTER_STRATEGIE", "strategie")


def wbudowane() -> Path:
    """Files shipped with the program: in the .exe, or in the repository."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "strategie"
