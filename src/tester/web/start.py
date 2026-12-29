"""Starts and closes the program. `sprawdz` drives the running program through HTTP.

One set of folders has one running program: two of them would write the same files. The lock
`program.zamek` in the data folder decides who runs, and `program.json` next to it says where to find it.
"""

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

from .. import __version__, klucz, pliki, sciezki
from ..dane.maskowanie import FiltrKlucza
from ..wersja import wersja_kodu
from ..zamek import BezBlokad, ZajetyPlik, zamek
from . import system
from .aktualizacja import Aktualizacja
from .api import utworz
from .bledy import po_ludzku
from .praca import Praca

log = logging.getLogger(__name__)
PORT = 8765
BEZCZYNNY = 120  # minutes; a browser may put a card in the background to sleep, so its silence says little
ADRES = "127.0.0.1"
_wyjdz = os._exit
KONIEC_S = 15.0  # for the other copy to finish
START_S = 60.0  # the first start of a fresh installation is checked by the antivirus


def _logi() -> None:
    system.wyjscie_utf8()
    folder = sciezki.dane()
    folder.mkdir(parents=True, exist_ok=True)
    plik = logging.handlers.RotatingFileHandler(
        folder / "tester.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    plik.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    plik.addFilter(FiltrKlucza())
    logging.basicConfig(level=logging.INFO, handlers=[plik], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def _stan(port: int) -> dict | None:
    """What the program on this port says about itself, or None when nothing of ours answers."""
    try:
        x = httpx.get(f"http://{ADRES}:{port}/api/stan", timeout=2, trust_env=False).json()
        return x if isinstance(x, dict) and "wersja" in x else None
    except (httpx.HTTPError, ValueError):
        return None


def _plik() -> Path:
    return sciezki.dane() / "program.json"


def _dzialajacy() -> tuple[int, int] | None:
    """Port and process of the copy that holds the lock."""
    try:
        x = pliki.czytaj_slownik(_plik())
        return int(x["port"]), int(x["pid"])
    except (OSError, pliki.ZlyPlik, KeyError, TypeError, ValueError):
        return None


def _popros_o_koniec(port: int) -> str | None:
    """None: it is closing. Otherwise the reason why not; a running test is never broken this way."""
    try:
        o = httpx.post(
            f"http://{ADRES}:{port}/api/zamknij", json={"gdy_bezczynny": True}, headers={"X-Tester": "1"},
            timeout=5, trust_env=False,
        )  # fmt: skip
        return None if o.is_success and o.json().get("zamykam") else str(o.json().get("blad") or "Odmowa.")
    except (httpx.HTTPError, ValueError):
        return "Program nie odpowiada."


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


# Longer than a page ever waits between two questions: 5 s, and a minute in a tab that nobody looks at. When
# both sides take the same time, a question can hit the connection just as it closes.
BEZCZYNNE_S = 75


class Program:
    def __init__(self, *, port: int = PORT, probny: bool = False, procesy: int | None = None) -> None:
        self.gniazdo = _gniazdo(port)
        self.adres = f"http://{ADRES}:{self.gniazdo.getsockname()[1]}/"
        self.praca = Praca(procesy)
        self.aktualizacja = Aktualizacja(probny=probny)
        self.app = utworz(
            probny=probny, praca=self.praca, zamknij=self.zamknij, aktualizacja=self.aktualizacja
        )
        self.port: int = self.gniazdo.getsockname()[1]
        # A page asking for something slow must not keep a closed program alive.
        self.serwer = uvicorn.Server(
            uvicorn.Config(
                self.app,
                log_config=None,
                access_log=False,
                timeout_graceful_shutdown=5,
                timeout_keep_alive=BEZCZYNNE_S,
            )
        )

    def zamknij(self) -> None:
        self.serwer.should_exit = True

    def zamknij_gdy_nieuzywany(self, minuty: float, co: float = 20.0) -> None:
        """Closing the browser tab does not stop a program without a window, so it stops itself."""

        def pilnuj() -> None:
            cisza, bylo, ostatnie = 0.0, time.monotonic(), self.app.state.ostatnie
            while not self.serwer.should_exit:
                time.sleep(co)
                teraz = time.monotonic()
                if self.praca.stan()["stan"] == "trwa" or self.app.state.ostatnie != ostatnie:
                    cisza, ostatnie = 0.0, self.app.state.ostatnie
                else:
                    # When the computer sleeps, hours pass between two looks. Nobody was away then.
                    cisza += min(teraz - bylo, 2 * co)
                bylo = teraz
                if cisza > minuty * 60:
                    log.info("Nikt nie używa programu, zamykam.")
                    self.aktualizacja.zlec(uruchom=False)
                    self.zamknij()

        threading.Thread(target=pilnuj, daemon=True).start()

    def dzialaj(self) -> None:
        try:
            self.serwer.run([self.gniazdo])
        finally:
            self.praca.zakoncz()


def uruchom(*, port: int, probny: bool, przegladarka: bool, procesy: int | None = None) -> int:
    def powiedz(tekst: str) -> None:
        if przegladarka:
            system.komunikat(tekst)
        else:
            print(tekst, file=sys.stderr, flush=True)

    try:
        _logi()
        koniec, poproszony = time.monotonic() + START_S, False
        while True:
            try:
                with zamek(sciezki.dane() / "program", 0):
                    return _prowadz(port, probny, przegladarka, procesy)
            except BezBlokad as e:
                powiedz(str(e))
                return 1
            except ZajetyPlik:
                if time.monotonic() > koniec:
                    powiedz(
                        "Program już się uruchamia albo zamyka i nie odpowiada. Poczekaj minutę i spróbuj ponownie."
                    )
                    return 1
            inny = _dzialajacy()
            stan = _stan(inny[0]) if inny else None
            if inny and stan and not poproszony:
                adres = f"http://{ADRES}:{inny[0]}/"
                if (stan["wersja"], stan.get("kod"), stan.get("probny")) == (
                    __version__,
                    wersja_kodu(),
                    probny,
                ):
                    print(f"Program już działa: {adres}", flush=True)
                    if przegladarka:
                        webbrowser.open(adres)
                    return 0
                if stan.get("praca", {}).get("stan") == "trwa":
                    if przegladarka:
                        webbrowser.open(adres)
                    powiedz(_zajety(stan, probny))
                    return 1
                # Another version, or the trial mode, that nobody needs: it makes room.
                poproszony = _popros_o_koniec(inny[0]) is None
            time.sleep(0.2)
    except Exception as e:
        log.exception("Program nie wstał")
        powiedz(f"Program nie może się uruchomić. {po_ludzku(e)}")
        return 1


def _zajety(stan: dict, probny: bool) -> str:
    if stan["wersja"] != __version__:
        kto = f"Działa jeszcze wersja {stan['wersja']} programu"
    elif stan.get("probny") != probny:
        kto = (
            "Program działa już w trybie próbnym"
            if stan.get("probny")
            else "Program działa już zwyczajnie, nie w trybie próbnym"
        )
    else:
        kto = "Działa jeszcze poprzednia wersja programu"
    return (
        f"{kto} i właśnie liczy ({stan['praca'].get('opis', 'praca w toku')}). Jego strona jest w przeglądarce. "
        "Poczekaj na koniec albo przerwij tam liczenie i uruchom program jeszcze raz."
    )


def _prowadz(port: int, probny: bool, przegladarka: bool, procesy: int | None) -> int:
    przed = threading.enumerate()
    p = Program(port=port, probny=probny, procesy=procesy)
    pliki.zapisz_json(_plik(), {"port": p.port, "pid": os.getpid()})
    print(f"Tester strategii {__version__}: {p.adres}", flush=True)
    if przegladarka:
        threading.Thread(target=_otworz_strone, args=(p,), daemon=True).start()
        p.zamknij_gdy_nieuzywany(BEZCZYNNY)
    p.aktualizacja.zacznij()
    p.dzialaj()
    p.aktualizacja.po_zamknieciu()
    if _czeka_na_siec(p, przed):
        # A request to EODHD can hang for a minute. Without the lock it would write next to a new copy
        # of the program; every write is whole or none, so ending here breaks nothing.
        log.info("Kończę mimo niedokończonego zapytania.")
        logging.shutdown()
        _wyjdz(0)
    return 0


def _czeka_na_siec(p: Program, przed: list[threading.Thread]) -> bool:
    """Threads that would keep the process alive, after a moment for those that are only finishing."""
    koniec = time.monotonic() + 2
    moje = [w for w in threading.enumerate() if w is p.praca.watek or not (w.daemon or w in przed)]
    for w in moje:
        w.join(max(0.0, koniec - time.monotonic()))
    return any(w.is_alive() for w in moje)


def _otworz_strone(p: Program) -> None:
    """Only when the server answers: a browser that comes too early shows an error and does not retry."""
    koniec = time.monotonic() + START_S
    while not _stan(p.port) and time.monotonic() < koniec:
        time.sleep(0.1)
    if not webbrowser.open(p.adres):
        system.komunikat(f"Program działa. Otwórz w przeglądarce adres {p.adres}")


def zamknij(czekaj: float = KONIEC_S) -> int:
    """For the installer. 0: nothing runs any more. 1: a test is being counted, or the program did not end."""
    koniec = time.monotonic() + czekaj
    inny, dzialal, powod = None, False, "Program nie odpowiada."
    while True:
        inny = _dzialajacy() or inny
        try:
            with zamek(sciezki.dane() / "program", 0):
                break
        except ZajetyPlik:
            dzialal = True
        if inny and (stan := _stan(inny[0])):
            if stan.get("praca", {}).get("stan") == "trwa":
                print(f"Program liczy: {stan['praca'].get('opis')}. Nie zamykam go.", flush=True)
                return 1
            powod = _popros_o_koniec(inny[0]) or "Program nie skończył pracy na czas."
        if time.monotonic() > koniec:
            print(powod, flush=True)
            return 1
        time.sleep(0.2)
    # The lock is free a moment before the process is gone, and until then its files cannot be replaced.
    # Without the lock seen, the number may belong by now to a program that has nothing to do with us.
    zostalo = max(1.0, koniec - time.monotonic()) if dzialal else 2.0
    if inny and not system.czekaj_na_koniec(inny[1], zostalo) and dzialal:
        print("Program nie skończył pracy na czas.", flush=True)
        return 1
    print("Program nie działa.", flush=True)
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
            _czekaj(lambda: _stan(p.port), 30, "serwer nie wstał")
            assert "<html" in k.get("/").text
            assert klucz.szyfrowanie_dziala(), "Windows nie szyfruje klucza"
            for adres, typ in (("/js/main.js", "text/javascript"), ("/styl.css", "text/css")):
                assert k.get(adres).headers["content-type"].startswith(typ), adres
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
            assert k.get("/api/nowosci").json()["tekst"], "brak CHANGELOG.md w paczce"
            konfiguracji = _przeszukaj(k, s["id"])
            wynik |= {"wynik": "OK", "transakcje": x["n"], "sekundy": stan["sekundy"], "dane": w["dane"]}
            wynik["konfiguracji"] = konfiguracji
    except Exception as e:
        log.exception("Tryb testowy")
        wynik |= {"wynik": "BŁĄD", "powod": f"{type(e).__name__}: {e}"}
    finally:
        p.zamknij()
        watek.join(15)
    tekst = json.dumps(wynik, ensure_ascii=False)
    print(tekst, flush=True)
    if plik:
        pliki.zapisz_tekst(plik, tekst)
    return 0 if wynik["wynik"] == "OK" else 1


def _przeszukaj(k: httpx.Client, s: str) -> int:
    """A small search: its worker processes start differently in a built program than from the sources.

    `s`: a strategy that is already there. One saved for this check would stay in the list of the user."""
    z = {
        "strategie": [s],
        "szablon": "wyjscia",
        "pary": ["EURUSD"],
        "limit": {"konfiguracje": 6},
        "finalistow": 1,
    }
    id_ = k.post("/api/szukanie", json=z).raise_for_status().json()["id"]

    def pozycja() -> dict | None:
        x = next(x for x in k.get("/api/szukanie").json()["pozycje"] if x["id"] == id_)
        return None if x["stan"] in ("czeka", "trwa") else x

    x = _czekaj(pozycja, 900, "przeszukiwanie trwa za długo")
    assert x["stan"] == "gotowe", x
    w = k.get(f"/api/szukanie/{id_}").json()
    assert w["policzono"] == w["planowano"] > 1 and w["werdykt"], w["policzono"]
    return w["policzono"]


def _czekaj(f: Callable[[], object], sekundy: float, co: str):  # type: ignore[no-untyped-def]
    koniec = time.monotonic() + sekundy
    while time.monotonic() < koniec:
        if x := f():
            return x
        time.sleep(0.2)
    raise TimeoutError(co)
