# PyInstaller: the interface and the starting strategies in one folder, or in one file (wydanie/zbuduj.py).
import importlib.util
import os
import shutil
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

REPO = Path(SPECPATH).parent
FOLDER = os.environ.get("TESTER_BUDOWA") == "folder"
dodatkowe = []
if sys.platform == "win32":
    # numba needs msvcp140.dll, which a Windows without the Visual C++ package does not have. Under Wine
    # PyInstaller skips it, so the copy that came with llvmlite goes in under its real name.
    llvmlite = Path(importlib.util.find_spec("llvmlite").origin).parent.parent / "llvmlite.libs"
    msvcp = REPO / "build" / "msvcp140.dll"
    msvcp.parent.mkdir(exist_ok=True)
    shutil.copyfile(next(llvmlite.glob("msvcp140-*.dll")), msvcp)
    dodatkowe = [(str(msvcp), ".")]
a = Analysis(
    [str(REPO / "wydanie" / "start.py")],
    pathex=[str(REPO / "src")],
    binaries=dodatkowe,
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
