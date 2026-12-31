"""Strategy files: the list, saving with a way back, the bin, and the strategies shipped with the program.

strategie/<id>.json                 what the user sees
strategie/poprzednie/<id>.json      the version before the last change
strategie/usuniete/<id>.json        deleted, can be taken back
strategie/wbudowane.lista           which shipped strategies were already given to this user
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import czas, pliki, sciezki
from ..badanie import Badana, rozwin
from ..historia import skrot
from ..klocki import REJESTR
from ..sejf import skrot_definicji
from ..silnik import Tasma
from ..strategia import FORMAT, ZlaStrategia, klocki, opisz, wczytaj
from ..swiece import DaneM1

NOWSZA = "Ten plik zrobiła nowsza wersja programu. Zaktualizuj program, żeby go otworzyć."
_LISTA = "wbudowane.lista"


class ZmienionaObok(ZlaStrategia):
    """The file has changed since the page read it, so saving would take away what someone else has done."""


class ZlePole(ZlaStrategia):
    """`pole`: path of the wrong setting in the definition."""

    def __init__(self, tekst: str, pole: str | None) -> None:
        super().__init__(tekst)
        self.pole = pole


# --- a definition


def pelna(d: object, warianty: list | None = None) -> tuple[dict, Badana]:
    """Every setting written out, plus the variants in the short form the editor uses.

    `warianty`: used instead of the ones written in the strategy.
    """
    if not isinstance(d, dict):
        raise ZlaStrategia("To nie jest plik strategii z tego programu.")
    if isinstance(f := d.get("format", FORMAT), int) and f > FORMAT:
        raise ZlaStrategia(NOWSZA)
    try:
        s = wczytaj(d)
    except ZlaStrategia as e:
        raise ZlePole(str(e), _pole(d, str(e))) from e
    except (KeyError, TypeError, IndexError, AttributeError) as e:
        raise ZlaStrategia("Strategia ma zły zapis i nie da się jej odczytać.") from e
    zmiany = d.get("warianty") or [] if warianty is None else warianty
    _sprawdz_warianty(d, zmiany)
    try:
        b = rozwin(d, zmiany)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        # The shape is checked above, so what is left of the ValueErrors was written for the user.
        tekst = (
            str(e)
            if isinstance(e, ValueError)
            else "Wariant zmienia ustawienie, którego ta strategia nie ma."
        )
        raise ZlePole(tekst, f"definicja.warianty.{_pierwszy_zly(d, zmiany)}") from e
    return {**s.slownik(), "warianty": d.get("warianty") or []}, b


def _pierwszy_zly(d: dict, zmiany: list[dict]) -> int:
    for i in range(len(zmiany) - 1):
        try:
            rozwin(d, zmiany[: i + 1])
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            return i
    return len(zmiany) - 1


def _sprawdz_warianty(d: dict, zmiany: object) -> None:
    dobre = isinstance(zmiany, list) and all(isinstance(z, dict) and z for z in zmiany)
    for z in zmiany if dobre else []:  # type: ignore[attr-defined]
        for sciezka in z:
            dobre &= bool(re.fullmatch(_SCIEZKA, str(sciezka)))
            m = re.match(r"(kontekst|potwierdzenie)\.(\d+)\.", str(sciezka))
            dobre &= not m or int(m[2]) < len(d.get(m[1]) or [])
    if not dobre:
        raise ZlePole("Warianty mają zły zapis. Ułóż je jeszcze raz w edytorze.", "definicja.warianty")


def z_wyniku(s: dict) -> dict:
    """The rules of a result as a strategy file, with its variants in the short form that the editor uses."""
    baza, *inne = [w["definicja"] for w in s["warianty"]]
    return {**baza, "warianty": [_zmiany(baza, w) for w in inne]}


def _zmiany(baza: dict, w: dict) -> dict:
    z = {}
    for rola, nr in klocki(baza):  # a variant never changes the set of blocks
        droga, a, b = (rola, baza[rola], w[rola]) if rola == "sygnal" else (f"{rola}.{nr}", baza[rola][nr], w[rola][nr])  # fmt: skip
        pelne = REJESTR[a["klocek"]].ustawienia(a["ustawienia"])
        for p, v in REJESTR[b["klocek"]].ustawienia(b["ustawienia"]).items():
            if v != pelne[p]:
                z[f"{droga}.ustawienia.{p}"] = v
        if a["interwal"] != b["interwal"]:
            z[f"{droga}.interwal"] = b["interwal"]
    z |= {f"waznosc.{k}": v for k, v in w["waznosc"].items() if v != baza["waznosc"][k]}
    z |= {k: w[k] for k in ("godziny", "sl", "tp") if w[k] != baza[k]}
    # These are not written down when they are not used, so taking them away needs a value of its own.
    puste: dict = {"dni": [], "trzymanie": None, "zarzadzanie": None}
    return z | {k: w.get(k, brak) for k, brak in puste.items() if w.get(k) != baza.get(k)}


@lru_cache(512)
def _kiedys_wejdzie(okna: tuple[tuple[int, int], ...], dni: tuple[int, ...]) -> bool:
    """Asks the engine about a whole week of an open market, so the two never differ."""
    od = czas.z_ny("2024-01-07 17:00")
    t = np.arange(od, od + 5 * czas.DOBA, 60)
    x = np.ones(len(t))
    tydzien = DaneM1("EURUSD", t, x, x, x, x, int(t[-1]) + 60, False, np.zeros(len(t), bool))
    return bool(Tasma.z(tydzien).dozwolone(list(okna), dni).any())


def bez_wejsc(d: dict) -> str:
    """Why hours and days of these rules let nothing in, whatever the prices are. Empty when they do."""
    s = wczytaj(d)
    if _kiedys_wejdzie(tuple(s.okna), s.numery_dni):
        return ""
    return (
        "W tych godzinach i dniach nie będzie ani jednej transakcji. Program nigdy nie wchodzi między 16:45 a 18:00 w Nowym Jorku, "
        "bo spread jest wtedy najszerszy, ani w piątek od 16:00. Zmień godziny albo dni wejścia, zanim test zużyje próby."
    )


def wynik_bez_wejsc(s: dict) -> str:
    """For a result without trades: the reason, when it is in the hours of every version."""
    try:
        powody = [] if s["n"] else [bez_wejsc(w["definicja"]) for w in s["warianty"]]
    except ZlaStrategia:
        return ""  # a result of an older version, with rules that this one does not read
    return powody[0] if all(powody) and powody else ""


def uwagi(b: Badana) -> list[str]:
    """Warnings that stop nothing."""
    w = [(i, bez_wejsc(d)) for i, d in enumerate(b.warianty)]
    if w[0][1]:
        return [w[0][1]]  # the variants mostly have the same hours, and one warning is enough
    return [f"Wariant {i}: {tekst}" for i, tekst in w if tekst]


_SCIEZKA = r"(sygnal|(kontekst|potwierdzenie)\.\d{1,3})\.(ustawienia\.\w+|interwal|klocek)|waznosc\.(swiece|interwal)|godziny|dni|trzymanie|zarzadzanie|sl|tp|kontekst|sygnal|potwierdzenie"
_GODZINA = r"([01]\d|2[0-3]):[0-5]\d"
_POCZATKI = (
    ("Podaj nazwę", "nazwa"), ("Kontekst", "kontekst"), ("Sygnał", "sygnal"), ("Potwierdzenie", "potwierdzenie"),
    ("To potwierdzenie", "potwierdzenie"), ("SL", "sl"), ("TP", "tp"), ("Podaj ważność", "waznosc"), ("Ważność", "waznosc"),
    ("Zarządzanie pozycją", "zarzadzanie"), ("Trzymanie", "trzymanie"), ("Godzin", "godziny"), ("Dni wejścia", "dni"), ("Warunki muszą", "kontekst"),
)  # fmt: skip


def _pole(d: dict, tekst: str) -> str | None:
    """Where in the editor the mistake is: the exact setting when one is wrong, otherwise the section."""
    listy = {r: x if isinstance(x := d.get(r) or [], list) else [] for r in ("kontekst", "potwierdzenie")}
    warunki = [(f"{r}.{i}", x) for r, lista in listy.items() for i, x in enumerate(lista)]
    for gdzie, w in [("sygnal", d.get("sygnal")), *warunki]:
        k = REJESTR.get(str(w.get("klocek"))) if isinstance(w, dict) else None
        podane = w.get("ustawienia") if isinstance(w, dict) else None
        if not k or not isinstance(podane, dict):
            continue
        for p in k.parametry:
            if p.klucz in podane and f"„{p.nazwa}”" in tekst:
                try:
                    k.ustawienia({p.klucz: podane[p.klucz]})
                except (ValueError, TypeError):
                    return f"definicja.{gdzie}.ustawienia.{p.klucz}"
        try:
            k.ustawienia(podane)
        except (ValueError, TypeError):
            return f"definicja.{gdzie}"
    if tekst.startswith("Godzin") and isinstance(d.get("godziny"), list):
        for i, g in enumerate(d["godziny"]):
            if isinstance(g, list | tuple) and len(g) == 2:
                zle = [j for j in (0, 1) if not re.fullmatch(_GODZINA, str(g[j]))]
                if zle or g[0] == g[1]:
                    return f"definicja.godziny.{i}.{zle[0] if zle else 1}"
    return next((f"definicja.{pole}" for poczatek, pole in _POCZATKI if tekst.startswith(poczatek)), None)


# --- files


def id_z_nazwy(nazwa: str) -> str:
    t = unicodedata.normalize("NFKD", nazwa.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9.]+", "-", t).strip("-.")[:60] or "strategia"


def _pliki(folder: Path) -> dict[str, Path]:
    # 10.1 comes after 9.8, not before 5.1.
    kolejno = sorted(
        folder.glob("*.json"),
        key=lambda p: [
            (not x.isdigit(), int(x) if x.isdigit() else x) for x in re.split(r"(\d+)", p.stem) if x
        ],
    )
    return {p.stem: p for p in kolejno}


def _gdzie(id_: object, folder: Path) -> Path:
    # A file put into the folder by hand may have any name; it is taken from the list, never from the path.
    if isinstance(id_, str) and (p := _pliki(folder).get(id_)):
        return p
    if not isinstance(id_, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,80}", id_):
        raise ZlaStrategia("Nie ma takiej strategii.")
    return folder / f"{id_}.json"


def _istniejacy(id_: object, folder: Path) -> Path:
    p = _gdzie(id_, folder)
    if not p.exists():
        raise ZlaStrategia("Nie ma takiej strategii.")
    return p


@lru_cache(1024)
def _wczytaj(plik: Path, _slad: tuple) -> tuple[dict, Badana]:
    return pelna(pliki.czytaj_slownik(plik))


def _odczytaj(plik: Path) -> tuple[dict, Badana]:
    s = plik.stat()
    return _wczytaj(plik, (s.st_mtime_ns, s.st_size))


def folder() -> Path:
    """The user's folder, with the shipped strategies this user has not been given yet."""
    f = sciezki.strategie()
    f.mkdir(parents=True, exist_ok=True)
    _doloz_nowe(f)
    return f


