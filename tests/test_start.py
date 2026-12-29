"""One set of folders has one running program: starting twice, updating, closing, sleeping."""

import contextlib
import errno
import http.client
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
from program import ustaw_foldery

from tester import cli, pliki, sciezki
from tester.historia import HistoriaNaruszona
from tester.web import start, system
from tester.zamek import zamek


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)
    return tmp_path


@pytest.fixture
def okna(monkeypatch):
    """What the user would see: cards of the browser and system windows."""
    w: dict[str, list] = {"karty": [], "komunikaty": []}
    monkeypatch.setattr(
        start.webbrowser, "open", lambda a: w["karty"].append((a, start._stan(_port(a)))) or True
    )
    monkeypatch.setattr(system, "komunikat", w["komunikaty"].append)
    # Both programs are threads of this very process, which of course does not end.
    monkeypatch.setattr(system, "czekaj_na_koniec", lambda *_: True)
    monkeypatch.setattr(start, "_wyjdz", lambda _: None)
    return w


def _port(adres):
    return int(adres.rsplit(":", 1)[1].strip("/"))


def _poczekaj(f, sekundy=180):  # a busy machine is slow; an idle one never waits so long
    koniec = time.monotonic() + sekundy
    while not (x := f()):
        assert time.monotonic() < koniec
        time.sleep(0.02)
    return x


class Uruchomiony:
    """The program in a thread of this test, so that its insides can be replaced."""

    def __init__(self, **k):
        self.kod = None
        self.programy: list[start.Program] = []
        self.w = threading.Thread(target=self._dzialaj, args=(k,), daemon=True)
        self.w.start()
        _poczekaj(lambda: (x := start._dzialajacy()) and start._stan(x[0]))
        self.port = start._dzialajacy()[0]

    def _dzialaj(self, k):
        self.kod = start.uruchom(**{"port": 0, "probny": True, "przegladarka": False, "procesy": 1, **k})

    def dziala(self):
        return self.w.is_alive() and start._stan(self.port) is not None

    def zamknij(self):
        httpx.post(f"http://127.0.0.1:{self.port}/api/zamknij", headers={"X-Tester": "1"}, trust_env=False)
        self.w.join(180)
        assert not self.w.is_alive() and self.kod == 0


@pytest.fixture
def zajety(monkeypatch):
    """Makes every program say that it is counting."""
    monkeypatch.setattr(
        "tester.web.praca.Praca.stan", lambda _: {"stan": "trwa", "opis": "Test: moja", "rodzaj": "test"}
    )


def test_drugie_klikniecie_pokazuje_dzialajacy_program(okna):
    p = Uruchomiony()
    assert start.uruchom(port=0, probny=True, przegladarka=True) == 0
    assert [_port(a) for a, _ in okna["karty"]] == [p.port] and not okna["komunikaty"] and p.dziala()
    p.zamknij()


def test_dwa_klikniecia_naraz_daja_jeden_program(okna):
    kody = []
    watki = [
        threading.Thread(
            target=lambda: kody.append(start.uruchom(port=0, probny=True, przegladarka=True, procesy=1))
        )
        for _ in range(3)
    ]
    for w in watki:
        w.start()
    _poczekaj(lambda: len(kody) == 2)
    _poczekaj(lambda: len(okna["karty"]) == 3)
    port = start._dzialajacy()[0]
    assert {_port(a) for a, _ in okna["karty"]} == {port} and not okna["komunikaty"]
    assert start.zamknij() == 0
    for w in watki:
        w.join(180)
    assert kody == [0, 0, 0]


@pytest.mark.parametrize("co", ["wersja", "kod", "probny"])
def test_stary_bezczynny_program_ustepuje_nowemu(okna, monkeypatch, co):
    stary = Uruchomiony()
    prawdziwy = start._stan

    def inny(port):
        s = prawdziwy(port)
        return {**s, co: False if co == "probny" else "stary"} if s and port == stary.port else s

    monkeypatch.setattr(start, "_stan", inny)
    nowy = threading.Thread(
        target=start.uruchom, kwargs={"port": 0, "probny": True, "przegladarka": True, "procesy": 1}
    )
    nowy.start()
    stary.w.join(180)
    assert stary.kod == 0
    _poczekaj(lambda: okna["karty"])
    assert _port(okna["karty"][0][0]) != stary.port and not okna["komunikaty"]
    assert start.zamknij() == 0
    nowy.join(180)


def test_stary_liczacy_program_zostaje_a_uzytkownik_wie_dlaczego(okna, monkeypatch, zajety):
    stary = Uruchomiony()
    monkeypatch.setattr(start, "wersja_kodu", lambda: "nowy kod")
    assert start.uruchom(port=0, probny=True, przegladarka=True) == 1
    assert stary.dziala() and _port(okna["karty"][0][0]) == stary.port
    assert "Test: moja" in okna["komunikaty"][0] and "jeszcze raz" in okna["komunikaty"][0]
    stary.zamknij()


