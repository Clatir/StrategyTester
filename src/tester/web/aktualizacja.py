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
MAKS_ZNIKNIEC = 2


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
        if self._faza == "instaluje" and not (self._plik and _w_uzyciu(self._plik)):
            self._faza, self._nieudana = "gotowa", True  # it has ended, and this is still the old version
        return {
            "faza": self._faza, "wersja": self._wersja, "procent": self._procent, "blad": self._blad,
            "nieudana": self._nieudana, "sprawdzano": self._sprawdzano, "samo": self._wlaczone(), "strona": STRONA,
        }  # fmt: skip

    def _wlaczone(self) -> bool:
        try:
            return not pamiec.ustawienia(self.probny).get("bez_aktualizacji")
        except (OSError, BladUzytkownika):
            # Nothing happens by itself as long as nobody knows what the user has chosen.
            return False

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
        if self.stan()["faza"] == "instaluje" or not self._zajete.acquire(blocking=False):
            return
        dawne = self._faza, self._wersja, self._nieudana
        znana = self._faza in ("gotowa", "nowa")
        try:
            self._blad = None
            if not znana:
                self._faza = "sprawdzam"
            self._sprawdz()
        except Exception as e:
            if not isinstance(e, BladUzytkownika | httpx.HTTPError | OSError):
                log.exception("Aktualizacja")
            self._blad = _po_ludzku(e)
            log.warning("Aktualizacja: %s", self._blad)
            # What was known before is still true: a version that waits can be installed.
            self._faza, self._wersja, self._nieudana = dawne if znana else ("blad", None, False)
        finally:
            self._procent = None
            self._sprawdzano = datetime.now(UTC).isoformat(timespec="seconds")
            self._zajete.release()

    def _sprawdz(self) -> None:
        with httpx.Client(
            headers={"User-Agent": "TesterStrategii"},
            timeout=30,
            follow_redirects=True,
            event_hooks={"request": [_tylko_bezpieczne]},
        ) as klient:
            o = klient.get(adres_wydania(), headers={"Accept": "application/vnd.github+json"})
            o.raise_for_status()
            wydanie = o.json()
            wersja = str(wydanie["tag_name"]).lstrip("v")
            if not _nowsza(wersja):
                # Also when a newer one was waiting: a release that was withdrawn is not to be installed.
                self._plik = None
                if _zainstalowany():
                    _posprzataj()
                self._faza, self._wersja, self._nieudana = "aktualna", None, False
                return
            if self._faza == "gotowa" and self._wersja == wersja:
                return
            zapis = _zapis()
            znikal = zapis.get("znikal", 0) if zapis.get("wersja") == wersja and _zainstalowany() else 0
            if not _zainstalowany() or znikal >= MAKS_ZNIKNIEC:
                self._faza, self._wersja, self._nieudana = "nowa", wersja, znikal >= MAKS_ZNIKNIEC
                return
            self._pobierz(klient, wersja, {p["name"]: p for p in wydanie["assets"]}, znikal)

    def _pobierz(self, klient: httpx.Client, wersja: str, zasoby: dict[str, dict], znikal: int) -> None:
        if INSTALATOR not in zasoby:
            raise BladAktualizacji(f"Wydanie {wersja} nie ma instalatora.")
        z = zasoby[INSTALATOR]
        suma = _suma(klient, z, zasoby.get(SUMY))
        if z["size"] > MAKS_BAJTOW:
            raise BladAktualizacji(f"Instalator wersji {wersja} jest podejrzanie duży. Nie pobieram go.")
        self._faza, self._wersja, self._procent = "pobieram", wersja, 0
        plik = _instalator(wersja)

        def zrob(robocza: Path) -> None:
            h, ile = hashlib.sha256(), 0
            with klient.stream("GET", z["browser_download_url"]) as o, robocza.open("wb") as f:
                o.raise_for_status()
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
        _zapisz({"wersja": wersja, "suma": suma, "proba": False, "znikal": znikal})
        self._plik, self._nieudana = plik, False
        self._faza = "gotowa"
        _posprzataj(plik, _plik_stanu())
        log.info("Wersja %s jest pobrana", wersja)

    def wczytaj(self) -> None:
        """After a start: a version that still waits, or leftovers to remove."""
        if not _zainstalowany():
            return  # a single .exe on the same data: these files belong to the installed copy
        with self._zajete:
            x = _zapis()
            if not _nowsza(str(x.get("wersja"))):
                _posprzataj()
                return
            self._wersja, plik = x["wersja"], _instalator(x["wersja"])
            if x.get("proba") and _w_uzyciu(plik):
                self._faza, self._plik = "instaluje", plik
            elif x.get("suma") and self._sprawny(plik, x):
                self._faza, self._plik, self._nieudana = "gotowa", plik, bool(x.get("proba"))
            elif _zapis().get("znikal", 0) >= MAKS_ZNIKNIEC:
                self._faza, self._nieudana = "nowa", True
            _posprzataj(self._plik, _plik_stanu())

    def _sprawny(self, plik: Path, zapis: dict) -> bool:
        """It may have waited for days in a folder that every program of this user can write to.

        A file that has gone or changed is counted: an antivirus program would do the same to the next one,
        and nobody would know why each start downloads it again.
        """
        with contextlib.suppress(OSError):
            if _sha256(plik) == zapis.get("suma"):
                return True
        log.warning("Pobrany instalator zniknął albo się zmienił, więc go nie uruchamiam")
        ile = zapis.get("znikal", 0) + 1
        self._plik, self._nieudana = None, ile >= MAKS_ZNIKNIEC
        self._faza = "nowa" if self._nieudana else "brak"
        with contextlib.suppress(OSError, BladUzytkownika):
            _zapisz({"wersja": zapis.get("wersja"), "suma": None, "proba": False, "znikal": ile})
        return False

    # --- installing

    def zlec(self, *, uruchom: bool) -> str | None:
        """Remembered until the server has stopped. Returns the version that is going to be installed."""
        if uruchom:
            if self.stan()["faza"] != "gotowa" or not self._plik:
                raise BladAktualizacji("Nie ma pobranej nowej wersji. Sprawdź aktualizacje jeszcze raz.")
            # Now, because after the server has stopped there is nobody left to tell.
            if not self._sprawny(self._plik, _zapis()):
                raise BladAktualizacji(
                    "Pobrany plik nowej wersji zniknął albo się zmienił. Często robi to program antywirusowy. Sprawdź aktualizacje jeszcze raz albo pobierz instalator z GitHuba."
                )
        self._zlecenie = uruchom
        return self._wersja if self._zainstaluje(uruchom) else None

    def _zainstaluje(self, uruchom: bool) -> bool:
        """By itself only once for a version; a click may repeat it."""
        gotowa = self.stan()["faza"] == "gotowa" and self._plik and _zainstalowany()
        return bool(gotowa and (uruchom or (not self._nieudana and self._wlaczone())))

    def po_zamknieciu(self) -> None:
        if self._zlecenie is None or self.zamykam(uruchom=self._zlecenie) or not self._zlecenie:
            return
        # The page has promised that the program comes back.
        if folder := _zainstalowany():
            with contextlib.suppress(OSError):
                _uruchom(f'"{folder / "TesterStrategii.exe"}"', folder)

    def zamykam(self, *, uruchom: bool) -> bool:
        """Starts the installer."""
        folder, zapis = _zainstalowany(), _zapis()
        if not folder or not self._zainstaluje(uruchom) or not self._plik:
            return False
        plik = self._plik
        if not self._sprawny(plik, zapis):
            return False
        try:
            _zapisz({**zapis, "proba": True})
            _uruchom(
                f'"{plik}" /S /AKTUALIZACJA{" /URUCHOM" if uruchom else ""} /D={folder}', _folder()
            )  # fmt: skip
        except (OSError, BladUzytkownika):
            log.exception("Instalator nie ruszył")
            return False
        log.info("Instaluję wersję %s", self._wersja)
        return True


