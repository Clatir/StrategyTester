"""Checks on Windows what the user does: install, use, update while the program runs, remove.

python wydanie/sprawdz_instalacje.py <folder for the check> [--plik <single .exe>]
Folders have a space and Polish letters in their names, as on a real account.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
INSTALATOR = DIST / "TesterStrategii-Instalator.exe"
NAZWA = "TesterStrategii.exe"


def powiedz(tekst: str) -> None:
    print(tekst, flush=True)


def czekaj(f, sekundy: float, co: str):  # type: ignore[no-untyped-def]
    koniec = time.monotonic() + sekundy
    while time.monotonic() < koniec:
        try:
            if x := f():
                return x
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.3)
    raise TimeoutError(co)


class Uzytkownik:
    def __init__(self, folder: Path) -> None:
        self.program = folder / "Programy użytkownika Łucja" / "Tester strategii"
        self.dane = folder / "Dane użytkownika Łucja"
        self.dane.mkdir(parents=True)
        self.env = {
            **os.environ,
            **{f"TESTER_{x}": str(self.dane / x.lower()) for x in ("DANE", "WYNIKI", "STRATEGIE")},
        }
        # The key of a cloud session has no place in a program being tested.
        self.env.pop("EODHD_API_TOKEN", None)

    def instaluj(self) -> int:
        # NSIS wants the folder as the last argument and without quotes, even with spaces.
        return subprocess.run(
            f'"{INSTALATOR}" /S /D={self.program}', env=self.env, check=False, timeout=600
        ).returncode

    def odinstaluj(self) -> int:
        # With `_?=` the uninstaller does not move itself to a temporary folder, so its end can be awaited.
        plik = self.program / "Odinstaluj.exe"
        return subprocess.run(
            f'"{plik}" /S _?={self.program}', env=self.env, check=False, timeout=600
        ).returncode

    def samosprawdzenie(self, exe: Path) -> None:
        plik = self.dane / "samosprawdzenie.json"
        plik.unlink(missing_ok=True)
        kod = subprocess.run(
            [exe, "sprawdz-program", "--plik", plik], env=self.env, check=False, timeout=1500
        ).returncode
        tekst = plik.read_text(encoding="utf-8") if plik.exists() else "brak pliku"
        powiedz(f"{exe}: kod {kod}, {tekst}")
        assert kod == 0 and json.loads(tekst)["wynik"] == "OK"

    def uruchom(self) -> int:
        """Starts the installed program and returns its process number."""
        wpis = self.dane / "dane" / "program.json"
        wpis.unlink(missing_ok=True)
        subprocess.Popen(
            [self.program / NAZWA, "serwer", "--probny", "--bez-przegladarki", "--port", "0"], env=self.env
        )
        czekaj(lambda: self.api("stan"), 180, "program nie wstał")
        return json.loads(wpis.read_text(encoding="utf-8"))["pid"]

    def api(self, adres: str, cialo: dict | None = None):  # type: ignore[no-untyped-def]
        port = json.loads((self.dane / "dane" / "program.json").read_text(encoding="utf-8"))["port"]
        z = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/{adres}", None if cialo is None else json.dumps(cialo).encode(),
            {"X-Tester": "1", "Content-Type": "application/json"},
        )  # fmt: skip
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(z, timeout=30) as o:
            return json.loads(o.read())

    def dziala(self) -> bool:
        try:
            return bool(self.api("stan"))
        except (OSError, ValueError):
            return False

    def pliki_danych(self) -> set[str]:
        """Everything the user owns, without the notes of a running program."""
        ulotne = ("program.json", "program.zamek", "tester.log")
        return {
            str(p.relative_to(self.dane))
            for p in self.dane.rglob("*")
            if p.is_file() and p.name not in ulotne
        }


def sprawdz(u: Uzytkownik) -> None:
    exe = u.program / NAZWA
    assert u.instaluj() == 0 and exe.exists(), "pierwsza instalacja"
    powiedz(f"Zainstalowany w: {u.program}")
    u.samosprawdzenie(exe)

    pid = u.uruchom()
    strategie = [s["definicja"] for s in u.api("strategie")][:5]
    u.api("test", {"strategie": strategie, "pary": ["EURUSD", "USDCHF", "AUDUSD"], "warianty": True})
    slad = exe.stat().st_mtime_ns, len(list((u.program / "_internal").rglob("*")))
    assert u.instaluj() == 2, "aktualizacja w trakcie testu ma się nie udać"
    assert u.api("stan")["praca"]["stan"] == "trwa", "aktualizacja nie przerywa testu"
    assert slad == (exe.stat().st_mtime_ns, len(list((u.program / "_internal").rglob("*")))), (
        "nic nie jest ruszone"
    )
    powiedz("Aktualizacja w trakcie testu: odmowa, program liczy dalej.")

    u.api("praca/przerwij", {})
    czekaj(lambda: u.api("stan")["praca"]["stan"] != "trwa", 60, "test się nie przerwał")
    smiec = u.program / "_internal" / "stary-plik.txt"
    smiec.write_text("x", encoding="utf-8")
    moje = u.pliki_danych()
    assert u.instaluj() == 0, "aktualizacja działającego, bezczynnego programu"
    assert not u.dziala() and exe.exists() and not smiec.exists(), "stara wersja znika cała"
    assert moje <= u.pliki_danych(), "dane zostają"
    powiedz(f"Aktualizacja działającego programu (proces {pid}): udana, dane zostały.")

    sprawdz_aktualizacje(u, exe)
    assert moje <= u.pliki_danych(), "aktualizacja z programu nie rusza danych"

    u.uruchom()
    assert u.odinstaluj() == 0
    assert not u.dziala() and not exe.exists() and not (u.program / "_internal").exists()
    assert moje <= u.pliki_danych(), "odinstalowanie nie rusza danych"
    powiedz("Odinstalowanie: program usunięty, dane zostały.")


class Wydanie(BaseHTTPRequestHandler):
    """Pretends to be GitHub with a newer version. The installer behind it is the one just built."""

    def do_GET(self) -> None:
        tresc = INSTALATOR.read_bytes()
        if self.path == "/wydanie":
            plik = {
                "name": INSTALATOR.name, "size": len(tresc), "digest": f"sha256:{hashlib.sha256(tresc).hexdigest()}",
                "browser_download_url": f"http://127.0.0.1:{self.server.server_address[1]}/plik",
            }  # fmt: skip
            tresc = json.dumps({"tag_name": "v99.0.0", "assets": [plik]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(tresc)))
        self.end_headers()
        self.wfile.write(tresc)

    def log_message(self, *_: object) -> None: ...


def sprawdz_aktualizacje(u: Uzytkownik, exe: Path) -> None:
    """The program downloads its successor, closes, is replaced and comes back by itself."""
    serwer = ThreadingHTTPServer(("127.0.0.1", 0), Wydanie)
    threading.Thread(target=serwer.serve_forever, daemon=True).start()
    u.env["TESTER_AKTUALIZACJE"] = f"http://127.0.0.1:{serwer.server_address[1]}"
    pid = u.uruchom()
    u.api("aktualizacja/sprawdz", {})
    stan = czekaj(
        lambda: (x := u.api("stan")["aktualizacja"])["faza"] in ("gotowa", "nowa", "blad") and x, 180, "pobieranie"
    )  # fmt: skip
    assert stan["faza"] == "gotowa" and not stan["nieudana"], stan
    smiec = u.program / "_internal" / "stary-plik.txt"
    smiec.write_text("x", encoding="utf-8")
    u.api("aktualizacja/zainstaluj", {})
    wpis = u.dane / "dane" / "program.json"
    czekaj(
        lambda: json.loads(wpis.read_text(encoding="utf-8"))["pid"] != pid and u.dziala(),
        300,
        "powrót programu",
    )
    assert exe.exists() and not smiec.exists(), "program jest podmieniony cały"
    powiedz("Aktualizacja z programu: pobrana, zainstalowana, program wrócił sam.")
    # The same installer has only pretended to be newer, so to the program this looks like a failure.
    stan = czekaj(
        lambda: (x := u.api("stan")["aktualizacja"])["faza"] == "gotowa" and x, 60, "stan po powrocie"
    )
    assert stan["nieudana"], stan
    u.api("zamknij", {})
    czekaj(lambda: not u.dziala(), 60, "zamknięcie")
    time.sleep(3)
    assert exe.exists() and not u.dziala(), "nieudana instalacja nie powtarza się sama"
    del u.env["TESTER_AKTUALIZACJE"]
    serwer.shutdown()
    powiedz("Nieudana aktualizacja: powiedziana, niepowtarzana.")


def main() -> None:
    for wyjscie in (sys.stdout, sys.stderr):
        wyjscie.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--plik", type=Path, help="pojedynczy .exe, także do samosprawdzenia")
    a = p.parse_args()
    u = Uzytkownik(a.folder.resolve())
    try:
        if a.plik:
            u.samosprawdzenie(a.plik.resolve())
        sprawdz(u)
    except BaseException:
        dziennik = u.dane / "dane" / "tester.log"
        if dziennik.exists():
            powiedz(dziennik.read_text(encoding="utf-8", errors="replace")[-5000:])
        raise


if __name__ == "__main__":
    main()
