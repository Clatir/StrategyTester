"""Builds the program for this system: python wydanie/zbuduj.py"""

from pathlib import Path

import PyInstaller.__main__

from tester.wersja import GOTOWA, zapisz_do_wydania

REPO = Path(__file__).resolve().parent.parent
zapisz_do_wydania()
try:
    PyInstaller.__main__.run(
        [str(REPO / "wydanie/tester.spec"), "--noconfirm", "--log-level", "WARN",
         "--distpath", str(REPO / "dist"), "--workpath", str(REPO / "build")]
    )  # fmt: skip
finally:
    GOTOWA.unlink()
