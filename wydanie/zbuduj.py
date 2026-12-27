"""Builds the program for this system.

python wydanie/zbuduj.py            one file, dist/TesterStrategii(.exe)
python wydanie/zbuduj.py --folder   a folder for the installer, dist/TesterStrategii/
"""

import argparse
import os
from pathlib import Path

import PyInstaller.__main__

from tester.wersja import GOTOWA, zapisz_do_wydania

REPO = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument("--folder", action="store_true")
folder = p.parse_args().folder
os.environ["TESTER_BUDOWA"] = "folder" if folder else "plik"
zapisz_do_wydania()
try:
    PyInstaller.__main__.run(
        [str(REPO / "wydanie/tester.spec"), "--noconfirm", "--log-level", "WARN",
         "--distpath", str(REPO / "dist"), "--workpath", str(REPO / "build" / ("folder" if folder else "plik"))]
    )  # fmt: skip
finally:
    GOTOWA.unlink()
