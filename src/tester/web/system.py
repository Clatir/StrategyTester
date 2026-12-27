"""The few things that need the operating system. Outside Windows they do as little as possible."""

from __future__ import annotations

import io
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

log = logging.getLogger(__name__)
_CIAGLE, _SYSTEM = 0x80000000, 0x00000001
_CZEKANIE = 0x00100000  # the right to wait for the end of a process


def wyjscie_utf8() -> None:
    """Output sent to a file or to an installer has the code page of Windows, which may lack Polish letters.

    The built program ignores PYTHONUTF8, and without a console it has no output at all.
    """
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    for wyjscie in (sys.stdout, sys.stderr):
        if isinstance(wyjscie, io.TextIOWrapper):
            wyjscie.reconfigure(encoding="utf-8", errors="replace")


def _windll():  # type: ignore[no-untyped-def]
    import ctypes

    return getattr(ctypes, "windll")  # noqa: B009 - absent outside Windows, so mypy must not look


def nie_usypiaj(tak: bool) -> None:
    """Keeps the computer awake while the calling thread counts. The screen may still go dark."""
    if sys.platform == "win32":
        _windll().kernel32.SetThreadExecutionState(_CIAGLE | (_SYSTEM if tak else 0))


def komunikat(tekst: str) -> None:
    """A program without a console has no other way to speak before its page is open."""
    log.warning("%s", tekst)
    if sys.platform == "win32":
        _windll().user32.MessageBoxW(None, tekst, "Tester strategii", 0x40 | 0x10000)
    else:
        print(tekst, file=sys.stderr, flush=True)


def otworz(sciezka: Path, *, zaznacz: Path | None = None) -> None:
    if sys.platform != "win32":
        return
    if zaznacz and zaznacz.exists():
        subprocess.Popen(f'explorer /select,"{zaznacz}"')
    else:
        os.startfile(sciezka)


def czekaj_na_koniec(pid: int, sekundy: float) -> bool:
    """Whether the process is gone. Until then Windows keeps its files locked."""
    if sys.platform == "win32":
        k = _windll().kernel32
        uchwyt = k.OpenProcess(_CZEKANIE, False, pid)
        if not uchwyt:
            return True
        try:
            return k.WaitForSingleObject(uchwyt, int(max(0.0, sekundy) * 1000)) == 0
        finally:
            k.CloseHandle(uchwyt)
    koniec = time.monotonic() + sekundy
    while _zyje(pid):
        if time.monotonic() > koniec:
            return False
        time.sleep(0.05)
    return True


def _zyje(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        # A finished child that nobody has collected yet still has a number.
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except ProcessLookupError:
        return False
    except OSError:
        return True
