"""What is new in this version, taken from CHANGELOG.md shipped with the program."""

from __future__ import annotations

import re

from .. import __version__, pliki, sciezki

W_TOKU = "W przygotowaniu"


def nowosci(wersja: str = __version__) -> dict:
    plik = sciezki.zmiany()
    czesci = _czesci(pliki.czytaj_tekst(plik)) if plik.exists() else {}
    # Before the first release the section still has its working title.
    return {"wersja": wersja, "tekst": czesci.get(wersja, czesci.get(W_TOKU, []))}


def _czesci(tekst: str) -> dict[str, list[str]]:
    w: dict[str, list[str]] = {}
    punkty: list[str] = []
    for linia in tekst.splitlines():
        if m := re.match(r"##\s+\[?([^\]\s]+(?: \w+)?)\]?", linia):
            nazwa = m[1] if m[1] == W_TOKU else m[1].split()[0].lstrip("v")
            punkty = w.setdefault(nazwa, [])
        elif m := re.match(r"[-*]\s+(.+)", linia):
            punkty.append(_bez_znacznikow(m[1]))
        elif linia.startswith("  ") and punkty:
            punkty[-1] += " " + _bez_znacznikow(linia.strip())
    return w


def _bez_znacznikow(x: str) -> str:
    return re.sub(r"\[([^\]]+)\]\([^)]*\)|\*\*([^*]+)\*\*|`([^`]+)`", lambda m: m[1] or m[2] or m[3], x)
