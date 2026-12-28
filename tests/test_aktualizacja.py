"""New versions from GitHub, against a small server on this computer. Nothing here is ever installed."""

import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tester.web import aktualizacja as a
from tester.web import pamiec
from tester.web.api import utworz
from tester.web.praca import Praca

PLIK = b"MZ" + b"instalator" * 5000
SUMA = hashlib.sha256(PLIK).hexdigest()
N = {"X-Tester": "1"}


class Github:
    """One release, with everything a test may want to spoil."""

    def __init__(self) -> None:
        self.wersja, self.plik, self.suma, self.skrot = "v99.0.0", PLIK, SUMA, f"sha256:{SUMA}"
        self.sumy, self.kod, self.pytania, self.przekieruj = True, 200, [], ""
        ja = self

        class Obsluga(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                ja.pytania.append((self.path, dict(self.headers)))
                if self.path == "/plik" and ja.przekieruj:
                    self.send_response(302)
                    self.send_header("Location", ja.przekieruj)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                tresc = ja.odpowiedz(self.path)
                self.send_response(ja.kod if self.path == "/wydanie" else 200)
                self.send_header("Content-Length", str(len(tresc)))
                self.end_headers()
                self.wfile.write(tresc)

            def log_message(self, *_: object) -> None: ...

        self.serwer = ThreadingHTTPServer(("127.0.0.1", 0), Obsluga)
        self.adres = f"http://127.0.0.1:{self.serwer.server_address[1]}"
        self.adres_pliku = f"{self.adres}/plik"
        threading.Thread(target=self.serwer.serve_forever, daemon=True).start()

    def odpowiedz(self, sciezka: str) -> bytes:
        if sciezka == "/plik":
            return self.plik
        if sciezka == "/sumy":
            return f"{self.suma}  {a.INSTALATOR}\n{'0' * 64}  TesterStrategii.exe\n".encode()
        pliki = [
            {"name": a.INSTALATOR, "size": len(PLIK), "browser_download_url": self.adres_pliku, "digest": self.skrot}
        ]  # fmt: skip
        if self.sumy:
            pliki.append({"name": a.SUMY, "size": 1, "browser_download_url": f"{self.adres}/sumy"})
        return json.dumps({"tag_name": self.wersja, "assets": pliki}).encode()

    def ile(self, sciezka: str) -> int:
        return sum(s == sciezka for s, _ in self.pytania)


@pytest.fixture
def github(monkeypatch, tmp_path):
    g = Github()
    monkeypatch.setenv("TESTER_AKTUALIZACJE", g.adres)
    monkeypatch.setenv("TESTER_DANE", str(tmp_path / "dane"))
    monkeypatch.setattr(a, "_zainstalowany", lambda: tmp_path / "Mój program")
    yield g
    g.serwer.shutdown()


@pytest.fixture
def uruchomione(monkeypatch):
    w: list[tuple[str, Path]] = []
    monkeypatch.setattr(a, "_uruchom", lambda polecenie, folder: w.append((polecenie, folder)))
    return w


def _folder() -> Path:
    from tester import sciezki

    return sciezki.dane() / "aktualizacja"


def test_nowsza_wersja_jest_pobrana_i_czeka(github):
    x = a.Aktualizacja()
    x.sprawdz()
    s = x.stan()
    assert (s["faza"], s["wersja"], s["blad"]) == ("gotowa", "99.0.0", None)
    assert [p.read_bytes() for p in _folder().glob("*.exe")] == [PLIK]
    assert not list(_folder().glob("*.tmp"))
    x.sprawdz()
    assert github.ile("/plik") == 1, "pobrana wersja nie jest pobierana drugi raz"


@pytest.mark.parametrize("wersja", ["v0.0.1", f"v{a.__version__}"])
def test_ta_sama_albo_starsza_wersja_nic_nie_pobiera(github, wersja):
    github.wersja = wersja
    x = a.Aktualizacja()
    x.sprawdz()
    assert x.stan()["faza"] == "aktualna" and github.ile("/plik") == 0


def test_1_10_jest_nowsze_niz_1_9():
    assert a.liczby("v1.10.0") > a.liczby("1.9.9") and a.liczby("1.2.0-test.1") is None


@pytest.mark.parametrize(
    "psuj",
    [
        lambda g: setattr(g, "plik", PLIK[:-1] + b"?"),
        lambda g: setattr(g, "suma", "1" * 64),  # the two sums disagree
        lambda g: (setattr(g, "sumy", False), setattr(g, "skrot", None)),
        lambda g: setattr(g, "plik", PLIK + b"dopisane"),
        lambda g: setattr(g, "adres_pliku", "http://example.com/plik"),
    ],
    ids=["inna treść", "dwie różne sumy", "brak sumy", "inny rozmiar", "bez HTTPS"],
)
def test_podejrzany_plik_nie_zostaje_na_dysku(github, psuj):
    psuj(github)
    x = a.Aktualizacja()
    x.sprawdz()
    assert x.stan()["faza"] == "blad" and x.stan()["blad"]
    assert not list(_folder().glob("*.exe")) and not list(_folder().glob("*.tmp"))
    assert not x.zamykam(uruchom=True)


@pytest.mark.parametrize(("kod", "slowo"), [(403, "za godzinę"), (404, "nie ma wydań"), (500, "błędem 500")])
def test_blad_githuba_jest_po_ludzku(github, kod, slowo):
    github.kod = kod
    x = a.Aktualizacja()
    x.sprawdz()
    assert slowo in x.stan()["blad"]


def test_bez_internetu_program_dziala_dalej(github, monkeypatch):
    monkeypatch.setenv("TESTER_AKTUALIZACJE", "http://127.0.0.1:9")
    x = a.Aktualizacja()
    x.sprawdz()
    assert x.stan()["faza"] == "blad" and "Brak połączenia" in x.stan()["blad"]


def test_obcy_adres_ze_srodowiska_jest_pomijany(monkeypatch):
    monkeypatch.setenv("TESTER_AKTUALIZACJE", "http://example.com")
    assert a.adres_wydania() == a.WYDANIE and a.WYDANIE.startswith("https://api.github.com/")


def test_zapytanie_nie_niesie_niczego_o_uzytkowniku(github):
    a.Aktualizacja().sprawdz()
    for _, naglowki in github.pytania:
        assert set(naglowki) <= {"Host", "Accept", "Accept-Encoding", "Connection", "User-Agent"}
        assert naglowki["User-Agent"] == "TesterStrategii"


def test_program_w_jednym_pliku_dostaje_tylko_link(github, monkeypatch, uruchomione):
    monkeypatch.setattr(a, "_zainstalowany", lambda: None)
    x = a.Aktualizacja()
    x.sprawdz()
    s = x.stan()
    assert s["faza"] == "nowa" and s["strona"].startswith("https://github.com/") and github.ile("/plik") == 0
    assert not x.zamykam(uruchom=True) and not uruchomione


def test_kopia_w_jednym_pliku_nie_rusza_wersji_pobranej_przez_zainstalowana(github, monkeypatch, uruchomione):
    """Both use the same data, but only one of them has something to replace."""
    x = a.Aktualizacja()
    x.sprawdz()
    monkeypatch.setattr(a, "_zainstalowany", lambda: None)
    y = a.Aktualizacja()
    y.wczytaj()
    assert y.stan()["faza"] == "brak"
    y.sprawdz()
    assert y.stan()["faza"] == "nowa" and not y.stan()["nieudana"]
    with pytest.raises(a.BladAktualizacji):
        y.zlec(uruchom=True)
    github.wersja = f"v{a.__version__}"
    y.sprawdz()
    assert len(list(_folder().glob("*"))) == 2, "pliki należą do zainstalowanej kopii"


def test_zamkniecie_instaluje_raz(github, uruchomione, tmp_path):
    x = a.Aktualizacja()
    x.sprawdz()
    assert x.zamykam(uruchom=False)
    ((polecenie, folder),) = uruchomione
    # NSIS takes everything after /D= as the folder, so it is last and without quotes.
    assert polecenie.endswith(f" /S /AKTUALIZACJA /D={tmp_path / 'Mój program'}")
    assert "/URUCHOM" not in polecenie
    assert folder == _folder()

    # The program starts again and is still the old one: the installation failed.
    y = a.Aktualizacja()
    y.wczytaj()
    assert y.stan()["faza"] == "gotowa" and y.stan()["nieudana"]
    assert not y.zamykam(uruchom=False), "sama nie próbuje drugi raz"
    assert y.zamykam(uruchom=True) and "/URUCHOM" in uruchomione[-1][0]


def _popsuj() -> None:
    (plik,) = _folder().glob("*.exe")
    plik.write_bytes(b"MZ" + b"cos innego")


def test_plik_podmieniony_po_pobraniu_nie_rusza(github, uruchomione):
    x = a.Aktualizacja()
    x.sprawdz()
    _popsuj()
    assert not x.zamykam(uruchom=False) and not uruchomione


def test_klikniecie_mowi_o_zlym_pliku_zanim_program_sie_zamknie(github, uruchomione):
    k, x, zamkniete = _program(uruchomione)
    x.sprawdz()
    _popsuj()
    o = k.post("/api/aktualizacja/zainstaluj", headers=N)
    assert o.status_code == 422 and "zniknął" in o.json()["blad"] and not zamkniete
    x.sprawdz()
    assert x.stan()["faza"] == "gotowa", "pobiera jeszcze raz"


@pytest.mark.parametrize("jak", ["zmieniony", "skasowany"])
def test_plik_ktory_ciagle_znika_nie_jest_pobierany_bez_konca(github, uruchomione, jak):
    """An antivirus program does that. The user hears about it and gets the link."""
    for _ in range(5):
        x = a.Aktualizacja()
        x.wczytaj()
        x.sprawdz()
        for plik in _folder().glob("*.exe"):
            plik.write_bytes(b"?") if jak == "zmieniony" else plik.unlink()
        x.zamykam(uruchom=False)
    assert github.ile("/plik") == 2 and not uruchomione
    assert (x.stan()["faza"], x.stan()["nieudana"]) == ("nowa", True)
    github.wersja = "v99.0.1"
    x.sprawdz()
    assert x.stan()["faza"] == "gotowa" and not x.stan()["nieudana"], "następna wersja zaczyna od nowa"


def test_gdy_instalator_nie_ruszy_program_wraca(github, monkeypatch, tmp_path):
    w = []

    def odmowa(polecenie: str, folder: Path) -> None:
        w.append(polecenie)
        if "/S" in polecenie:
            raise OSError("zablokowany")

    monkeypatch.setattr(a, "_uruchom", odmowa)
    x = a.Aktualizacja()
    x.sprawdz()
    x.zlec(uruchom=True)
    x.po_zamknieciu()
    assert w[-1] == f'"{tmp_path / "Mój program" / "TesterStrategii.exe"}"'


def test_wycofane_wydanie_nie_jest_instalowane(github, uruchomione):
    x = a.Aktualizacja()
    x.sprawdz()
    github.wersja = f"v{a.__version__}"
    x.sprawdz()
    assert x.stan()["faza"] == "aktualna" and not list(_folder().glob("*"))
    assert not x.zamykam(uruchom=False) and not uruchomione


def test_nieudane_pobranie_nowszej_zostawia_pobrana(github, uruchomione):
    x = a.Aktualizacja()
    x.sprawdz()
    github.wersja, github.plik = "v99.1.0", PLIK[:-1] + b"?"
    x.sprawdz()
    s = x.stan()
    assert (s["faza"], s["wersja"]) == ("gotowa", "99.0.0") and x.zamykam(uruchom=False)


def test_nowsza_zastepuje_pobrana(github):
    x = a.Aktualizacja()
    x.sprawdz()
    github.wersja = "v99.1.0"
    x.sprawdz()
    assert x.stan()["wersja"] == "99.1.0"
    assert [p.name for p in _folder().glob("*.exe")] == ["TesterStrategii-Instalator-99.1.0.exe"]


def test_nieudane_sprawdzenie_nie_chowa_znanej_nowej_wersji(github, monkeypatch):
    monkeypatch.setattr(a, "_zainstalowany", lambda: None)
    x = a.Aktualizacja()
    x.sprawdz()
    github.kod = 500
    x.sprawdz()
    assert x.stan()["faza"] == "nowa" and x.stan()["blad"]


def test_przekierowanie_bez_szyfrowania_nie_jest_nawet_odwiedzane(github):
    obcy = Github()
    github.przekieruj = f"{obcy.adres}/plik"
    x = a.Aktualizacja()
    x.sprawdz()
    obcy.serwer.shutdown()
    assert x.stan()["faza"] == "blad" and "szyfrowany" in x.stan()["blad"] and not obcy.pytania


def test_program_otwarty_w_czasie_instalacji_mowi_o_niej(github, uruchomione, monkeypatch):
    x = a.Aktualizacja()
    x.sprawdz()
    x.zamykam(uruchom=False)
    monkeypatch.setattr(a, "_w_uzyciu", lambda plik: True)
    y = a.Aktualizacja()
    y.wczytaj()
    assert y.stan()["faza"] == "instaluje" and not y.stan()["nieudana"]
    y.sprawdz()
    assert y.stan()["faza"] == "instaluje" and not y.zamykam(uruchom=False)
    monkeypatch.setattr(a, "_w_uzyciu", lambda plik: False)
    assert y.stan()["faza"] == "gotowa" and y.stan()["nieudana"], "instalator skończył, a program jest stary"


def test_nieczytelne_ustawienia_nie_psuja_stanu(github, monkeypatch):
    def blad(_: bool) -> dict:
        raise OSError("plik zajęty")

    k = _program([])[0]
    monkeypatch.setattr(pamiec, "ustawienia", blad)
    assert k.get("/api/stan").json()["aktualizacja"]["samo"] is False


def test_zamkniecie_mowi_ze_cos_sie_instaluje(github, uruchomione):
    k, x, _ = _program(uruchomione)
    assert k.post("/api/zamknij", headers=N).json() == {"zamykam": True, "instaluje": None}
    x.sprawdz()
    assert k.post("/api/zamknij", headers=N).json() == {"zamykam": True, "instaluje": "99.0.0"}
    pamiec.zmien(False, {"bez_aktualizacji": True})
    assert k.post("/api/zamknij", headers=N).json()["instaluje"] is None


def test_wylaczone_aktualizacje_niczego_nie_robia(github, uruchomione, monkeypatch):
    monkeypatch.setattr(a, "PO_STARCIE_S", 0.0)
    x = a.Aktualizacja()
    x.sprawdz()
    pamiec.zmien(False, {"bez_aktualizacji": True})
    assert not x.stan()["samo"] and not x.zamykam(uruchom=False) and not uruchomione
    ile = len(github.pytania)
    y = a.Aktualizacja()
    y.zacznij()
    czekaj(lambda: y.stan()["faza"] == "gotowa")
    time.sleep(0.1)
    assert len(github.pytania) == ile, "po starcie nie pyta GitHuba"


def czekaj(f, sekundy: float = 10) -> None:
    koniec = time.monotonic() + sekundy
    while not f():
        assert time.monotonic() < koniec
        time.sleep(0.01)


def test_po_starcie_sprawdza_sama(github, monkeypatch):
    monkeypatch.setattr(a, "PO_STARCIE_S", 0.0)
    x = a.Aktualizacja()
    x.zacznij()
    czekaj(lambda: x.stan()["faza"] == "gotowa")


@pytest.mark.parametrize("probny", [True, False])
def test_bez_paczki_i_na_probe_nie_pyta_githuba(monkeypatch, probny):
    monkeypatch.delenv("TESTER_AKTUALIZACJE", raising=False)
    assert not a.Aktualizacja(probny=probny).sama()


def test_uszkodzony_albo_zainstalowany_plik_znika(github, monkeypatch):
    x = a.Aktualizacja()
    x.sprawdz()
    (plik,) = _folder().glob("*.exe")
    plik.write_bytes(b"uszkodzony")
    y = a.Aktualizacja()
    y.wczytaj()
    assert y.stan()["faza"] == "brak" and not list(_folder().glob("*.exe"))

    y = a.Aktualizacja()
    y.sprawdz()
    monkeypatch.setattr(a, "__version__", "99.0.0")
    z = a.Aktualizacja()
    z.wczytaj()
    assert z.stan()["faza"] == "brak" and not list(_folder().iterdir())


def _program(uruchomione: list, praca: Praca | None = None) -> tuple[TestClient, a.Aktualizacja, list]:
    x, zamkniete = a.Aktualizacja(), []
    app = utworz(praca=praca, zamknij=lambda: zamkniete.append(True), aktualizacja=x)
    return TestClient(app, base_url="http://127.0.0.1"), x, zamkniete


def test_przycisk_zamyka_program_i_zostawia_zlecenie(github, uruchomione):
    k, x, zamkniete = _program(uruchomione)
    assert k.post("/api/aktualizacja/zainstaluj", headers=N).status_code == 422, "nie ma jeszcze czego"
    k.post("/api/aktualizacja/sprawdz", headers=N)
    czekaj(lambda: k.get("/api/stan").json()["aktualizacja"]["faza"] == "gotowa")
    assert k.post("/api/aktualizacja/zainstaluj", headers=N).json() == {"zamykam": True}
    assert zamkniete and not uruchomione, "instalator rusza dopiero po końcu serwera"
    x.po_zamknieciu()
    assert "/URUCHOM" in uruchomione[0][0]


def test_trwajacego_liczenia_nie_przerywa(github, uruchomione):
    praca, stoj = Praca(), threading.Event()
    k, x, zamkniete = _program(uruchomione, praca)
    x.sprawdz()
    praca.zacznij("test", "Test", lambda p: stoj.wait(10))
    o = k.post("/api/aktualizacja/zainstaluj", headers=N)
    stoj.set()
    assert o.status_code == 409 and not zamkniete
    x.po_zamknieciu()
    assert not uruchomione


@pytest.mark.parametrize(("cialo", "ile"), [(None, 1), ({"gdy_bezczynny": True}, 0)])
def test_instalator_zamykajacy_program_nie_dostaje_drugiego(github, uruchomione, cialo, ile):
    k, x, _ = _program(uruchomione)
    x.sprawdz()
    k.post("/api/zamknij", json=cialo, headers=N)
    x.po_zamknieciu()
    assert len(uruchomione) == ile
