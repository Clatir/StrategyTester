"""Results kept by the program, one folder per test. Nothing here can be deleted from the screen.

Every p goes to a history of its own before the result is written. A result that is later damaged or
deleted still counts in Holm's correction, so losing a file never makes a good verdict easier.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import re
import secrets
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .. import ocena, pliki, sciezki, strategia, zegar
from ..bledy import BladUzytkownika
from ..historia import Historia, HistoriaNaruszona, skrot
from ..sejf import skrot_definicji
from ..silnik.koszty import SPREADY
from ..silnik.realizacja import POWODY

log = logging.getLogger(__name__)
BADANIE = "badanie"  # result of `tester badanie`, or of its file opened in the program
PROBNE = "syntetyczne"
FORMAT = 1  # of the files; a file with a higher number comes from a newer program
UKLAD = 2  # of the header alone; another number means: build it again from the result
NOWSZY = "Ten plik zrobiła nowsza wersja programu. Zaktualizuj program, żeby go otworzyć."


class NieMaWyniku(BladUzytkownika):
    pass


class ZlyWynik(BladUzytkownika):
    pass


def _folder() -> Path:
    return sciezki.wyniki() / "program"


def _plik(id_: str) -> Path:
    if id_ == BADANIE:
        return sciezki.wyniki() / BADANIE / "wynik.json"
    if not re.fullmatch(r"[0-9a-f-]{8,40}", id_):
        raise NieMaWyniku("Nie ma takiego wyniku.")
    return _folder() / id_ / "wynik.json"


def _format(x: dict) -> None:
    if not isinstance(x.get("format", FORMAT), int) or x.get("format", FORMAT) > FORMAT:
        raise ZlyWynik(NOWSZY)


def zlecenie(badane: list, w: dict) -> str:
    """Fingerprint of everything that was ordered: the same one means that the result would be the same.

    `metoda` and not the version of the program: a new screen changes no result.
    """
    return skrot(
        [sorted([skrot_definicji(x) for x in b] for b in badane)]
        + [w[k] for k in ("zakres", "okna", "koszty", "ile_losowych", "ziarno", "dane", "metoda")]
    )


def _naglowek(id_: str, w: dict, bajty: int) -> dict:
    pola = ("nazwa", "werdykt", "n", "srednia", "przedzial", "p_holm", "obsuniecie", "suma")
    return {
        "format": FORMAT, "uklad": UKLAD, "bajty": bajty,
        "id": id_, "kiedy": w.get("kiedy"), "dane": w["dane"], "zakres": w["zakres"], "proby": w["proby"],
        "okna": [w["okna"][0][0], w["okna"][-1][1]], "sejf": "sejf" in w, "tresc": skrot(w["strategie"]),
        "zlecenie": zlecenie([b["warianty"] for b in w["badane"]], w) if "badane" in w and "metoda" in w else None,
        "strategie": [
            {k: x[k] for k in pola}
            | {"skrot": skrot_definicji(x["definicja"]), "warianty": len(x["warianty"]), "lepsza_od": x["losowe"]["lepsza_od"]}
            for x in w["strategie"]
        ],
    }  # fmt: skip


def nowe_id(folder: Path, kiedy: float) -> str:
    """Takes the folder at once: two of the same second with the same ending would replace one another."""
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        id_ = f"{dt.datetime.fromtimestamp(kiedy, dt.UTC):%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
        try:
            (folder / id_).mkdir()
        except FileExistsError:
            continue
        return id_


def zapisz(w: dict, id_: str | None = None) -> str:
    kiedy = zegar.teraz()
    id_ = id_ or nowe_id(_folder(), kiedy)
    w = {"format": FORMAT, "kiedy": int(kiedy), **w}
    tresc = json.dumps(w, ensure_ascii=False, allow_nan=False).encode()
    n = _naglowek(id_, w, len(tresc))
    _dopisz_p([n])
    plik = _plik(id_)
    pliki.zapisz_bajty(plik, tresc)
    pliki.zapisz_json(plik.with_name("naglowek.json"), n)
    return id_


@lru_cache(2)
def _czytaj(plik: Path, _zmiana: int) -> dict:
    w = pliki.czytaj_slownik(plik)
    _format(w)
    if not {"strategie", "zakres", "dane"} <= set(w):
        raise pliki.ZlyPlik(f"Plik {plik.name} jest niepełny.")
    return w


def wczytaj(id_: str) -> dict:
    plik = _plik(id_)
    if not plik.exists():
        raise NieMaWyniku("Nie ma takiego wyniku.")
    try:
        return _czytaj(plik, plik.stat().st_mtime_ns)
    except BladUzytkownika as e:
        raise ZlyWynik(f"Nie da się wczytać wyniku z folderu {plik.parent}. {e}") from e


def _wczytaj_naglowek(plik: Path) -> dict:
    n, bajty = plik.with_name("naglowek.json"), plik.stat()
    if n.exists() and n.stat().st_mtime_ns >= bajty.st_mtime_ns:
        try:
            x = pliki.czytaj_slownik(n)
            _format(x)
            if (x.get("uklad"), x.get("bajty")) == (UKLAD, bajty.st_size):
                return x
        except pliki.ZlyPlik as e:
            log.warning("Odbudowuję nagłówek wyniku: %s", e)
    id_ = plik.parent.name
    try:
        x = _naglowek(id_, wczytaj(id_), bajty.st_size)
    except (KeyError, TypeError, IndexError, AttributeError) as e:
        raise ZlyWynik("Plik wynik.json jest niepełny.") from e
    pliki.zapisz_json(n, x)
    return x


def przejrzyj() -> tuple[list[dict], list[dict]]:
    """Headers, newest first, and the folders that could not be read. One bad file spoils nothing else."""
    dobre, zle = [], []
    for plik in [_plik(BADANIE), *sorted(_folder().glob("*/wynik.json"))]:
        if not plik.exists():
            continue
        try:
            x = _wczytaj_naglowek(plik)
            dobre.append({**x, "ukryty": plik.with_name("ukryty").exists()})
        except (BladUzytkownika, OSError) as e:
            zle.append({"folder": str(plik.parent), "powod": _powod(e)})
    return sorted(dobre, key=lambda x: (x["kiedy"] or 0, x["id"]), reverse=True), zle


def _powod(e: Exception) -> str:
    if isinstance(e, BladUzytkownika):
        return str(e.__cause__ if isinstance(e.__cause__, BladUzytkownika) else e)
    return f"System nie pozwolił otworzyć pliku ({type(e).__name__})."


def lista() -> list[dict]:
    return przejrzyj()[0]


def ukryj(id_: str, ukryty: bool) -> None:
    """Only the list on the screen gets shorter. A hidden result counts like any other."""
    plik = _plik(id_)
    if not plik.exists():
        raise NieMaWyniku("Nie ma takiego wyniku.")
    if ukryty:
        pliki.zapisz_bajty(plik.with_name("ukryty"), b"")
    else:
        pliki.usun(plik.with_name("ukryty"))


# --- p of every strategy ever tested


def _historia(dane: str) -> Historia:
    if dane == PROBNE:
        return Historia(sciezki.wyniki() / "probne" / "wartosci_p.jsonl", "Historia wartości p")
    return Historia(
        sciezki.wyniki() / "wartosci_p.jsonl", "Historia wartości p", sciezki.dane() / "wartosci_p.kontrola.json"
    )  # fmt: skip


def _p(naglowek: dict) -> dict[str, float]:
    w: dict[str, float] = {}
    for s in naglowek["strategie"]:
        p = s["przedzial"]["p"] if s["n"] >= ocena.PROG_TRANSAKCJI else 1.0
        w[s["skrot"]] = max(w.get(s["skrot"], 0.0), p)
    return w


def _dopisz_p(naglowki: list[dict]) -> None:
    for dane in {x["dane"] for x in naglowki}:
        h = _historia(dane)
        with h.zamek():
            znane = [(z["wynik"], z["dane"], z["p"]) for z in h.wpisy()]
            for x in naglowki:
                wpis = (x["id"], dane, _p(x))
                if x["dane"] == dane and wpis not in znane:
                    h.dopisz(dict(zip(("wynik", "dane", "p"), wpis, strict=True)))


def rodzina(dane: str) -> dict[str, float]:
    """p of every strategy ever tested here on this kind of data: all of them count in Holm's correction.

    Of several tests of the same rules the largest p counts, so repeating a test on another range
    never loosens the correction.
    """
    naglowki, zle = przejrzyj()
    # Results that came past `zapisz`, like the study counted from the command line.
    _dopisz_p([x for x in naglowki if x["dane"] == dane])
    wpisy = _historia(dane).wpisy()
    w: dict[str, float] = {}
    for z in wpisy:
        if z["dane"] == dane:
            for s, p in z["p"].items():
                w[s] = max(w.get(s, 0.0), p)
    znane = {z["wynik"] for z in wpisy}
    try:
        znane |= {z["wynik"] for z in _historia(PROBNE if dane != PROBNE else "").wpisy()}
    except HistoriaNaruszona as e:
        log.warning("%s", e)
    for x in zle:
        if Path(x["folder"]).name not in znane:
            w[f"nieczytelny {Path(x['folder']).name}"] = 1.0
    return w


# --- results from other computers


@dataclass(frozen=True)
class _Moze:
    """A part that older results do not have. When it is there, it must be right."""

    wzor: object


_LICZBA = (int, float)
_ALBO_NIC = (int, float, type(None))
_CZESC = ("czesc_t", "czesc", "limitem")  # only in strategies that manage the open position
_TRANSAKCJA = {
    "para": str, "kier": int, "sygnal_t": int, "wejscie_t": int, "wejscie": _LICZBA, "sl": _LICZBA, "tp1": _ALBO_NIC, "tp2": _ALBO_NIC,
    "wyjscie1_t": int, "wyjscie_t": int, "wyjscie": _LICZBA, "powod": str, "r": _LICZBA, "koszt_spread": _LICZBA, "koszt_poslizg": _LICZBA,
    "koszt_swap": _LICZBA, "wariant": int,
    "czesc_t": _Moze(int), "czesc": _Moze(_ALBO_NIC), "limitem": _Moze(int),
    "warunki": [{"rola": str, "klocek": str, "interwal": str, "znane": int, "punkty": [list]}],
}  # fmt: skip
_STRATEGIA = {
    "nazwa": str, "definicja": dict, "opis": str, "n": int, "przedzial": {"srednia": _ALBO_NIC, "od": _ALBO_NIC, "do": _ALBO_NIC, "p": _LICZBA},
    "srednia": _ALBO_NIC, "suma": _LICZBA, "trafne": _ALBO_NIC, "obsuniecie": _ALBO_NIC, "dsr": _ALBO_NIC, "p_holm": _ALBO_NIC,
    "werdykt": str, "powody": [str], "losowe": {"lepsza_od": _ALBO_NIC, "srednia": _ALBO_NIC},
    "koszty": {"razy_1_5": _ALBO_NIC, "srednio_w_r": (dict, type(None)), "sl_najgorzej": _Moze(_ALBO_NIC)},
    "okna": [{"od": int, "do": int, "wariant": int, "opis": str, "n": int, "srednia": _ALBO_NIC}],
    "warianty": [{"opis": str, "definicja": dict, "n": int, "srednia": _ALBO_NIC, "odrzucone": dict, "lejek": dict, "otwarte": int}],
    "podzial": dict, "wklad": [{"rola": str, "klocek": str, "interwal": str, "ocena": str, "roznica": dict}], "koncowy": int,
    "transakcje": [_TRANSAKCJA],
    "obsuniecie_mozliwe": _Moze({"mediana": _ALBO_NIC, "p95": _ALBO_NIC}),
    "pozniej": _Moze([{"minuty": int, "n": int, "srednia": _ALBO_NIC}]),
    "zmiennosc": _Moze([{"grupa": str, "n": int, "srednia": _ALBO_NIC, "od": _ALBO_NIC, "do": _ALBO_NIC}]),
    "poziomy": _Moze({"klocki": [str], "ile": int, "n": _LICZBA, "n_prawdziwych": int, **dict.fromkeys(("srednia", "od", "do", "srednia_prawdziwych", "lepsza_od"), _ALBO_NIC)}),
    "ustawienia": _Moze({"ile": int, "bez_transakcji": int, "nad_zerem": int, "mediana": _ALBO_NIC, "nauka": _ALBO_NIC, "test": _ALBO_NIC}),
    "serie": _Moze({"straty": int, "naraz": _Moze(int), "na_miesiac": _LICZBA, "bez_szczytu_dni": _ALBO_NIC}),
    "odpornosc": _Moze({"polowy": _Moze([{"n": int, "srednia": _ALBO_NIC}]), "bez_roku": _Moze({"srednia": _ALBO_NIC})}),
    "sejf": _Moze(dict.fromkeys(("n", "srednia", "od", "do", "obsuniecie", "suma"), _ALBO_NIC)),
}  # fmt: skip
_WYNIK = {
    "strategie": [_STRATEGIA], "zakres": {"pary": [str], "od": int, "do": int}, "okna": [list], "dane": str, "proby": int, "kod": str,
    "koszty": {"spread": dict, "poslizg": _LICZBA, "swap": _LICZBA, "mnoznik_1700": _LICZBA, "wykres": str}, "ile_losowych": int,
    "ziarno": int, "rodzina": int, "badane": _Moze([{"nazwa": str, "warianty": [dict], "opisy": [str]}]),
    "szukanie": _Moze({"id": str, "konfiguracji": int}),
}  # fmt: skip


def _brakuje(x: object, wzor: object, gdzie: str = "") -> str | None:
    """Path of the first part that the screens need and the file does not have."""
    if isinstance(wzor, dict):
        if not isinstance(x, dict):
            return gdzie or "cała treść"
        dalej = [
            (x.get(k, _BRAK), v.wzor if isinstance(v, _Moze) else v, f"{gdzie}.{k}".strip("."))
            for k, v in wzor.items()
            if k in x or not isinstance(v, _Moze)
        ]
    elif isinstance(wzor, list):
        if not isinstance(x, list):
            return gdzie
        dalej = [(y, wzor[0], f"{gdzie}[{i}]") for i, y in enumerate(x)]
    else:
        dobre = isinstance(x, wzor) and not isinstance(x, bool)  # type: ignore[arg-type]
        return None if dobre and (not isinstance(x, float) or math.isfinite(x)) else gdzie
    return next((z for d in dalej if (z := _brakuje(*d))), None)


_BRAK = object()
ROK_2100 = 4102444800
NAJDLUZEJ = 366 * 86400  # far more than any strategy may hold a position


def _czasy_pasuja(t: dict, od: int, do: int) -> bool:
    """Tables of days are as long as the times say, so one absurd time would take all the memory."""
    a, b = t["wejscie_t"], t["wyjscie_t"]
    po_drodze = (t["wyjscie1_t"], t.get("czesc_t", 0))  # 0: did not happen
    return (
        od <= a < do
        and 0 <= t["sygnal_t"] <= a <= b <= a + NAJDLUZEJ
        and all(x == 0 or a <= x <= b for x in po_drodze)
    )


def dodaj_z_pliku(tresc: bytes, *, probny: bool) -> str:
    """A result made on another computer, e.g. the study done in the cloud."""
    nie = "To nie jest pełny plik z wynikiem z tego programu."
    try:
        w = pliki.z_json(tresc.decode("utf-8-sig"), "z wynikiem")
    except (UnicodeDecodeError, pliki.ZlyPlik) as e:
        raise ZlyWynik(f"{nie} {e if isinstance(e, pliki.ZlyPlik) else 'Nie jest zapisany w UTF-8.'}") from e
    if isinstance(w, dict):
        _format(w)
    if brak := _brakuje(w, _WYNIK):
        raise ZlyWynik(f"{nie} Brakuje w nim albo ma zły zapis: {brak}.")
    assert isinstance(w, dict)
    if not w["strategie"] or not w["okna"] or not all(len(o) == 2 for o in w["okna"]):
        raise ZlyWynik(f"{nie} Nie ma w nim żadnej strategii albo okna testu.")
    granice = [x for o in w["okna"] for x in o]
    if (
        not all(type(x) is int and 0 <= x <= ROK_2100 for x in granice)
        or granice != sorted(granice)
        or any(a == b for a, b in w["okna"])
    ):
        raise ZlyWynik(f"{nie} Okna testu mają złe daty.")
    for s in w["strategie"]:
        if len(s["transakcje"]) != s["n"]:
            raise ZlyWynik(f"{nie} Lista transakcji strategii „{s['nazwa']}” jest ucięta.")
        # The screens take the columns from the first trade, and the chart needs them to follow the stop.
        kolumny = {tuple(k in t for k in _CZESC) for t in s["transakcje"]}
        if len(kolumny) > 1 or (
            any(v["definicja"].get("zarzadzanie") for v in s["warianty"]) and kolumny - {(True,) * 3}
        ):
            raise ZlyWynik(f"{nie} Strategia „{s['nazwa']}” nie w każdej transakcji podaje zamknięte części.")
        for t in s["transakcje"]:
            if (
                t["para"] not in SPREADY
                or t["powod"] not in POWODY
                or not _czasy_pasuja(t, granice[0], granice[-1])
                or not any(x["rola"] == "sygnal" for x in t["warunki"])
            ):
                raise ZlyWynik(f"{nie} Strategia „{s['nazwa']}” ma transakcję, której ten program nie zna.")
        warianty = {s["koncowy"], *(x["wariant"] for x in (*s["okna"], *s["transakcje"]))}
        if not warianty <= set(range(len(s["warianty"]))):
            raise ZlyWynik(f"{nie} Strategia „{s['nazwa']}” mówi o wariancie, którego w nim nie ma.")
        try:
            strategia.wczytaj(s["definicja"])
        except ValueError as e:
            raise ZlyWynik(
                f"{nie} Strategia „{s['nazwa']}” ma zasady, których ten program nie zna: {e}"
            ) from e
    if (w["dane"] == PROBNE) != probny:  # it would be saved and then missing from the list
        gdzie = "zwyczajnie" if probny else "w trybie próbnym"
        raise ZlyWynik(
            f"Ten wynik policzono na {'prawdziwych' if probny else 'sztucznych'} cenach. Otwórz go w programie uruchomionym {gdzie}."
        )
    skrot_tresci = skrot(w["strategie"])
    for x in lista():
        if x["tresc"] == skrot_tresci:
            return x["id"]
    try:
        return zapisz({**w, "z_pliku": True})
    except ValueError as e:  # infinity in a part that the screens do not show
        raise ZlyWynik(f"{nie} Jest w nim liczba, której nie da się zapisać.") from e
