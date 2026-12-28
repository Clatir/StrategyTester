"""Trial counter. Every run is written down before it starts, so failed and rejected ones count too.

There is no way to reset it; see historia.py for what protects it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import sciezki
from .historia import Historia, HistoriaNaruszona, skrot
from .sejf import SEJF_OD, skrot_definicji
from .wersja import skrot_zasad, wersja_kodu

# What counts as a separate idea tried on the data. The rest only checks an existing one.
PROBY = ("wariant", "ablacja")
RODZAJE = (*PROBY, "koszty", "losowe", "opoznienie", "sejf")


class BezLicznika(Exception):
    pass


@dataclass(frozen=True)
class Proba:
    """Proof that a run is in the counter. The engine asks for it before touching real prices."""

    nr: int
    plik: str
    swiadek: str


def pilnuj(
    proba: Proba | None,
    *,
    zasady: str | None,
    koszty: dict,
    para: str,
    od: int,
    do: int,
    opoznienie: int | None = None,
) -> None:
    """Called for real prices: this very computation has to be written down and still running.

    `od`: the earliest signal, `do`: end of the data used. `opoznienie`: None where it is not known.
    """
    if proba:
        wpisy = Licznik(Path(proba.plik).parent, Path(proba.swiadek)).wpisy()
        moje = {w["typ"]: w for w in wpisy if w["nr"] == proba.nr}
        s = moje.get("start")
        if s and "koniec" not in moje and (s["zasady"], s["koszty"]) == (zasady, koszty):
            z = s["zakres"]
            ten_kod = s["kod_zasad"] == kod_zasad(s["definicja"])
            ten_moment = opoznienie in (None, s.get("opoznienie", 0))
            if para in z["pary"] and z["od"] <= od and do <= z["do"] and ten_kod and ten_moment:
                return
    raise BezLicznika(
        "Wynik na prawdziwych cenach można policzyć tylko przez licznik prób, "
        "z tymi samymi zasadami, kosztami i zakresem, które są w nim zapisane."
    )


def kod_zasad(definicja: dict) -> str:
    """Fingerprint of the code that gives these rules their meaning."""
    return skrot_zasad(_klocki(definicja))


def _klocki(x: object) -> set[str]:
    """Ids of all blocks used in a definition."""
    if isinstance(x, dict):
        swoj = {x["klocek"]} if isinstance(x.get("klocek"), str) else set()
        return swoj.union(*(_klocki(v) for v in x.values()))
    return set().union(*(_klocki(v) for v in x)) if isinstance(x, list | tuple) else set()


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
        opoznienie: int = 0,
    ) -> Proba:
        """Called before anything is computed."""
        if rodzaj not in RODZAJE:
            raise ValueError(f"Nieznany rodzaj próby: {rodzaj}")
        with self.historia.zamek():
            starty = [w for w in self.wpisy() if w["typ"] == "start"]
            zasady, kod = skrot_definicji(definicja), kod_zasad(definicja)
            if rodzaj == "sejf" and zakres["od"] < SEJF_OD:
                raise BezLicznika("Przebieg „sejf” może obejmować tylko okres zamknięty w sejfie.")
            # The vault has its own range by nature; the other checks repeat a counted run exactly.
            if rodzaj not in PROBY and not self.policzona(definicja, None if rodzaj == "sejf" else zakres):
                raise BezLicznika(
                    f"Przebieg „{rodzaj}” dotyczy zasad, zakresu albo wersji kodu, "
                    "które nie były jeszcze policzone jako próba."
                )
            nr = 1 + len(starty)
            self.historia.dopisz(
                {
                    "typ": "start", "nr": nr, "rodzaj": rodzaj, "strategia": strategia, "zasady": zasady,
                    "definicja": definicja, "zakres": zakres, "koszty": koszty, "dane": dane, "ziarno": ziarno,
                    "kod": wersja_kodu(), "kod_zasad": kod, **({"opoznienie": opoznienie} if opoznienie else {}),
                }
            )  # fmt: skip
            return Proba(nr, str(self.historia.plik), str(self.historia.swiadkowie[-1]))

    def policzona(self, definicja: dict, zakres: dict | None = None) -> bool:
        """Whether these rules were counted as a trial by the present code (in this range, if given)."""
        szukane = skrot_definicji(definicja), kod_zasad(definicja)
        return any(
            w["typ"] == "start" and w["rodzaj"] in PROBY and (w["zasady"], w["kod_zasad"]) == szukane
            and zakres in (None, w["zakres"])
            for w in self.wpisy()
        )  # fmt: skip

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
