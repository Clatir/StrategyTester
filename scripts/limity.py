#!/usr/bin/env python3
"""Size limits of memory files and integrity of docs/zadania.json."""

import json
import re
import sys
from pathlib import Path

KORZEN = Path(__file__).resolve().parent.parent


def main() -> int:
    bledy = []
    postep = (KORZEN / "docs/postep.md").stat().st_size
    if postep > 20_000:
        bledy.append(f"docs/postep.md ma {postep} bajtów (limit 20 000): przenieś wpisy do docs/archiwum/")
    linie = len((KORZEN / "CLAUDE.md").read_text(encoding="utf-8").splitlines())
    if linie > 60:
        bledy.append(f"CLAUDE.md ma {linie} linii (limit 60)")
    male = [(KORZEN / "docs/decyzje.md", 200_000)]
    # The list of blocks is generated from the code, nobody reads it whole.
    male += [(p, 20_000) for p in (KORZEN / "docs/moduly").glob("*.md") if p.name != "spis-klockow.md"]
    for plik, limit in male:
        if (ma := plik.stat().st_size) > limit:
            bledy.append(f"{plik.relative_to(KORZEN)} ma {ma} bajtów (limit {limit})")
    lista = (KORZEN / "docs/postep.md").read_text(encoding="utf-8").partition("## Do przejrzenia")[2]
    if (ile := len(re.findall(r"^\d+\. ", lista.partition("\n## ")[0], re.M))) > 15:
        bledy.append(f"docs/postep.md: „Do przejrzenia” ma {ile} pozycji (limit 15)")
    zadania = json.loads((KORZEN / "docs/zadania.json").read_text(encoding="utf-8"))["punkty"]
    for z in zadania:
        if set(z) != {"id", "faza", "opis", "polecenie", "passes", "dowod"}:
            bledy.append(f"zadania.json: zły zestaw pól w {z.get('id')}")
        elif z["passes"] and not z["dowod"]:
            bledy.append(f"zadania.json: {z['id']} zamknięty bez dowodu")
    for b in bledy:
        print("LIMIT: " + b, file=sys.stderr)
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
