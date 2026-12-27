"""Raw M1 store: one Parquet file per finished request, written once and never changed.

The file name carries the requested range, so coverage is known without opening files and
an interrupted download continues with the first missing range.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl

from .zrodlo import SwieceSurowe, ZrodloDanych

DZIEN = 86400
POCZATEK_HISTORII = 1230768000  # 2009-01-01 UTC


@dataclass(frozen=True)
class Zakres:
    od: int
    do: int


class Magazyn:
    def __init__(self, folder: Path, zrodlo: str = "EODHD") -> None:
        self.folder = folder / "surowe" / zrodlo.lower()

    def _katalog(self, para: str, interwal: str) -> Path:
        return self.folder / interwal / para

    def pokrycie(self, para: str, interwal: str = "M1") -> list[Zakres]:
        wynik = []
        for p in self._katalog(para, interwal).glob("*.parquet"):
            od, do = p.stem.split("_")
            wynik.append(Zakres(int(od), int(do)))
        return sorted(wynik, key=lambda z: z.od)

    def braki(self, para: str, od: int, do: int, maks_dni: int, interwal: str = "M1") -> Iterator[Zakres]:
        poz = od
        for z in [*self.pokrycie(para, interwal), Zakres(do, do)]:
            koniec = min(z.od, do)
            while poz < koniec:
                nast = min(poz + maks_dni * DZIEN, koniec)
                yield Zakres(poz, nast)
                poz = nast
            poz = max(poz, z.do)

    def zapisz(self, para: str, interwal: str, z: Zakres, s: SwieceSurowe) -> None:
        plik = self._katalog(para, interwal) / f"{z.od}_{z.do}.parquet"
        if plik.exists():
            raise FileExistsError(f"Surowe dane się nie zmieniają: {plik.name} już istnieje")
        plik.parent.mkdir(parents=True, exist_ok=True)
        tmp = plik.with_suffix(".tmp")
        pl.DataFrame({"t": s.t, "o": s.o, "h": s.h, "l": s.l, "c": s.c}).write_parquet(
            tmp, compression="zstd"
        )
        os.replace(tmp, plik)

    def czytaj_surowe(self, para: str, interwal: str, od: int, do: int) -> SwieceSurowe:
        """Without vault control: only for the data module and data quality checks."""
        czesci = [
            pl.read_parquet(self._katalog(para, interwal) / f"{z.od}_{z.do}.parquet")
            for z in self.pokrycie(para, interwal)
            if z.od < do and z.do > od
        ]
        if not czesci:
            return SwieceSurowe.puste()
        df = (
            pl.concat(czesci)
            .filter((pl.col("t") >= od) & (pl.col("t") < do))
            .unique("t", keep="first")
            .sort("t")
        )
        return SwieceSurowe(*(df[k].to_numpy().copy() for k in "tohlc"))

    def zle_dni(self, para: str) -> np.ndarray:
        """FX days on which M1 contradicts another EODHD series (see `kontrola`)."""
        plik = self.folder / "zle_dni.json"
        if not plik.exists():
            return np.empty(0, np.int64)
        return np.array(json.loads(plik.read_text()).get(para, []), np.int64)

    def zapisz_zle_dni(self, dni: dict[str, list[int]]) -> None:
        (self.folder / "zle_dni.json").write_text(json.dumps(dni))

    def pobierz_braki(
        self,
        zrodlo: ZrodloDanych,
        pary: list[str],
        od: int,
        do: int,
        interwal: str = "M1",
        maks_dni: int | None = None,
        postep: Callable[[int, int, str], None] | None = None,
        przerwij: Callable[[], bool] = lambda: False,
        watki: int = 4,
    ) -> int:
        """Downloads only missing ranges. Returns the number of new files."""
        dni = maks_dni or zrodlo.maks_dni_m1
        zadania = [(p, z) for p in pary for z in self.braki(p, od, do, dni, interwal)]
        gotowe = 0

        def jedno(zad: tuple[str, Zakres]) -> str | None:
            para, z = zad
            if przerwij():
                return None
            self.zapisz(para, interwal, z, zrodlo.pobierz(para, interwal, z.od, z.do))
            return para

        with ThreadPoolExecutor(watki) as pula:
            for para in pula.map(jedno, zadania):
                if para is None:
                    continue
                gotowe += 1
                if postep:
                    postep(gotowe, len(zadania), para)
        return gotowe


def sprawdz_swiece(s: SwieceSurowe) -> np.ndarray:
    """Mask of candles that make sense: positive prices, high and low around open and close."""
    return (
        (s.l > 0)
        & (s.h >= np.maximum(s.o, s.c))
        & (s.l <= np.minimum(s.o, s.c))
        & np.isfinite(s.o + s.h + s.l + s.c)
        & (s.t % 60 == 0)
    )
