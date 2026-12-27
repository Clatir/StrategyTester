"""The local program through its HTTP interface, on made-up prices."""

import json
import threading
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from tester import klucz
from tester.dane.eodhd import BladEODHD, KlientEODHD
from tester.klocki import REJESTR
from tester.web import praca as modul_pracy
from tester.web import testy, wyniki
from tester.web.api import utworz
from tester.web.praca import Praca, Zajete

SEKRET = "tajny-klucz-123456"
PROSTA = {
    "nazwa": "Zażółć: średnie 1", "uzasadnienie": "Test programu.",
    "kontekst": [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 5, "wolna": 20}}],
    "sygnal": {"klocek": "przeciecie", "interwal": "H1", "ustawienia": {"szybka": 5, "wolna": 20}},
    "potwierdzenie": [], "waznosc": {"swiece": 1, "interwal": "H1"}, "warianty": [{"sygnal.ustawienia.wolna": 40}],
}  # fmt: skip


@pytest.fixture(scope="module", autouse=True)
def foldery(tmp_path_factory):
    f = tmp_path_factory.mktemp("program")
    with pytest.MonkeyPatch.context() as m:
        m.setenv("TESTER_WYNIKI", str(f / "wyniki"))
        m.setenv("TESTER_DANE", str(f / "dane"))
        m.setenv("TESTER_STRATEGIE", str(f / "strategie"))
        yield f


def klient(probny=False, **k) -> TestClient:
    return TestClient(utworz(probny=probny, **k), headers={"X-Tester": "1"}, raise_server_exceptions=False)


@pytest.fixture
def k():
    return klient()


# --- only this computer