def test_karta_otwiera_sie_gdy_program_juz_odpowiada(okna, monkeypatch):
    prawdziwy = start.uvicorn.Server.startup

    async def powoli(self, sockets=None):
        time.sleep(1)
        await prawdziwy(self, sockets)

    monkeypatch.setattr(start.uvicorn.Server, "startup", powoli)
    p = Uruchomiony(przegladarka=True)
    _poczekaj(lambda: okna["karty"])
    assert okna["karty"][0][1] is not None
    p.zamknij()


def test_program_ktory_nie_wstal_mowi_dlaczego(okna, monkeypatch, tmp_path):
    monkeypatch.setenv("TESTER_DANE", "wzgledna/sciezka")
    assert start.uruchom(port=0, probny=True, przegladarka=True) == 1
    assert "pełną ścieżką" in okna["komunikaty"][0]


# --- closing from outside, for the installer


def test_zamknij_gdy_nic_nie_dziala(capsys):
    assert cli.main(["zamknij"]) == 0
    pliki.zapisz_json(sciezki.dane() / "program.json", {"port": 1, "pid": os.getpid()})
    assert cli.main(["zamknij"]) == 0, "stary wpis po awarii nikogo nie blokuje"


def test_zamknij_konczy_bezczynny_i_zostawia_liczacy(monkeypatch, capsys):
    p = Uruchomiony()
    with monkeypatch.context() as m:
        m.setattr("tester.web.praca.Praca.stan", lambda _: {"stan": "trwa", "opis": "Test: moja"})
        assert start.zamknij() == 1 and "Test: moja" in capsys.readouterr().out
        # Even when the test starts between the question and the request to close.
        assert start._popros_o_koniec(p.port) and p.dziala()
    monkeypatch.setattr(system, "czekaj_na_koniec", lambda *_: True)  # it is a thread of this process
    assert start.zamknij() == 0
    p.w.join(180)
    assert p.kod == 0


def test_zamknij_nie_czeka_bez_konca(monkeypatch, capsys):
    p = Uruchomiony()
    monkeypatch.setattr(start, "_popros_o_koniec", lambda _: "Program nie odpowiada.")
    t = time.monotonic()
    assert start.zamknij(0.5) == 1 and time.monotonic() - t < 60
    p.zamknij()


def test_zamknij_czeka_na_koniec_procesu(tmp_path):
    """The real program in its own process."""
    p = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "tester.cli",
            "serwer",
            "--port",
            "0",
            "--probny",
            "--bez-przegladarki",
            "--procesy",
            "1",
        ]
    )
    try:
        _poczekaj(lambda: (x := start._dzialajacy()) and start._stan(x[0]))
        assert start._dzialajacy()[1] == p.pid
        assert start.zamknij(180) == 0
        assert p.wait(5) == 0
    finally:
        p.kill()


CICHY_SERWER = """
import socket, sys
from tester.dane import eodhd
from tester.web import start
g = socket.socket()
g.bind(("127.0.0.1", 0))
g.listen()
eodhd.ADRES = f"http://127.0.0.1:{g.getsockname()[1]}/"
sys.exit(start.uruchom(port=0, probny=False, przegladarka=False, procesy=1))
"""


