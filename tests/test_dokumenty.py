"""Documents that must not drift away from the program."""

import runpy
from pathlib import Path

REPO = Path(__file__).parent.parent


def test_spis_klockow_jest_aktualny():
    m = runpy.run_path(str(REPO / "scripts/spis_klockow.py"))
    assert m["PLIK"].read_text(encoding="utf-8") == m["spis"](), "Uruchom scripts/spis_klockow.py."
