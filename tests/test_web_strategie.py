"""Strategy files: nothing the user made is lost, and a new version of the program adds only what is new."""

import json

import pytest
from program import PROSTA, klient, ustaw_foldery

from tester import sciezki
from tester.klocki import REJESTR
from tester.web import strategie

GOTOWE = list(sciezki.wbudowane().glob("[0-9]*.json"))


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)
    return tmp_path / "strategie"


@pytest.fixture
def k():
    return klient()


@pytest.fixture
def program(tmp_path, monkeypatch):
    """Strategies shipped with the program, which a new version may change."""
    f = tmp_path / "program"
    f.mkdir()
    monkeypatch.setattr(sciezki, "wbudowane", lambda: f)

    def wydaj(nazwa, **zmiany):
        tekst = json.dumps({**PROSTA, "nazwa": nazwa, **zmiany})
        (f / f"{nazwa}.json").write_text(tekst, encoding="utf-8")
        strategie._slad_wydanej.cache_clear()  # one run of the program never sees two versions

    return wydaj


def _lista(k):
    return {x["id"]: x for x in k.get("/api/strategie").json()}


def _dodaj(k, **zmiany):
    return k.post("/api/strategie", json={"definicja": {**PROSTA, **zmiany}}).json()["id"]


def test_wszystkie_gotowe_strategie_sa_na_liscie(k, folder):
    x = _lista(k)
    assert len(x) == len(GOTOWE) and k.get("/api/strategie/nieczytelne").json() == []
    assert all(s["wbudowana"] and not s["zmieniona"] and not s["ma_poprzednia"] for s in x.values())
    assert k.get("/api/klocki").json()["limity"]["strategie"] >= len(GOTOWE)


def test_jeden_zly_plik_nie_zatrzymuje_listy(k, folder):
    ile = len(_lista(k))
    (folder / "ucieta.json").write_text('{"nazwa": "x"', encoding="utf-8")
    (folder / "obca.json").write_text('{"a": 1}', encoding="utf-8")
    (folder / "nowsza.json").write_text(json.dumps({**PROSTA, "format": 2}), encoding="utf-8")
    zle = {**PROSTA, "nazwa": "zła", "warianty": [{"kontekst.7.ustawienia.wolna": 3}]}
    (folder / "warianty.json").write_text(json.dumps(zle), encoding="utf-8")
    (folder / "Z notatnika ą.json").write_bytes(
        b"\xef\xbb\xbf" + json.dumps({**PROSTA, "nazwa": "BOM"}).encode()
    )
    assert len(_lista(k)) == ile + 1 and "Z notatnika ą" in _lista(k)
    x = {z["plik"]: z["powod"] for z in k.get("/api/strategie/nieczytelne").json()}
    assert set(x) == {"ucieta.json", "obca.json", "nowsza.json", "warianty.json"} and all(x.values())
    assert "nowsza wersja programu" in x["nowsza.json"]
    # Saving still works, and a file with any name can be taken out and deleted.
    assert _dodaj(k, nazwa="Nowa") == "nowa"
    assert k.get("/api/strategie/Z notatnika ą/plik").json()["nazwa"] == "BOM"
    assert k.delete("/api/strategie/ucieta").status_code == 200


def test_usuniecie_da_sie_cofnac_razem_z_poprzednia_wersja(k, folder):
    id_ = _dodaj(k)
    k.post("/api/strategie", json={"id": id_, "definicja": {**PROSTA, "uzasadnienie": "Druga."}})
    assert k.delete(f"/api/strategie/{id_}").status_code == 200
    assert id_ not in _lista(k) and (folder / "usuniete" / f"{id_}.json").exists()
    assert k.delete(f"/api/strategie/{id_}").status_code == 422
    s = k.post(f"/api/strategie/{id_}/cofnij-usuniecie").json()
    assert (s["id"], s["definicja"]["uzasadnienie"], s["ma_poprzednia"]) == (id_, "Druga.", True)
    o = k.post(f"/api/strategie/{id_}/cofnij-usuniecie")
    assert o.status_code == 422 and "usuniętych" in o.json()["blad"]


