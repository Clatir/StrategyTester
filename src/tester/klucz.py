"""The EODHD key given by the user. It stays on this computer and is never shown again."""

from __future__ import annotations

import sys
from pathlib import Path

from . import pliki, sciezki
from .bledy import BladUzytkownika

NAZWA = "eodhd.klucz"


class ZlyKlucz(BladUzytkownika):
    pass


def _plik() -> Path:
    return sciezki.dane() / NAZWA


def _dpapi(dane: bytes, szyfruj: bool) -> bytes:
    """Windows encrypts for the signed-in user, so a copied file is useless elsewhere."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]

    bufor = ctypes.create_string_buffer(dane, len(dane))
    we, wy = Blob(len(dane), bufor), Blob()
    f = getattr(ctypes, "windll").crypt32  # noqa: B009 - absent outside Windows, so mypy must not look
    funkcja = f.CryptProtectData if szyfruj else f.CryptUnprotectData
    if not funkcja(ctypes.byref(we), None, None, None, None, 0, ctypes.byref(wy)):
        raise OSError("Windows nie odszyfrował klucza EODHD.")
    try:
        return ctypes.string_at(wy.p, wy.n)
    finally:
        getattr(ctypes, "windll").kernel32.LocalFree(wy.p)  # noqa: B009


def szyfrowanie_dziala() -> bool:
    """For the self-test on the user's system, without touching the stored key."""
    return sys.platform != "win32" or _dpapi(_dpapi(b"proba", True), False) == b"proba"


def odczytaj() -> str | None:
    plik = _plik()
    if not plik.exists():
        return None
    dane = pliki.czytaj_bajty(plik)
    try:
        return (_dpapi(dane, False) if sys.platform == "win32" else dane).decode("ascii").strip() or None
    except (OSError, UnicodeDecodeError):  # without the cause: it could quote a part of the key
        raise ZlyKlucz(
            "Zapisanego klucza EODHD nie da się odczytać, na przykład po przeniesieniu plików z innego "
            "komputera. Wklej klucz jeszcze raz na ekranie „Dane”.",
            "klucz",
        ) from None


def zapisz(klucz: str) -> None:
    dane = klucz.strip().encode()
    if sys.platform == "win32":
        dane = _dpapi(dane, True)
    pliki.zapisz_bajty(_plik(), dane, prawa=0o600)


def usun() -> None:
    pliki.usun(_plik())
