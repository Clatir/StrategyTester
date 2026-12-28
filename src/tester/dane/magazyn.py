"""Raw M1 store: one Parquet file per finished request, written once and never changed.

The file name carries the requested range, so coverage is known without opening files and
an interrupted download continues with the first missing range.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl

from .. import czas, pliki, zegar
from .zrodlo import SwieceSurowe, ZrodloDanych

DZIEN = 86400
POCZATEK_HISTORII = 1230768000  # 2009-01-01 UTC
ZLE_DNI_OD = 1722470400  # 2024-08-01 UTC, equal to jakosc.SKAZONE_DO
SWIEZE = 3 * DZIEN  # so long a provider may still be filling in the last day
CISZA = {"M1": 300, "M5": 300 + 300, "H1": 300 + 3600}  # longest wait for a candle before the market closes


class BrakDanych(Exception):
    """Message for the user: what is missing and where to get it."""


@dataclass(frozen=True)
class Zakres:
    od: int
    do: int


def ostatnie_zamkniecie(t: float) -> int:
    """The last end of a trading day (17:00 New York, Monday to Friday) that is not later than t."""
    doba = int(czas.numer_doby_fx(np.array([int(t)]))[0])
    while (doba + 2) % 7 > 4:  # the day before it would end on Saturday or Sunday
        doba -= 1
    return int(czas.z_lokalnego(np.array([doba * DZIEN - czas.PRZESUNIECIE_DOBY]))[0])


class Magazyn:
    def __init__(self, folder: Path, zrodlo: str = "EODHD") -> None:
        self.folder = folder / "surowe" / zrodlo.lower()

    def _katalog(self, para: str, interwal: str) -> Path:
        return self.folder / interwal / para

    def pokrycie(self, para: str, interwal: str = "M1") -> list[Zakres]:
        wynik = []
        for p in self._katalog(para, interwal).glob("*.parquet"):
            if m := re.fullmatch(r"(\d+)_(\d+)", p.stem):  # not a copy made by hand or by a cloud drive
                wynik.append(Zakres(int(m[1]), int(m[2])))
        return sorted(wynik, key=lambda z: z.od)

    def odcisk(self, para: str, interwal: str = "M1") -> str:
        h = hashlib.sha256()
        swiece = sorted(self._katalog(para, interwal).glob("*.parquet"))
        for p in [*swiece, self.folder / "zle_dni.json"]:
            if p.exists():
                h.update(p.name.encode() + p.read_bytes())
        return h.hexdigest()[:16]

    def braki(self, para: str, od: int, do: int, maks_dni: int, interwal: str = "M1") -> Iterator[Zakres]:
        poz = od
        for z in [*self.pokrycie(para, interwal), Zakres(do, do)]:
            koniec = min(z.od, do)
            while poz < koniec:
                nast = min(poz + maks_dni * DZIEN, koniec)
                yield Zakres(poz, nast)
                poz = nast
            poz = max(poz, z.do)

    def _ma_swiece(self, para: str, interwal: str, z: Zakres) -> bool:
        return len(self._tabela(para, interwal, z)) > 0

    def _tabela(self, para: str, interwal: str, z: Zakres) -> pl.DataFrame:
        plik = self._katalog(para, interwal) / f"{z.od}_{z.do}.parquet"
        try:
            return pl.read_parquet(plik)
        except pl.exceptions.PolarsError as e:
            raise BrakDanych(
                f"Plik ze świecami {para} jest uszkodzony: {plik}. Usuń go i pobierz braki na ekranie „Dane”."
            ) from e

    def zapisz(self, para: str, interwal: str, z: Zakres, s: SwieceSurowe) -> None:
        plik = self._katalog(para, interwal) / f"{z.od}_{z.do}.parquet"
        if plik.exists():
            raise FileExistsError(f"Surowe dane się nie zmieniają: {plik.name} już istnieje")
        tabela = pl.DataFrame({"t": s.t, "o": s.o, "h": s.h, "l": s.l, "c": s.c})
        pliki.zapisz_przez(plik, lambda p: tabela.write_parquet(p, compression="zstd"))

    def czytaj_surowe(self, para: str, interwal: str, od: int, do: int) -> SwieceSurowe:
        """Without vault control: only for the data module and data quality checks."""
        czesci = [
            self._tabela(para, interwal, z) for z in self.pokrycie(para, interwal) if z.od < do and z.do > od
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

    def poczatek(self, para: str) -> int:
        """Open time of the first stored M1 candle."""
        for z in self.pokrycie(para):
            t = self._tabela(para, "M1", z)["t"]
            if len(t):
                return int(t[0])
        raise BrakDanych(f"Brak świec M1 dla {para}. Pobierz je na ekranie „Dane”.")

    def zle_dni(self, para: str, do: int) -> np.ndarray:
        """FX days with untrusted prices (see `kontrola`). Needed only for the newer source."""
        wpis = self._lista_dni().get(para, {"do": 0, "dni": []})
        if do > ZLE_DNI_OD and wpis["do"] < do:
            raise BrakDanych(
                f"Dane {para} nie przeszły jeszcze kontroli jakości. Uruchom ją na ekranie „Dane”."
            )
        return np.array(wpis["dni"], np.int64)

    def _lista_dni(self) -> dict:
        plik = self.folder / "zle_dni.json"
        if not plik.exists():
            return {}
        try:
            return pliki.czytaj_slownik(plik)
        except pliki.ZlyPlik as e:
            raise BrakDanych(
                "Lista dni z niepewnymi cenami jest uszkodzona. "
                "Kliknij „Pobierz braki” na ekranie „Dane”: program sprawdzi ceny od nowa."
            ) from e

    def zapisz_zle_dni(self, do: int, dni: dict[str, list[int]]) -> None:
        """A check of a shorter range never removes days found earlier."""
        try:
            lista = self._lista_dni()
        except BrakDanych:  # damaged; a new check covers everything that is stored
            lista = {}
        for para, nowe in dni.items():
            if lista.get(para, {"do": 0})["do"] <= do:
                lista[para] = {"do": do, "dni": nowe}
        pliki.zapisz_json(self.folder / "zle_dni.json", lista)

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
        # A day that has not finished yet would be stored as complete.
        koniec = ostatnie_zamkniecie(zegar.teraz())
        do = min(do, koniec)
        dni = maks_dni or zrodlo.maks_dni_m1
        zadania = [(p, z) for p in pary for z in self.braki(p, od, do, dni, interwal)]
        przed = {p: self.pokrycie(p, interwal) for p in pary}
        puste: list[tuple[str, Zakres]] = []
        stop = threading.Event()

        def jedno(zad: tuple[str, Zakres]) -> bool | None:
            para, z = zad
            if stop.is_set() or przerwij():
                return None
            try:
                s = zrodlo.pobierz(para, interwal, z.od, z.do)
                if z.do > koniec - SWIEZE and (len(s) or z.do - z.od <= SWIEZE + 2 * DZIEN):
                    z = Zakres(z.od, _caly_dzien(s.t, z, CISZA[interwal]))
                    s = s.wybierz(s.t < z.do)
                    if z.do == z.od:
                        return False
                elif not len(s) and any(
                    p.do <= z.od and self._ma_swiece(para, interwal, p) for p in przed[para]
                ):
                    # Stored as empty, a temporary fault would become a silent hole of months.
                    raise BrakDanych(
                        f"{zrodlo.nazwa} nie oddało świec {para} od {_dzien(z.od)}. Spróbuj ponownie później."
                    )
                if not len(s):
                    puste.append((para, z))
                    return False
                self.zapisz(para, interwal, z, s)
            except BaseException:
                stop.set()  # without it the other ranges would still be fetched before the user learns of it
                raise
            return True

        nowe = 0
        with ThreadPoolExecutor(watki) as pula:
            for i, (zad, wynik) in enumerate(zip(zadania, pula.map(jedno, zadania), strict=True)):
                nowe += bool(wynik)
                if postep and wynik is not None:
                    postep(i + 1, len(zadania), zad[0])
        return nowe + self._zapisz_puste(zrodlo.nazwa, puste, interwal, przerwane=stop.is_set() or przerwij())

    def _zapisz_puste(
        self, dostawca: str, puste: list[tuple[str, Zakres]], interwal: str, *, przerwane: bool
    ) -> int:
        """An empty range is true only before the first candle of a pair. Anywhere else it is a fault."""
        ile = 0
        for para in sorted({p for p, _ in puste}):
            pierwszy = next(
                (z for z in self.pokrycie(para, interwal) if self._ma_swiece(para, interwal, z)), None
            )
            for z in sorted((z for p, z in puste if p == para), key=lambda z: z.od):
                if pierwszy and z.do <= pierwszy.od:
                    self.zapisz(para, interwal, z, SwieceSurowe.puste())
                    ile += 1
                elif not przerwane:
                    raise BrakDanych(
                        f"{dostawca} nie oddało świec {para} od {_dzien(z.od)}. Spróbuj ponownie później."
                    )
        return ile


def _caly_dzien(t: np.ndarray, z: Zakres, cisza: int) -> int:
    """End of the last trading day in the range that the provider has whole; z.od when it has none."""
    k = z.do
    while k > z.od:
        i = int(np.searchsorted(t, k)) - 1
        if i < 0:
            return z.od
        if t[i] >= k - cisza:
            return k
        # Anything after the last candle is missing, so earlier days are judged from there.
        k = ostatnie_zamkniecie(min(k - 1, int(t[i]) + cisza))
    return z.od


def _dzien(t: int) -> str:
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%d.%m.%Y")


def sprawdz_swiece(s: SwieceSurowe) -> np.ndarray:
    """Mask of candles that make sense: positive prices, high and low around open and close."""
    return (
        (s.l > 0)
        & (s.h >= np.maximum(s.o, s.c))
        & (s.l <= np.minimum(s.o, s.c))
        & np.isfinite(s.o + s.h + s.l + s.c)
        & (s.t % 60 == 0)
    )
