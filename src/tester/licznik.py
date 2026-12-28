"""Trial counter. Every run is written down before it starts, so failed and rejected ones count too.

There is no way to reset it; see historia.py for what protects it.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import chain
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
        moje = Licznik(Path(proba.plik).parent, Path(proba.swiadek)).przebieg(proba.nr)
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


# Entries of every run by its number. The engine asks twice for every computation, and a search leaves tens
# of thousands of entries to look through.
_PO_NR: dict[Path, tuple[tuple[dict, ...], dict[int, dict[str, dict]]]] = {}


class Licznik:
    def __init__(self, folder: Path, swiadek: Path | None = None) -> None:
        self.historia = Historia(folder / "licznik_prob.jsonl", "Historia prób", swiadek)

    def wpisy(self) -> list[dict]:
        return self.historia.wpisy()

    def przebieg(self, nr: int) -> dict[str, dict]:
        """Entries of one run by their type."""
        wpisy = self.historia.sprawdzone()
        znane = _PO_NR.get(self.historia.plik)
        if not znane or znane[0] is not wpisy:
            po_nr: dict[int, dict[str, dict]] = {}
            for w in wpisy:
                po_nr.setdefault(w["nr"], {})[w["typ"]] = w
            znane = _PO_NR[self.historia.plik] = wpisy, po_nr
        return znane[1].get(nr, {})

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
        return self.rozpocznij_wiele(
            [{"rodzaj": rodzaj, "strategia": strategia, "definicja": definicja, "zakres": zakres, "koszty": koszty,
              "dane": dane, "ziarno": ziarno, "opoznienie": opoznienie}]
        )[0]  # fmt: skip

    def rozpocznij_wiele(self, przebiegi: Sequence[dict]) -> list[Proba]:
        """`przebiegi`: arguments of `rozpocznij`. One that is refused stops them all."""
        with self.historia.zamek():
            dawne = self.historia.sprawdzone()
            nr = 1 + sum(w["typ"] == "start" for w in dawne)
            nowe: list[dict] = []
            for i, p in enumerate(przebiegi):
                nowe.append(self._start(nr + i, chain(dawne, nowe), **p))
            self.historia.dopisz_wiele(nowe)
        plik, swiadek = str(self.historia.plik), str(self.historia.swiadkowie[-1])
        return [Proba(w["nr"], plik, swiadek) for w in nowe]

    @staticmethod
    def _start(
        nr: int, wczesniej: Iterable[dict], *, rodzaj: str, strategia: str, definicja: dict, zakres: dict,
        koszty: dict, dane: str, ziarno: int = 0, opoznienie: int = 0,
    ) -> dict:  # fmt: skip
        if rodzaj not in RODZAJE:
            raise ValueError(f"Nieznany rodzaj próby: {rodzaj}")
        if rodzaj == "sejf" and zakres["od"] < SEJF_OD:
            raise BezLicznika("Przebieg „sejf” może obejmować tylko okres zamknięty w sejfie.")
        # The vault has its own range by nature; the other checks repeat a counted run exactly.
        if rodzaj not in PROBY and not _policzona(wczesniej, definicja, None if rodzaj == "sejf" else zakres):
            raise BezLicznika(
                f"Przebieg „{rodzaj}” dotyczy zasad, zakresu albo wersji kodu, "
                "które nie były jeszcze policzone jako próba."
            )
        return {
            "typ": "start", "nr": nr, "rodzaj": rodzaj, "strategia": strategia, "zasady": skrot_definicji(definicja),
            "definicja": definicja, "zakres": zakres, "koszty": koszty, "dane": dane, "ziarno": ziarno,
            "kod": wersja_kodu(), "kod_zasad": kod_zasad(definicja), **({"opoznienie": opoznienie} if opoznienie else {}),
        }  # fmt: skip

    def policzona(self, definicja: dict, zakres: dict | None = None) -> bool:
        """Whether these rules were counted as a trial by the present code (in this range, if given)."""
        return _policzona(self.wpisy(), definicja, zakres)

    def zakoncz(self, proba: Proba, wynik: dict) -> None:
        self.zakoncz_wiele([(proba, wynik)])

    def zakoncz_wiele(self, wyniki: Iterable[tuple[Proba, dict]]) -> None:
        with self.historia.zamek():
            self.historia.dopisz_wiele([{"typ": "koniec", "nr": p.nr, "wynik": w} for p, w in wyniki])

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


def _policzona(wpisy: Iterable[dict], definicja: dict, zakres: dict | None) -> bool:
    szukane = skrot_definicji(definicja), kod_zasad(definicja)
    return any(
        w["typ"] == "start" and w["rodzaj"] in PROBY and (w["zasady"], w["kod_zasad"]) == szukane
        and zakres in (None, w["zakres"])
        for w in wpisy
    )  # fmt: skip


def licznik_programu() -> Licznik:
    return Licznik(sciezki.wyniki(), sciezki.dane() / "licznik_prob.kontrola.json")
