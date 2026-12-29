"""Results on disk: one bad file spoils nothing else, and no loss of a file makes a verdict easier."""

import json
import shutil

import pytest
from program import PROSTA, klient, maly_wynik, ustaw_foldery

from tester import pliki, sciezki
from tester.czas import z_ny
from tester.sejf import skrot_definicji
from tester.silnik import Koszty, Tasma, symuluj
from tester.strategia import Rynek, wczytaj, zbuduj
from tester.web import testy, wykres, wyniki

DANE = "syntetyczne"


@pytest.fixture(autouse=True)
def foldery(tmp_path, monkeypatch):
    ustaw_foldery(monkeypatch, tmp_path)


@pytest.fixture
def k():
    return klient(probny=True)


def _folder(id_):
    return sciezki.wyniki() / "program" / id_


def test_dwa_wyniki_z_tej_samej_sekundy_nie_nadpisuja_sie(k, monkeypatch):
    """With the same random ending the second result took the folder of the first one."""
    koncowki, losowa = iter(["abcd", "abcd", "abcd", "0123"]), wyniki.secrets.token_hex
    monkeypatch.setattr(wyniki.zegar, "teraz", lambda: 1_700_000_000.0)
    monkeypatch.setattr(wyniki.secrets, "token_hex", lambda n: next(koncowki) if n == 2 else losowa(n))
    a, b = wyniki.zapisz(maly_wynik((20, 0.01))), wyniki.zapisz(maly_wynik((30, 0.02)))
    assert a != b and [wyniki.wczytaj(x)["strategie"][0]["nazwa"] for x in (a, b)] == ["Strategia 20", "Strategia 30"]  # fmt: skip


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


POZIOMY = {"klocki": ["poziom"], "ile": 100, "n": 118.4, "srednia": -0.05, "od": -0.2, "do": 0.1, "n_prawdziwych": 100, "srednia_prawdziwych": 0.02, "lepsza_od": 78}  # fmt: skip
ZMIENNOSC = [
    {"grupa": "spokojne", "n": 80, "srednia": 0.1, "od": -0.1, "do": 0.3},
    {"grupa": "zwykłe", "n": 40, "srednia": 0.1, "od": -0.2, "do": 0.4},
    {"grupa": "nerwowe", "n": 0, "srednia": None, "od": None, "do": None},
]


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
        (
            lambda w: w["strategie"][0].update(zmiennosc=[ZMIENNOSC[0], {"grupa": "nerwowe", "n": 3}]),
            "zmiennosc[1].srednia",
        ),
        (lambda w: w["strategie"][0].update(zmiennosc=[ZMIENNOSC[0] | {"od": "zero"}]), "zmiennosc[0].od"),
        (lambda w: w["strategie"][0].update(zmiennosc={"spokojne": 1}), "zmiennosc"),
        (lambda w: w["strategie"][0].update(poziomy=POZIOMY | {"od": "zero"}), "poziomy.od"),
        (lambda w: w["strategie"][0].update(poziomy=POZIOMY | {"klocki": [1]}), "poziomy.klocki[0]"),
        (lambda w: w["strategie"][0]["przedzial"].update(p=None), "przedzial.p"),
        (lambda w: w["strategie"][0]["transakcje"][0].update(para="=HYPERLINK(1)"), "nie zna"),
        (lambda w: w["strategie"][0]["transakcje"][0].update(powod="inny"), "nie zna"),
        (lambda w: w["strategie"][0]["transakcje"][0]["warunki"].clear(), "nie zna"),
        # Times that are numbers and make no sense would stop the simulator, the chart and the search later on.
        *(
            (lambda w, o=o: w.update(okna=o), "złe daty")
            for o in ([["a", "b"]], [[2.5, 10**9]], [[0, 10**14]], [[10**9, 0]], [[0, 0]], [[0, 9], [5, 20]])
        ),
        *(
            (lambda w, x=x: w["strategie"][0]["transakcje"][0].update(x), "nie zna")
            for x in (
                {"wyjscie_t": 10**14},
                {"wyjscie_t": 0},
                {"wejscie_t": 10**9},
                {"sygnal_t": 10**14},
                {"wyjscie1_t": 5},
            )
        ),
        (lambda w: w["strategie"][0]["transakcje"][0].update(wariant=7), "o wariancie"),
        (lambda w: w["strategie"][0]["okna"][0].update(wariant=-1), "o wariancie"),
        (lambda w: w["strategie"][0].update(koncowy=1), "o wariancie"),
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


