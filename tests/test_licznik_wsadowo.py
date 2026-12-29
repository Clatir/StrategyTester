"""Many runs written to the counter at once: the same history as one by one, and just as hard to change."""

import datetime as dt
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from tester import historia
from tester.historia import HistoriaNaruszona
from tester.licznik import BezLicznika, Licznik, pilnuj
from tester.sejf import skrot_definicji

ZAKRES = {"pary": ["EURUSD"], "od": 50, "do": 100}
# Written by version 1.2.1.
STARY = """\
{"typ": "start", "nr": 1, "rodzaj": "wariant", "strategia": "Zażółć", "zasady": "461b06088af6528a", "definicja": {"nazwa": "Zażółć", "x": 1.5}, "zakres": {"pary": ["EURUSD"], "od": 50, "do": 100}, "koszty": {"swap": 0.5}, "dane": "syntetyczne", "ziarno": 0, "kod": "1c05bb118b79", "kod_zasad": "1c5c397ac634", "czas": "2026-12-28T22:17:54+00:00", "poprzedni": "", "skrot": "773e059113e4e4c6"}
{"typ": "koniec", "nr": 1, "wynik": {"transakcje": 3, "sredni_r": -0.1}, "czas": "2026-12-28T22:17:54+00:00", "poprzedni": "773e059113e4e4c6", "skrot": "7ad4aecf4fb48e30"}
{"typ": "start", "nr": 2, "rodzaj": "koszty", "strategia": "Zażółć", "zasady": "461b06088af6528a", "definicja": {"nazwa": "Zażółć", "x": 1.5}, "zakres": {"pary": ["EURUSD"], "od": 50, "do": 100}, "koszty": {"swap": 0.0}, "dane": "syntetyczne", "ziarno": 2, "kod": "1c05bb118b79", "kod_zasad": "1c5c397ac634", "czas": "2026-12-28T22:17:54+00:00", "poprzedni": "7ad4aecf4fb48e30", "skrot": "95918172e4156205"}
"""


def wpis(x=1, rodzaj="wariant", **inne):
    return {
        "rodzaj": rodzaj, "strategia": "S", "definicja": {"nazwa": "S", "x": x}, "zakres": ZAKRES, "koszty": {},
        "dane": "syntetyczne", **inne,
    }  # fmt: skip


@pytest.fixture
def licznik(tmp_path):
    return Licznik(tmp_path)


@pytest.fixture
def stoi_czas(monkeypatch):
    chwila = dt.datetime(2026, 12, 28, 12, tzinfo=dt.UTC)
    monkeypatch.setattr(
        historia, "dt", SimpleNamespace(UTC=dt.UTC, datetime=SimpleNamespace(now=lambda _: chwila))
    )


def _obcy_zapis(zapisz):
    """Another process writes: this one still remembers the history as it was before."""
    dawne = dict(historia._SPRAWDZONE)
    zapisz()
    historia._SPRAWDZONE.clear()
    historia._SPRAWDZONE.update(dawne)


def test_wsadowo_powstaje_ten_sam_plik_co_pojedynczo(tmp_path, stoi_czas):
    razem, osobno = Licznik(tmp_path / "a"), Licznik(tmp_path / "b")
    wpisy = [wpis(x) for x in range(7)] + [wpis(3, "koszty", ziarno=5), wpis(3, "opoznienie", opoznienie=15)]
    a = razem.rozpocznij_wiele(wpisy)
    b = [osobno.rozpocznij(**w) for w in wpisy]
    assert [p.nr for p in a] == [p.nr for p in b] == list(range(1, 10))
    razem.zakoncz_wiele([(p, {"suma_r": p.nr / 7}) for p in a])
    for p in b:
        osobno.zakoncz(p, {"suma_r": p.nr / 7})
    for x, y in zip((razem.historia.plik, *razem.historia.swiadkowie), (osobno.historia.plik, *osobno.historia.swiadkowie), strict=True):  # fmt: skip
        assert x.read_bytes() == y.read_bytes()
    assert razem.proby() == 7 and razem.przebiegi() == 9


def test_wsad_to_jeden_zapis_na_dysk(licznik, monkeypatch):
    razy = []
    monkeypatch.setattr(historia.os, "fsync", razy.append)
    licznik.rozpocznij(**wpis())
    licznik.rozpocznij(**wpis())
    jeden = len(razy) // 2
    licznik.rozpocznij_wiele([wpis(x) for x in range(50)])
    assert len(razy) == 3 * jeden + 1  # the very first entry also starts the witness
    licznik.rozpocznij_wiele([])
    licznik.zakoncz_wiele([])
    assert len(razy) == 3 * jeden + 1 and licznik.przebiegi() == 52


def test_zly_wpis_zatrzymuje_caly_wsad(licznik):
    licznik.rozpocznij(**wpis())
    for zly, blad in ((wpis(2, "nieznany"), ValueError), (wpis(2, "koszty"), BezLicznika)):
        with pytest.raises(blad):
            licznik.rozpocznij_wiele([wpis(5), zly])
    assert licznik.przebiegi() == 1
    # The trial that the check of costs asks for may stand earlier in the same batch.
    licznik.rozpocznij_wiele([wpis(2), wpis(2, "koszty")])
    assert licznik.przebiegi() == 3 and licznik.proby() == 2


