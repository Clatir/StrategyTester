"""What can be checked without Windows: the script of the installer, its sums and the order of a release."""

import hashlib
import re
import runpy
import shutil
from pathlib import Path

import pytest

from tester import __version__

REPO = Path(__file__).parent.parent
NSI = (REPO / "wydanie/instalator.nsi").read_text(encoding="utf-8")
WYDANIE = (REPO / ".github/workflows/wydanie.yml").read_text(encoding="utf-8")
instalator = runpy.run_path(str(REPO / "wydanie/instalator.py"))


def _kod(tekst: str) -> str:
    """Script without comments."""
    return "\n".join(w for w in tekst.splitlines() if not w.lstrip().startswith(";"))


def _sekcja() -> str:
    return _kod(NSI).split("\nSection\n")[1].split("SectionEnd")[0]


def test_stara_wersja_dziala_az_nowa_jest_cala():
    """Someone can switch the computer off during an installation that nobody sees."""
    s = _sekcja()
    rozpakowanie, podmiana = s.index("File /r"), s.index('StrCpy $5 "_stara\\_internal"')
    assert s.rindex("SetOutPath", 0, rozpakowanie) == s.index('SetOutPath "$INSTDIR\\_nowa"')
    assert rozpakowanie < s.index("Nie udało się rozpakować") < s.rindex("Call zamknijProgram") < podmiana
    przed = s[:podmiana]
    assert "Rename" not in przed and "Delete" not in przed
    assert set(re.findall(r'RMDir /r "([^"]+)"', przed)) == {"$INSTDIR\\_nowa", "$INSTDIR\\_stara"}


def test_kazda_zmiana_nazwy_ma_droge_powrotu():
    s = _sekcja()
    podmiana, powrot = s.split("cofnij:")[0], s.split("cofnij:")[1].split("podmienione:")[0]
    assert (
        podmiana.count("Call przenies")
        == 4
        == podmiana.count("IfErrors cofnij") + podmiana.count("IfErrors 0 podmienione")
    )
    for co in ("_internal", "TesterStrategii.exe"):
        assert f'StrCpy $4 "_stara\\{co}"' in powrot
    assert "Abort" in powrot and powrot.index("Call przenies") < powrot.index("Abort")


def test_brak_nowego_pliku_nie_uchodzi_za_przeniesiony():
    """An antivirus program can take a file away between unpacking and the swap."""
    s, funkcja = _sekcja(), _kod(NSI).split("Function przenies")[1].split("FunctionEnd")[0]
    assert "IfFileExists" not in funkcja, "brak pliku to błąd"
    podmiana = s.index('StrCpy $5 "_stara\\_internal"')
    # The first start is when such a program looks at the files, so they are counted after it.
    assert s.index("--version") < s.index("${ILE_PLIKOW}") < podmiana


def test_dwa_instalatory_nie_dziela_folderu():
    kod = _kod(NSI)
    for f in ("Function .onInit", "Function un.onInit"):
        assert "!insertmacro JEDEN_NARAZ" in kod.split(f + "\n")[1].split("FunctionEnd")[0]


def test_po_aktualizacji_z_programu_program_wraca():
    """Also after a failure, because the one who asked for the update has already closed."""
    kod = _kod(NSI)
    for f in ("Function .onInstSuccess", "Function .onInstFailed"):
        assert kod.split(f)[1].split("FunctionEnd")[0].strip().endswith("!insertmacro WROC")
    wroc = kod.split("!macro WROC")[1].split("!macroend")[0]
    # An installer started by hand has its own „run now” on the last page.
    assert wroc.index("IfSilent 0 bez_powrotu") < wroc.index("/URUCHOM") < wroc.index("Exec ")


def test_skoki_ida_do_nazwanych_miejsc():
    """`+4` goes somewhere else after every added line."""
    assert not re.search(r"^\s*(?:Goto|IfErrors|IfFileExists|StrCmp|IntCmp)\b.*\s[+-]\d", _kod(NSI), re.M)


def test_instalator_nie_dotyka_danych():
    kasowane = re.findall(r'^\s*(?:Delete|RMDir)(?: /r)? "([^"]+)"', _kod(NSI), re.M)
    assert kasowane
    assert all(k.startswith(("$INSTDIR", "$SMPROGRAMS\\", "$DESKTOP\\")) for k in kasowane)
    # Everything goes only inside the program's own folders.
    assert set(re.findall(r'RMDir /r "([^"]+)"', _kod(NSI))) == {
        f"$INSTDIR\\{x}" for x in ("_internal", "_nowa", "_stara")
    }


@pytest.mark.skipif(not shutil.which("makensis"), reason="bez NSIS")
def test_instalator_sie_buduje_a_sumy_sa_jego(tmp_path):
    program = tmp_path / "pró ba" / "TesterStrategii"
    (program / "_internal").mkdir(parents=True)
    (program / "TesterStrategii.exe").write_bytes(b"MZ")
    (program / "_internal" / "ą.txt").write_text("x", encoding="utf-8")
    wynik = instalator["zbuduj"](program, tmp_path / "do", shutil.which("makensis"))
    assert wynik.name == "TesterStrategii-Instalator.exe"
    suma = hashlib.sha256(wynik.read_bytes()).hexdigest()
    assert instalator["sumy"](wynik.parent) == f"{suma}  {wynik.name}\n"
    assert __version__.encode("utf-16-le") in wynik.read_bytes()


def test_bez_programu_nie_ma_instalatora(tmp_path):
    with pytest.raises(SystemExit, match="Najpierw"):
        instalator["zbuduj"](tmp_path, tmp_path, "makensis")


def test_wydanie_tylko_po_zielonych_testach_i_z_najmniejszymi_prawami():
    uzyte = re.findall(r"uses: (\S+)", WYDANIE)
    assert uzyte
    assert all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) for u in uzyte)
    przed, wydanie = WYDANIE.split("\n  wydanie:\n")
    assert "contents: write" not in przed
    assert "contents: write" in wydanie
    assert "needs: [kontrola, program]" in wydanie


def test_paczka_nie_liczy_na_biblioteki_z_komputera_uzytkownika():
    """The program built in Wine had no msvcp140.dll. It worked there and would not start on a clean Windows."""
    assert '"msvcp140-*.dll"' in (REPO / "wydanie/tester.spec").read_text(encoding="utf-8")
    buduj = (REPO / "wydanie/zbuduj.py").read_text(encoding="utf-8")
    assert "msvcp140" not in buduj and "raise SystemExit" in buduj.split("brakujace(REPO")[1]


def test_paczka_ma_nowosci_i_ta_sama_nazwe_w_kazdym_miejscu():
    spec = (REPO / "wydanie/tester.spec").read_text(encoding="utf-8")
    assert "CHANGELOG.md" in spec
    assert "exclude_binaries=True" in spec
    assert 'COLLECT(exe, a.binaries, a.datas, name="TesterStrategii"' in spec
    assert "dist\\TesterStrategii\\TesterStrategii.exe" in WYDANIE
    assert "$INSTDIR\\TesterStrategii.exe" in NSI
