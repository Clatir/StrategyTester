"""The only way the program writes and reads its own files.

A file is replaced whole or not at all. On Windows an antivirus or a cloud drive may hold a file for a
moment, so a refused operation is repeated before it counts as a failure.
"""

from __future__ import annotations

import contextlib
import json
import os
import secrets
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

from .bledy import BladUzytkownika

PONAWIAJ_S = 5.0


class PlikZajety(BladUzytkownika):
    pass


class ZlyPlik(BladUzytkownika):
    """A file that exists but cannot be understood."""


def ponawiaj[T](f: Callable[[], T], ile_s: float | None = None) -> T:
    """Windows refuses to replace or open a file for the moment another process has it open."""
    koniec = time.monotonic() + (PONAWIAJ_S if ile_s is None else ile_s)
    while True:
        try:
            return f()
        except PermissionError:
            if time.monotonic() > koniec:
                raise
            time.sleep(0.02)


def zapisz_bajty(plik: Path, bajty: bytes, *, prawa: int = 0o666) -> None:
    plik.parent.mkdir(parents=True, exist_ok=True)
    robocza = _robocza(plik)
    try:
        # The rights hold from the first moment, not only after the content is already there.
        with os.fdopen(os.open(robocza, _TWORZ, prawa), "wb") as f:
            f.write(bajty)
            f.flush()
            os.fsync(f.fileno())
        podmien(robocza, plik)
    finally:
        with contextlib.suppress(OSError):
            robocza.unlink()


def zapisz_tekst(plik: Path, tekst: str) -> None:
    zapisz_bajty(plik, tekst.encode("utf-8"))


def zapisz_json(plik: Path, x: object, **opcje: object) -> None:
    zapisz_tekst(plik, json.dumps(x, ensure_ascii=False, allow_nan=False, **opcje))  # type: ignore[arg-type]


def zapisz_przez(plik: Path, zrob: Callable[[Path], object]) -> None:
    """For libraries that write files by themselves: `zrob` gets the name of a working copy."""
    plik.parent.mkdir(parents=True, exist_ok=True)
    robocza = _robocza(plik)
    try:
        zrob(robocza)
        podmien(robocza, plik)
    finally:
        with contextlib.suppress(OSError):
            robocza.unlink()


def podmien(skad: Path, dokad: Path) -> None:
    try:
        ponawiaj(partial(skad.replace, dokad))
    except PermissionError as e:
        raise PlikZajety(
            f"Nie udało się zapisać pliku {dokad}, bo używa go inny program albo folder jest tylko do odczytu. "
            "Zamknij ten program i spróbuj jeszcze raz."
        ) from e


def usun(plik: Path) -> None:
    ponawiaj(partial(plik.unlink, missing_ok=True))


def czytaj_bajty(plik: Path) -> bytes:
    return ponawiaj(plik.read_bytes)


def czytaj_tekst(plik: Path) -> str:
    """Notepad adds an invisible mark at the start of a file; it is not part of the text."""
    try:
        return czytaj_bajty(plik).decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ZlyPlik(f"Plik {plik.name} nie jest zapisany w UTF-8. Zapisz go w Notatniku jako UTF-8.") from e


def czytaj_json(plik: Path) -> object:
    return z_json(czytaj_tekst(plik), plik.name)


def z_json(tekst: str, nazwa: str) -> object:
    if not tekst.strip():
        raise ZlyPlik(f"Plik {nazwa} jest pusty.")
    try:
        return json.loads(tekst, parse_constant=_bez_nieskonczonosci)
    except json.JSONDecodeError as e:
        raise ZlyPlik(f"Plik {nazwa} jest ucięty albo uszkodzony (wiersz {e.lineno}, znak {e.colno}).") from e
    except (ValueError, RecursionError) as e:
        raise ZlyPlik(f"Plik {nazwa} ma w środku coś, co nie jest poprawnym zapisem.") from e


def czytaj_slownik(plik: Path) -> dict:
    x = czytaj_json(plik)
    if not isinstance(x, dict):
        raise ZlyPlik(f"Plik {plik.name} ma inną budowę niż pliki tego programu.")
    return x


_TWORZ = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)


def _robocza(plik: Path) -> Path:
    # Two windows writing the same file must not share a working copy.
    return plik.with_name(f"{plik.name}.{secrets.token_hex(4)}.tmp")


def _bez_nieskonczonosci(x: str) -> float:
    raise ValueError(x)
