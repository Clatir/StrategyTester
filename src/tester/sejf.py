"""Vault: the last three years of history, closed until a strategy is frozen.

The history file is the source of truth. A pass only points to an opening recorded there,
so it survives a trip to another process and cannot be made up without leaving a trace.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from . import czas

SEJF_OD = czas.z_ny("2023-12-24 17:00")
# Fields that describe a strategy without changing its rules.
OPISOWE = {"nazwa", "opis", "uzasadnienie"}


class SejfZamkniety(Exception):
    pass


@dataclass(frozen=True)
class Przepustka:
    plik: str
    skroty: frozenset[str]

    def pasuje(self, skrot: str | None) -> bool:
        return skrot in self.skroty and any(
            skrot in z["skroty"].values() for z in Sejf(Path(self.plik)).otwarcia()
        )


def _bez_opisu(x: object) -> object:
    if isinstance(x, dict):
        return {k: _bez_opisu(v) for k, v in x.items() if k not in OPISOWE}
    if isinstance(x, list | tuple):
        return [_bez_opisu(v) for v in x]
    if isinstance(x, float) and x.is_integer():
        return int(x)  # 1 and 1.0 are the same rule
    return x


def skrot_definicji(definicja: dict) -> str:
    """Fingerprint of the rules alone: a new name does not make a new strategy."""
    tekst = json.dumps(_bez_opisu(definicja), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(tekst.encode()).hexdigest()[:16]


def pilnuj(do: int, prawdziwe: bool, przepustka: Przepustka | None, skrot: str | None) -> None:
    """Raises when real data up to `do` (exclusive) reach into the vault without a valid pass."""
    if prawdziwe and do > SEJF_OD and not (przepustka and przepustka.pasuje(skrot)):
        raise SejfZamkniety(
            f"Dane od {czas.tekst_ny(SEJF_OD)} (NY) są w sejfie. "
            "Najpierw zamroź strategię, potem otwórz sejf. Można to zrobić raz."
        )


@contextlib.contextmanager
def _zamek(plik: Path) -> Iterator[None]:
    """Lock file held from the check to the write, so two windows cannot open the vault at once."""
    zamek = plik.with_suffix(".zamek")
    zamek.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(200):
        try:
            os.close(os.open(zamek, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            with contextlib.suppress(FileNotFoundError):
                if time.time() - zamek.stat().st_mtime > 30:  # left by a killed process
                    zamek.unlink()
            time.sleep(0.05)
    else:
        raise SejfZamkniety("Inne okno programu właśnie używa sejfu. Spróbuj ponownie.")
    try:
        yield
    finally:
        zamek.unlink(missing_ok=True)


class Sejf:
    """Frozen strategies and the history of openings, one JSON line per event."""

    def __init__(self, plik: Path) -> None:
        self.plik = plik

    def _zdarzenia(self) -> list[dict]:
        if not self.plik.exists():
            return []
        return [json.loads(w) for w in self.plik.read_text(encoding="utf-8").splitlines() if w]

    def _dopisz(self, **pola: object) -> None:
        pola["czas"] = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        with self.plik.open("a", encoding="utf-8") as f:
            f.write(json.dumps(pola, ensure_ascii=False) + "\n")

    def zamroz(self, nazwa: str, definicja: dict) -> str:
        with _zamek(self.plik):
            if self.otwarcia(nazwa):
                raise SejfZamkniety(f"Strategia „{nazwa}” miała już otwarty sejf. Nie można jej zmienić.")
            skrot = skrot_definicji(definicja)
            if not self.zamrozona(nazwa, definicja):
                self._dopisz(typ="zamrozenie", nazwa=nazwa, skrot=skrot, definicja=definicja)
            return skrot

    def zamrozona(self, nazwa: str, definicja: dict) -> bool:
        ostatnie = [z for z in self._zdarzenia() if z["typ"] == "zamrozenie" and z["nazwa"] == nazwa]
        return bool(ostatnie) and ostatnie[-1]["skrot"] == skrot_definicji(definicja)

    def otwarcia(self, nazwa: str | None = None) -> list[dict]:
        return [
            z for z in self._zdarzenia() if z["typ"] == "otwarcie" and (nazwa is None or nazwa in z["nazwy"])
        ]

    def otworz(self, strategie: dict[str, dict]) -> Przepustka:
        """One opening for all given strategies. Recorded before any data are read."""
        with _zamek(self.plik):
            skroty = {n: skrot_definicji(d) for n, d in strategie.items()}
            for nazwa, definicja in strategie.items():
                if not self.zamrozona(nazwa, definicja):
                    raise SejfZamkniety(f"Strategia „{nazwa}” nie jest zamrożona w tej wersji.")
                if self.otwarcia(nazwa):
                    raise SejfZamkniety(f"Sejf dla strategii „{nazwa}” był już otwarty. Można to zrobić raz.")
            dawne = {s for z in self.otwarcia() for s in z["skroty"].values()}
            if dawne & set(skroty.values()):
                raise SejfZamkniety("Strategia o takich samych zasadach miała już otwarty sejf.")
            self._dopisz(typ="otwarcie", nazwy=list(strategie), skroty=skroty)
            return Przepustka(str(self.plik), frozenset(skroty.values()))

    def powtorz(self, strategie: dict[str, dict]) -> Przepustka:
        """Recomputes an already seen result: the same rules only, and the repeat is recorded."""
        with _zamek(self.plik):
            for nazwa, definicja in strategie.items():
                if skrot_definicji(definicja) not in {z["skroty"].get(nazwa) for z in self.otwarcia(nazwa)}:
                    raise SejfZamkniety(f"Sejf dla strategii „{nazwa}” w tej wersji nie był jeszcze otwarty.")
            self._dopisz(typ="powtorka", nazwy=list(strategie))
            return Przepustka(str(self.plik), frozenset(skrot_definicji(d) for d in strategie.values()))