def test_przerwany_wsad_zostawia_to_co_zdazyl_zapisac(licznik):
    licznik.rozpocznij(**wpis())
    swiadek = licznik.historia.swiadkowie[0]
    stary = swiadek.read_bytes()
    licznik.rozpocznij_wiele([wpis(x) for x in range(10)])
    wiersze = licznik.historia.plik.read_bytes().splitlines(keepends=True)
    licznik.historia.plik.write_bytes(b"".join(wiersze[:4]) + wiersze[4][:60])
    swiadek.write_bytes(stary)
    assert licznik.przebiegi() == 4 and licznik.rozpocznij(**wpis(20)).nr == 5
    assert licznik.przebiegi() == 5


def test_zmiana_dowolnego_wpisu_jest_wykryta_takze_gdy_znany_jest_poczatek(licznik):
    p = licznik.rozpocznij_wiele([wpis(x) for x in range(6)])
    licznik.zakoncz_wiele([(x, {"suma_r": 1.5}) for x in p])
    plik = licznik.historia.plik
    _obcy_zapis(lambda: licznik.rozpocznij_wiele([wpis(x) for x in range(6, 9)]))
    dobry = plik.read_bytes()
    wiersze = dobry.splitlines(keepends=True)
    znane = dict(historia._SPRAWDZONE)
    for i, w in enumerate(wiersze):
        zmieniony = w.replace(b'"nr": ', b'"nr": 1', 1)
        inny = json.loads(w) | {"czas": "2020-01-01T00:00:00+00:00"}
        inny["skrot"] = historia.skrot({k: v for k, v in inny.items() if k != "skrot"})
        for nowy in (zmieniony, b"", w + w, json.dumps(inny, ensure_ascii=False).encode() + b"\n"):
            historia._SPRAWDZONE.clear()
            historia._SPRAWDZONE.update(znane)
            plik.write_bytes(b"".join([*wiersze[:i], nowy, *wiersze[i + 1 :]]))
            with pytest.raises(HistoriaNaruszona):
                licznik.przebiegi()
            with pytest.raises(HistoriaNaruszona):
                licznik.rozpocznij_wiele([wpis(30)])
    plik.write_bytes(dobry)
    assert licznik.przebiegi() == 9


def test_po_zmianie_czytana_jest_tylko_nowa_czesc(licznik, monkeypatch):
    licznik.rozpocznij_wiele([wpis(x) for x in range(40)])
    _obcy_zapis(lambda: licznik.rozpocznij_wiele([wpis(x) for x in range(40, 43)]))
    liczone, prawdziwy = [], historia.skrot
    monkeypatch.setattr(historia, "skrot", lambda x: liczone.append(1) or prawdziwy(x))
    assert licznik.przebiegi() == 43 and len(liczone) == 3
    assert licznik.przebiegi() == 43 and len(liczone) == 3


def test_licznik_z_wersji_1_2_1_wczytuje_sie_i_rosnie_dalej(licznik):
    h = licznik.historia
    h.plik.write_text(STARY, encoding="utf-8")
    h.swiadkowie[0].write_text('{"wpisy": 3, "ostatni": "95918172e4156205"}', encoding="utf-8")
    assert licznik.przebiegi() == 2 and licznik.proby() == 1
    assert [p.nr for p in licznik.rozpocznij_wiele([wpis(1), wpis(2)])] == [3, 4]
    historia._SPRAWDZONE.clear()
    assert licznik.przebiegi() == 4 and h.plik.read_text(encoding="utf-8").startswith(STARY)


def test_pilnuj_jest_szybkie_przy_dziesiatkach_tysiecy_wpisow(licznik):
    p = licznik.rozpocznij_wiele([wpis(x) for x in range(20_000)])
    licznik.zakoncz_wiele([(x, {}) for x in p[:-1]])
    dobre = dict(zasady=skrot_definicji(wpis(19_999)["definicja"]), koszty={}, para="EURUSD", od=50, do=100)
    od = time.perf_counter()
    for _ in range(2000):
        pilnuj(p[-1], **dobre)
    assert time.perf_counter() - od < 2  # looking through all entries takes several times as long
    with pytest.raises(BezLicznika):
        pilnuj(p[0], **{**dobre, "zasady": skrot_definicji(wpis(0)["definicja"])})  # it has ended
    licznik.zakoncz(p[-1], {})
    with pytest.raises(BezLicznika):
        pilnuj(p[-1], **dobre)


def _pisz(folder, ile):
    for i in range(ile):
        l = Licznik(Path(folder))
        l.zakoncz_wiele([(p, {}) for p in l.rozpocznij_wiele([wpis(10 * i + x) for x in range(5)])])


def test_wsady_z_dwoch_procesow_nie_mieszaja_numerow(licznik):
    from tester.rownolegle import pula

    with pula(2) as p:
        for x in [p.submit(_pisz, str(licznik.historia.plik.parent), 6) for _ in range(2)]:
            x.result()
    starty = [w["nr"] for w in licznik.wpisy() if w["typ"] == "start"]
    assert starty == list(range(1, 61)) and len(licznik.wpisy()) == 120
