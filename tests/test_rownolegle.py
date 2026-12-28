"""Closing the program has to end all of its work."""

import os
import subprocess
import sys
import time

import pytest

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
