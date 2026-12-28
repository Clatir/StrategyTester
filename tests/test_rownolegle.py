"""Closing the program has to end all of its work."""

import os
import subprocess
import sys
import time

import pytest

from tester import rownolegle
from tester.rownolegle import na_ile_czesci, naraz, pamiec_gb

PROGRAM = """
import os, time
from tester.rownolegle import pula

if __name__ == "__main__":
    p = pula(1)
    print(p.submit(os.getpid).result(), flush=True)
    p.submit(time.sleep, 60)
    time.sleep(60)
"""


def _zyje(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


@pytest.mark.skipif(sys.platform == "win32", reason="os.kill(pid, 0) kończy proces na Windows")
def test_zabity_program_nie_zostawia_liczacych_procesow(tmp_path):
    plik = tmp_path / "program.py"
    plik.write_text(PROGRAM)
    p = subprocess.Popen([sys.executable, str(plik)], stdout=subprocess.PIPE, text=True)
    assert p.stdout is not None
    robotnik = int(p.stdout.readline())
    assert _zyje(robotnik)
    p.kill()
    p.wait()
    koniec = time.monotonic() + 10
    while _zyje(robotnik) and time.monotonic() < koniec:
        time.sleep(0.05)
    zyje = _zyje(robotnik)
    if zyje:
        os.kill(robotnik, 9)
    assert not zyje


def test_podzial_na_czesci_zajmuje_wszystkie_rdzenie():
    assert [na_ile_czesci(1, p) for p in (1, 2, 4, 8)] == [1, 2, 4, 8]
    assert na_ile_czesci(4, 4) == 1 and na_ile_czesci(40, 4) == 1  # full already, more parts only load more
    assert na_ile_czesci(5, 4) >= 3  # one pair left for the end would leave three processes idle


def test_pamiec_ogranicza_liczbe_procesow(monkeypatch):
    class Pula:
        _max_workers = 8

    assert 0.1 < pamiec_gb() < 100_000
    for gb, ile in ((float("inf"), 8), (16, 5), (4, 1), (1, 1)):
        monkeypatch.setattr(rownolegle, "pamiec_gb", lambda gb=gb: gb)
        assert naraz(Pula(), 3) == ile
