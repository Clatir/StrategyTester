"""Fingerprints of the program's own source, the same with or without git."""

from __future__ import annotations

import ast
import hashlib
import json
import os
from collections.abc import Collection, Iterable
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent
GOTOWA = FOLDER / "_wersja.json"  # written by the .exe build, where sources are not shipped
# Everything besides the blocks themselves that decides what a strategy does.
WSPOLNE = (
    "czas.py", "swiece.py", "strategia.py", "przebieg.py", "dane/jakosc.py", "dane/kontrola.py",
    "dane/magazyn.py", "dane/dostep.py", "silnik/*.py",
    "klocki/baza.py", "klocki/narzedzia.py",
)  # fmt: skip
# Screens, commands, made-up prices and the release number: changing them cannot change a result on real prices.
POZA_METODA = (
    "__init__.py",
    "web",
    "cli.py",
    "klucz.py",
    "przyklady.py",
    "raport.py",
    "raport_badania.py",
    "kalibracja.py",
    "syntetyczne.py",
    "szukanie",
)


def _tresc(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")


def _skrot(pliki: Iterable[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(pliki):
        h.update(p.relative_to(FOLDER).as_posix().encode() + _tresc(p))
    return h.hexdigest()[:12]


def _same_zasady(p: Path) -> str:
    """The code without comments, layout and docstrings: editing those changes no rule."""
    drzewo = ast.parse(_tresc(p))
    for n in ast.walk(drzewo):
        if isinstance(n, ast.Module | ast.ClassDef | ast.FunctionDef) and ast.get_docstring(n) is not None:
            n.body = n.body[1:]
    return ast.dump(drzewo)


def _z_zaleznymi(modul: str) -> set[str]:
    """A block module and the sibling modules it imports from."""
    znane, nowe = set(), {modul}
    while nowe:
        m = nowe.pop()
        znane.add(m)
        for n in ast.walk(ast.parse(_tresc(FOLDER / "klocki" / f"{m}.py"))):
            if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module:
                nowe |= {n.module} - znane
    return znane


def _bez_zrodel() -> bool:
    return not (FOLDER / "wersja.py").exists()


@lru_cache(1)
def _opis() -> dict:
    # The file may be left over from a build, so sources always win.
    return json.loads(GOTOWA.read_text(encoding="utf-8")) if _bez_zrodel() else _ze_zrodel()


def _ze_zrodel() -> dict:
    """What a build needs to keep, because it ships no sources."""
    from .klocki import REJESTR

    wspolne = sorted(p for w in WSPOLNE for p in FOLDER.glob(w))
    moduly = {k: REJESTR[k].zdarzenia.__module__.rpartition(".")[2] for k in REJESTR}
    zasady = {p.stem: _same_zasady(p) for p in FOLDER.glob("klocki/*.py")}
    return {
        "wersja": _skrot(FOLDER.rglob("*.py")),
        "metoda": _skrot(
            p for p in FOLDER.rglob("*.py") if p.relative_to(FOLDER).parts[0] not in POZA_METODA
        ),
        "rdzen": _skrot(
            p
            for p in FOLDER.rglob("*.py")
            if (c := p.relative_to(FOLDER).parts)[0] not in POZA_METODA
            and (c[0] != "klocki" or c[1] in ("baza.py", "narzedzia.py"))
        ),
        "wspolne": hashlib.sha256("".join(map(_same_zasady, wspolne)).encode()).hexdigest(),
        "klocki": {
            k: hashlib.sha256("".join(zasady[z] for z in sorted(_z_zaleznymi(m))).encode()).hexdigest()
            for k, m in moduly.items()
        },
    }


def zapisz_do_wydania() -> None:
    GOTOWA.write_text(json.dumps(_ze_zrodel()), encoding="utf-8")


def wersja_kodu() -> str:
    return _opis()["wersja"]


def wersja_metody() -> str:
    """Everything that can change a result, so a new screen does not make old results invalid."""
    return _opis()["metoda"]


def wersja_metody_dla(klocki: Collection[str]) -> str:
    """As above, but only for strategies made of these blocks: a new block elsewhere does not count."""
    return hashlib.sha256((_opis()["rdzen"] + skrot_zasad(klocki)).encode()).hexdigest()[:12]


def skrot_zasad(klocki: Collection[str] = ()) -> str:
    """Changes when code changes the meaning of a strategy made of these blocks."""
    o = _opis()
    h = hashlib.sha256(o["wspolne"].encode())
    for k in sorted(set(klocki)):
        h.update(f"{k}:{o['klocki'].get(k)}".encode())
    return h.hexdigest()[:12]


def skrot_kompilacji() -> str:
    """Changes with every file that holds compiled code or constants built into it."""
    if _bez_zrodel():
        return wersja_kodu()
    return _skrot(p for p in FOLDER.rglob("*.py") if p.name == "stale.py" or b"njit" in p.read_bytes())


def ustaw_pamiec_kompilacji() -> None:
    """Numba notices only changes of the compiled file itself, not of constants it imports.

    With an old cache the engine would silently keep the old values, so each version gets its own,
    also inside a folder chosen from outside. Child processes inherit the variables and must work
    out their own version, so the base folder is remembered separately.
    """
    domyslna = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "tester-strategii" / "numba"
    baza = os.environ.get("TESTER_NUMBA_BAZA") or os.environ.get("NUMBA_CACHE_DIR") or str(domyslna)
    os.environ["TESTER_NUMBA_BAZA"] = baza
    os.environ["NUMBA_CACHE_DIR"] = str(Path(baza) / skrot_kompilacji())
