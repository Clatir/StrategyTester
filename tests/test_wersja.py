import shutil

import pytest

from tester import wersja


@pytest.fixture
def kopia(tmp_path, monkeypatch):
    """A copy of the sources to edit; returns a function giving the rules fingerprint after an edit."""
    shutil.copytree(wersja.FOLDER, tmp_path / "tester", ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(wersja, "FOLDER", tmp_path / "tester")
    monkeypatch.setattr(wersja, "GOTOWA", tmp_path / "tester" / "_wersja.json")

    def skrot(plik=None, stare="", nowe="", klocki=("trend",)):
        if plik:
            p = tmp_path / "tester" / plik
            s = p.read_text(encoding="utf-8")
            assert stare in s
            p.write_text(s.replace(stare, nowe, 1), encoding="utf-8")
        wersja._opis.cache_clear()
        return wersja.skrot_zasad(klocki)

    yield skrot
    wersja._opis.cache_clear()


def test_skrot_zasad_zmienia_sie_tylko_z_zasadami(kopia):
    a = kopia()
    # Comments, docstrings and code that decides nothing about results.
    assert kopia("klocki/trend.py", '"""', '"""New words. ') == a
    assert kopia("klocki/trend.py", "\nimport numpy as np\n", "\n\nimport numpy as np  # why\n") == a
    assert kopia("raport.py", "wiersze = [", "wiersze = [*[],") == a
    for plik, x in (
        ("czas.py", "MINUTA"),
        ("silnik/stale.py", "NIGDY = "),
        ("dane/kontrola.py", "ZGODNOSC_PIPSY"),
        ("klocki/trend.py", "NURT = "),
    ):
        b = kopia(plik, f"\n{x}", f"\nNOWA = 1\n{x}")
        assert b != a
        a = b


def test_nowy_numer_wersji_nie_uniewaznia_starych_wynikow(kopia):
    def metoda(*zmiana):
        kopia(*zmiana)
        return wersja.wersja_metody(), wersja.wersja_metody_dla(["trend"])

    a = metoda()
    assert metoda("__init__.py", '__version__ = "', '__version__ = "9.') == a
    assert metoda("klocki/__init__.py", "from ", "NOWA = 1\nfrom ") != a


def test_wydanie_bez_zrodel_ma_ten_sam_skrot(kopia):
    a, w = kopia(), wersja.wersja_kodu()
    wersja.zapisz_do_wydania()
    for p in wersja.FOLDER.rglob("*.py"):
        p.unlink()
    assert kopia() == a and wersja.wersja_kodu() == w


def test_plik_z_poprzedniej_budowy_nie_zamraza_wersji(kopia):
    a, w = kopia(), wersja.wersja_kodu()
    wersja.zapisz_do_wydania()
    b = kopia("klocki/narzedzia.py", "BUFOR = 0.1", "BUFOR = 0.9")
    assert b != a and wersja.wersja_kodu() != w
    wersja.zapisz_do_wydania()
    assert w not in wersja.GOTOWA.read_text()


def test_pamiec_kompilacji_zalezy_od_wersji_takze_we_wskazanym_folderze(monkeypatch, tmp_path):
    monkeypatch.delenv("TESTER_NUMBA_BAZA", raising=False)
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path))
    foldery = []
    for skrot in ("stary", "nowy"):  # the second call is what a child process does after an edit
        monkeypatch.setattr(wersja, "skrot_kompilacji", lambda s=skrot: s)
        wersja.ustaw_pamiec_kompilacji()
        foldery.append(wersja.os.environ["NUMBA_CACHE_DIR"])
    assert foldery == [str(tmp_path / "stary"), str(tmp_path / "nowy")]


def test_kalibracja_starzeje_sie_z_metoda_i_swoimi_klockami(kopia):
    """A block that calibration does not use must not force hours of computing again."""

    def skrot():
        return wersja.wersja_metody_dla(["trend", "rsi"])

    kopia()
    a = skrot()
    kopia("klocki/zmiennosc.py", "\nimport numpy", "\nNOWA = 1\nimport numpy")
    assert skrot() == a and wersja.wersja_metody_dla(["zmiennosc"]) != a
    for plik, x in (("ocena.py", "PROG_SEJFU"), ("badanie.py", "STRES"), ("klocki/trend.py", "NURT = ")):
        kopia(plik, f"\n{x}", f"\nNOWA = 1\n{x}")
        assert skrot() != a
        a = skrot()
