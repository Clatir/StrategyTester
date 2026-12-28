"""Makes the installer from dist/TesterStrategii/ and writes SHA-256 sums of everything to publish.

python wydanie/instalator.py [--program <folder>] [--do <folder>] [--makensis <program>]
Needs NSIS 3: `apt install nsis` on Linux, `choco install nsis` on Windows.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from tester import __version__

REPO = Path(__file__).resolve().parent.parent
NAZWA = "TesterStrategii-Instalator.exe"
SUMY = "SHA256.txt"


def makensis(podany: str | None) -> str:
    # The installer of NSIS does not add itself to the path.
    miejsca = [podany, shutil.which("makensis"), *(
        str(Path(os.environ[z]) / "NSIS" / "makensis.exe") for z in ("ProgramFiles(x86)", "ProgramFiles") if z in os.environ
    )]  # fmt: skip
    for m in miejsca:
        if m and Path(m).exists():
            return m
    raise SystemExit("Nie ma programu makensis (NSIS 3).")


def zbuduj(program: Path, do: Path, nsis: str, wersja: str = __version__) -> Path:
    if not (program / "TesterStrategii.exe").is_file() or not (program / "_internal").is_dir():
        raise SystemExit(
            f"W {program} nie ma zbudowanego programu. Najpierw: python wydanie/zbuduj.py --folder"
        )
    # The installer swaps these two by name; a third thing would never reach its place.
    if obce := {p.name for p in program.iterdir()} - {"TesterStrategii.exe", "_internal"}:
        raise SystemExit(f"Instalator nie wie, co zrobić z: {', '.join(sorted(obce))}")
    do.mkdir(parents=True, exist_ok=True)
    wynik = (do / NAZWA).resolve()
    # Windows accepts only numbers in the version of a file.
    liczby = (re.findall(r"\d+", wersja) + ["0"] * 4)[:4]
    subprocess.run(
        [nsis, "-V2", "-WX", "-INPUTCHARSET", "UTF8", f"-DWERSJA={wersja}", f"-DWERSJA_PLIKU={'.'.join(liczby)}",
         f"-DPLIKI={program.resolve()}{os.sep}*",
         f"-DILE_PLIKOW={sum(p.is_file() for p in program.rglob('*'))}", f"-DWYNIK={wynik}", str(REPO / "wydanie" / "instalator.nsi")],
        check=True,
    )  # fmt: skip
    return wynik


def sumy(folder: Path) -> str:
    """One line per file, in the form that `sha256sum -c` reads."""
    pliki = sorted(p for p in folder.glob("TesterStrategii*") if p.is_file())
    return "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in pliki)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--program", type=Path, default=REPO / "dist" / "TesterStrategii")
    p.add_argument("--do", type=Path, default=REPO / "dist")
    p.add_argument("--makensis")
    a = p.parse_args()
    wynik = zbuduj(a.program, a.do, makensis(a.makensis))
    (a.do / SUMY).write_bytes(sumy(a.do).encode())
    sys.stdout.buffer.write(f"Zbudowano: {wynik}\n".encode())


if __name__ == "__main__":
    main()
