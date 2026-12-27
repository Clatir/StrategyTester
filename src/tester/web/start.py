"""Starts the server and opens the browser. `sprawdz` drives the running program through HTTP."""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import socket
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

import httpx
import uvicorn

from .. import __version__, sciezki
from ..dane.maskowanie import FiltrKlucza
from .api import utworz
from .praca import Praca

log = logging.getLogger(__name__)
PORT = 8765
BEZCZYNNY = 15  # minutes; an open page asks for progress all the time
ADRES = "127.0.0.1"


def _logi() -> None:
    folder = sciezki.dane()
    folder.mkdir(parents=True, exist_ok=True)
    plik = logging.handlers.RotatingFileHandler(
        folder / "tester.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    plik.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    plik.addFilter(FiltrKlucza())
    logging.basicConfig(level=logging.INFO, handlers=[plik], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if sys.stdout is None:  # a program without a console has nowhere to print
        sys.stdout = sys.stderr = open(os.devnull, "w")  # noqa: SIM115


def _nasz(port: int) -> bool:
    try:
        return "wersja" in httpx.get(f"http://{ADRES}:{port}/api/stan", timeout=2, trust_env=False).json()
    except (httpx.HTTPError, ValueError):
        return False


def _gniazdo(port: int) -> socket.socket:
    """The usual port, or any free one when another program holds it."""
    for p in (port, 0):
        g = socket.socket()
        try:
            g.bind((ADRES, p))
            return g
        except OSError:
            g.close()
    raise OSError("Nie ma wolnego portu na tym komputerze.")


class Program:
    def __init__(self, *, port: int = PORT, probny: bool = False, procesy: int | None = None) -> None:
        self.gniazdo = _gniazdo(port)
        self.adres = f"http://{ADRES}:{self.gniazdo.getsockname()[1]}/"
        self.praca = Praca(procesy)
        self.app = utworz(probny=probny, praca=self.praca, zamknij=self.zamknij)
        self.serwer = uvicorn.Server(uvicorn.Config(self.app, log_config=None, access_log=False))

    def zamknij(self) -> None:
        self.serwer.should_exit = True

    def zamknij_gdy_nieuzywany(self, minuty: float, co: float = 20.0) -> None:
        """Closing the browser tab does not stop a program without a window, so it stops itself."""

        def pilnuj() -> None:
            while not self.serwer.should_exit:
                time.sleep(co)
                if self.praca.stan()["stan"] == "trwa":
                    self.app.state.ostatnie = time.monotonic()
                elif time.monotonic() - self.app.state.ostatnie > minuty * 60:
                    log.info("Nikt nie używa programu, zamykam.")
                    self.zamknij()

        threading.Thread(target=pilnuj, daemon=True).start()

    def dzialaj(self) -> None:
        try:
            self.serwer.run([self.gniazdo])
        finally:
            self.praca.zakoncz()


def uruchom(*, port: int, probny: bool, przegladarka: bool, procesy: int | None = None) -> int:
    _logi()
    if port and not probny and _nasz(port):  # already running: show it instead of starting another
        webbrowser.open(f"http://{ADRES}:{port}/")
        return 0
    p = Program(port=port, probny=probny, procesy=procesy)
    print(f"Tester strategii {__version__}: {p.adres}", flush=True)
    if przegladarka:
        threading.Timer(0.7, webbrowser.open, [p.adres]).start()
        p.zamknij_gdy_nieuzywany(BEZCZYNNY)
    p.dzialaj()
    return 0


def sprawdz(plik: Path | None) -> int:
    """Self-test of the built program: strategy 5.1 on made-up prices, from the page to the chart.

    A windowed program has no console, so the outcome also goes to `plik`.
    """
    _logi()
    p = Program(port=0, probny=True, procesy=2)
    watek = threading.Thread(target=p.dzialaj, daemon=True)
    watek.start()
    wynik: dict = {"wersja": __version__}
    try:
        with httpx.Client(base_url=p.adres, headers={"X-Tester": "1"}, timeout=60, trust_env=False) as k:
            _czekaj(lambda: _nasz(p.gniazdo.getsockname()[1]), 30, "serwer nie wstał")
            assert "<html" in k.get("/").text
            s = next(x for x in k.get("/api/strategie").json() if x["definicja"]["nazwa"].startswith("5.2"))
            d = {**s["definicja"], "potwierdzenie": [], "godziny": []}
            z = {"strategie": [d], "pary": ["EURUSD", "USDCHF"], "warianty": False}
            k.post("/api/test", json=z).raise_for_status()
            stan = _czekaj(
                lambda: (x := k.get("/api/stan").json()["praca"])["stan"] != "trwa" and x,
                900,
                "test trwa za długo",
            )
            assert stan["stan"] == "gotowe", stan
            w = k.get(f"/api/wyniki/{stan['wynik']}").json()
            x = w["strategie"][0]
            assert w["dane"] == "syntetyczne" and x["n"] > 20 and x["werdykt"]
            wykres = k.get(f"/api/wyniki/{stan['wynik']}/0/transakcje/0/wykres").json()
            assert len(wykres["swiece"]["t"]) > 20
            wynik |= {"wynik": "OK", "transakcje": x["n"], "sekundy": stan["sekundy"], "dane": w["dane"]}
    except Exception as e:
        log.exception("Tryb testowy")
        wynik |= {"wynik": "BŁĄD", "powod": f"{type(e).__name__}: {e}"}
    finally:
        p.zamknij()
        watek.join(15)
    tekst = json.dumps(wynik, ensure_ascii=False)
    print(tekst, flush=True)
    if plik:
        plik.write_text(tekst, encoding="utf-8")
    return 0 if wynik["wynik"] == "OK" else 1


def _czekaj(f: Callable[[], object], sekundy: float, co: str):  # type: ignore[no-untyped-def]
    koniec = time.monotonic() + sekundy
    while time.monotonic() < koniec:
        if x := f():
            return x
        time.sleep(0.2)
    raise TimeoutError(co)