def test_cofniecie_nie_nadpisuje_strategii_ktora_zajela_miejsce(k):
    id_ = _dodaj(k)
    k.delete(f"/api/strategie/{id_}")
    assert _dodaj(k, uzasadnienie="Nowa.") == id_
    o = k.post(f"/api/strategie/{id_}/cofnij-usuniecie")
    assert o.status_code == 422 and PROSTA["nazwa"] in o.json()["blad"]
    k.post("/api/strategie", json={"id": id_, "definicja": {**PROSTA, "nazwa": "Inna"}})
    assert k.post(f"/api/strategie/{id_}/cofnij-usuniecie").json()["id"] == f"{id_}-2"
    assert _lista(k)[id_]["definicja"]["nazwa"] == "Inna"


def test_poprzednia_wersja_wraca_i_da_sie_od_niej_odejsc(k):
    id_ = _dodaj(k)
    assert k.post(f"/api/strategie/{id_}/poprzednia").status_code == 422
    k.post("/api/strategie", json={"id": id_, "definicja": PROSTA})
    assert not _lista(k)[id_]["ma_poprzednia"], "zapis bez zmian nie tworzy wersji"
    k.post("/api/strategie", json={"id": id_, "definicja": {**PROSTA, "uzasadnienie": "Druga."}})
    assert _lista(k)[id_]["ma_poprzednia"]
    for tekst in ("Test programu.", "Druga.", "Test programu."):
        assert k.post(f"/api/strategie/{id_}/poprzednia").json()["definicja"]["uzasadnienie"] == tekst


def test_oryginal_gotowej_strategii(k):
    id_, s = next(iter(_lista(k).items()))
    d = {**s["definicja"], "uzasadnienie": "Moje."}
    k.post("/api/strategie", json={"id": id_, "definicja": d})
    assert _lista(k)[id_]["zmieniona"]
    s2 = k.post(f"/api/strategie/{id_}/oryginal").json()
    assert s2["definicja"] == s["definicja"] and not s2["zmieniona"] and s2["ma_poprzednia"]
    o = k.post(f"/api/strategie/{_dodaj(k)}/oryginal")
    assert o.status_code == 422 and "oryginału" in o.json()["blad"]


def test_nowa_wersja_programu_doklada_nowe_i_szanuje_zmiany(k, program):
    for n in ("a", "b", "c"):
        program(n)
    assert set(_lista(k)) == {"a", "b", "c"}
    k.delete("/api/strategie/a")
    k.post("/api/strategie", json={"id": "b", "definicja": {**PROSTA, "nazwa": "b", "uzasadnienie": "Moje."}})
    for n in ("a", "b", "c", "d"):  # the next version: all changed, one new
        program(n, uzasadnienie="Z nowej wersji.")
    x = {i: s["definicja"]["uzasadnienie"] for i, s in _lista(k).items()}
    assert x == {"b": "Moje.", "c": "Z nowej wersji.", "d": "Z nowej wersji."}
    assert _lista(k)["c"]["ma_poprzednia"], "wersja sprzed aktualizacji zostaje"
    assert k.post("/api/strategie/przywroc-gotowe").json() == {"przywrocone": ["a"]}
    assert set(_lista(k)) == {"a", "b", "c", "d"} and _lista(k)["b"]["zmieniona"]


def test_uszkodzona_lista_gotowych_nie_przywraca_usunietych(k, folder, program):
    program("a")
    program("b")
    _lista(k)
    k.delete("/api/strategie/a")
    (folder / "wbudowane.lista").write_text("{", encoding="utf-8")
    assert set(_lista(k)) == {"b"}


def test_nazwy_plikow_gotowych_strategii_sa_rozne():
    assert len({strategie.id_z_nazwy(p.stem) for p in GOTOWE}) == len(GOTOWE)


