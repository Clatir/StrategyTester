"""Vault: the last three years of history, closed until a strategy is frozen.

`Przepustka` can only be created by `otworz`, which checks the frozen definition, writes the
opening to the history first, and refuses a second opening of the same strategy.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from . import czas

SEJF_OD = czas.z_ny("2023-12-24 17:00")
_PIECZEC = object()


class SejfZamkniety(Exception):
    pass


@dataclass(frozen=True)
class Przepustka:
    skroty: frozenset[str]
    pieczec: object

    def pasuje(self, skrot: str | None) -> bool:
        return self.pieczec is _PIECZEC and skrot in self.skroty


def skrot_definicji(definicja: dict) -> str:
    tekst = json.dumps(definicja, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(tekst.encode()).hexdigest()[:16]


def pilnuj(ostatnia: int, prawdziwe: bool, przepustka: Przepustka | None, skrot: str | None) -> None:
    """Raises when real data reach into the vault without a valid pass for this strategy."""
    if prawdziwe and ostatnia >= SEJF_OD and not (przepustka and przepustka.pasuje(skrot)):
        raise SejfZamkniety(
            f"Dane od {czas.tekst_ny(SEJF_OD)} (NY) są w sejfie. "
            "Najpierw zamroź strategię, potem otwórz sejf. Można to zrobić raz."
        )


class Sejf:
    """Frozen strategies and the history of openings, one JSON line per event."""

    def __init__(self, plik: Path) -> None:
        self.plik = plik

    def _zdarzenia(self) -> list[dict]:
        if not self.plik.exists():
            return []
        return [json.loads(w) for w in self.plik.read_text(encoding="utf-8").splitlines() if w]

    def _dopisz(self, **pola: object) -> None:
        self.plik.parent.mkdir(parents=True, exist_ok=True)
        pola["czas"] = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        with self.plik.open("a", encoding="utf-8") as f:
            f.write(json.dumps(pola, ensure_ascii=False) + "\n")

    def zamroz(self, nazwa: str, definicja: dict) -> str:
        skrot = skrot_definicji(definicja)
        for z in self._zdarzenia():
            if z["typ"] == "otwarcie" and nazwa in z["nazwy"]:
                raise SejfZamkniety(f"Strategia „{nazwa}” miała już otwarty sejf. Nie można jej zmienić.")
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
        for nazwa, definicja in strategie.items():
            if not self.zamrozona(nazwa, definicja):
                raise SejfZamkniety(f"Strategia „{nazwa}” nie jest zamrożona w tej wersji.")
            if self.otwarcia(nazwa):
                raise SejfZamkniety(f"Sejf dla strategii „{nazwa}” był już otwarty. Można to zrobić raz.")
        skroty = {n: skrot_definicji(d) for n, d in strategie.items()}
        # The same rules under a new name would be a second look at the vault.
        dawne = {s for z in self.otwarcia() for s in z["skroty"].values()}
        if dawne & set(skroty.values()):
            raise SejfZamkniety("Strategia o takich samych zasadach miała już otwarty sejf.")
        self._dopisz(typ="otwarcie", nazwy=list(strategie), skroty=skroty)
        return Przepustka(frozenset(skroty.values()), _PIECZEC)
