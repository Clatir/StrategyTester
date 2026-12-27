"""One long job at a time, in the background, with progress and a stop button."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import Executor

from ..dane.maskowanie import zamaskuj
from ..przebieg import Przerwane
from ..rownolegle import pula, zamknij

log = logging.getLogger(__name__)


class Zajete(Exception):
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

    @property
    def pula(self) -> Executor:
        if self._pula is None:
            self._pula = pula(self.procesy)
        return self._pula

    def stan(self) -> dict:
        with self._zamek:
            s = dict(self._stan)
        if s["stan"] == "trwa":
            s["sekundy"] = round(time.time() - s["od"])
        return s

    def zacznij(self, rodzaj: str, opis: str, f: Callable[[Praca], str | None]) -> None:
        with self._zamek:
            if self._stan["stan"] == "trwa":
                raise Zajete(f"Trwa już: {self._stan['opis']}. Poczekaj albo przerwij.")
            self._stop.clear()
            self._stan = {
                "stan": "trwa", "rodzaj": rodzaj, "opis": opis, "etap": "Przygotowanie", "udzial": 0.0, "od": time.time(),
            }  # fmt: skip
        self._watek = threading.Thread(target=self._wykonaj, args=(f,), daemon=True)
        self._watek.start()

    def _wykonaj(self, f: Callable[[Praca], str | None]) -> None:
        try:
            wynik = {"stan": "gotowe", "wynik": f(self), "udzial": 1.0}
        except Przerwane:
            self._zwolnij()
            wynik = {"stan": "przerwane"}
        except Exception as e:
            log.exception("Praca nie powiodła się")
            self._zwolnij()
            wynik = {"stan": "blad", "komunikat": zamaskuj(e) or type(e).__name__}
        with self._zamek:
            self._stan = {**self._stan, **wynik, "sekundy": round(time.time() - self._stan["od"])}

    def _zwolnij(self) -> None:
        if self._pula:
            zamknij(self._pula)
        self._pula = None

    def postep(self, etap: str, udzial: float) -> None:
        with self._zamek:
            self._stan |= {"etap": etap, "udzial": max(0.0, min(1.0, udzial))}

    def przerwij(self) -> None:
        self._stop.set()

    def przerwana(self) -> bool:
        return self._stop.is_set()

    def zakoncz(self) -> None:
        self.przerwij()
        if self._watek:
            self._watek.join(5)
        self._zwolnij()
