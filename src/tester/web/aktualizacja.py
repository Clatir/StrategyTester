"""New versions of the program: found on GitHub, downloaded in the background, installed when it closes.

The installer never runs next to a working program: `zamykam` is called after the server has stopped.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import os
import re
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path

import httpx

from .. import __version__, pliki, sciezki
from ..bledy import BladUzytkownika
from . import pamiec

log = logging.getLogger(__name__)
WYDANIE = "https://api.github.com/repos/Clatir/StrategyTester/releases/latest"
STRONA = "https://github.com/Clatir/StrategyTester/releases/latest"
INSTALATOR = "TesterStrategii-Instalator.exe"
SUMY = "SHA256.txt"
PO_STARCIE_S = 15.0
CO_S = 6 * 3600.0
MAKS_BAJTOW = 1_000_000_000


class BladAktualizacji(BladUzytkownika):
    pass


def liczby(wersja: str) -> tuple[int, ...] | None:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", wersja.strip())
    return tuple(map(int, m.groups())) if m else None


def _probny_serwer() -> str | None:
    """Tests put their own server here. Only this computer counts, so the variable cannot redirect anyone."""
    x = os.environ.get("TESTER_AKTUALIZACJE", "")
    return x if re.fullmatch(r"http://127\.0\.0\.1:\d+", x) else None


def adres_wydania() -> str:
    return f"{p}/wydanie" if (p := _probny_serwer()) else WYDANIE


def _bezpieczny(adres: str) -> bool:
    p = _probny_serwer()
    return adres.startswith("https://") or bool(p and adres.startswith(f"{p}/"))


def _zainstalowany() -> Path | None:
    """The folder of a program put there by the installer; a single .exe has none and cannot replace itself."""
    folder = Path(sys.executable).parent
    dobry = sys.platform == "win32" and getattr(sys, "frozen", False) and (folder / "Odinstaluj.exe").exists()
    return folder if dobry else None


def _uruchom(polecenie: str, folder: Path) -> None:
    if sys.platform != "win32":
        return
    import ctypes

    # Both are passed on to a child of a PyInstaller program and would point it into the folder being replaced.
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen(
        polecenie,
        cwd=folder,
        env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )


class Aktualizacja:
    def __init__(self, *, probny: bool = False) -> None:
        self.probny = probny
        self._zajete = threading.Lock()
        self._faza, self._wersja = "brak", None  # type: tuple[str, str | None]
        self._procent: int | None = None
        self._blad: str | None = None
        self._sprawdzano: str | None = None
        self._nieudana = False
        self._plik: Path | None = None
        self._zlecenie: bool | None = None  # None: nothing to do at the end, True: start the program again

    # --- what the page sees

    def stan(self) -> dict:
        return {
            "faza": self._faza, "wersja": self._wersja, "procent": self._procent, "blad": self._blad,
            "nieudana": self._nieudana, "sprawdzano": self._sprawdzano, "samo": self._wlaczone(), "strona": STRONA,
        }  # fmt: skip

    def _wlaczone(self) -> bool:
        return not pamiec.ustawienia(self.probny).get("bez_aktualizacji")

    # --- checking and downloading

    def sama(self) -> bool:
        """Only the built program asks by itself, and never in the trial mode."""
        return bool(_probny_serwer()) or (bool(getattr(sys, "frozen", False)) and not self.probny)

    def zacznij(self) -> None:
        if self.sama():
            threading.Thread(target=self._pilnuj, daemon=True).start()

    def _pilnuj(self) -> None:
        self.wczytaj()
        cisza = threading.Event()
        cisza.wait(PO_STARCIE_S)
        while True:
            if self._wlaczone():
                self.sprawdz()
            cisza.wait(CO_S)

    def sprawdz_w_tle(self) -> None:
        threading.Thread(target=self.sprawdz, daemon=True).start()

    def sprawdz(self) -> None:
        if not self._zajete.acquire(blocking=False):
            return
        try:
            self._blad = None
            if self._faza != "gotowa":
                self._faza = "sprawdzam"
            self._sprawdz()
        except Exception as e:
            if not isinstance(e, BladUzytkownika | httpx.HTTPError | OSError):
                log.exception("Aktualizacja")
            self._blad = _po_ludzku(e)
            log.warning("Aktualizacja: %s", self._blad)
            if self._faza != "gotowa":
                self._faza = "blad"
        finally:
            self._procent = None
            self._sprawdzano = datetime.now(UTC).isoformat(timespec="seconds")
            self._zajete.release()

    def _sprawdz(self) -> None:
        with httpx.Client(
            headers={"User-Agent": "TesterStrategii"}, timeout=30, follow_redirects=True
        ) as klient:
            o = klient.get(adres_wydania(), headers={"Accept": "application/vnd.github+json"})
            o.raise_for_status()
            wydanie = o.json()
            wersja = str(wydanie["tag_name"]).lstrip("v")
            nowa, ta = liczby(wersja), liczby(__version__)
            if not nowa or not ta or nowa <= ta:
                if self._faza != "gotowa":
                    self._faza, self._wersja = "aktualna", None
                return
            if self._faza == "gotowa" and self._wersja == wersja:
                return
            if not _zainstalowany():
                self._faza, self._wersja = "nowa", wersja
                return
            self._pobierz(klient, wersja, {p["name"]: p for p in wydanie["assets"]})

    def _pobierz(self, klient: httpx.Client, wersja: str, zasoby: dict[str, dict]) -> None:
        if INSTALATOR not in zasoby:
            raise BladAktualizacji(f"Wydanie {wersja} nie ma instalatora.")
        z = zasoby[INSTALATOR]
        suma = _suma(klient, z, zasoby.get(SUMY))
        if z["size"] > MAKS_BAJTOW:
            raise BladAktualizacji(f"Instalator wersji {wersja} jest podejrzanie duży. Nie pobieram go.")
        self._faza, self._wersja, self._procent = "pobieram", wersja, 0
        plik = _folder() / f"TesterStrategii-Instalator-{wersja}.exe"

        def zrob(robocza: Path) -> None:
            h, ile = hashlib.sha256(), 0
            with _otworz(klient, z["browser_download_url"]) as o, robocza.open("wb") as f:
                for kawalek in o.iter_bytes(1 << 20):
                    ile += len(kawalek)
                    if ile > z["size"]:
                        break
                    h.update(kawalek)
                    f.write(kawalek)
                    self._procent = 100 * ile // max(1, z["size"])
            if ile != z["size"] or h.hexdigest() != suma:
                raise BladAktualizacji(
                    f"Pobrany instalator wersji {wersja} jest inny niż na GitHubie, więc go odrzucam. Spróbuję jeszcze raz później."
                )

        pliki.zapisz_przez(plik, zrob)
        pliki.zapisz_json(_folder() / "stan.json", {"wersja": wersja, "suma": suma, "proba": False})
        self._plik, self._nieudana = plik, False
        self._faza = "gotowa"
        log.info("Wersja %s jest pobrana", wersja)

    def wczytaj(self) -> None:
        """After a start: a version that still waits, or leftovers to remove."""
        with self._zajete:
            folder = _folder()
            with contextlib.suppress(OSError, pliki.ZlyPlik, KeyError, TypeError, ValueError):
                x = pliki.czytaj_slownik(folder / "stan.json")
                plik = folder / f"TesterStrategii-Instalator-{x['wersja']}.exe"
                nowa, ta = liczby(x["wersja"]), liczby(__version__)
                if nowa and ta and nowa > ta and _sha256(plik) == x["suma"]:
                    self._plik, self._wersja, self._nieudana = plik, x["wersja"], bool(x["proba"])
                    self._faza = "gotowa"
            zostaje = {self._plik, folder / "stan.json"} if self._plik else set()
            for p in folder.glob("*"):
                if p not in zostaje:
                    with contextlib.suppress(OSError):
                        pliki.usun(p)

    # --- installing

    def zlec(self, *, uruchom: bool) -> None:
        """Remembered until the server has stopped."""
        if uruchom and self._faza != "gotowa":
            raise BladAktualizacji("Nie ma pobranej nowej wersji. Sprawdź aktualizacje jeszcze raz.")
        self._zlecenie = uruchom

    def po_zamknieciu(self) -> None:
        if self._zlecenie is not None:
            self.zamykam(uruchom=self._zlecenie)

    def zamykam(self, *, uruchom: bool) -> bool:
        """Starts the installer. By itself only once for a version; a click may repeat it."""
        folder = _zainstalowany()
        if self._faza != "gotowa" or not self._plik or not folder:
            return False
        if not uruchom and (self._nieudana or not self._wlaczone()):
            return False
        try:
            stan = _folder() / "stan.json"
            x = pliki.czytaj_slownik(stan)
            # It may have waited for days in a folder that every program of this user can write to.
            if _sha256(self._plik) != x.get("suma"):
                log.warning("Pobrany instalator zmienił się na dysku, więc go nie uruchamiam")
                return False
            pliki.zapisz_json(stan, {**x, "proba": True})
            _uruchom(f'"{self._plik}" /S{" /URUCHOM" if uruchom else ""} /D={folder}', _folder())
        except (OSError, BladUzytkownika):
            log.exception("Instalator nie ruszył")
            return False
        log.info("Instaluję wersję %s", self._wersja)
        return True


def _folder() -> Path:
    return sciezki.dane() / "aktualizacja"


def _sha256(plik: Path) -> str:
    with plik.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@contextlib.contextmanager
def _otworz(klient: httpx.Client, adres: str):  # type: ignore[no-untyped-def]
    if not _bezpieczny(adres):
        raise BladAktualizacji("Adres nowej wersji nie jest szyfrowany, więc jej nie pobieram.")
    with klient.stream("GET", adres) as o:
        o.raise_for_status()
        if not all(_bezpieczny(str(x.url)) for x in (*o.history, o)):
            raise BladAktualizacji("Adres nowej wersji nie jest szyfrowany, więc jej nie pobieram.")
        yield o


def _suma(klient: httpx.Client, zasob: dict, plik_sum: dict | None) -> str:
    """The sum counted by GitHub and the one written by the build. Those that exist have to agree."""
    sumy = set()
    if m := re.fullmatch(r"sha256:([0-9a-f]{64})", str(zasob.get("digest") or "").lower()):
        sumy.add(m[1])
    if plik_sum:
        with _otworz(klient, plik_sum["browser_download_url"]) as o:
            tekst = o.read().decode("utf-8", "replace")
        sumy |= {
            m[1].lower()
            for m in re.finditer(r"(?m)^([0-9a-fA-F]{64})  (\S+)\s*$", tekst)
            if m[2] == INSTALATOR
        }
    if len(sumy) != 1:
        raise BladAktualizacji("Nowa wersja nie ma zgodnej sumy kontrolnej, więc jej nie pobieram.")
    return sumy.pop()


def _po_ludzku(e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError):
        kod = e.response.status_code
        if kod in (403, 429):
            return "GitHub ogranicza teraz liczbę zapytań. Spróbuj za godzinę."
        if kod == 404:
            return "Na GitHubie nie ma wydań tego programu."
        return f"GitHub odpowiedział błędem {kod}. Spróbuj później."
    if isinstance(e, httpx.HTTPError):
        return "Brak połączenia z GitHubem. Spróbuję ponownie później."
    if isinstance(e, BladUzytkownika):
        return str(e)
    if isinstance(e, OSError):
        return "Nie udało się zapisać nowej wersji na dysku. Sprawdź wolne miejsce."
    return "GitHub odpowiedział inaczej niż zwykle. Spróbuj później."
