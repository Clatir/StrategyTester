"""The commit guard is tested on a real temporary git repository."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

KORZEN = Path(__file__).resolve().parent.parent
KLUCZ = "abcdef12345678" + "." + "87654321"
CENY = "1.1000,1.1001,1.0999,1.1000"


@pytest.fixture
def repo(tmp_path):
    # Inherited GIT_* variables would redirect these commands to the real repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*a, ok=True):
        r = subprocess.run(["git", *a], cwd=tmp_path, capture_output=True, text=True, check=False, env=env)
        assert not ok or r.returncode == 0, r.stderr
        return r

    git("init", "-q")
    git("config", "user.name", "test")
    git("config", "user.email", "test@example.com")
    git("config", "core.hooksPath", ".githooks")
    git("config", "commit.gpgsign", "false")
    shutil.copytree(KORZEN / ".githooks", tmp_path / ".githooks")
    (tmp_path / "scripts").mkdir()
    shutil.copy(KORZEN / "scripts/kontrola_publikacji.py", tmp_path / "scripts")
    git("add", ".")
    git("commit", "-qm", "start")
    return tmp_path, git


ZLE = [
    ("ustawienia.py", f"KLUCZ = '{KLUCZ}'"),
    ("adres.txt", "https://eodhd.com/api?api_" + "token=abc123def456"),
    ("ust.json", '{"api_' + 'token": "abc123def456"}'),
    ("env.py", 'os.environ["EODHD_API_' + 'TOKEN"] = "abcdefghijkl1234"'),
    ("naglowek.md", "Authorization: Bea" + "rer abcdefghij0123456789"),
    (f"EURGBP?api_tok{'en'}={KLUCZ}", "[]"),
    ("ceny.csv", "a,b"),
    ("eurusd.parquet", "x"),
    ("eurusd.tgz", "x"),
    ("wykres.svg", "<svg/>"),
    ("raport.html", "x"),
    ("wydanie/wykres.ico", "x"),
    ("ikona.ico", "x"),
    ("dane/plik.txt", "x"),
    (".env", "A=1"),
    ("zrzut.png", "x"),
    ("m1.json", '[{"timestamp":1797292800,"gmtoffset":0,"open":0.83,"high":1},' * 3),
    ("slownik.txt", "{'timestamp': 1797292800, 'open': 1.1}\n" * 3),
    ("tabela.txt", "2020-01-01 00:00, 1.1000, 1.1001, 1.0999\n" * 5),
    ("mt4.txt", f"2020.01.01,00:00,{CENY}\n" * 5),
    ("tabela.md", "| 2020-01-01 | 00:00 | 1.1000 | 1.1001 | 1.0999 |\n" * 5),
    ("lista.json", f"[1797292800,{CENY}],\n" * 5),
    ("osoba.md", "kontakt: ktos" + "@" + "student.poczta.edu.pl"),
]


@pytest.mark.parametrize("nazwa,tresc", ZLE, ids=[f"{i}" for i in range(len(ZLE))])
def test_commit_jest_blokowany(repo, nazwa, tresc):
    katalog, git = repo
    (katalog / nazwa).parent.mkdir(exist_ok=True)
    (katalog / nazwa).write_text(tresc)
    git("add", "-f", nazwa)
    r = git("commit", "-m", "proba", ok=False)
    assert r.returncode != 0 and "ZABLOKOWANE" in r.stderr
    assert KLUCZ not in r.stderr


def test_pliki_instalatora_przechodza(repo):
    katalog, git = repo
    (katalog / "wydanie").mkdir()
    for n in ("ikona.ico", "instalator.nsi"):
        (katalog / "wydanie" / n).write_text("x")
    git("add", ".")
    git("commit", "-qm", "instalator")


def test_klucz_w_utf16_i_po_zamianie_dowiazania_na_plik(repo):
    katalog, git = repo
    (katalog / "notatka.txt").write_text(f"KLUCZ={KLUCZ}", encoding="utf-16")
    git("add", ".")
    assert git("commit", "-m", "proba", ok=False).returncode != 0
    git("rm", "-q", "--cached", "notatka.txt")
    (katalog / "notatka.txt").unlink()
    (katalog / "link").symlink_to("scripts")
    git("add", ".")
    git("commit", "-m", "dowiazanie")
    (katalog / "link").unlink()
    (katalog / "link").write_text(KLUCZ)
    git("add", ".")
    assert git("commit", "-m", "proba", ok=False).returncode != 0


def test_prywatny_adres_autora_blokuje_commit(repo):
    katalog, git = repo
    (katalog / "a.md").write_text("x")
    git("add", ".")
    git("config", "user.email", "ktos" + "@" + "poczta.pl")
    r = git("commit", "-m", "proba", ok=False)
    assert r.returncode != 0 and "autor" in r.stderr and "poczta" not in r.stderr


def test_historia_wykrywa_klucz_usuniety_w_pozniejszym_commicie(repo):
    katalog, git = repo
    (katalog / "a.md").write_text(KLUCZ)
    git("add", ".")
    git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "wyciek")
    git("rm", "-q", "a.md")
    git("commit", "-qm", "usuniecie")

    def kontrola(*a):
        return subprocess.run(
            ["python3", "scripts/kontrola_publikacji.py", *a], cwd=katalog, capture_output=True, check=False
        ).returncode

    assert kontrola("--wszystko") == 0
    assert kontrola("--wszystko", "--historia") == 1


@pytest.mark.dymny
def test_zwykly_plik_przechodzi_a_opis_commita_tez_jest_sprawdzany(repo):
    katalog, git = repo
    (katalog / "notatka.md").write_text("api_token w adresie jest zakazany, nagłówek: Bearer <klucz>")
    git("add", ".")
    assert git("commit", "-m", f"klucz {KLUCZ}", ok=False).returncode != 0
    git("commit", "-m", "zwykly opis")
