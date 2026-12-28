"""One writer at a time for the append-only histories: vault and trial counter.

The lock belongs to the operating system, so a killed process releases it by itself.
"""

from __future__ import annotations

import contextlib
import errno
import sys
import time
from collections.abc import Iterator
from pathlib import Path

CZEKAJ_S = 60.0


# What the systems answer when someone else holds the lock.
ZAJETY = {errno.EAGAIN, errno.EACCES, errno.EDEADLK, errno.EWOULDBLOCK}


class ZajetyPlik(Exception):
    pass


class BezBlokad(ZajetyPlik):
    """The folder cannot lock files at all, so waiting changes nothing."""


if sys.platform == "win32":
    import msvcrt

    def _sprobuj(fd: int) -> None:
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
else:
    import fcntl

    def _sprobuj(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextlib.contextmanager
def zamek(plik: Path, czekaj: float = CZEKAJ_S) -> Iterator[None]:
    """Held from the check to the write, so two windows cannot write at once."""
    z = plik.with_suffix(".zamek")
    z.parent.mkdir(parents=True, exist_ok=True)
    koniec = time.monotonic() + czekaj
    # The lock file stays on disk: deleting it could take the lock away from someone else.
    with z.open("a+b") as f:
        while True:
            try:
                f.seek(0)
                _sprobuj(f.fileno())
                break
            except OSError as e:
                if e.errno not in ZAJETY:
                    raise BezBlokad(
                        f"Nie da się bezpiecznie zapisać {plik.name}: folder {plik.parent} nie obsługuje blokowania "
                        f"plików ({e.strerror}). Wybierz folder na zwykłym dysku."
                    ) from e
                if time.monotonic() > koniec:
                    raise ZajetyPlik(
                        f"Inne okno programu właśnie zapisuje {plik.name}. Spróbuj ponownie."
                    ) from e
                time.sleep(0.02)
        yield  # closing the file releases the lock
