"""Trial counter. Every run is written down before it starts, so failed and rejected ones count too.

There is no way to reset it; see historia.py for what protects it.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import sciezki
from .historia import Historia, HistoriaNaruszona, skrot
from .sejf import skrot_definicji
from .wersja import skrot_zasad, wersja_kodu

# What counts as a separate idea tried on the data. The rest only checks an existing one.
PROBY = ("wariant", "ablacja")
RODZAJE = (*PROBY, "koszty", "losowe", "sejf")


class BezLicznika(Exception):
    pass


@dataclass(frozen=True)
class Proba:
    """Proof that a run is in the counter. The engine asks for it before touching real prices."""

    nr: int
    plik: str
    swiadek: str


@lru_cache(4096)
def _zapisana(p: Proba) -> bool:
    wpisy = Licznik(Path(p.plik).parent, Path(p.swiadek)).wpisy()
    return any(w["typ"] == "start" and w["nr"] == p.nr for w in wpisy)


def pilnuj(prawdziwe: bool, proba: Proba | None) -> None:
    if prawdziwe and not (proba and _zapisana(proba)):
        raise BezLicznika("Wynik na prawdziwych cenach można policzyć tylko przez licznik prób.")


class Licznik:
    def __init__(self, folder: Path, swiadek: Path | None = None) -> None:
        self.historia = Historia(folder / "licznik_prob.jsonl", "Historia prób", swiadek)

    def wpisy(self) -> list[dict]:
        return self.historia.wpisy()

    def rozpocznij(
        self,
        rodzaj: str,
        strategia: str,
        definicja: dict,
        *,
        zakres: dict,
        koszty: dict,
        dane: str,
        ziarno: int = 0,
    ) -> Proba:
        """Called before anything is computed."""
        if rodzaj not in RODZAJE:
            raise ValueError(f"Nieznany rodzaj próby: {rodzaj}")
        with self.historia.zamek():
            starty = [w for w in self.wpisy() if w["typ"] == "start"]
            zasady = skrot_definicji(definicja)
            if rodzaj not in PROBY and zasady not in {w["zasady"] for w in starty if w["rodzaj"] in PROBY}:
                raise BezLicznika(
                    f"Przebieg „{rodzaj}” dotyczy zasad, które nie były jeszcze policzone jako próba."
                )
            nr = 1 + len(starty)
            self.historia.dopisz(
                {
                    "typ": "start", "nr": nr, "rodzaj": rodzaj, "strategia": strategia, "zasady": zasady,
                    "definicja": definicja, "zakres": zakres, "koszty": koszty, "dane": dane, "ziarno": ziarno,
                    "kod": wersja_kodu(), "kod_zasad": skrot_zasad(),
                }
            )  # fmt: skip
            return Proba(nr, str(self.historia.plik), str(self.historia.swiadek))

    def zakoncz(self, proba: Proba, wynik: dict) -> None:
        with self.historia.zamek():
            self.historia.dopisz({"typ": "koniec", "nr": proba.nr, "wynik": wynik})

    def przebiegi(self) -> int:
        return sum(w["typ"] == "start" for w in self.wpisy())

    def proby(self, strategia: str | None = None) -> int:
        """Different rule sets tried: settings, range and the code that gives them meaning.

        Repeating the same run does not add a new idea.
        """
        return len(
            {
                (w["zasady"], w["kod_zasad"], skrot(w["zakres"]))
                for w in self.wpisy()
                if w["typ"] == "start" and w["rodzaj"] in PROBY and strategia in (None, w["strategia"])
            }
        )

    def bez_wynikow(self) -> list[dict]:
        """Copy that may be published: what was run and when, never what came out."""
        pola = ("nr", "czas", "rodzaj", "strategia", "zasady", "kod", "skrot")
        return [{p: w[p] for p in pola} for w in self.wpisy() if w["typ"] == "start"]

    def sprawdz_z_kopia(self, kopia: list[dict]) -> None:
        """Compares with a published copy, which also survives the loss of both local files."""
        if self.bez_wynikow()[: len(kopia)] != kopia:
            raise HistoriaNaruszona("Historia prób nie zgadza się z opublikowaną kopią.")


def licznik_programu() -> Licznik:
    return Licznik(sciezki.wyniki(), sciezki.dane() / "licznik_prob.kontrola.json")
