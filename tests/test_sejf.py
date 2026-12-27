import ast
from pathlib import Path

import numpy as np
import pytest

from tester import sejf
from tester.dane import dostep
from tester.dane.magazyn import Magazyn, Zakres
from tester.dane.zrodlo import SwieceSurowe
from tester.sejf import SEJF_OD, Przepustka, Sejf, SejfZamkniety, skrot_definicji

A, B = {"nazwa": "A", "x": 1}, {"nazwa": "B", "x": 2}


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
    with pytest.raises(SejfZamkniety):  # a home-made pass does not work
        dostep.wczytaj(magazyn, "EURUSD", 0, SEJF_OD + 60, Przepustka(frozenset({"x"}), object()), "x")
    s = Sejf(tmp_path / "sejf.jsonl")
    s.zamroz("A", A)
    p = s.otworz({"A": A})
    assert len(dostep.wczytaj(magazyn, "EURUSD", SEJF_OD, SEJF_OD + 86400, p, skrot_definicji(A)))
    with pytest.raises(SejfZamkniety):  # the pass belongs to A only
        dostep.wczytaj(magazyn, "EURUSD", SEJF_OD, SEJF_OD + 86400, p, skrot_definicji(B))


def test_sejf_otwiera_sie_raz_i_tylko_dla_zamrozonej_wersji(tmp_path):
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
    s.zamroz("kopia", A)
    with pytest.raises(SejfZamkniety):  # the same rules under a new name
        s.otworz({"kopia": A})
    assert len(s.otwarcia()) == 1


def test_tylko_kontrola_danych_omija_sejf():
    """Any new module that reads raw candles directly has to be added here on purpose."""
    dozwolone = {"dane/magazyn.py", "dane/dostep.py", "dane/kontrola.py"}
    korzen = Path(sejf.__file__).parent
    winni, importy = set(), set()
    for p in korzen.rglob("*.py"):
        nazwa = p.relative_to(korzen).as_posix()
        for w in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(w, ast.Attribute) and w.attr == "czytaj_surowe":
                winni.add(nazwa)
            if isinstance(w, ast.ImportFrom) and any(a.name in ("kontrola",) for a in w.names):
                importy.add(nazwa)
    assert winni <= dozwolone
    assert importy <= {"cli.py", "serwer.py"}
