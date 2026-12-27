"""Trial counter. Every run is written down before it starts, so failed and rejected ones count too.

There is no way to reset it: entries are chained by hashes and a second file remembers the
length and the last hash, so a cut, edited or deleted history stops the program.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from functools import lru_cache
from pathlib import Path

from .sejf import skrot_definicji
from .zamek import zamek

# What counts as a separate idea tried on the data. The rest only checks an existing one.
PROBY = ("wariant", "ablacja")
RODZAJE = (*PROBY, "koszty", "losowe", "sejf")


class LicznikNaruszony(Exception):
    pass


def _skrot(x: object) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


@lru_cache(1)
def wersja_kodu() -> str:
    """Fingerprint of the program's own source, the same with or without git."""
    folder = Path(__file__).parent
    gotowa = folder / "_wersja.txt"  # written by the .exe build, where sources are not shipped
    if gotowa.exists():
        return gotowa.read_text(encoding="utf-8").strip()
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*.py")):
        h.update(p.relative_to(folder).as_posix().encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


class Licznik:
    def __init__(self, folder: Path) -> None:
        self.plik = folder / "licznik_prob.jsonl"
        self.swiadek = folder / "licznik_prob.kontrola.json"

    def wpisy(self) -> list[dict]:
        """All entries after checking that nothing was removed or changed."""
        wiersze = self.plik.read_text(encoding="utf-8").splitlines() if self.plik.exists() else []
        try:
            wpisy = [json.loads(w) for w in wiersze]
        except ValueError as e:
            raise LicznikNaruszony(self._opis("zawiera uszkodzony wpis")) from e
        poprzedni = ""
        for w in wpisy:
            if w.get("poprzedni") != poprzedni or w.get("skrot") != _skrot(
                {k: v for k, v in w.items() if k != "skrot"}
            ):
                raise LicznikNaruszony(self._opis("ma zmieniony wpis"))
            poprzedni = w["skrot"]
        if self.swiadek.exists():
            s = json.loads(self.swiadek.read_text(encoding="utf-8"))
            # The history is written first, so after a crash it may be ahead of the witness.
            if len(wpisy) < s["wpisy"] or (s["wpisy"] and wpisy[s["wpisy"] - 1]["skrot"] != s["ostatni"]):
                raise LicznikNaruszony(self._opis("jest krótszy niż był"))
        elif wpisy:
            raise LicznikNaruszony(self._opis("nie ma pliku kontrolnego"))
        return wpisy

    def _opis(self, co: str) -> str:
        return (
            f"Licznik prób ({self.plik}) {co}. Licznika nie można zerować ani poprawiać: "
            "przywróć plik z kopii, bo bez niego liczba prób w raporcie byłaby nieprawdziwa."
        )

    def _dopisz(self, wpis: dict) -> dict:
        wpisy = self.wpisy()
        wpis = {
            **wpis,
            "czas": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "poprzedni": wpisy[-1]["skrot"] if wpisy else "",
        }
        wpis["skrot"] = _skrot(wpis)
        with self.plik.open("a", encoding="utf-8") as f:
            f.write(json.dumps(wpis, ensure_ascii=False) + "\n")
        kontrola = json.dumps({"wpisy": len(wpisy) + 1, "ostatni": wpis["skrot"]})
        nowy = self.swiadek.with_suffix(".nowy")
        nowy.write_text(kontrola, encoding="utf-8")
        nowy.replace(self.swiadek)
        return wpis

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
    ) -> int:
        """Called before anything is computed. Returns the run number."""
        if rodzaj not in RODZAJE:
            raise ValueError(f"Nieznany rodzaj próby: {rodzaj}")
        with zamek(self.plik):
            nr = 1 + sum(w["typ"] == "start" for w in self.wpisy())
            self._dopisz(
                {
                    "typ": "start", "nr": nr, "rodzaj": rodzaj, "strategia": strategia,
                    "zasady": skrot_definicji(definicja), "definicja": definicja, "zakres": zakres,
                    "koszty": koszty, "dane": dane, "ziarno": ziarno, "kod": wersja_kodu(),
                }
            )  # fmt: skip
            return nr

    def zakoncz(self, nr: int, wynik: dict) -> None:
        with zamek(self.plik):
            self._dopisz({"typ": "koniec", "nr": nr, "wynik": wynik})

    def przebiegi(self) -> int:
        return sum(w["typ"] == "start" for w in self.wpisy())

    def proby(self, strategia: str | None = None) -> int:
        """Different rule sets tried. Repeating the same run does not add a new idea."""
        return len(
            {
                (w["zasady"], _skrot(w["zakres"]))
                for w in self.wpisy()
                if w["typ"] == "start" and w["rodzaj"] in PROBY and strategia in (None, w["strategia"])
            }
        )

    def bez_wynikow(self) -> list[dict]:
        """Copy that may be published: what was run and when, never what came out."""
        pola = ("nr", "czas", "rodzaj", "strategia", "zasady", "kod", "skrot")
        return [{p: w[p] for p in pola} for w in self.wpisy() if w["typ"] == "start"]