def _folder() -> Path:
    return sciezki.dane() / "aktualizacja"


def _plik_stanu() -> Path:
    return _folder() / "stan.json"


def _instalator(wersja: str) -> Path:
    return _folder() / f"TesterStrategii-Instalator-{wersja}.exe"


def _zapis() -> dict:
    try:
        x = pliki.czytaj_slownik(_plik_stanu())
    except (OSError, BladUzytkownika):
        return {}
    return x if isinstance(x.get("znikal", 0), int) else {}


def _zapisz(x: dict) -> None:
    pliki.zapisz_json(_plik_stanu(), x)


def _posprzataj(*zostaje: Path | None) -> None:
    for p in sorted(_folder().glob("*"), key=lambda p: p.suffix != ".json"):  # the note about a file first
        if p not in zostaje:
            with contextlib.suppress(OSError):
                pliki.usun(p)


def _nowsza(wersja: str) -> bool:
    nowa, ta = liczby(wersja), liczby(__version__)
    return bool(nowa and ta and nowa > ta)


def _w_uzyciu(plik: Path) -> bool:
    """Windows lets nobody write to the file of a running program, so an installer at work can be seen."""
    try:
        with plik.open("r+b"):
            return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def _sha256(plik: Path) -> str:
    with plik.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _tylko_bezpieczne(zapytanie: httpx.Request) -> None:
    """Called before every request, so also before each step of a redirect."""
    if not _bezpieczny(str(zapytanie.url)):
        raise BladAktualizacji("Adres nowej wersji nie jest szyfrowany, więc jej nie pobieram.")


def _suma(klient: httpx.Client, zasob: dict, plik_sum: dict | None) -> str:
    """The sum counted by GitHub and the one written by the build. Those that exist have to agree."""
    sumy = set()
    if m := re.fullmatch(r"sha256:([0-9a-f]{64})", str(zasob.get("digest") or "").lower()):
        sumy.add(m[1])
    if plik_sum:
        o = klient.get(plik_sum["browser_download_url"])
        o.raise_for_status()
        tekst = o.content.decode("utf-8", "replace")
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
