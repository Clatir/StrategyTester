"""Append-only history used by the trial counter and the vault.

Entries are chained by hashes and a small second file (the witness) remembers how many there were,
so a cut, edited or deleted history stops the program instead of starting from zero.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

from .zamek import zamek


class HistoriaNaruszona(Exception):
    pass


def skrot(x: object) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _ponawiaj[T](f: Callable[[], T], ile_s: float = 5.0) -> T:
    """Windows refuses to replace or open a file for the moment another process has it open."""
    koniec = time.monotonic() + ile_s
    while True:
        try:
            return f()
        except PermissionError:
            if time.monotonic() > koniec:
                raise
            time.sleep(0.02)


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
                    x = json.loads(_ponawiaj(p.read_bytes))
                    w.append({"wpisy": int(x["wpisy"]), "ostatni": str(x["ostatni"])})
                except (ValueError, KeyError, TypeError) as e:
                    raise self._blad(f"ma uszkodzony plik kontrolny {p}", p) from e
        return w

    def _czytaj(self) -> tuple[list[dict], int]:
        """Checked entries and the length in bytes of the part that is complete."""
        # The witnesses first: another window may add an entry between the two reads.
        swiadectwa = self._swiadectwa()
        dane = _ponawiaj(self.plik.read_bytes) if self.plik.exists() else b""
        if not swiadectwa and dane:
            swiadectwa = self._swiadectwa()  # the very first entry may have come in between
            if not swiadectwa:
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
        return self._czytaj()[0]

    def _zapisz_swiadka(self, wpisy: int, ostatni: str) -> None:
        for p in self.swiadkowie:
            p.parent.mkdir(parents=True, exist_ok=True)
            nowy = p.with_suffix(".nowy")
            with nowy.open("w", encoding="utf-8") as f:
                json.dump({"wpisy": wpisy, "ostatni": ostatni}, f)
                f.flush()
                os.fsync(f.fileno())
            _ponawiaj(partial(nowy.replace, p))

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
        with self.plik.open("ab") as f:
            f.truncate(dlugosc)  # drops only the rest of an interrupted write
            f.write(json.dumps(wpis, ensure_ascii=False).encode() + b"\n")
            f.flush()
            os.fsync(f.fileno())
        self._zapisz_swiadka(len(wpisy) + 1, wpis["skrot"])
        return wpis
