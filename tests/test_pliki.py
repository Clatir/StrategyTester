"""Files of the program: whole or not at all, in spite of an antivirus, a full disk and Notepad."""

import ast
import json
import os
from pathlib import Path

import pytest

import tester
from tester import klucz, pliki, protokol
from tester.dane import przeglad
from tester.dane.eodhd import LicznikWywolan
from tester.dane.magazyn import BrakDanych, Magazyn, Zakres
from tester.dane.zrodlo import SwieceSurowe


@pytest.fixture
def antywirus(monkeypatch):
    """Refuses the first `ile` replacements, the way Windows does while something reads the file."""
    prawdziwe, stan = os.replace, {"ile": 2, "razy": 0}

    def zamien(skad, dokad):
        stan["razy"] += 1
        if stan["razy"] <= stan["ile"]:
            raise PermissionError(13, "plik jest używany", str(dokad))
        prawdziwe(skad, dokad)

    monkeypatch.setattr(os, "replace", zamien)
    return stan


def _zapisy(f: Path) -> dict:
    s = SwieceSurowe.puste()
    return {
        "wynik": (lambda: protokol.zapisz(f / "w" / "wynik.json", "{}"), f / "w" / "wynik.json"),
        "bajty": (lambda: pliki.zapisz_bajty(f / "b.pkl", b"\x00\r\n"), f / "b.pkl"),
        "klucz": (lambda: klucz.zapisz("abcdefgh"), f / "dane" / klucz.NAZWA),
        "limit": (lambda: LicznikWywolan(f / "limit.json").dolicz(5), f / "limit.json"),
        "świece": (lambda: Magazyn(f).zapisz("EURUSD", "M1", Zakres(0, 60), s), f / "surowe/eodhd/M1/EURUSD/0_60.parquet"),
        "złe dni": (lambda: Magazyn(f).zapisz_zle_dni(5, {"EURUSD": [1]}), f / "surowe/eodhd/zle_dni.json"),
        "stan": (lambda: przeglad.zapisz_stan(f, {"EURUSD": {}}), f / "stan_danych.json"),
    }  # fmt: skip


@pytest.mark.parametrize("co", ["wynik", "bajty", "klucz", "limit", "świece", "złe dni", "stan"])
def test_kazdy_zapis_czeka_az_plik_bedzie_wolny(tmp_path, monkeypatch, antywirus, co):
    monkeypatch.setenv("TESTER_DANE", str(tmp_path / "dane"))
    zapisz, plik = _zapisy(tmp_path)[co]
    zapisz()
    assert plik.exists() and antywirus["razy"] == 3
    assert not list(tmp_path.rglob("*.tmp")), "kopia robocza nie zostaje na dysku"


def test_po_poddaniu_sie_stary_plik_zostaje_a_blad_mowi_ktory(tmp_path, monkeypatch, antywirus):
    p = tmp_path / "wynik.json"
    p.write_text("stary")
    antywirus["ile"] = 10**9
    monkeypatch.setattr(pliki, "PONAWIAJ_S", 0.1)
    with pytest.raises(pliki.PlikZajety, match=r"wynik\.json"):
        pliki.zapisz_tekst(p, "nowy")
    assert p.read_text() == "stary" and len(list(tmp_path.iterdir())) == 1


def test_bajty_sa_zapisane_co_do_jednego(tmp_path):
    b = bytes(range(256)) + b"\r\n\n"
    pliki.zapisz_bajty(tmp_path / "x", b)
    assert (tmp_path / "x").read_bytes() == b
    pliki.zapisz_tekst(tmp_path / "x", "ąę\n")
    assert (tmp_path / "x").read_bytes() == "ąę\n".encode()


def test_plik_z_notatnika_daje_sie_przeczytac(tmp_path):
    p = tmp_path / "s.json"
    p.write_bytes(b"\xef\xbb\xbf" + json.dumps({"a": "ż"}, ensure_ascii=False).encode())
    assert pliki.czytaj_slownik(p) == {"a": "ż"}


@pytest.mark.parametrize(
    ("bajty", "powod"),
    [
        (b"", "pusty"),
        (b'{"a": [1, 2', "wiersz 1"),
        (b"[]", "budow"),
        ("ż".encode("cp1250"), "UTF-8"),
        (b'{"a": NaN}', "poprawnym zapisem"),
        (b"[" * 100_000, "s.json"),
    ],
)
def test_zly_plik_ma_polski_powod(tmp_path, bajty, powod):
    p = tmp_path / "s.json"
    p.write_bytes(bajty)
    with pytest.raises(pliki.ZlyPlik, match=powod):
        pliki.czytaj_slownik(p)


def test_uszkodzone_pliki_kontroli_danych(tmp_path):
    (tmp_path / "stan_danych.json").write_text("{")
    assert przeglad.stan_par(tmp_path) == {}
    m = Magazyn(tmp_path)
    m.folder.mkdir(parents=True)
    (m.folder / "zle_dni.json").write_text('{"EURUSD": {"do"')
    with pytest.raises(BrakDanych, match="Dane"):
        m.zle_dni("EURUSD", 5)
    m.zapisz_zle_dni(9, {"EURUSD": [1]})
    assert list(m.zle_dni("EURUSD", 9)) == [1]


def test_nikt_nie_zapisuje_plikow_na_wlasna_reke():
    """A new `os.replace` or `write_text` would lose the repetition and the whole-or-nothing rule."""
    # Reports read by people, the build, and files owned by one process at a time.
    wolno = {"pliki.py", "cli.py", "przyklady.py", "wersja.py", "kalibracja.py"}
    winni = set()
    for p in Path(tester.__file__).parent.rglob("*.py"):
        for w in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not (isinstance(w, ast.Call) and isinstance(w.func, ast.Attribute)):
                continue
            podmiana = (w.func.attr == "replace" and len(w.args) == 1) or ast.unparse(w.func) == "os.replace"
            if podmiana or w.func.attr in ("write_text", "write_bytes"):
                winni.add(p.name)
    assert winni - wolno <= {"badanie.py"}
