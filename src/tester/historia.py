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

from .zamek import zamek


class HistoriaNaruszona(Exception):
    pass


def skrot(x: object) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


class Historia:
    """`swiadek`: the program keeps it with the market data, so losing the results folder alone
    does not start the history from zero."""

    def __init__(self, plik: Path, nazwa: str, swiadek: Path | None = None) -> None:
        self.plik = plik
        self.nazwa = nazwa
        self.swiadek = swiadek or plik.with_suffix(".kontrola.json")

    def _blad(self, co: str) -> HistoriaNaruszona:
        return HistoriaNaruszona(
            f"{self.nazwa} ({self.plik}) {co}. Tej historii nie można zerować ani poprawiać: "
            "przywróć plik z kopii, bo bez niego liczby w raporcie byłyby nieprawdziwe."
        )

    def _czytaj(self) -> tuple[list[dict], int]:
        """Checked entries and the length in bytes of the part that is complete."""
        # The witness first: another window may add an entry between the two reads.
        s = json.loads(self.swiadek.read_text(encoding="utf-8")) if self.swiadek.exists() else None
        dane = self.plik.read_bytes() if self.plik.exists() else b""
        if s is None:
            if dane:
                raise self._blad("nie ma pliku kontrolnego")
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
        if len(wpisy) < s["wpisy"] or (s["wpisy"] and wpisy[s["wpisy"] - 1]["skrot"] != s["ostatni"]):
            raise self._blad("jest krótsza niż była")
        return wpisy, dlugosc

    def wpisy(self) -> list[dict]:
        """All entries after checking that nothing was removed or changed."""
        return self._czytaj()[0]

    def _zapisz_swiadka(self, wpisy: int, ostatni: str) -> None:
        self.swiadek.parent.mkdir(parents=True, exist_ok=True)
        nowy = self.swiadek.with_suffix(".nowy")
        nowy.write_text(json.dumps({"wpisy": wpisy, "ostatni": ostatni}), encoding="utf-8")
        nowy.replace(self.swiadek)

    def zamek(self):
        """Hold it from the check to the write."""
        return zamek(self.plik)

    def dopisz(self, wpis: dict) -> dict:
        """Call it only while holding `zamek`."""
        wpisy, dlugosc = self._czytaj()
        if not self.swiadek.exists():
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