@pytest.mark.parametrize("co", ["klucz", "dane/pobierz"])
def test_zapytanie_bez_odpowiedzi_nie_trzyma_zamknietego_programu(tmp_path, monkeypatch, co):
    """EODHD is silent. The lock must not be free while the old process can still write."""
    for x in ("WYNIKI", "DANE", "STRATEGIE"):
        monkeypatch.setenv(f"TESTER_{x}", str(tmp_path / x.lower()))
    for x in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(x, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    p = subprocess.Popen([sys.executable, "-c", CICHY_SERWER])
    try:
        port = _poczekaj(lambda: (x := start._dzialajacy()) and start._stan(x[0]) and x[0])
        z = dict(json={"klucz": "abcdefgh12345678"}, headers={"X-Tester": "1"}, trust_env=False)

        def zapytaj():
            with contextlib.suppress(httpx.HTTPError):
                httpx.post(f"http://127.0.0.1:{port}/api/{co}", timeout=120, **z)

        threading.Thread(target=zapytaj, daemon=True).start()
        time.sleep(2)
        httpx.post(f"http://127.0.0.1:{port}/api/zamknij", **z)
        assert p.wait(40) == 0
        with zamek(sciezki.dane() / "program", 0):
            pass
    finally:
        p.kill()


@pytest.mark.parametrize(
    "blad", [HistoriaNaruszona("Licznik prób jest uszkodzony."), PermissionError(13, "zajęty", "x")]
)
def test_program_z_uszkodzonym_licznikiem_da_sie_znalezc_i_zamknac(okna, monkeypatch, blad):
    """Without it the second click waited a minute and the installer refused to update."""

    def rzuc(_):
        raise blad

    monkeypatch.setattr("tester.web.testy.proby", rzuc)
    p, t = Uruchomiony(), time.monotonic()
    assert start.uruchom(port=0, probny=True, przegladarka=True) == 0 and len(okna["karty"]) == 1
    assert start.zamknij(60) == 0 and time.monotonic() - t < 60
    p.w.join(60)


def test_folder_bez_blokad_ma_swoj_komunikat(okna, monkeypatch):
    def rzuc(*_):
        raise OSError(errno.ENOLCK, "No locks available")

    monkeypatch.setattr("tester.zamek._sprobuj", rzuc)
    t = time.monotonic()
    assert start.uruchom(port=0, probny=True, przegladarka=True) == 1 and time.monotonic() - t < 20
    assert "nie obsługuje blokowania" in okna["komunikaty"][0]


def test_polski_tekst_w_przekierowanym_wyjsciu(tmp_path):
    """Windows gives a redirected output an old code page. The built program starts from this very file."""
    k = subprocess.run(
        [sys.executable, "wydanie/start.py", "zamknij"], check=False, capture_output=True, timeout=120,
        cwd=Path(__file__).parent.parent, env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
    )  # fmt: skip
    assert k.returncode == 0, k.stderr
    assert k.stdout.decode("utf-8").strip() == "Program nie działa."


def test_proces_ktorego_nie_ma_jest_skonczony():
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    assert system.czekaj_na_koniec(p.pid, 0.2) is False
    p.kill()
    assert system.czekaj_na_koniec(p.pid, 5) is True
    p.wait()


# --- nobody uses it


def test_polaczenie_strony_czeka_na_jej_nastepne_pytanie():
    """An idle page asks every 5 seconds. Closed after 5 too, the connection sometimes broke under a question."""
    p = start.Program(port=0, probny=True, procesy=1)
    w = threading.Thread(target=p.dzialaj, daemon=True)
    w.start()
    _poczekaj(lambda: p.serwer.started, 60)
    k = http.client.HTTPConnection("127.0.0.1", p.port, timeout=10)
    gniazda = []
    for przerwa in (0, 5.5):
        time.sleep(przerwa)
        k.request("GET", "/api/stan")
        assert k.getresponse().read()
        gniazda.append(k.sock)
    assert gniazda[0] is gniazda[1], "to samo połączenie"
    p.zamknij()  # and the open connection does not hold a closed program
    w.join(4)
    assert not w.is_alive()
    k.close()


def test_uspienie_komputera_nie_zamyka_programu(monkeypatch):
    """Hours of sleep between two looks count as one look; a real silence closes the program."""
    p = start.Program(port=0, probny=True, procesy=1)
    prawdziwy, skok = time.monotonic, [0.0]
    monkeypatch.setattr(start.time, "monotonic", lambda: prawdziwy() + skok[0])
    p.app.state.ostatnie = start.time.monotonic()
    p.zamknij_gdy_nieuzywany(minuty=1.5 / 60, co=0.05)
    time.sleep(0.2)
    skok[0] = 8 * 3600
    time.sleep(0.4)
    assert not p.serwer.should_exit
    _poczekaj(lambda: p.serwer.should_exit, 10)
    p.gniazdo.close()


def test_komputer_nie_zasypia_w_trakcie_liczenia(monkeypatch):
    from tester.web.praca import Praca

    slady = []
    monkeypatch.setattr(system, "nie_usypiaj", lambda tak: slady.append((tak, threading.get_ident())))
    p = Praca(1)
    for f in (lambda _: None, lambda _: 1 / 0):
        p.zacznij("test", "x", f)
        p.watek.join(5)
    assert [t for t, _ in slady] == [True, False, True, False]
    assert slady[0][1] == slady[1][1] and slady[2][1] == slady[3][1], (
        "Windows liczy to osobno dla każdego wątku"
    )


# --- files of the page


def test_typy_plikow_nie_zaleza_od_rejestru_windows(monkeypatch):
    import mimetypes

    from program import klient

    for koncowka in (".js", ".css", ".svg"):
        mimetypes.add_type("text/plain", koncowka)
    k = klient(probny=True)
    assert k.get("/js/main.js").headers["content-type"].startswith("text/javascript")
    assert k.get("/styl.css").headers["content-type"].startswith("text/css")
    assert mimetypes.guess_type("x.svg")[0] == "image/svg+xml"


def test_samosprawdzenie_zapisuje_wynik(tmp_path, monkeypatch):
    monkeypatch.setattr(start, "Program", lambda **_: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        start.sprawdz(tmp_path / "w.json")


def test_plik_programu_mowi_gdzie_go_szukac():
    p = Uruchomiony()
    x = json.loads((sciezki.dane() / "program.json").read_text(encoding="utf-8"))
    assert x == {"port": p.port, "pid": os.getpid()} and Path(sciezki.dane() / "program.zamek").exists()
    p.zamknij()
