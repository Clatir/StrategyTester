# PyInstaller: the interface and the starting strategies in one folder, or in one file (wydanie/zbuduj.py).
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

REPO = Path(SPECPATH).parent
FOLDER = os.environ.get("TESTER_BUDOWA") == "folder"
a = Analysis(
    [str(REPO / "wydanie" / "start.py")],
    pathex=[str(REPO / "src")],
    datas=[
        (str(REPO / "src" / "tester" / "web" / "static"), "tester/web/static"),
        (str(REPO / "src" / "tester" / "_wersja.json"), "tester"),
        (str(REPO / "strategie"), "strategie"),
        (str(REPO / "CHANGELOG.md"), "."),
        *collect_data_files("tzdata"),
    ],
    hiddenimports=[*collect_submodules("tester"), *collect_submodules("uvicorn")],
    excludes=["matplotlib", "tkinter", "PIL", "IPython", "pytest", "mypy", "scipy", "pandas", "pyarrow"],
)
# The windowed program has no console: messages go to the screen and to tester.log.
wspolne = {"name": "TesterStrategii", "console": False, "upx": False, "icon": str(REPO / "wydanie" / "ikona.ico")}
if FOLDER:
    # Starts at once: one file has to unpack itself to a temporary folder every time.
    exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, **wspolne)
    COLLECT(exe, a.binaries, a.datas, name="TesterStrategii", upx=False)
else:
    EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, **wspolne)
