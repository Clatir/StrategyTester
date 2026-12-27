"""Fingerprints of the program's own source, the same with or without git."""

from __future__ import annotations

import ast
import hashlib
import os
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent
GOTOWA = FOLDER / "_wersja.txt"  # written by the .exe build, where sources are not shipped


def _skrot(pliki: Iterable[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(pliki):
        h.update(p.relative_to(FOLDER).as_posix().encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


@lru_cache(1)
def wersja_kodu() -> str:
    if GOTOWA.exists():
        return GOTOWA.read_text(encoding="utf-8").strip()
    return _skrot(FOLDER.rglob("*.py"))


@lru_cache(1)
def skrot_zasad() -> str:
    """Changes when the meaning of a strategy changes in code; comments and layout do not count."""
    if GOTOWA.exists():
        return wersja_kodu()
    h = hashlib.sha256()
    for p in sorted(
        [
            *FOLDER.glob("klocki/*.py"),
            *FOLDER.glob("silnik/*.py"),
            FOLDER / "strategia.py",
            FOLDER / "swiece.py",
        ]
    ):
        h.update(ast.dump(ast.parse(p.read_text(encoding="utf-8"))).encode())
    return h.hexdigest()[:12]


def skrot_kompilacji() -> str:
    """Changes with every file that holds compiled code or constants built into it."""
    if GOTOWA.exists():
        return wersja_kodu()
    return _skrot(p for p in FOLDER.rglob("*.py") if p.name == "stale.py" or b"njit" in p.read_bytes())


def ustaw_pamiec_kompilacji() -> None:
    """Numba notices only changes of the compiled file itself, not of constants it imports.

    With an old cache the engine would silently keep the old values, so each version gets its own.
    """
    baza = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    os.environ.setdefault("NUMBA_CACHE_DIR", str(baza / "tester-strategii" / "numba" / skrot_kompilacji()))