@pytest.mark.parametrize(
    ("zmiana", "pole"),
    [
        ({"nazwa": ""}, "definicja.nazwa"),
        (
            {"sygnal": {**PROSTA["sygnal"], "ustawienia": {"wolna": 10**6}}},
            "definicja.sygnal.ustawienia.wolna",
        ),
        (
            {"kontekst": [{**PROSTA["kontekst"][0], "ustawienia": {"szybka": 0}}]},
            "definicja.kontekst.0.ustawienia.szybka",
        ),
        ({"warianty": [{"sygnal.ustawienia.nie_ma": 1}]}, "definicja.warianty.0"),
        ({"warianty": [{"sygnal": {}}]}, "definicja.warianty.0"),
        ({"warianty": "x"}, "definicja.warianty"),
        ({"sl": {"typ": "nie-ma"}}, "definicja.sl"),
        ({"sl": {"typ": "sygnal", "min": 30, "max": 10}}, "definicja.sl"),
        (
            {"warianty": [{"dni": ["wt"]}, {"sl": {"typ": "sygnal", "min": 0}}, {"dni": ["sr"]}]},
            "definicja.warianty.1",
        ),
        ({"warianty": [{"dni": ["wt"]}, {"dni": ["wt"]}]}, "definicja.warianty.1"),
        ({"dni": ["so"]}, "definicja.dni"),
        ({"warianty": [{"dni": ["so"]}]}, "definicja.warianty.0"),
        ({"zarzadzanie": {"nic": 1}}, "definicja.zarzadzanie"),
        ({"zarzadzanie": {"czesc": {"po": 0, "procent": 50}}}, "definicja.zarzadzanie"),
        (
            {"zarzadzanie": {"na_zero": {"po": 2}}, "tp": {"typ": "r", "razy": 2}},
            "definicja.zarzadzanie",
        ),
        ({"warianty": [{"dni": ["wt"]}, {"zarzadzanie": {"czesc": 1}}]}, "definicja.warianty.1"),
        ({"warianty": [{"zarzadzanie.czesc.po": 2}]}, "definicja.warianty"),
    ],
)
def test_blad_strategii_wskazuje_pole(k, zmiana, pole):
    d = {**PROSTA, **zmiana}
    for o in (k.post("/api/opis", json=d), k.post("/api/strategie", json={"definicja": d})):
        assert o.json()["pole"] == pole, o.text


@pytest.mark.parametrize(
    "co",
    ["kontekst", "sygnal", "potwierdzenie", "waznosc", "godziny", "sl", "tp", "nazwa", "warianty", "zarzadzanie"],
)  # fmt: skip
@pytest.mark.parametrize(
    "x", [5, "x", [1], [None], [{}], {"a": {}}, {"klocek": ["x"]}, [{"klocek": "trend", "ustawienia": 3}]]
)
def test_dowolna_tresc_pliku_konczy_sie_zdaniem_a_nie_bledem_programu(k, co, x):
    o = k.post("/api/strategie", json={"definicja": {**PROSTA, "nazwa": f"Dowolna {co}", co: x}})
    assert o.status_code in (200, 422), o.text
    assert "Błąd programu" not in o.text


def test_zarzadzanie_pozycja_wraca_z_pliku_w_pelnej_postaci(k):
    podane = {"na_zero": {"po": 1}, "kroczacy": {"typ": "swing"}}
    warianty = [{"zarzadzanie": None}, {"zarzadzanie": {"czesc": {"po": 1, "procent": 50}}}]
    id_ = _dodaj(k, zarzadzanie=podane, warianty=warianty)
    s = _lista(k)[id_]
    assert s["definicja"]["zarzadzanie"] == {"na_zero": {"po": 1, "zapas": 0}, "kroczacy": {"typ": "swing"}}
    assert s["definicja"]["warianty"] == warianty
    assert s["warianty"][1:] == ["bez zarządzania pozycją", "zarządzanie: 50% po 1 R"]
    assert "przesuwam SL dokładnie na cenę wejścia" in s["opis"]
    k.post("/api/strategie", json={"id": id_, "definicja": s["definicja"]})
    assert not _lista(k)[id_]["ma_poprzednia"], "zapis bez zmian nie tworzy wersji"
    for i, puste in enumerate((None, {})):
        id_ = _dodaj(k, nazwa=f"pusta {i}", zarzadzanie=puste)
        assert "zarzadzanie" not in _lista(k)[id_]["definicja"]


def test_kazdy_parametr_ma_opis_gdy_klocek_go_ma(k):
    x = {
        y["id"]: {p["klucz"]: p["opis"] for p in y["parametry"]}
        for y in k.get("/api/klocki").json()["klocki"]
    }
    assert x == {i: {p.klucz: p.podpowiedz or None for p in kl.parametry} for i, kl in REJESTR.items()}
