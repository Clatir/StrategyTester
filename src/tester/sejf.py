"""Vault: the last three years of history, closed until a strategy is frozen.

The history file is the source of truth. A pass only points to an opening recorded there,
so it survives a trip to another process and cannot be made up without leaving a trace.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from . import czas, sciezki
from .historia import Historia
from .wersja import wersja_kodu

SEJF_OD = czas.z_ny("2023-12-24 17:00")
# Fields that describe a strategy without changing its rules.
OPISOWE = {"nazwa", "opis", "uzasadnienie"}
BEZ_KOLEJNOSCI = {"kontekst", "potwierdzenie", "godziny", "dni", "formacje"}


class SejfZamkniety(Exception):
    pass


@dataclass(frozen=True)
class Przepustka:
    plik: str
    swiadek: str
    skroty: frozenset[str]

    def pasuje(self, skrot: str | None) -> bool:
        return skrot in self.skroty and any(
            skrot in z["skroty"].values() for z in Sejf(Path(self.plik), Path(self.swiadek)).otwarcia()
        )


def _tekst(x: object) -> str:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _bez_opisu(x: object) -> object:
    if isinstance(x, dict):
        w = {k: _bez_opisu(v) for k, v in x.items() if k not in OPISOWE}
        # All conditions must hold and all hours are allowed, so their order changes nothing.
        return {
            k: sorted(v, key=_tekst) if k in BEZ_KOLEJNOSCI and isinstance(v, list) else v
            for k, v in w.items()
        }
    if isinstance(x, list | tuple):
        return [_bez_opisu(v) for v in x]
    if isinstance(x, float) and x.is_integer():
        return int(x)  # 1 and 1.0 are the same rule
    return x


def skrot_definicji(definicja: dict) -> str:
    """Fingerprint of the rules alone: a new name does not make a new strategy."""
    return hashlib.sha256(_tekst(_bez_opisu(definicja)).encode()).hexdigest()[:16]


def pilnuj(do: int, prawdziwe: bool, przepustka: Przepustka | None, skrot: str | None) -> None:
    """Raises when real data up to `do` (exclusive) reach into the vault without a valid pass."""
    if prawdziwe and do > SEJF_OD and not (przepustka and przepustka.pasuje(skrot)):
        raise SejfZamkniety(
            f"Dane od {czas.tekst_ny(SEJF_OD)} (NY) są w sejfie. "
            "Najpierw zamroź strategię, potem otwórz sejf. Można to zrobić raz."
        )


class Sejf:
    """Frozen strategies and the history of openings."""

    def __init__(self, plik: Path, swiadek: Path | None = None) -> None:
        self.historia = Historia(plik, "Historia sejfu", swiadek)

    def _dopisz(self, **pola: object) -> None:
        self.historia.dopisz({**pola, "kod": wersja_kodu()})

    def zamroz(self, nazwa: str, definicja: dict) -> str:
        with self.historia.zamek():
            if self.otwarcia(nazwa):
                raise SejfZamkniety(
                    f"Strategia „{nazwa}” miała już otwarty sejf, a otwiera się go raz. Pozostałe strategie z tego wyniku przetestuj bez niej."
                )
            skrot = skrot_definicji(definicja)
            if not self.zamrozona(nazwa, definicja):
                self._dopisz(typ="zamrozenie", nazwa=nazwa, skrot_zasad=skrot, definicja=definicja)
            return skrot

    def zamrozona(self, nazwa: str, definicja: dict) -> bool:
        ostatnie = [z for z in self.historia.wpisy() if z["typ"] == "zamrozenie" and z["nazwa"] == nazwa]
        return bool(ostatnie) and ostatnie[-1]["skrot_zasad"] == skrot_definicji(definicja)

    def otwarcia(self, nazwa: str | None = None) -> list[dict]:
        return [
            z
            for z in self.historia.wpisy()
            if z["typ"] == "otwarcie" and (nazwa is None or nazwa in z["nazwy"])
        ]

    def _przepustka(self, skroty: dict[str, str]) -> Przepustka:
        return Przepustka(
            str(self.historia.plik), str(self.historia.swiadkowie[-1]), frozenset(skroty.values())
        )

    def otworz(self, strategie: dict[str, dict]) -> Przepustka:
        """One opening for all given strategies. Recorded before any data are read."""
        with self.historia.zamek():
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
            return self._przepustka(skroty)

    def powtorz(self, strategie: dict[str, dict]) -> Przepustka:
        """Recomputes an already seen result: the same rules only, and the repeat is recorded.

        The entry holds the code version, so a repeat after a bug fix can be told from the original.
        """
        with self.historia.zamek():
            skroty = {n: skrot_definicji(d) for n, d in strategie.items()}
            for nazwa, skrot in skroty.items():
                if skrot not in {z["skroty"].get(nazwa) for z in self.otwarcia(nazwa)}:
                    raise SejfZamkniety(f"Sejf dla strategii „{nazwa}” w tej wersji nie był jeszcze otwarty.")
            self._dopisz(typ="powtorka", nazwy=list(strategie))
            return self._przepustka(skroty)


def sejf_programu() -> Sejf:
    return Sejf(sciezki.wyniki() / "sejf.jsonl", sciezki.dane() / "sejf.kontrola.json")
