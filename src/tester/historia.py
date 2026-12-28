"""Append-only history used by the trial counter and the vault.

Entries are chained by hashes and a small second file (the witness) remembers how many there were,
so a cut, edited or deleted history stops the program instead of starting from zero.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path

from .pliki import ponawiaj, zapisz_json
from .zamek import zamek

# Checked histories by file. The screen asks for the counter every second, and checking ten thousand
# hashes each time would keep one core busy.
_SPRAWDZONE: dict[tuple[Path, ...], tuple[tuple, list[dict], int]] = {}


class HistoriaNaruszona(Exception):
    pass


def skrot(x: object) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


class Historia:
    """`swiadek`: a second copy of the witness, kept with the market data. Losing the results folder
    alone does not start the history from zero, and losing the data folder alone does not lock it."""

    def __init__(self, plik: Path, nazwa: str, swiadek: Path | None = None) -> None:
        self.plik = plik
        self.nazwa = nazwa
        wlasny = plik.with_suffix(".kontrola.json")
        self.swiadkowie = tuple(dict.fromkeys((wlasny, swiadek or wlasny)))

    def _blad(self, co: str, plik: Path | None = None) -> HistoriaNaruszona:
        return HistoriaNaruszona(
            f"{self.nazwa} ({self.plik}) {co}. Tej historii nie można zerować ani poprawiać: "
            f"przywróć z kopii plik {plik or self.plik}, bo bez niego liczby w raporcie byłyby nieprawdziwe."
        )

    def _swiadectwa(self) -> list[dict]:
        w = []
        for p in self.swiadkowie:
            if p.exists():
                try:
                    x = json.loads(ponawiaj(p.read_bytes))
                    w.append({"wpisy": int(x["wpisy"]), "ostatni": str(x["ostatni"])})
                except (ValueError, KeyError, TypeError) as e:
                    raise self._blad(f"ma uszkodzony plik kontrolny {p}", p) from e
        return w

    def slad(self) -> tuple:
        """Changes with every change of the history or of its witnesses."""
        w: list[tuple[int, ...]] = []
        for p in (self.plik, *self.swiadkowie):
            try:
                s = p.stat()
                w.append((s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino))
            except FileNotFoundError:
                w.append(())
        return tuple(w)

    def _zapamietaj(self, slad: tuple, wpisy: list[dict], dlugosc: int) -> None:
        _SPRAWDZONE[self.plik, *self.swiadkowie] = slad, wpisy, dlugosc

    def _czytaj(self) -> tuple[list[dict], int]:
        """Checked entries and the length in bytes of the part that is complete."""
        slad = self.slad()
        znane = _SPRAWDZONE.get((self.plik, *self.swiadkowie))
        if znane and znane[0] == slad:
            return znane[1], znane[2]
        wpisy, dlugosc = self._sprawdz()
        if self.slad() == slad:
            self._zapamietaj(slad, wpisy, dlugosc)
        return wpisy, dlugosc

    def _sprawdz(self) -> tuple[list[dict], int]:
        # The witnesses first: another window may add an entry between the two reads.
        swiadectwa = self._swiadectwa()
        dane = ponawiaj(self.plik.read_bytes) if self.plik.exists() else b""
        if not swiadectwa and dane:
            if self._swiadectwa():  # the very first entry came in between: read both again
                return self._sprawdz()
            braki = " ani ".join(map(str, self.swiadkowie))
            raise self._blad(f"nie ma pliku kontrolnego {braki}", self.swiadkowie[0])
        if not swiadectwa:
            return [], 0
        wpisy: list[dict] = []
        poprzedni, dlugosc = "", 0
        for w in dane.split(b"\n")[:-1]:  # a line without its end is an interrupted write
            try:
                x = json.loads(w)
            except ValueError as e:
                raise self._blad("zawiera uszkodzony wpis") from e
            if x.get("poprzedni") != poprzedni or x.get("skrot") != skrot(
                {k: v for k, v in x.items() if k != "skrot"}
            ):
                raise self._blad("ma zmieniony wpis")
            poprzedni = x["skrot"]
            wpisy.append(x)
            dlugosc += len(w) + 1
        # The history is written first, so after a crash it may be ahead of the witness.
        for s in swiadectwa:
            if len(wpisy) < s["wpisy"] or (s["wpisy"] and wpisy[s["wpisy"] - 1]["skrot"] != s["ostatni"]):
                raise self._blad("jest krótsza niż była")
        return wpisy, dlugosc

    def wpisy(self) -> list[dict]:
        """All entries after checking that nothing was removed or changed."""
        return list(self._czytaj()[0])

    def _zapisz_swiadka(self, wpisy: int, ostatni: str) -> None:
        for p in self.swiadkowie:
            zapisz_json(p, {"wpisy": wpisy, "ostatni": ostatni})

    def zamek(self):
        """Hold it from the check to the write."""
        return zamek(self.plik)

    def dopisz(self, wpis: dict) -> dict:
        """Call it only while holding `zamek`."""
        wpisy, dlugosc = self._czytaj()
        if not wpisy:
            self._zapisz_swiadka(0, "")
        wpis = {
            **wpis,
            "czas": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "poprzedni": wpisy[-1]["skrot"] if wpisy else "",
        }
        wpis["skrot"] = skrot(wpis)
        wiersz = json.dumps(wpis, ensure_ascii=False).encode() + b"\n"
        with ponawiaj(lambda: self.plik.open("ab")) as f:
            f.truncate(dlugosc)  # drops only the rest of an interrupted write
            f.write(wiersz)
            f.flush()
            os.fsync(f.fileno())
        self._zapisz_swiadka(len(wpisy) + 1, wpis["skrot"])
        self._zapamietaj(self.slad(), [*wpisy, wpis], dlugosc + len(wiersz))
        return wpis
