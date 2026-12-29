"""Append-only history used by the trial counter and the vault.

Entries are chained by hashes and a small second file (the witness) remembers how many there were,
so a cut, edited or deleted history stops the program instead of starting from zero.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .pliki import ponawiaj, zapisz_json
from .zamek import zamek


@dataclass(frozen=True)
class _Znane:
    """The complete part of a history that has been checked."""

    wpisy: tuple[dict, ...] = ()
    dlugosc: int = 0  # in bytes
    bajty: hashlib.blake2b = field(default_factory=hashlib.blake2b)  # hash of these very bytes


# Checked histories by file. The screen asks for the counter every second, and checking ten thousand
# hashes each time would keep one core busy.
_SPRAWDZONE: dict[tuple[Path, ...], tuple[tuple, _Znane]] = {}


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

    def _zapamietaj(self, slad: tuple, znane: _Znane) -> None:
        _SPRAWDZONE[self.plik, *self.swiadkowie] = slad, znane

    def _czytaj(self) -> _Znane:
        slad = self.slad()
        dawny, znane = _SPRAWDZONE.get((self.plik, *self.swiadkowie), ((), _Znane()))
        if dawny == slad:
            return znane
        znane = self._sprawdz(znane)
        if self.slad() == slad:
            self._zapamietaj(slad, znane)
        return znane

    def _sprawdz(self, znane: _Znane) -> _Znane:
        # The witnesses first: another window may add an entry between the two reads.
        swiadectwa = self._swiadectwa()
        dane = ponawiaj(self.plik.read_bytes) if self.plik.exists() else b""
        if not swiadectwa and dane:
            if self._swiadectwa():  # the very first entry came in between: read both again
                return self._sprawdz(znane)
            braki = " ani ".join(map(str, self.swiadkowie))
            raise self._blad(f"nie ma pliku kontrolnego {braki}", self.swiadkowie[0])
        if not swiadectwa:
            return _Znane()
        # A search adds hundreds of entries at a time to tens of thousands. When not a byte of the known
        # beginning has changed, its entries were checked before and only the rest has to be read.
        bajty = hashlib.blake2b(memoryview(dane)[: znane.dlugosc])
        if bajty.digest() != znane.bajty.digest():
            znane, bajty = _Znane(), hashlib.blake2b()
        nowe: list[dict] = []
        poprzedni, dlugosc = znane.wpisy[-1]["skrot"] if znane.wpisy else "", znane.dlugosc
        for w in dane[dlugosc:].split(b"\n")[:-1]:  # a line without its end is an interrupted write
            try:
                x = json.loads(w)
            except ValueError as e:
                raise self._blad("zawiera uszkodzony wpis") from e
            if x.get("poprzedni") != poprzedni or x.get("skrot") != skrot(
                {k: v for k, v in x.items() if k != "skrot"}
            ):
                raise self._blad("ma zmieniony wpis")
            poprzedni = x["skrot"]
            nowe.append(x)
            dlugosc += len(w) + 1
        bajty.update(memoryview(dane)[znane.dlugosc : dlugosc])
        wpisy = (*znane.wpisy, *nowe)
        # The history is written first, so after a crash it may be ahead of the witness.
        for s in swiadectwa:
            if len(wpisy) < s["wpisy"] or (s["wpisy"] and wpisy[s["wpisy"] - 1]["skrot"] != s["ostatni"]):
                raise self._blad("jest krótsza niż była")
        return _Znane(wpisy, dlugosc, bajty)

    def wpisy(self) -> list[dict]:
        """All entries after checking that nothing was removed or changed."""
        return list(self.sprawdzone())

    def sprawdzone(self) -> tuple[dict, ...]:
        """As above, but without a copy: the same object for as long as the history does not change."""
        return self._czytaj().wpisy

    def _zapisz_swiadka(self, wpisy: int, ostatni: str) -> None:
        for p in self.swiadkowie:
            zapisz_json(p, {"wpisy": wpisy, "ostatni": ostatni})

    def zamek(self):
        """Hold it from the check to the write."""
        return zamek(self.plik)

    def dopisz(self, wpis: dict) -> dict:
        """Call it only while holding `zamek`."""
        return self.dopisz_wiele([wpis])[0]

    def dopisz_wiele(self, wpisy: Sequence[dict]) -> list[dict]:
        """The same history as from adding them one by one, but the disk is asked to finish only once."""
        if not wpisy:
            return []
        znane = self._czytaj()
        if not znane.wpisy:
            self._zapisz_swiadka(0, "")
        czas = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        poprzedni = znane.wpisy[-1]["skrot"] if znane.wpisy else ""
        nowe = []
        for w in wpisy:
            wpis = {**w, "czas": czas, "poprzedni": poprzedni}
            wpis["skrot"] = poprzedni = skrot(wpis)
            nowe.append(wpis)
        wiersze = b"".join(json.dumps(w, ensure_ascii=False).encode() + b"\n" for w in nowe)
        with ponawiaj(lambda: self.plik.open("ab")) as f:
            f.truncate(znane.dlugosc)  # drops only the rest of an interrupted write
            f.write(wiersze)
            f.flush()
            os.fsync(f.fileno())
        self._zapisz_swiadka(len(znane.wpisy) + len(nowe), poprzedni)
        bajty = znane.bajty.copy()
        bajty.update(wiersze)
        self._zapamietaj(self.slad(), _Znane((*znane.wpisy, *nowe), znane.dlugosc + len(wiersze), bajty))
        return nowe
