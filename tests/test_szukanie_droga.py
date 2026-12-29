"""One search all the way through the program: real parts, artificial prices, nothing played by stand-ins."""

import csv
import io

import pytest
from program import PROSTA, czekaj, klient, ustaw_foldery

from tester.web.praca import Praca

ZLECENIE = {
    "szablon": "wyjscia",
    "pary": ["EURUSD", "USDCHF"],
    "limit": {"konfiguracje": 16},
    "finalistow": 1,
}


def _szukaj(folder, monkeypatch, procesy=2):
    """The result, the program and the number of trials after it."""
    ustaw_foldery(monkeypatch, folder)
    praca = Praca(procesy)
    k = klient(probny=True, praca=praca)
    try:
        id_ = k.post("/api/strategie", json={"definicja": {**PROSTA, "warianty": []}}).json()["id"]
        z = {**ZLECENIE, "strategie": [id_]}
        podglad = k.post("/api/szukanie/podglad", json=z).json()
        o = k.post("/api/szukanie", json=z)
        assert o.status_code == 200, o.text
        sid = o.json()["id"]
        while True:
            czekaj(k)
            p = next(p for p in k.get("/api/szukanie").json()["pozycje"] if p["id"] == sid)
            if p["stan"] not in ("czeka", "trwa"):
                break
        assert p["stan"] == "gotowe", p
        w = k.get(f"/api/szukanie/{sid}").json()
        wyniki = [
            (
                k.get(f"/api/wyniki/{f['wynik_id']}").json()["strategie"][f["wynik_nr"]],
                k.get(f"/api/wyniki/{f['wynik_id']}/{f['wynik_nr']}/transakcje").json(),
            )
            for f in w["finalisci"]
        ]
        plik = k.get(f"/api/szukanie/{sid}/konfiguracje.csv").text
        return podglad, w, wyniki, plik, k.get("/api/stan").json()["proby"]
    finally:
        k.app.state.kolejka.zakoncz()
        praca.zakoncz()


@pytest.fixture(scope="module")
def przebieg(tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        yield _szukaj(tmp_path_factory.mktemp("droga"), m)


def test_kazda_konfiguracja_jest_policzona_wpisana_i_pokazana(przebieg):
    podglad, w, _, plik, proby = przebieg
    n = podglad["konfiguracji"]
    assert n > 10 and w["planowano"] == w["policzono"] == n == len(w["konfiguracje"]["nr"])
    assert len(list(csv.reader(io.StringIO(plik.lstrip("\ufeff")), delimiter=";"))) == n + 1
    assert n <= proby <= podglad["nowych_prob"]
    assert sum(w["konfiguracje"]["n"]) > 100 and w["dane"] == "syntetyczne"
    finalisci = {f["nr"] for f in w["finalisci"]}
    kto = {nr for nr, p in zip(w["konfiguracje"]["nr"], w["konfiguracje"]["powod"], strict=True) if p is None}
    assert kto == finalisci


def test_finalisci_sa_sprawdzeni_tylko_na_pozniejszych_latach(przebieg):
    _, w, wyniki, *_ = przebieg
    od, do = w["lata"]["sprawdzian"]
    assert w["lata"]["przesiew"][1] < od
    assert w["finalisci"], "bez finalisty ten test niczego nie sprawdza"
    for f, (s, transakcje) in zip(w["finalisci"], wyniki, strict=True):
        assert s["n"] == f["sprawdzian"]["n"] == len(transakcje["r"]) and s["werdykt"] == f["werdykt"]
        assert all(od <= t < do for t in transakcje["wejscie_t"])


def test_powtorka_na_innej_liczbie_procesow_daje_ten_sam_wynik(przebieg, tmp_path, monkeypatch):
    drugi = _szukaj(tmp_path, monkeypatch, procesy=3)

    def bez_czasu(w):
        w = {k: v for k, v in w.items() if k not in ("id", "kiedy")}
        return w | {"finalisci": [{k: v for k, v in f.items() if k != "wynik_id"} for f in w["finalisci"]]}

    assert bez_czasu(drugi[1]) == bez_czasu(przebieg[1])
    assert [t for _, t in drugi[2]] == [t for _, t in przebieg[2]] and drugi[4] == przebieg[4]