def _wbudowane() -> dict[str, Path]:
    # The same folder holds the lists of what each study covers.
    pliki_ = [
        p for p in sorted(sciezki.wbudowane().glob("*.json")) if not re.match(r"badanie|runda-\d", p.name)
    ]
    return {id_z_nazwy(p.stem): p for p in pliki_}


def _doloz_nowe(f: Path) -> None:
    """Adds what is new in this version. What the user deleted stays deleted, what they changed stays changed."""
    lista = f / _LISTA
    try:
        dane = pliki.czytaj_slownik(lista) if lista.exists() else {}
    except pliki.ZlyPlik:
        dane = {
            k: "" for k in _wbudowane()
        }  # damaged: better to miss a new one than bring back a deleted one
    nowe = dict(dane)
    for id_, zrodlo in _wbudowane().items():
        cel, wydana = f / f"{id_}.json", _slad_wydanej(zrodlo)
        if nowe.get(id_) == wydana:
            continue
        if id_ not in nowe:
            if not cel.exists():
                pliki.zapisz_bajty(cel, zrodlo.read_bytes())
        elif cel.exists() and nowe[id_] and _slad_tresci(cel) == nowe[id_]:
            # Never touched by the user, so it follows the program. The old text stays one click away.
            pliki.zapisz_bajty(f / "poprzednie" / cel.name, pliki.czytaj_bajty(cel))
            pliki.zapisz_bajty(cel, zrodlo.read_bytes())
        nowe[id_] = wydana
    if nowe != dane or not lista.exists():
        pliki.zapisz_json(lista, nowe)


