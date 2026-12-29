"""Process pool that is safe with Polars and works the same on Windows."""

import ctypes
import multiprocessing as mp
import os
import threading
from concurrent.futures import Executor, ProcessPoolExecutor
from math import ceil, inf


def rdzenie() -> int:
    return max(1, min(8, (os.cpu_count() or 2)))


def pamiec_gb() -> float:
    """Memory of this computer; infinite when the system does not say."""
    try:
        if os.name == "nt":
            stan = (ctypes.c_uint64 * 8)(64)  # MEMORYSTATUSEX: its own length first, all memory second
            jest = ctypes.windll.kernel32.GlobalMemoryStatusEx(stan)  # type: ignore[attr-defined]
            return stan[1] / 2**30 if jest else inf
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (AttributeError, OSError, ValueError):
        return inf


def naraz(p: Executor, gb: float) -> int:
    """How many tasks may run together when each of them keeps `gb` of candles for itself."""
    procesy = getattr(p, "_max_workers", None) or rdzenie()
    return max(1, min(procesy, int(min(pamiec_gb() / gb, procesy))))


WCZYTANIE = 0.15  # part of a whole task that every piece repeats, because it has to load the candles


def _potrwa(zadan: int, procesow: int, n: int, wczytanie: float) -> float:
    return ceil(zadan * n / procesow) * (1 / n + wczytanie)


def czas_zadan(zadan: int, procesow: int) -> float:
    """How long `zadan` equal tasks take when cut in the best way, counted in whole tasks."""
    return _potrwa(zadan, procesow, na_ile_czesci(zadan, procesow), WCZYTANIE)


def na_ile_czesci(zadan: int, procesow: int, wczytanie: float = WCZYTANIE) -> int:
    """Into how many parts to cut each of `zadan` equal tasks, so that all of them end the earliest."""
    return min(range(1, procesow + 1), key=lambda n: _potrwa(zadan, procesow, n, wczytanie))


def _razem_z_rodzicem() -> None:
    """A worker whose parent was killed would keep counting for minutes, unseen by the user."""
    rodzic = mp.parent_process()

    def czekaj() -> None:
        if rodzic:
            rodzic.join()
            os._exit(1)

    threading.Thread(target=czekaj, daemon=True).start()


def pula(procesy: int | None = None) -> ProcessPoolExecutor:
    # A forked child inherits locked Polars threads and hangs, so processes start clean.
    return ProcessPoolExecutor(
        procesy or rdzenie(), mp_context=mp.get_context("spawn"), initializer=_razem_z_rodzicem
    )


def zamknij(p: Executor) -> None:
    """Stops at once. `shutdown` alone would wait for computations that nobody needs any more."""
    robotnicy = list((getattr(p, "_processes", None) or {}).values())
    p.shutdown(wait=False, cancel_futures=True)
    for x in robotnicy:
        x.kill()
