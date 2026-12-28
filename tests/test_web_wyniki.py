"""Results on disk: one bad file spoils nothing else, and no loss of a file makes a verdict easier."""

import json
import shutil

import pytest
from program import klient, maly_wynik, ustaw_foldery

from tester import pliki, sciezki
from tester.sejf import skrot_definicji
from tester.web import wyniki

DANE = "syntetyczne"


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)


@pytest.fixture
def k():
    return klient(probny=True)


def _folder(id_):
    return sciezki.wyniki() / "program" / id_


def _skroty(*wolne):
    return {skrot_definicji(s["definicja"]) for s in maly_wynik(*((w, 0.5) for w in wolne))["strategie"]}


@pytest.mark.parametrize("bajty", [b"", b'{"strategie": [', b"[]", b"{}", b"\xff\xfe\x00"])
def test_jeden_uszkodzony_wynik_nie_ukrywa_reszty(k, bajty):
    dobry, zly = wyniki.zapisz(maly_wynik((20, 0.01))), wyniki.zapisz(maly_wynik((30, 0.02)))
    (_folder(zly) / "wynik.json").write_bytes(bajty)
    x = k.get("/api/wyniki").json()
    assert [w["id"] for w in x["wyniki"]] == [dobry]
    assert [zly in w["folder"] and bool(w["powod"]) for w in x["nieczytelne"]] == [True]
    o = k.get(f"/api/wyniki/{zly}")
    assert o.status_code == 422 and zly in o.json()["blad"]
    assert k.get("/api/strategie").status_code == 200


def test_naglowek_ma_wszystko_dla_listy_i_odbudowuje_sie_z_wyniku(k):
    id_ = wyniki.zapisz(maly_wynik((20, 0.01)))
    plik = _folder(id_) / "naglowek.json"
    bylo = k.get("/api/wyniki").json()["wyniki"][0]
    s = bylo["strategie"][0]
    assert bylo["format"] == 1 and (s["suma"], s["lepsza_od"], bylo["ukryty"]) == (12.0, 0.7, False)
    assert json.loads((_folder(id_) / "wynik.json").read_text(encoding="utf-8"))["format"] == 1
    for psuj in (lambda: plik.write_text("{"), plik.unlink, lambda: plik.write_text('{"format": 1}')):
        psuj()
        assert k.get("/api/wyniki").json()["wyniki"] == [bylo]
        assert json.loads(plik.read_text(encoding="utf-8"))["uklad"] == wyniki.UKLAD


def test_plik_z_nowszej_wersji_jest_nazwany_po_imieniu(k):
    id_ = wyniki.zapisz(maly_wynik((20, 0.01)))
    for nazwa in ("wynik.json", "naglowek.json"):
        plik = _folder(id_) / nazwa
        plik.write_text(
            json.dumps({**json.loads(plik.read_text(encoding="utf-8")), "format": 2}), encoding="utf-8"
        )
    assert "nowsza wersja programu" in k.get("/api/wyniki").json()["nieczytelne"][0]["powod"]
    assert "nowsza wersja programu" in k.get(f"/api/wyniki/{id_}").json()["blad"]
    o = k.post("/api/wyniki/plik", content=json.dumps({**maly_wynik((30, 0.1)), "format": 2}))
    assert o.status_code == 422 and "nowsza wersja programu" in o.json()["blad"]


def test_ukrycie_zmienia_tylko_liste(k):
    id_ = wyniki.zapisz(maly_wynik((20, 0.01)))
    assert k.post(f"/api/wyniki/{id_}/ukryj", json={"ukryty": True}).json()["ukryty"] is True
    assert k.get("/api/wyniki").json()["wyniki"][0]["ukryty"] is True
    assert set(wyniki.rodzina(DANE)) == _skroty(20), "ukryty wynik liczy się w poprawce dalej"
    k.post(f"/api/wyniki/{id_}/ukryj", json={"ukryty": False})
    assert k.get("/api/wyniki").json()["wyniki"][0]["ukryty"] is False
    assert k.post("/api/wyniki/20200101-000000-abcd/ukryj", json={"ukryty": True}).status_code == 404


# --- Holm's correction


def test_usuniety_ani_uszkodzony_wynik_nie_oslabia_poprawki():
    a, b = wyniki.zapisz(maly_wynik((20, 0.01), (25, 0.3))), wyniki.zapisz(maly_wynik((30, 0.02)))
    pelna = wyniki.rodzina(DANE)
    assert sorted(pelna.values()) == [0.01, 0.02, 0.3]
    shutil.rmtree(_folder(a))
    (_folder(b) / "wynik.json").write_text("{", encoding="utf-8")
    (_folder(b) / "naglowek.json").unlink()
    assert wyniki.rodzina(DANE) == pelna


def test_nieczytelny_wynik_bez_sladu_w_historii_liczy_sie_jako_jeden():
    f = _folder("20260101-000000-abcd")
    pliki.zapisz_tekst(f / "wynik.json", "{")
    assert list(wyniki.rodzina(DANE).values()) == [1.0]
    assert list(wyniki.rodzina("EODHD M1").values()) == [1.0]