@lru_cache(256)
def _slad_wydanej(zrodlo: Path) -> str:
    return _slad_tresci(zrodlo)


def _slad_tresci(plik: Path) -> str:
    try:
        return skrot(pliki.czytaj_slownik(plik))
    except pliki.ZlyPlik:
        return "nieczytelny"


def _opis(plik: Path, ostatnie: dict[str, dict]) -> dict:
    d, b = _odczytaj(plik)
    oryginal = _wbudowane().get(plik.stem)
    return {
        "id": plik.stem, "definicja": d, "opis": opisz(wczytaj(d)), "warianty": list(b.opisy),
        "ostatni": ostatnie.get(skrot_definicji(b.warianty[0])), "wbudowana": oryginal is not None,
        "zmieniona": oryginal is not None and _odczytaj(oryginal)[0] != d,
        "ma_poprzednia": (plik.parent / "poprzednie" / plik.name).exists(), "slad": skrot(d),
    }  # fmt: skip


def lista(ostatnie: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Strategies and the files that could not be read. `ostatnie`: last verdict by fingerprint."""
    dobre, zle = [], []
    for id_, p in _pliki(folder()).items():
        try:
            dobre.append(_opis(p, ostatnie))
        except (ZlaStrategia, pliki.ZlyPlik) as e:
            zle.append({"id": id_, "plik": p.name, "powod": str(e)})
        except OSError:
            zle.append({"id": id_, "plik": p.name, "powod": "System nie pozwolił otworzyć tego pliku."})
    return dobre, zle


def jedna(id_: str, ostatnie: dict[str, dict]) -> dict:
    return _opis(_istniejacy(id_, folder()), ostatnie)


def tekst(id_: str) -> tuple[str, str]:
    p = _istniejacy(id_, folder())
    return pliki.czytaj_tekst(p), p.name


def _nazwy(f: Path, poza: str | None) -> set[str]:
    w = set()
    for id_, p in _pliki(f).items():
        if id_ != poza:
            try:
                w.add(str(pliki.czytaj_slownik(p).get("nazwa")))
            except (pliki.ZlyPlik, OSError):
                continue
    return w


def _wolne(id_: str, f: Path) -> str:
    zajete, w, i = set(_pliki(f)), id_, 2
    while w in zajete:
        w, i = f"{id_}-{i}", i + 1
    return w


def zapisz(d: object, id_: str | None = None, slad: str | None = None) -> str:
    """`slad`: the version that the page started from; when another one is in the file, nothing is written."""
    calosc, _ = pelna(d)
    f = folder()
    if id_ and slad and (stara := _na_dysku(_gdzie(id_, f))) and slad != skrot(stara) and stara != calosc:
        raise ZmienionaObok(
            "Ta strategia zmieniła się w innej karcie albo na dysku, odkąd ją tu otwarto. Wybierz, która wersja ma zostać."
        )
    if calosc["nazwa"] in _nazwy(f, id_):
        raise ZlePole(f"Strategia „{calosc['nazwa']}” już istnieje. Zmień nazwę.", "definicja.nazwa")
    plik = _gdzie(id_, f) if id_ else f / f"{_wolne(id_z_nazwy(calosc['nazwa']), f)}.json"
    _podmien(plik, calosc)
    return plik.stem


def _na_dysku(plik: Path) -> dict | None:
    try:
        return _odczytaj(plik)[0]
    except (ZlaStrategia, pliki.ZlyPlik, OSError):
        return None  # deleted or damaged: what the user has on the page is all there is


def _podmien(plik: Path, d: dict) -> None:
    """The version that disappears stays in `poprzednie`, unless nothing changes."""
    if plik.exists():
        try:
            if _odczytaj(plik)[0] == d:
                return
        except (ZlaStrategia, pliki.ZlyPlik):
            pass  # a damaged file is kept too: some of it may be worth reading
        pliki.zapisz_bajty(plik.parent / "poprzednie" / plik.name, pliki.czytaj_bajty(plik))
    pliki.zapisz_tekst(plik, json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def usun(id_: str) -> None:
    f = folder()
    p = _istniejacy(id_, f)
    kosz, poprzednia = f / "usuniete", f / "poprzednie" / p.name
    kosz.mkdir(exist_ok=True)
    if (stary := kosz / p.name).exists():  # deleted once before under the same name: both stay
        pliki.podmien(stary, kosz / f"{p.stem}~{stary.stat().st_mtime_ns}.json")
    pliki.podmien(p, kosz / p.name)
    if poprzednia.exists():
        pliki.podmien(poprzednia, kosz / f"{p.stem}.poprzednia")


def cofnij_usuniecie(id_: str) -> str:
    f = folder()
    p = _pliki(f / "usuniete").get(id_)
    if p is None:
        raise ZlaStrategia("Tej strategii nie ma wśród usuniętych.")
    try:
        nazwa = pliki.czytaj_slownik(p).get("nazwa")
    except pliki.ZlyPlik:
        nazwa = None
    if nazwa is not None and str(nazwa) in _nazwy(f, None):
        raise ZlaStrategia(f"Masz już strategię „{nazwa}”. Zmień jej nazwę, a potem cofnij usunięcie.")
    nowy, poprzednia = f / f"{_wolne(id_, f)}.json", p.with_name(f"{p.stem}.poprzednia")
    pliki.podmien(p, nowy)
    if poprzednia.exists():
        (f / "poprzednie").mkdir(exist_ok=True)
        pliki.podmien(poprzednia, f / "poprzednie" / nowy.name)
    return nowy.stem


def oryginal(id_: str) -> str:
    p = _gdzie(id_, folder())
    zrodlo = _wbudowane().get(p.stem)
    if zrodlo is None:
        raise ZlaStrategia("Tej strategii nie było w programie, więc nie ma oryginału.")
    _podmien(p, _odczytaj(zrodlo)[0])
    return p.stem


def poprzednia(id_: str) -> str:
    """Swaps the two versions, so doing it twice changes nothing."""
    p = _istniejacy(id_, folder())
    stara = p.parent / "poprzednie" / p.name
    if not stara.exists():
        raise ZlaStrategia("Ta strategia nie ma wcześniejszej wersji.")
    d, _ = _odczytaj(stara)
    if d["nazwa"] in _nazwy(p.parent, p.stem):
        raise ZlaStrategia(
            f"Wcześniejsza wersja nazywa się „{d['nazwa']}”, a taką nazwę ma już inna strategia."
        )
    _podmien(p, d)
    return p.stem


def przywroc_gotowe() -> list[str]:
    """Brings back shipped strategies that are missing. The ones that are here stay as they are."""
    f = folder()
    w = []
    for id_, zrodlo in _wbudowane().items():
        d = _odczytaj(zrodlo)[0]
        if not (f / f"{id_}.json").exists() and d["nazwa"] not in _nazwy(f, None):
            pliki.zapisz_bajty(f / f"{id_}.json", zrodlo.read_bytes())
            w.append(id_)
    return w
