#!/usr/bin/env python3
"""Blocks API keys, personal data and market data from entering the public repository.

  (no arguments)   files staged for commit (index content)
  --autor          also the identity that would be stored in the commit
  --opis PLIK      a commit message
  --wszystko       every tracked file (CI and sprawdz.sh)
  --historia       every commit reachable from HEAD: content, message, author

Standard library only: the hook has to work before dependencies are installed.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

# Only these types may be published. An allow-list, because archives and data
# formats have too many names to list the forbidden ones.
DOZWOLONE_ROZSZERZENIA = {
    "", ".py", ".md", ".toml", ".lock", ".json", ".yml", ".yaml", ".sh", ".txt", ".js", ".cjs",
    ".mjs", ".css", ".spec", ".cfg", ".ini", ".bat", ".ps1",
}  # fmt: skip
DOZWOLONE_WYJATKI = {".gitignore", ".gitattributes", ".gitkeep"}
# Charts and screenshots can show real prices; HTML and images only as parts of the interface.
PLIKI_INTERFEJSU = "src/tester/web/static/"
ROZSZERZENIA_INTERFEJSU = {".html", ".svg", ".ico", ".woff2"}
# Parts of the installer: a drawn icon and its script. Named one by one, so no other image can slip in.
PLIKI_INSTALATORA = {"wydanie/ikona.ico", "wydanie/instalator.nsi"}
ZAKAZANE_KATALOGI = {"dane", "wyniki", "prywatne"}
LIMIT_BAJTOW = 700_000
BEZ_LIMITU = {"uv.lock"}

_DOWOLNY = r"(?!\*|<|\{|\$|\.\.\.)[A-Za-z0-9._-]"
WZORCE = [
    ("klucz EODHD", re.compile(r"(?<![0-9a-f])[0-9a-f]{12,18}\.\d{8}(?!\d)", re.I)),
    ("api_token z wartością", re.compile(r"api_token[\"'\]]*\s*[=:]\s*[\"']?" + _DOWOLNY + "{6,}", re.I)),
    ("nagłówek Bearer z wartością", re.compile(r"Bearer\s+" + _DOWOLNY + "{16,}")),
    ("przypisany klucz", re.compile(r"EODHD_API_TOKEN[\"'\]]*\s*[=:]\s*[\"']?" + _DOWOLNY + "{10,}")),
    ("token GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}")),
    ("klucz prywatny", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
MAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})\b")
MAIL_DOZWOLONE = {"example.com", "users.noreply.github.com", "anthropic.com", "github.com"}
SWIECA = re.compile(
    r"[\"']?(?:timestamp|datetime|time|t)[\"']?\s*:[^{}]{0,160}?[\"']?(?:open|o)[\"']?\s*:\s*\d"
)
# A date or an epoch, then at least three prices with 3+ decimals, any separators.
_CENA = r"[\s,;|\t\"']+\d{1,3}\.\d{3,6}"
WIERSZ_CEN = re.compile(
    r"(?:\b\d{4}[-./]\d\d[-./]\d\d\b|\b1[0-9]{9}(?:\d{3})?\b)[^\n]{0,20}?(?:" + _CENA + "){3}"
)


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def _tekst(tresc: bytes) -> str:
    # PowerShell saves UTF-16; decoded as UTF-8 it would hide every pattern.
    if tresc[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return tresc.decode("utf-16", errors="replace")
    if b"\0" in tresc[:4000]:
        return tresc.replace(b"\0", b"").decode("utf-8", errors="replace")
    return tresc.decode("utf-8", errors="replace")


def _zamaskuj(tekst: str) -> str:
    for _, wzor in WZORCE:
        tekst = wzor.sub("***", tekst)
    return MAIL.sub("***", tekst)


def sprawdz_tekst(nazwa: str, tekst: str) -> list[str]:
    """Matched values are never printed: the log may be public."""
    bledy = []
    for opis, wzor in WZORCE:
        m = wzor.search(tekst)
        if m:
            bledy.append(f"{nazwa}:{tekst.count(chr(10), 0, m.start()) + 1}: {opis}")
    if any(d.lower() not in MAIL_DOZWOLONE for d in MAIL.findall(tekst)):
        bledy.append(f"{nazwa}: adres e-mail")
    if len(SWIECA.findall(tekst)) >= 3 or len(WIERSZ_CEN.findall(tekst)) >= 5:
        bledy.append(f"{nazwa}: świece lub tabela cen")
    return bledy


def sprawdz_plik(sciezka: str, tresc: bytes) -> list[str]:
    p = PurePosixPath(sciezka)
    nazwa = _zamaskuj(sciezka)
    bledy = [f"{nazwa}: {b.split(': ', 1)[1]} w nazwie pliku" for b in sprawdz_tekst("nazwa", sciezka)]
    roz = p.suffix.lower()
    interfejs = sciezka.startswith(PLIKI_INTERFEJSU) and roz in ROZSZERZENIA_INTERFEJSU
    if p.name.lower().startswith(".env"):
        bledy.append(f"{nazwa}: plik .env")
    elif (
        not interfejs
        and sciezka not in PLIKI_INSTALATORA
        and roz not in DOZWOLONE_ROZSZERZENIA
        and p.name not in DOZWOLONE_WYJATKI
    ):
        bledy.append(f"{nazwa}: typ pliku spoza listy dozwolonych (dane, archiwum, obraz lub raport)")
    if ZAKAZANE_KATALOGI & {c.lower() for c in p.parts[:-1]} and not sciezka.startswith(("src/", "tests/")):
        bledy.append(f"{nazwa}: katalog przeznaczony na dane prywatne")
    if len(tresc) > LIMIT_BAJTOW and p.name not in BEZ_LIMITU:
        bledy.append(f"{nazwa}: plik większy niż {LIMIT_BAJTOW // 1000} KB")
    if roz not in {".ico", ".woff2"}:
        bledy += sprawdz_tekst(nazwa, _tekst(tresc))
    return bledy


def sprawdz_tozsamosc(kto: str, opis: str) -> list[str]:
    m = MAIL.search(kto)
    if m and m.group(1).lower() in MAIL_DOZWOLONE:
        return []
    return [f"{opis}: autor commita ma prywatny adres; ustaw adres noreply z GitHuba"]


def _pliki(*args: str) -> list[str]:
    return [p for p in _git(*args).decode().split("\0") if p]


def sprawdz_historie() -> list[str]:
    bledy = []
    for c in _git("rev-list", "HEAD").decode().split():
        skrot = c[:8]
        kto, zapis, tresc = _git("show", "-s", "--format=%ae%x00%ce%x00%B", c).decode().split("\0", 2)
        # The first commit was made on github.com before this guard existed.
        if not _git("rev-list", "--parents", "-1", c).decode().split()[1:]:
            continue
        bledy += sprawdz_tozsamosc(f"<{kto}>", skrot) + sprawdz_tozsamosc(f"<{zapis}>", skrot)
        bledy += sprawdz_tekst(f"{skrot} (opis)", tresc)
        for p in _pliki("diff-tree", "-r", "-z", "-m", "--no-commit-id", "--name-only", "--diff-filter=d", c):
            bledy += [f"{skrot} {b}" for b in sprawdz_plik(p, _git("show", f"{c}:{p}"))]
    return bledy


def main(argv: list[str]) -> int:
    bledy: list[str] = []
    if "--opis" in argv:
        bledy += sprawdz_tekst("opis commita", _tekst(Path(argv[argv.index("--opis") + 1]).read_bytes()))
    elif "--wszystko" in argv:
        for p in dict.fromkeys(_pliki("ls-files", "-z")):
            bledy += sprawdz_plik(p, _git("show", f":{p}"))
    else:
        # Index content, not the working copy: that is what would be published.
        for p in _pliki("diff", "--cached", "--name-only", "--diff-filter=d", "-z"):
            bledy += sprawdz_plik(p, _git("show", f":{p}"))
    if "--autor" in argv:
        bledy += sprawdz_tozsamosc(_git("var", "GIT_AUTHOR_IDENT").decode(), "autor")
        bledy += sprawdz_tozsamosc(_git("var", "GIT_COMMITTER_IDENT").decode(), "zapisujący")
    if "--historia" in argv:
        bledy += sprawdz_historie()
    if bledy:
        print("ZABLOKOWANE: to nie może trafić do publicznego repozytorium:", file=sys.stderr)
        for b in dict.fromkeys(bledy):
            print("  - " + b, file=sys.stderr)
        return 1
    print("Kontrola publikacji: czysto.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
