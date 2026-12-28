"""Writes docs/moduly/spis-klockow.md from the program, so that the list cannot differ from it."""

import re
from pathlib import Path

from tester.klocki import REJESTR

PLIK = Path(__file__).parent.parent / "docs/moduly/spis-klockow.md"
ROLE = {"kontekst": "kontekst", "sygnal": "sygnał", "potwierdzenie": "potwierdzenie"}


def spis() -> str:
    w = [
        "# Spis klocków",
        "",
        "Plik tworzy `scripts/spis_klockow.py`, nie poprawiaj go ręcznie. "
        "Ustawienia domyślne; pozostałe są w edytorze na ekranie „Strategie”.",
    ]
    nurty = dict.fromkeys(k.nurt for k in REJESTR.values())
    for nurt in sorted(nurty):
        w += ["", f"## {nurt}"]
        for k in REJESTR.values():
            if k.nurt != nurt:
                continue
            p = k.ustawienia()
            w += [
                "",
                f"**{k.nazwa}** (`{k.id}`; {', '.join(ROLE[r] for r in k.role)})",
                f"- Warunek: {k.opis(p)}.",
            ]
            if k.opis_sl:
                w.append(f"- SL: {k.opis_poziomu('sl', p)}. TP: {k.opis_poziomu('tp', p)}.")
            w.append(f"- Ustawienia: {'; '.join(_ustawienie(x) for x in k.parametry)}.")
    return re.sub(r"(\d)\.(\d)", r"\1,\2", "\n".join(w)) + "\n"


def _ustawienie(p) -> str:
    if p.opcje:
        nazwy = dict(p.opcje)
        wybrane = p.domyslna if isinstance(p.domyslna, list) else [p.domyslna]
        return f"{p.nazwa}: {', '.join(nazwy[x] for x in wybrane)}"
    return f"{p.nazwa}: {p.domyslna:g}{' ' + p.jednostka if p.jednostka else ''}"


if __name__ == "__main__":
    PLIK.write_text(spis(), encoding="utf-8")
