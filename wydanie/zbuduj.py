"""Builds the program for this system.

python wydanie/zbuduj.py            one file, dist/TesterStrategii(.exe)
python wydanie/zbuduj.py --folder   a folder for the installer, dist/TesterStrategii/
"""

import argparse
import os
import sys
from pathlib import Path

import PyInstaller.__main__

from tester.wersja import GOTOWA, zapisz_do_wydania

REPO = Path(__file__).resolve().parent.parent
# Part of every Windows 10 and 11.
SYSTEMOWE = set(
    [
        "advapi32",
        "bcrypt",
        "bcryptprimitives",
        "comctl32",
        "crypt32",
        "gdi32",
        "iphlpapi",
        "kernel32",
        "ntdll",
        "ole32",
        "oleaut32",
        "pdh",
        "powrprof",
        "propsys",
        "psapi",
        "rpcrt4",
        "shell32",
        "ucrtbase",
        "user32",
        "userenv",
        "version",
        "ws2_32",
    ]
)
ZBEDNE = {"tbb12", "vcomp140"}  # other ways of numba to use many threads; the program uses processes


def brakujace(folder: Path) -> dict[str, str]:
    """Libraries that the program would look for on the user's computer, and who needs each of them."""
    import pefile

    pliki = [x for x in folder.rglob("*") if x.suffix.lower() in (".dll", ".pyd", ".exe")]
    w_paczce = {x.stem.lower() for x in pliki}
    braki = {}
    for x in pliki:
        pe = pefile.PE(str(x), fast_load=True)
        pe.parse_data_directories([1, 13])  # imports, also the delayed ones
        for wpis in (
            *getattr(pe, "DIRECTORY_ENTRY_IMPORT", ()),
            *getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", ()),
        ):
            n = wpis.dll.decode().lower().removesuffix(".dll")
            if not n.startswith("api-ms-win-") and n not in SYSTEMOWE | ZBEDNE | w_paczce:
                braki[n] = x.name
        pe.close()
    return braki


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
if folder and sys.platform == "win32" and (braki := brakujace(REPO / "dist" / "TesterStrategii")):
    raise SystemExit(f"W paczce brakuje bibliotek: {braki}. Na innym komputerze program nie ruszy.")