def test_powtarzanie_na_innym_zakresie_nigdy_nie_rozluznia_poprawki():
    wyniki.zapisz(maly_wynik((20, 0.4)))
    wyniki.zapisz(maly_wynik((20, 0.001), od=1356998400))
    assert list(wyniki.rodzina(DANE).values()) == [0.4]
    wyniki.zapisz(maly_wynik((20, 0.9), od=1388534400))
    assert list(wyniki.rodzina(DANE).values()) == [0.9]
    wyniki.zapisz(maly_wynik((20, 0.001), n=5))  # too few trades say nothing in favour
    assert list(wyniki.rodzina(DANE).values()) == [1.0]


def test_p_jest_zapisane_zanim_powstanie_plik_wyniku(monkeypatch):
    zapisz = pliki.zapisz_bajty

    def pelny_dysk(plik, *x, **y):
        if plik.name == "wynik.json":
            raise OSError(28, "No space left on device")
        zapisz(plik, *x, **y)

    with monkeypatch.context() as m, pytest.raises(OSError, match="space"):
        m.setattr(pliki, "zapisz_bajty", pelny_dysk)
        wyniki.zapisz(maly_wynik((20, 0.2)))
    assert list(wyniki.rodzina(DANE).values()) == [0.2]


def test_badanie_z_wiersza_polecen_tez_wchodzi_do_rodziny_i_zostaje_w_niej():
    plik = sciezki.wyniki() / "badanie" / "wynik.json"
    pliki.zapisz_json(plik, maly_wynik((20, 0.05), dane="EODHD M1"))
    assert list(wyniki.rodzina("EODHD M1").values()) == [0.05] and wyniki.rodzina(DANE) == {}
    plik.unlink()
    assert list(wyniki.rodzina("EODHD M1").values()) == [0.05]


# --- a result from another computer


def _bez(sciezka):
    def zmien(w):
        *droga, ostatni = sciezka
        x = w
        for y in droga:
            x = x[y]
        del x[ostatni]

    return zmien


@pytest.mark.parametrize(
    ("zmien", "czego"),
    [
        (_bez(["proby"]), "proby"),
        (_bez(["zakres", "do"]), "zakres.do"),
        (_bez(["strategie", 0, "przedzial"]), "strategie[0].przedzial"),
        (_bez(["strategie", 0, "transakcje", 3, "r"]), "transakcje[3].r"),
        (_bez(["strategie", 0, "transakcje", 3]), "ucięta"),
        (lambda w: w["strategie"].clear(), "strategii"),
        (lambda w: w["strategie"][0]["definicja"]["sygnal"].update(klocek="nieznany"), "nie zna"),
        (lambda w: w["strategie"][0].update(srednia="0,1"), "srednia"),
        (lambda w: w.update(badane=[{"nazwa": "x"}]), "warianty"),
        (lambda w: w.update(dane="EODHD M1"), "prawdziwych"),
        (lambda w: w["strategie"][0].update(obsuniecie_mozliwe={"mediana": 1.0}), "obsuniecie_mozliwe.p95"),
        (lambda w: w["strategie"][0].update(pozniej=[{"minuty": 1}]), "pozniej[0].n"),
        (lambda w: w["strategie"][0]["przedzial"].update(p=None), "przedzial.p"),
        (lambda w: w["strategie"][0]["transakcje"][0].update(para="=HYPERLINK(1)"), "nie zna"),
        (lambda w: w["strategie"][0]["transakcje"][0].update(powod="inny"), "nie zna"),
        (lambda w: w["strategie"][0]["transakcje"][0]["warunki"].clear(), "nie zna"),
    ],
)
def test_niepelny_wynik_jest_odrzucony_z_powodem(k, zmien, czego):
    w = maly_wynik((20, 0.01))
    zmien(w)
    o = k.post("/api/wyniki/plik", content=json.dumps(w))
    assert o.status_code == 422 and czego in o.json()["blad"], o.text
    assert k.get("/api/wyniki").json() == {"wyniki": [], "nieczytelne": []} and wyniki.rodzina(DANE) == {}


@pytest.mark.parametrize("pole", ["suma", "nowe_pole"])
def test_nieskonczona_liczba_w_pliku_jest_odrzucona(k, pole):
    w = maly_wynik((20, 0.01))
    w["strategie"][0][pole] = 123456.5
    o = k.post("/api/wyniki/plik", content=json.dumps(w).replace("123456.5", "1e999"))
    assert o.status_code == 422 and "nie jest pełny plik" in o.json()["blad"]


def test_wczytany_wynik_z_notatnika_nie_dubluje_sie(k):
    tresc = b"\xef\xbb\xbf" + json.dumps(maly_wynik((20, 0.01))).encode()
    id_ = k.post("/api/wyniki/plik", content=tresc).json()["id"]
    assert k.post("/api/wyniki/plik", content=tresc).json()["id"] == id_
    assert k.get(f"/api/wyniki/{id_}/0/transakcje").json()["r"] == [2.0] * 120
