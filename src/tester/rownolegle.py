"""Process pool that is safe with Polars and works the same on Windows."""

import multiprocessing as mp
import os
import threading
from concurrent.futures import Executor, ProcessPoolExecutor


def rdzenie() -> int:
    return max(1, min(8, (os.cpu_count() or 2)))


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