def test_wynik_z_losowymi_poziomami(k):
    for p in (
        POZIOMY,
        POZIOMY
        | dict.fromkeys(("srednia", "od", "do", "srednia_prawdziwych", "lepsza_od"))
        | {"n": 0.0, "n_prawdziwych": 0},
    ):
        w = maly_wynik((20, 0.01))
        w["strategie"][0]["poziomy"] = p
        o = k.post("/api/wyniki/plik", content=json.dumps(w))
        assert o.status_code == 200, o.text
        assert k.get(f"/api/wyniki/{o.json()['id']}").json()["strategie"][0]["poziomy"] == p


def test_wynik_z_podzialem_wedlug_zmiennosci_i_dawny_bez_niego(k):
    """Also a result from before the minute of delay was added."""
    for x, minuty in (({"zmiennosc": ZMIENNOSC}, (1, 5, 15, 60)), ({}, (5, 15, 60))):
        w = maly_wynik((20, 0.01))
        w["strategie"][0] |= {**x, "pozniej": [{"minuty": m, "n": 120, "srednia": 0.1} for m in minuty]}
        o = k.post("/api/wyniki/plik", content=json.dumps(w))
        assert o.status_code == 200, o.text
        s = k.get(f"/api/wyniki/{o.json()['id']}").json()["strategie"][0]
        assert s.get("zmiennosc") == x.get("zmiennosc")
        assert tuple(y["minuty"] for y in s["pozniej"]) == minuty


# --- the management of the position


CZESC = {"czesc_t": 1325462400 + 9000, "czesc": 1.11, "limitem": 0}
BEZ_CZESCI = {"czesc_t": 0, "czesc": None, "limitem": 1}


def _z_czescia(w):
    """Three columns of the part closed on the way: in the first trade there was one, in the rest none."""
    for i, t in enumerate(w["strategie"][0]["transakcje"]):
        t.update(BEZ_CZESCI if i else CZESC)
    return w


def test_wynik_z_zamknieta_czescia_otwiera_sie_z_pliku_i_ma_ja_w_csv(k):
    o = k.post("/api/wyniki/plik", content=json.dumps(_z_czescia(maly_wynik((20, 0.01)))))
    assert o.status_code == 200, o.text
    adres = f"/api/wyniki/{o.json()['id']}/0/transakcje"
    t = k.get(adres).json()
    assert (t["czesc_t"][:2], t["czesc"][:2], t["limitem"][:2]) == (
        [CZESC["czesc_t"], 0],
        [1.11, None],
        [0, 1],
    )
    naglowek, pierwsza, druga = k.get(f"{adres}.csv").text.split("\r\n")[:3]
    assert "Część zamknięta (NY);Cena części" in naglowek
    assert ";2012-01-01 21:30;1,11000;" in pierwsza and "1,11000" not in druga


def test_dawny_wynik_bez_nowych_kolumn_otwiera_sie_jak_dotad(k):
    id_ = k.post("/api/wyniki/plik", content=json.dumps(maly_wynik((20, 0.01)))).json()["id"]
    assert "czesc_t" not in k.get(f"/api/wyniki/{id_}/0/transakcje").json()
    assert "Część" not in k.get(f"/api/wyniki/{id_}/0/transakcje.csv").text


@pytest.mark.parametrize(
    ("zmien", "czego"),
    [
        (lambda t: t[2].update(czesc_t="wczoraj"), "transakcje[2].czesc_t"),
        (lambda t: t[2].update(czesc="1,1"), "transakcje[2].czesc"),
        (lambda t: t[2].update(czesc_t=5), "nie zna"),
        # The screen takes the columns from the first trade, so a hole further on would stop the whole list.
        (lambda t: t[2].pop("czesc_t"), "zamknięte części"),
        (lambda t: t[0].pop("limitem"), "zamknięte części"),
        (lambda t: [x.pop(k) for x in t for k in CZESC], "zamknięte części"),
    ],
)
def test_zepsute_kolumny_czesci_sa_odrzucone_z_powodem(k, zmien, czego):
    w = _z_czescia(maly_wynik((20, 0.01)))
    w["strategie"][0]["warianty"][0]["definicja"]["zarzadzanie"] = {"kroczacy": {"typ": "swing"}}
    zmien(w["strategie"][0]["transakcje"])
    o = k.post("/api/wyniki/plik", content=json.dumps(w))
    assert o.status_code == 422 and czego in o.json()["blad"], o.text


