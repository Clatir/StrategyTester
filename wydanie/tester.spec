# PyInstaller: one file with the interface and the starting strategies. Built by .github/workflows/wydanie.yml
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

REPO = Path(SPECPATH).parent
a = Analysis(
    [str(REPO / "wydanie" / "start.py")],
    pathex=[str(REPO / "src")],
    datas=[
        (str(REPO / "src" / "tester" / "web" / "static"), "tester/web/static"),
        (str(REPO / "src" / "tester" / "_wersja.json"), "tester"),
        (str(REPO / "strategie"), "strategie"),
        *collect_data_files("tzdata"),
    ],
    hiddenimports=[*collect_submodules("tester"), *collect_submodules("uvicorn")],
    excludes=["matplotlib", "tkinter", "PIL", "IPython", "pytest", "mypy", "scipy", "pandas", "pyarrow"],
)
# The windowed program has no console: messages go to the screen and to tester.log.
EXE(
    PYZ(a.pure), a.scripts, a.binaries, a.datas,
    name="TesterStrategii", console=False, upx=False,
)
