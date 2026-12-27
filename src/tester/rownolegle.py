"""Process pool that is safe with Polars and works the same on Windows."""

import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor


def rdzenie() -> int:
    return max(1, min(8, (os.cpu_count() or 2)))


def pula(procesy: int | None = None) -> ProcessPoolExecutor:
    # A forked child inherits locked Polars threads and hangs, so processes start clean.
    return ProcessPoolExecutor(procesy or rdzenie(), mp_context=mp.get_context("spawn"))
