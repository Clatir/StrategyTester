import ast
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest

from tester import sejf
from tester.dane import dostep
from tester.dane.magazyn import Magazyn, Zakres
from tester.dane.zrodlo import SwieceSurowe
from tester.historia import HistoriaNaruszona
from tester.rownolegle import pula
from tester.sejf import SEJF_OD, Przepustka, Sejf, SejfZamkniety, skrot_definicji

A = A_ = {"nazwa": "A", "x": 1}
B = {"nazwa": "B", "x": 2}


@pytest.fixture
def magazyn(tmp_path):
    m = Magazyn(tmp_path)
    od, do = SEJF_OD - 86400 * 7, SEJF_OD + 86400 * 7
    t = np.arange(od, do, 60)
    c = np.full(len(t), 1.1)
    m.zapisz("EURUSD", "M1", Zakres(od, do), SwieceSurowe(t, c, c, c, c))
    return m


def test_bez_przepustki_sejf_jest_zamkniety(magazyn, tmp_path):
    assert len(dostep.wczytaj(magazyn, "EURUSD", 0, SEJF_OD))
    with pytest.raises(SejfZamkniety):
        dostep.wczytaj(magazyn, "EURUSD", 0, SEJF_OD + 60)
    with pytest.raises(SejfZamkniety):  # not even one second
        dostep.wczytaj(magazyn, "EURUSD", 0, SEJF_OD + 1)
    with pytest.raises(SejfZamkniety):  # a pass without a recorded opening does not work
        falszywa = Przepustka(str(tmp_path / "sejf.jsonl"), str(tmp_path / "s"), frozenset({"x"}))
        dostep.wczytaj(magazyn, "EURUSD", 0, SEJF_OD + 60, falszywa, "x")
    s = Sejf(tmp_path / "sejf.jsonl")
    s.zamroz("A", A)
    p = s.otworz({"A": A})
    assert len(dostep.wczytaj(magazyn, "EURUSD", SEJF_OD, SEJF_OD + 86400, p, skrot_definicji(A)))
    with pytest.raises(SejfZamkniety):  # the pass belongs to A only
        dostep.wczytaj(magazyn, "EURUSD", SEJF_OD, SEJF_OD + 86400, p, skrot_definicji(B))


def test_sejf_otwiera_sie_raz_i_tylko_dla_zamrozonej_wersji(tmp_path):
    A = A_
    s = Sejf(tmp_path / "sejf.jsonl")
    with pytest.raises(SejfZamkniety):
        s.otworz({"A": A})
    s.zamroz("A", A)
    with pytest.raises(SejfZamkniety):
        s.otworz({"A": dict(A, x=5)})
    s.otworz({"A": A})
    s = Sejf(tmp_path / "sejf.jsonl")  # after a restart too
    with pytest.raises(SejfZamkniety):
        s.otworz({"A": A})
    with pytest.raises(SejfZamkniety):
        s.zamroz("A", dict(A, x=5))
    A = dict(A_, nazwa="kopia", x=1.0)
    s.zamroz("kopia", A)
    with pytest.raises(SejfZamkniety):  # the same rules under a new name
        s.otworz({"kopia": A})
    assert len(s.otwarcia()) == 1


def _pracownik(magazyn, przepustka):
    return len(dostep.wczytaj(magazyn, "EURUSD", SEJF_OD, SEJF_OD + 3600, przepustka, skrot_definicji(A)))


def test_przepustka_dziala_w_procesie_roboczym_i_pozwala_odtworzyc_wynik(magazyn, tmp_path):
    s = Sejf(tmp_path / "sejf.jsonl")
    s.zamroz("A", A)
    with pytest.raises(SejfZamkniety):
        s.powtorz({"A": A})
    s.otworz({"A": A})
    p = s.powtorz({"A": A})
    with pytest.raises(SejfZamkniety):
        s.powtorz({"A": dict(A, x=3)})
    with pula(1) as procesy:
        assert procesy.submit(_pracownik, magazyn, p).result() == 60


def test_dwa_okna_naraz_otwieraja_sejf_tylko_raz(tmp_path):
    for i in range(20):
        s = Sejf(tmp_path / f"{i}.jsonl")
        s.zamroz("A", A)

        def proba(_, s=s):
            try:
                return bool(s.otworz({"A": A}))
            except SejfZamkniety:
                return False

        with ThreadPoolExecutor(3) as w:
            assert sum(w.map(proba, range(3))) == 1


def _importuje_kontrole(drzewo):
    for w in ast.walk(drzewo):
        if isinstance(w, ast.ImportFrom) and (
            (w.module or "").endswith("kontrola") or any(a.name == "kontrola" for a in w.names)
        ):
            return True
        if isinstance(w, ast.Import) and any(a.name.endswith("kontrola") for a in w.names):
            return True
    return False


def test_tylko_kontrola_danych_omija_sejf():
    """Any new module that reads raw candles directly has to be added here on purpose."""
    dozwolone = {"dane/magazyn.py", "dane/dostep.py", "dane/kontrola.py"}
    korzen = Path(sejf.__file__).parent
    winni, importy = set(), set()
    assert _importuje_kontrole(ast.parse("from .dane.kontrola import surowe_utc"))
    assert _importuje_kontrole(ast.parse("import tester.dane.kontrola"))
    assert _importuje_kontrole(ast.parse("from .dane import kontrola"))
    for p in korzen.rglob("*.py"):
        nazwa = p.relative_to(korzen).as_posix()
        drzewo = ast.parse(p.read_text(encoding="utf-8"))
        if any(isinstance(w, ast.Attribute) and w.attr == "czytaj_surowe" for w in ast.walk(drzewo)):
            winni.add(nazwa)
        if _importuje_kontrole(drzewo):
            importy.add(nazwa)
    assert winni <= dozwolone
    assert importy <= {"cli.py", "serwer.py"}


def test_historii_sejfu_nie_da_sie_skasowac(tmp_path):
    s = Sejf(tmp_path / "wyniki" / "sejf.jsonl", tmp_path / "dane" / "kontrola.json")
    s.zamroz("A", A)
    s.otworz({"A": A})
    s.historia.plik.unlink()
    with pytest.raises(HistoriaNaruszona):
        s.otwarcia()
    with pytest.raises(HistoriaNaruszona):
        s.zamroz("B", B)


def test_kolejnosc_warunkow_nie_tworzy_nowej_strategii():
    a = {"kontekst": [{"k": 1}, {"k": 2}], "godziny": [["02:00", "04:00"], ["07:00", "10:00"]]}
    b = {"kontekst": [{"k": 2}, {"k": 1}], "godziny": [["07:00", "10:00"], ["02:00", "04:00"]]}
    assert skrot_definicji(a) == skrot_definicji(b)
    a = {"kontekst": [{"k": 1, "z": 9}, {"k": 2, "z": 0}]}
    b = {"kontekst": [{"z": 9, "k": 1}, {"z": 0, "k": 2}]}
    assert skrot_definicji(a) == skrot_definicji(b)
