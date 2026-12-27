"""One long job at a time, in the background, with progress and a stop button."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import Executor

from .. import zegar
from ..bledy import BladUzytkownika
from ..przebieg import Przerwane
from ..rownolegle import pula, zamknij
from . import system
from .bledy import po_ludzku

log = logging.getLogger(__name__)
# An estimate from less than this would jump by minutes from one second to the next.
MIN_UDZIAL, MIN_SEKUNDY = 0.05, 3


class Zajete(BladUzytkownika):
    pass


class Praca:
    """`f(praca)` calls `praca.postep(...)`, asks `praca.przerwana()` and returns the id of a result."""

    def __init__(self, procesy: int | None = None) -> None:
        self.procesy = procesy
        self._zamek = threading.Lock()
        self._stop = threading.Event()
        self._pula: Executor | None = None
        self._stan: dict = {"stan": "brak"}
        self._watek: threading.Thread | None = None
        self._start = self._ostatni = 0.0  # monotonic, so a corrected clock does not spoil the estimate

    @property
    def pula(self) -> Executor:
        if self._pula is None:
            self._pula = pula(self.procesy)
        return self._pula

    def stan(self) -> dict:
        with self._zamek:
            s, start, ostatni = dict(self._stan), self._start, self._ostatni
        if s["stan"] == "trwa":
            minelo = time.monotonic() - start
            s["sekundy"], s["zostalo_s"] = round(minelo), None
            if s["udzial"] >= MIN_UDZIAL and ostatni - start >= MIN_SEKUNDY:
                # The pace up to the last report; since then the time only runs.
                calosc = (ostatni - start) / s["udzial"]
                s["zostalo_s"] = max(0, round(calosc - minelo))
        return s

    def zacznij(
        self, rodzaj: str, opis: str, f: Callable[[Praca], str | None], *, mozna_przerwac: bool = True
    ) -> None:
        with self._zamek:
            if self._stan["stan"] == "trwa":
                raise Zajete(f"Trwa już: {self._stan['opis']}. Poczekaj albo przerwij.")
            self._stop.clear()
            self._stan = {
                "stan": "trwa", "rodzaj": rodzaj, "opis": opis, "etap": "Przygotowanie", "udzial": 0.0, "od": zegar.teraz(),
                "mozna_przerwac": mozna_przerwac,
            }  # fmt: skip
            self._start = self._ostatni = time.monotonic()
        self._watek = threading.Thread(target=self._wykonaj, args=(f,), daemon=True)
        self._watek.start()

    def _wykonaj(self, f: Callable[[Praca], str | None]) -> None:
        wynik: dict
        system.nie_usypiaj(True)
        try:
            wynik = {"stan": "gotowe", "wynik": f(self), "udzial": 1.0}
        except Przerwane:
            self._zwolnij()
            wynik = {"stan": "przerwane"}
        except Exception as e:
            log.exception("Praca nie powiodła się")
            self._zwolnij()
            wynik = {"stan": "blad", "komunikat": po_ludzku(e)}
        finally:
            system.nie_usypiaj(False)
        with self._zamek:
            self._stan = {
                **self._stan, **wynik, "mozna_przerwac": False, "sekundy": round(time.monotonic() - self._start),
            }  # fmt: skip

    def _zwolnij(self) -> None:
        if self._pula:
            zamknij(self._pula)
        self._pula = None

    def postep(self, etap: str, udzial: float) -> None:
        with self._zamek:
            if udzial > self._stan.get("udzial", 0.0):
                self._ostatni = time.monotonic()
            self._stan |= {"etap": etap, "udzial": max(0.0, min(1.0, udzial))}

    def przerwij(self) -> None:
        with self._zamek:
            if self._stan["stan"] == "trwa" and not self._stan["mozna_przerwac"]:
                raise Zajete("Tej pracy nie da się przerwać. Poczekaj na jej koniec.")
        self._stop.set()

    def czekaj(self, sekundy: float) -> None:
        """A pause that the stop button ends at once."""
        if self._stop.wait(sekundy):
            raise Przerwane("Przerwano.")

    def przerwana(self) -> bool:
        return self._stop.is_set()

    def zakoncz(self) -> None:
        self._stop.set()
        if self._watek:
            self._watek.join(5)
        self._zwolnij()
