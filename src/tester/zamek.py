"""Lock file for the append-only histories: vault and trial counter."""

from __future__ import annotations

import contextlib
import os
import time
from collections.abc import Iterator
from pathlib import Path


class ZajetyPlik(Exception):
    pass


@contextlib.contextmanager
def zamek(plik: Path) -> Iterator[None]:
    """Lock file held from the check to the write, so two windows cannot write at once."""
    z = plik.with_suffix(".zamek")
    z.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(200):
        try:
            os.close(os.open(z, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            with contextlib.suppress(FileNotFoundError):
                if time.time() - z.stat().st_mtime > 30:  # left by a killed process
                    z.unlink()
            time.sleep(0.05)
    else:
        raise ZajetyPlik(f"Inne okno programu właśnie zapisuje {plik.name}. Spróbuj ponownie.")
    try:
        yield
    finally:
        z.unlink(missing_ok=True)