def test_obca_strona_nie_steruje_programem(k):
    assert k.get("/api/stan").status_code == 200
    assert k.get("/api/stan", headers={"Host": "zla-strona.pl"}).status_code == 403
    obca = TestClient(k.app)
    for metoda, adres in (
        ("POST", "/api/zamknij"),
        ("POST", "/api/klucz"),
        ("DELETE", "/api/klucz"),
        ("DELETE", "/api/strategie/x"),
    ):
        assert obca.request(metoda, adres).status_code == 403
    # No permission for other origins is ever given.
    o = k.options(
        "/api/klucz", headers={"Origin": "http://zla-strona.pl", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in o.headers


# --- strategies


def test_strategie_startowe_sa_na_liscie_z_opisem(k):
    s = k.get("/api/strategie").json()
    assert len(s) == 10 and all(x["opis"] and len(x["warianty"]) > 1 for x in s)
    assert s[0]["definicja"]["nazwa"].startswith("5.1") and s[0]["ostatni"] is None


def test_zapis_zmiana_i_usuniecie_strategii(k):
    id_ = k.post("/api/strategie", json={"definicja": PROSTA}).json()["id"]
    assert id_ == "zazolc-srednie-1"
    x = next(x for x in k.get("/api/strategie").json() if x["id"] == id_)
    assert x["definicja"]["warianty"] == PROSTA["warianty"]
    assert x["definicja"]["sl"] == {"typ": "sygnal"}, "wszystkie ustawienia są zapisane wprost"
    o = k.post("/api/strategie", json={"definicja": PROSTA})
    assert o.status_code == 422 and "już istnieje" in o.json()["blad"]
    zmieniona = {**PROSTA, "uzasadnienie": "Inne."}
    assert k.post("/api/strategie", json={"id": id_, "definicja": zmieniona}).json()["id"] == id_
    assert json.loads(k.get(f"/api/strategie/{id_}/plik").text)["uzasadnienie"] == "Inne."
    k.delete(f"/api/strategie/{id_}")
    assert id_ not in [x["id"] for x in k.get("/api/strategie").json()]


@pytest.mark.parametrize("id_", ["..%2F..%2Fx", "../../etc/passwd", "A", "a/b", ""])
def test_nazwa_pliku_nie_wychodzi_z_folderu(k, id_):
    assert k.delete(f"/api/strategie/{id_}").status_code in (404, 405, 422)
    assert k.post("/api/strategie", json={"id": id_ or "/", "definicja": PROSTA}).status_code == 422


@pytest.mark.parametrize(
    ("zmiana", "czego"),
    [
        ({"sygnal": {"klocek": "nie-ma", "interwal": "H1"}}, "nie-ma"),
        ({"sygnal": None}, ""),
        ({"nazwa": ""}, ""),
        ({"warianty": [{"sygnal.ustawienia.wolna": 100000}]}, ""),
        ({"warianty": [{"sygnal.ustawienia.wolna": 21 + i} for i in range(21)]}, "20"),
    ],
)
def test_zla_strategia_ma_zrozumialy_blad(k, zmiana, czego):
    o = k.post("/api/opis", json={**PROSTA, **zmiana})
    assert o.status_code == 200 and czego in o.json()["blad"]
    o = k.post("/api/strategie", json={"definicja": {**PROSTA, **zmiana}})
    assert o.status_code == 422 and "Traceback" not in o.text


def test_edytor_dostaje_kazdy_klocek_z_granicami(k):
    x = k.get("/api/klocki").json()
    assert {y["id"] for y in x["klocki"]} == set(REJESTR)
    assert all({"min", "maks", "opcje", "nazwa"} <= set(p) for y in x["klocki"] for p in y["parametry"])


# --- the key


def test_klucz_jest_zapisany_po_probie_i_nigdy_nie_wraca(k, monkeypatch):
    uzyte = []
    monkeypatch.setattr(KlientEODHD, "pobierz", lambda self, *a: uzyte.append(a))
    assert k.get("/api/dane").json()["klucz"] is False
    o = k.post("/api/klucz", json={"klucz": f"  {SEKRET} "})
    assert o.json() == {"klucz": True} and len(uzyte) == 1 and klucz.odczytaj() == SEKRET
    for adres in ("/api/dane", "/api/stan", "/api/test"):
        assert SEKRET not in k.get(adres).text
    assert k.delete("/api/klucz").json() == {"klucz": False} and klucz.odczytaj() is None


def test_odrzucony_klucz_nie_jest_zapisany_ani_pokazany(k, monkeypatch):
    def odmowa(self, *a):
        raise BladEODHD(f"401 https://eodhd.com/api/intraday?api_token={SEKRET}")

    monkeypatch.setattr(KlientEODHD, "pobierz", odmowa)
    o = k.post("/api/klucz", json={"klucz": SEKRET})
    assert o.status_code == 422 and SEKRET not in o.text and klucz.odczytaj() is None
    assert k.post("/api/klucz", json={"klucz": "krótki klucz"}).status_code == 422


# --- the order for a test


@pytest.mark.parametrize(
    ("zmiana", "czego"),
    [
        ({"strategie": []}, "strategii"),
        ({"pary": []}, "parę"),
        ({"pary": ["XAUUSD"]}, "parę"),
        ({"od": "2009-01-01"}, "Daty"),
        ({"do": "2025-06-01"}, "sejfie"),
        ({"od": "2015-01-01", "do": "2015-03-01"}, "pół roku"),
        ({"od": "wczoraj"}, "postaci"),
        ({"od": "2015-01-01", "do": "2017-01-01", "warianty": True}, "lat"),
        ({"koszty": {"spread": {"EURUSD": -1}}}, ""),
        ({"koszty": {"poslizg": 1000}}, "pipsach"),
        ({"strategie": [PROSTA, PROSTA]}, "nazwę"),
    ],
)  # fmt: skip
def test_zle_zlecenie_nie_zuzywa_proby(k, zmiana, czego):
    przed = k.get("/api/stan").json()
    o = k.post("/api/test", json={"strategie": [PROSTA], "pary": ["EURUSD"], **zmiana})
    assert o.status_code == 422 and czego in o.json()["blad"], o.text
    assert k.get("/api/stan").json() == przed


def test_brak_danych_nie_zuzywa_proby(k):
    przed = k.get("/api/stan").json()
    assert k.post("/api/test", json={"strategie": [PROSTA], "pary": ["EURUSD"]}).status_code == 200
    s = czekaj(k)
    assert s["stan"] == "blad" and s["komunikat"]
    assert {x: v for x, v in k.get("/api/stan").json().items() if x != "praca"} == {
        x: v for x, v in przed.items() if x != "praca"
    }


def test_podzial_na_nauke_i_test():
    z = testy.przygotuj({"strategie": [PROSTA], "pary": ["EURUSD"], "warianty": True}, probny=False)
    okna = z.ustawienia.okna
    assert okna[0][0] - z.ustawienia.zakres.od > 3 * 365 * 86400 and okna[-1][1] == z.ustawienia.zakres.do
    z = testy.przygotuj({"strategie": [PROSTA], "pary": ["EURUSD"]}, probny=False)
    assert len(z.badane[0].warianty) == 1 and z.ustawienia.okna == (
        (z.ustawienia.zakres.od, z.ustawienia.zakres.do),
    )


# --- one job at a time


def czekaj(k, sekundy=100):
    koniec = time.monotonic() + sekundy
    while time.monotonic() < koniec:
        s = k.get("/api/stan").json()["praca"]
        if s["stan"] != "trwa":
            return s
        time.sleep(0.1)
    raise TimeoutError


def test_jedna_praca_naraz_z_przerwaniem(monkeypatch):
    p, stoi = Praca(1), threading.Event()

    def dluga(x):
        x.postep("Liczę", 0.5)
        stoi.set()
        while not x.przerwana():
            time.sleep(0.01)
        raise modul_pracy.Przerwane("x")

    k = klient(praca=p)
    p.zacznij("test", "długa", dluga)
    assert stoi.wait(5)
    s = k.get("/api/stan").json()["praca"]
    assert (s["stan"], s["etap"], s["udzial"]) == ("trwa", "Liczę", 0.5)
    with pytest.raises(Zajete):
        p.zacznij("test", "druga", dluga)
    k.post("/api/praca/przerwij")
    assert czekaj(k, 5)["stan"] == "przerwane"
    p.zacznij("test", "z błędem", lambda x: 1 / 0)
    assert czekaj(k, 5)["stan"] == "blad"


# --- the whole way: order, count, look at the result


@pytest.fixture(scope="module")
def policzone(foldery):
    with pytest.MonkeyPatch.context() as m:
        m.setattr(testy, "PROBNE_DO", "2013-07-01")
        p = Praca(2)
        k = klient(probny=True, praca=p)
        d = {**PROSTA, "sl": {"typ": "atr", "razy": 3}, "tp": {"typ": "r", "razy": 1}}
        o = k.post("/api/test", json={"strategie": [d], "pary": ["USDCHF", "EURUSD"]})
        assert o.status_code == 200, o.text
        s = czekaj(k)
        assert s["stan"] == "gotowe", s
        yield k, s["wynik"]
        p.zakoncz()


def test_wynik_ma_wszystko_co_pokazuje_ekran(policzone):
    k, id_ = policzone
    lista = k.get("/api/wyniki").json()
    assert [x["id"] for x in lista] == [id_] and lista[0]["dane"] == "syntetyczne"
    w = k.get(f"/api/wyniki/{id_}").json()
    s = w["strategie"][0]
    assert s["n"] > 50 and s["werdykt"] and "transakcje" not in s and w["sejf_mozliwy"]
    assert {"obsuniecie", "przedzial", "losowe", "wklad", "p_holm", "dsr", "powody"} <= set(s)
    assert k.get("/api/stan").json()["proby"] == w["proby"] >= 1
    t = k.get(f"/api/wyniki/{id_}/0/transakcje").json()
    assert len(t["r"]) == s["n"]
    csv = k.get(f"/api/wyniki/{id_}/0/transakcje.csv")
    assert csv.text.count("\n") == s["n"] + 1 and "attachment" in csv.headers["content-disposition"]
    assert json.loads(k.get(f"/api/wyniki/{id_}/0/strategia.json").text)["nazwa"] == PROSTA["nazwa"]


def test_wykres_transakcji_obejmuje_cala_transakcje(policzone):
    k, id_ = policzone
    for i, interwal in ((0, ""), (3, "M5"), (3, "D")):
        w = k.get(f"/api/wyniki/{id_}/0/transakcje/{i}/wykres", params={"interwal": interwal}).json()
        s, t = w["swiece"], w["transakcja"]
        assert s["t"][0] <= t["wejscie_t"] < s["znane"][-1] and t["wyjscie_t"] <= s["znane"][-1] + 86400
        assert len({len(s[x]) for x in s}) == 1 and all(a <= b for a, b in zip(s["l"], s["h"], strict=True))
    assert k.get(f"/api/wyniki/{id_}/0/transakcje/99999/wykres").status_code == 404
    assert k.get(f"/api/wyniki/{id_}/7/transakcje").status_code == 404
    assert k.get("/api/wyniki/..%2Fx").status_code == 404


def test_wyniki_na_sztucznych_cenach_nie_mieszaja_sie_z_prawdziwymi(policzone):
    assert policzone
    prawdziwy = klient()
    assert prawdziwy.get("/api/wyniki").json() == []
    assert prawdziwy.get("/api/stan").json()["proby"] == 0
    assert wyniki.rodzina("EODHD M1") == {} and len(wyniki.rodzina("syntetyczne")) == 1


def test_wynik_z_pliku_wraca_taki_sam_i_nie_otwiera_sejfu(policzone):
    k, id_ = policzone
    tresc = k.get(f"/api/wyniki/{id_}/plik").content
    assert k.post("/api/wyniki/plik", content=tresc).json()["id"] == id_, "ten sam wynik nie dubluje się"
    w = json.loads(tresc)
    del w["badane"]
    w["strategie"][0]["nazwa"] = "z innego komputera"
    nowy = k.post("/api/wyniki/plik", content=json.dumps(w)).json()["id"]
    assert k.get(f"/api/wyniki/{nowy}").json()["sejf_mozliwy"] is False
    for zly in (b"", b"{}", b"[1]", b'{"strategie": []}', b"\xff\xfe"):
        o = k.post("/api/wyniki/plik", content=zly)
        assert o.status_code == 422 and "plik" in o.json()["blad"]
    assert klient().post(f"/api/wyniki/{id_}/sejf").status_code == 422


# --- start and stop


def test_program_wstaje_i_zamyka_sie_przyciskiem():
    from tester.web.start import Program, _nasz

    p = Program(port=0, probny=True, procesy=1)
    w = threading.Thread(target=p.dzialaj, daemon=True)
    w.start()
    port = int(p.adres.rsplit(":", 1)[1].strip("/"))
    koniec = time.monotonic() + 20
    while not _nasz(port) and time.monotonic() < koniec:
        time.sleep(0.05)
    assert p.adres.startswith("http://127.0.0.1:") and _nasz(port)
    httpx.post(p.adres + "api/zamknij", headers={"X-Tester": "1"}, trust_env=False)
    w.join(20)
    assert not w.is_alive() and not _nasz(port)


def test_nieuzywany_program_zamyka_sie_ale_nie_w_trakcie_liczenia():
    from tester.web.start import Program

    p, dalej = Program(port=0, probny=True, procesy=1), threading.Event()
    p.praca.zacznij("test", "długa", lambda x: dalej.wait(20) and None)
    w = threading.Thread(target=p.dzialaj, daemon=True)
    w.start()
    p.zamknij_gdy_nieuzywany(minuty=0.005, co=0.05)
    w.join(1.5)
    assert w.is_alive()
    dalej.set()
    w.join(20)
    assert not w.is_alive()


def test_zajety_port_nie_przeszkadza():
    import socket

    from tester.web.start import _gniazdo

    with socket.socket() as zajety:
        zajety.bind(("127.0.0.1", 0))
        zajety.listen()
        port = zajety.getsockname()[1]
        with _gniazdo(port) as g:
            assert g.getsockname()[1] != port