def _wynik_silnika(zmiany):
    """A result with the trades of the engine itself, without the study around them."""
    s = wczytaj({**PROSTA, "nazwa": "x", "warianty": [], **zmiany})
    od, do = z_ny("2012-01-02 00:00"), z_ny("2012-07-01 00:00")
    m1 = testy.zrodlo(od, do, probny=True)("EURUSD").do(do)
    p, koszty = zbuduj(s, Rynek(m1)), Koszty()
    x = symuluj(
        Tasma.z(m1), p.zlecenia, koszty, p.wyjscia, s.okna, trzymanie=s.trzymanie, dni=s.numery_dni,
        zarzadzanie=s.silnikowe, za_swingiem=p.za_swingiem,
    )  # fmt: skip
    w = maly_wynik((20, 0.01), n=1)
    (wzor,), kolumny = w["strategie"][0]["transakcje"], x.kolumny()
    w["strategie"][0]["warianty"][0]["definicja"] = s.slownik()
    w["zakres"], w["koszty"] = {"pary": ["EURUSD"], "od": od, "do": do}, koszty.slownik()
    w["strategie"][0]["transakcje"] = [
        {**wzor, **{k: None if v[i] != v[i] else v[i].item() for k, v in kolumny.items()}, "powod": x.powod_tekst(i)}
        for i in range(len(x))
    ]  # fmt: skip
    return w


SREDNIE = {"sl": {"typ": "atr", "razy": 1.5}, "tp": {"typ": "r", "razy": 4}}
KANAL = {"sygnal": {"klocek": "donchian", "interwal": "H1", "ustawienia": {}}}
KOREKTA = {
    "sygnal": {"klocek": "korekta", "interwal": "M15", "ustawienia": {"polowa": 33.3, "poziomy": "nie", "wejscie": "zamkniecie"}},
}  # fmt: skip
CZESC_1R, NA_ZERO = {"po": 1, "procent": 50}, {"po": 1, "zapas": 1}


@pytest.mark.parametrize(
    ("zasady", "zarzadzanie"),
    [
        (SREDNIE, {"czesc": CZESC_1R, "na_zero": NA_ZERO}),
        (SREDNIE, {"kroczacy": {"typ": "r", "razy": 1}}),
        (SREDNIE, {"na_zero": NA_ZERO, "kroczacy": {"typ": "swing"}}),
        (KANAL, {"czesc": CZESC_1R, "na_zero": NA_ZERO}),
        (KOREKTA, {"czesc": {"po": 0.3, "procent": 30}}),
    ],
)
def test_schodki_sl_na_wykresie_koncza_sie_na_cenie_wyjscia(zasady, zarzadzanie):
    w = _wynik_silnika({**zasady, "zarzadzanie": zarzadzanie})
    s = w["strategie"][0]
    przesuniete, dokladnie, czesci = 0, 0, 0
    for x in s["transakcje"][:150]:
        o = wykres.wykres(w, s, x, "M15", probny=True)
        l, k = o["kroczacy"], x["kier"]
        if x["czesc_t"]:
            assert o["czesc"] == {
                "t": x["czesc_t"],
                "cena": x["czesc"],
                "procent": zarzadzanie["czesc"]["procent"],
            }
            assert x["wejscie_t"] < x["czesc_t"] <= x["wyjscie_t"] or not x["limitem"]
            czesci += 1
        else:
            assert o["czesc"] is None
        chwile = [t for t, _ in l]
        assert chwile == sorted(set(chwile)) and all(x["wejscie_t"] <= t <= x["wyjscie_t"] for t in chwile)
        if l:
            assert l[0] == [x["wejscie_t"], round(x["sl"], 6)] or zasady is KANAL
        if x["powod"].startswith("SL"):
            # Slippage makes it worse; a jump over the level too, and then the price is not the level.
            roznica = k * ((l[-1][1] if l else x["sl"]) - x["wyjscie"]) / o["pip"]
            assert roznica > 0, x
            przesuniete += bool(l)
            dokladnie += bool(l) and abs(roznica - w["koszty"]["poslizg"]) < 0.011
    assert przesuniete >= 5 and dokladnie >= 0.6 * przesuniete
    assert czesci >= 5 or "czesc" not in zarzadzanie


def test_wykres_bez_zarzadzania_idzie_dawna_droga(monkeypatch):
    monkeypatch.setattr(wykres, "slad_sl", lambda *_, **__: pytest.fail("silnik nie ma tu czego śledzić"))
    w = _wynik_silnika(SREDNIE)
    s = w["strategie"][0]
    for x in s["transakcje"][:3]:
        dawna = {k: v for k, v in x.items() if k not in wyniki._CZESC}
        o = wykres.wykres(w, s, dawna, probny=True)
        assert (o["kroczacy"], o["czesc"]) == ([], None)
