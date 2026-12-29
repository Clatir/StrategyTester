"""Searches ordered on the screen „Automat”: their files, the queue and the test of the finalists.

wyniki/szukania/<id>/zlecenie.json   what was ordered; never changes
wyniki/szukania/<id>/plan.json       every configuration, in the order of counting
wyniki/szukania/<id>/stan.json       how far it is
wyniki/szukania/<id>/czesci/         finished parts, only until the end
wyniki/szukania/<id>/wynik.json      what came out
wyniki/szukania/szablony.json        what the user saved for later
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import logging
import re
import secrets
import shutil
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import Executor
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from pathlib import Path

from .. import czas, ocena, pliki, protokol, rownolegle, sciezki, zegar
from ..badanie import GB_NA_PROCES, STRAZNIK, Badana, przerwa, wersje_bez
from ..bledy import BladUzytkownika
from ..dane.magazyn import Magazyn
from ..historia import skrot
from ..klocki import REJESTR
from ..klocki.narzedzia import odmien
from ..licznik import PROBY, _klocki, kod_zasad
from ..obok import z_obok
from ..przebieg import Przerwane, Zakres
from ..przyszlosc import CzytaPrzyszlosc
from ..sejf import skrot_definicji
from ..silnik import Koszty
from ..silnik.koszty import SPREADY
from ..szukanie.umowa import MAKS, TRANSZA, WERSJA_SZUKANIA, Konfiguracja, Lata, Os, podziel_lata
from ..wersja import skrot_zasad
from . import czas_testu, strategie, testy, wyniki
from . import dane as ekran_danych
from .bledy import po_ludzku
from .praca import Praca, Zajete

log = logging.getLogger(__name__)
FORMAT = 1
WSZYSTKIE = "wszystkie"
PROGI = (500, 2000)  # sizes offered on the screen
MAKS_MINUT = 7 * 24 * 60
MAKS_FINALISTOW = 5
KOLEJKA = ("trwa", "czeka")
# After a pause made by hand the next search waits so long, or a test could never get its turn.
ODDECH_S = 60.0
MAKS_WLASNYCH = 100
CO_ILE_S = 0.5
ZAPIS_CO_S = 5.0  # progress goes to the disk no more often than this
# Seconds of one core, until this computer has a finished search of its own to compare with.
S_NA_ROK = 0.027  # one configuration, one pair, one year
S_NA_KONTROLE = 0.85  # one definition that the guard has to pass, one year
S_NA_FINALISTE = 160.0
ROK = 365.25 * 86400


class ZleSzukanie(BladUzytkownika):
    pass


class ZleWartosci(ZleSzukanie):
    """Says also what there is to choose from: without it the screen could not draw the field that is wrong."""

    def __init__(self, tekst: str, pole: str | None, osie: list[dict]) -> None:
        super().__init__(tekst, pole)
        self.osie = osie


class NieMaSzukania(wyniki.NieMaWyniku):
    pass


# --- files


def _folder() -> Path:
    return sciezki.wyniki() / "szukania"


def _plik(id_: str, nazwa: str) -> Path:
    if not re.fullmatch(r"[0-9a-f-]{8,40}", id_):
        raise NieMaSzukania("Nie ma takiego przeszukiwania.")
    return _folder() / id_ / nazwa


def _czytaj(plik: Path) -> dict:
    x = pliki.czytaj_slownik(plik)
    wyniki._format(x)
    return x


@lru_cache(64)
def _z_pamieci(plik: Path, _slad: tuple) -> dict:
    return _czytaj(plik)


def _wczytaj(id_: str, nazwa: str) -> dict:
    plik = _plik(id_, nazwa)
    try:
        s = plik.stat()
    except FileNotFoundError as e:
        raise NieMaSzukania("Nie ma takiego przeszukiwania.") from e
    return _z_pamieci(plik, (s.st_mtime_ns, s.st_size))


def zlecenie(id_: str) -> dict:
    x = _wczytaj(id_, "zlecenie.json")
    if not {"nazwa", "kiedy", "dane", "zlecenie", "podstawy", "lata", "wszystkich"} <= set(x):
        raise pliki.ZlyPlik("Plik zlecenie.json jest niepełny.")
    return x


def wynik(id_: str) -> dict:
    return _wczytaj(id_, "wynik.json")


def _jest_wynik(id_: str) -> bool:
    return _plik(id_, "wynik.json").exists()


def plan(id_: str) -> tuple[Konfiguracja, ...]:
    x = _czytaj(_plik(id_, "plan.json"))  # too big to be kept in memory
    return tuple(Konfiguracja(**{**k, "pary": tuple(k["pary"])}) for k in x["konfiguracje"])


def _lata(x: dict) -> Lata:
    return Lata(tuple(x["przesiew"]), tuple(x["sprawdzian"]))


# --- templates

_ZAMEK_SZABLONOW = threading.Lock()


def _plik_szablonow() -> Path:
    return _folder() / "szablony.json"


def wlasne_szablony() -> list[dict]:
    plik = _plik_szablonow()
    if not plik.exists():
        return []
    return _czytaj(plik)["szablony"]


def szablony() -> tuple[list[dict], list[dict]]:
    """For the screen, and what could not be read."""
    gotowe = _gotowe_szablony()
    w = [{"id": k, "nazwa": s.nazwa, "opis": s.opis, "wlasny": False} for k, s in gotowe.items()]
    try:
        wlasne = wlasne_szablony()
    except (BladUzytkownika, OSError) as e:
        return w, [{"folder": str(_plik_szablonow()), "powod": wyniki._powod(e)}]
    for s in wlasne:
        z = s["zlecenie"]
        co = gotowe[z["szablon"]].nazwa if z["szablon"] in gotowe else "z innej wersji programu"
        moje = [
            t
            for t, jest in (("wybrane wartości", s["wartosci"]), ("własne wartości", z.get("wlasne")))
            if jest
        ]
        opis = f"Twój szablon: {', '.join((co, *moje))}."
        w.append({"id": s["id"], "nazwa": s["nazwa"], "opis": opis, "wlasny": True, "zlecenie": z})
    return w, []


def _gotowe_szablony() -> dict:
    from ..szukanie import zakresy

    return zakresy.SZABLONY


def dodaj_szablon(nazwa: object, z: object, *, probny: bool) -> str:
    """Keeps only what differs from the usual order, so that it stays good when new years of prices come.

    The size is always kept: for a single strategy the screen has a smaller usual one.
    """
    if not isinstance(nazwa, str) or not 1 <= len(nazwa := nazwa.strip()) <= 80:
        raise ZleSzukanie("Podaj nazwę szablonu, najwyżej 80 znaków.", "nazwa")
    x = zloz(z, probny=probny)
    zwykle = domyslne(probny)
    moje = {k: v for k, v in x.podane.items() if k == "limit" or (k != "osie" and v != zwykle[k])} | {
        "szablon": x.szablon
    }
    with _ZAMEK_SZABLONOW:
        wlasne, znane = wlasne_szablony(), szablony()[0]
        if nazwa in {s["nazwa"] for s in znane}:
            raise ZleSzukanie(f"Szablon „{nazwa}” już istnieje. Zmień nazwę.", "nazwa")
        id_ = _wolne(strategie.id_z_nazwy(nazwa), {s["id"] for s in znane}, "{}-{}")
        _zapisz_szablony([*wlasne, {"id": id_, "nazwa": nazwa, "zlecenie": moje, "wartosci": x.wartosci}])
    return id_


def usun_szablon(id_: str) -> None:
    with _ZAMEK_SZABLONOW:
        wlasne = wlasne_szablony()
        zostaja = [s for s in wlasne if s["id"] != id_]
        if len(zostaja) == len(wlasne):
            raise ZleSzukanie("Nie ma takiego szablonu.")
        _zapisz_szablony(zostaja)


def _zapisz_szablony(x: list[dict]) -> None:
    pliki.zapisz_json(_plik_szablonow(), {"format": FORMAT, "szablony": x})


def _wolne(nazwa: str, zajete: Iterable[str], wzor: str) -> str:
    w, i = nazwa, 2
    while w in zajete:
        w, i = wzor.format(nazwa, i), i + 1
    return w


# --- the order


@dataclass(frozen=True)
class Zlozone:
    """A checked order with its plan. Making it writes nothing and counts nothing."""

    podane: dict  # with what was left out filled in
    zlecenie: dict  # as above, and nothing is left to be found out later
    szablon: str  # the one of the program, also when the user chose their own
    nazwa: str
    podstawy: tuple[dict, ...]  # {"id", "nazwa", "definicja"}
    osie: tuple[tuple[Os, ...], ...]  # all that the template offers, for each of the strategies
    reczne: tuple[str, ...]  # axes of a single strategy that stay off until the user turns them on
    wartosci: dict[str, list[str]] | None  # chosen values in words, None: all
    plan: tuple[Konfiguracja, ...]
    mozliwych: int
    lata: Lata
    ostrzezenia: tuple[str, ...]


def domyslne(probny: bool) -> dict:
    m, k = testy.zakres_mozliwy(probny), Koszty()
    return {
        "strategie": WSZYSTKIE, "szablon": next(iter(_gotowe_szablony())), "osie": None, "wlasne": {},
        "limit": {"konfiguracje": PROGI[-1], "minuty": None}, "pary": None, "pary_osobno": False,
        "od": m["od"], "do": m["do"], "koszty": _zapis_kosztow(k), "ziarno": 0, "finalistow": 3,
    }  # fmt: skip


def _zapis_kosztow(k: Koszty) -> dict:
    return {"spread": dict(k.spread), "poslizg": k.poslizg, "swap": k.swap}


def _uzupelnij(z: dict, probny: bool) -> tuple[dict, str, dict[str, list[str]] | None, set[str]]:
    """The whole order, the program's own template behind it, the values the user's template keeps, and the
    axes with the user's own numbers.

    The rest of the user's template is for the screen to fill in: what counts is what the user sees there.
    """
    zwykle = domyslne(probny)
    podane = {**zwykle, **{k: v for k, v in z.items() if k in zwykle}}
    if not isinstance(podane["limit"], dict):
        raise ZleSzukanie("Liczba konfiguracji: zły zapis.", "limit.konfiguracje")
    podane["limit"] = {**zwykle["limit"], **podane["limit"]}
    if not isinstance(podane["wlasne"], dict) or not all(
        isinstance(v, list) for v in podane["wlasne"].values()
    ):
        raise ZleSzukanie("Własne wartości: zły zapis.", "wlasne")
    gotowy, wartosci, moje = podane["szablon"], None, set(podane["wlasne"])
    if s := next((x for x in _wlasne_albo_nic() if x["id"] == gotowy), None):
        gotowy, wartosci = s["zlecenie"]["szablon"], s["wartosci"]
        # Its axes stay on the screen also while the user has the field empty.
        moje |= set(s["zlecenie"].get("wlasne", ()))
    if not isinstance(gotowy, str) or gotowy not in _gotowe_szablony():
        raise ZleSzukanie("Nie ma takiego szablonu. Wybierz inny.", "szablon")
    return podane, gotowy, wartosci, moje


def _wlasne_albo_nic() -> list[dict]:
    try:
        return wlasne_szablony()
    except BladUzytkownika:  # the screen says it; the templates of the program still work
        return []


def _calkowita(x: object, nazwa: str, pole: str, od: int, do: int) -> int:
    if not isinstance(x, int) or isinstance(x, bool) or not od <= x <= do:
        raise ZleSzukanie(f"{nazwa}: wpisz liczbę całkowitą od {od} do {do}.", pole)
    return x


def _dostepne(probny: bool) -> frozenset[str]:
    """Blocks whose prices, yields and reports are on this computer."""
    if probny:
        return frozenset(REJESTR)
    m, stopy = Magazyn(sciezki.dane()), bool(ekran_danych._makro())
    sa = {p for p in SPREADY if m.pokrycie(p)}
    return frozenset(k.id for k in REJESTR.values() if set(k.obok) <= sa and (stopy or not k.makro))


def _podstawy(podane: object, dostepne: frozenset[str]) -> tuple[list[dict], list[str]]:
    """Chosen strategies and names of those left out, because the data they need are not here."""
    znane = {x["id"]: x["definicja"] for x in strategie.lista({})[0]}
    if podane != WSZYSTKIE and (
        not isinstance(podane, list) or not all(isinstance(x, str) and x in znane for x in podane)
    ):
        raise ZleSzukanie("Nie ma takiej strategii. Odśwież stronę i wybierz jeszcze raz.", "strategie")
    w, bez_danych = [], []
    for id_ in znane if podane == WSZYSTKIE else dict.fromkeys(podane):  # type: ignore[call-overload]
        d = strategie.pelna(znane[id_], [])[1].warianty[0]
        if _klocki(d) <= dostepne:
            w.append({"id": id_, "nazwa": d["nazwa"], "definicja": d})
        else:
            bez_danych.append(d["nazwa"])
    if bez_danych and podane != WSZYSTKIE:
        raise ZleSzukanie(
            f"Brakuje danych, których potrzebuje: {_wymien(bez_danych)}. Pobierz je na ekranie „Dane”.",
            "strategie",
        )
    if not w:
        raise ZleSzukanie("Wybierz co najmniej jedną strategię.", "strategie")
    return w, bez_danych


def _wymien(nazwy: Sequence[str]) -> str:
    reszta = len(nazwy) - 3
    return ", ".join(nazwy[:3]) + (
        f" i {reszta} {odmien(reszta, 'inna', 'inne', 'innych')}" if reszta > 0 else ""
    )


def _pary(podane: object, probny: bool) -> object:
    """All that have prices when nothing was chosen. The rest is checked as in a test."""
    m = Magazyn(sciezki.dane())
    sa = [p for p in SPREADY if probny or m.pokrycie(p)]
    if podane is None:
        if not sa:
            raise ZleSzukanie("Nie ma jeszcze żadnych cen. Pobierz je na ekranie „Dane”.", "pary")
        return sa
    if brak := [p for p in SPREADY if isinstance(podane, list) and p in podane and p not in sa]:
        raise ZleSzukanie(f"Brak cen: {', '.join(brak)}. Pobierz je na ekranie „Dane”.", "pary")
    return podane


@lru_cache(512)
def _osie(definicja: str, szablon: str, dostepne: frozenset[str]) -> tuple[tuple[Os, ...], tuple[Os, ...]]:
    """What the template changes and what only the user may add to it. Most of the time of a preview, and the
    same for every click on the screen."""
    from ..szukanie import zakresy

    d, s = json.loads(definicja), zakresy.SZABLONY[szablon]
    return tuple(zakresy.osie(d, s, dostepne=dostepne)), tuple(zakresy.reczne(d, s, dostepne=dostepne))


def _z_szablonu(
    osie: tuple[Os, ...], wartosci: dict[str, list[str]] | None, moje: set[str]
) -> tuple[Os, ...]:
    """Kept in words: under the same number another strategy has another value.

    An axis from `moje` stays also with nothing from the list, or numbers would count that nobody can see."""
    if wartosci is None:
        return osie
    w = (
        replace(o, wartosci=tuple(x for x in o.wartosci if x["opis"] in wartosci.get(o.klucz, ())))
        for o in osie
    )
    return tuple(o for o in w if o.wartosci or o.klucz in moje)


def _niepuste(osie: Iterable[Os]) -> tuple[Os, ...]:
    return tuple(o for o in osie if o.wartosci)


def _wybrane(
    osie: tuple[tuple[Os, ...], ...], domyslne: tuple[tuple[Os, ...], ...], wybor: object
) -> tuple[tuple[Os, ...], ...]:
    """`wybor`: per axis the numbers of values on the list that the preview has given."""
    if wybor is None:
        return tuple(_niepuste(o) for o in domyslne)
    ile = {o.klucz: len(o.wartosci) for o in osie[0]}
    if len(osie) > 1:
        raise ZleSzukanie("Wartości wybiera się tylko wtedy, gdy przeszukujesz jedną strategię.", "osie")
    if not isinstance(wybor, dict) or not all(
        isinstance(v, list) and all(type(x) is int and 0 <= x < ile.get(k, 0) for x in v)
        for k, v in wybor.items()
    ):
        raise ZleSzukanie("Lista wartości jest już inna. Odśwież stronę i wybierz jeszcze raz.", "osie")
    w = (
        replace(o, wartosci=tuple(x for i, x in enumerate(o.wartosci) if i in wybor.get(o.klucz, ())))
        for o in osie[0]
    )
    return (_niepuste(w),)


def _z_wlasnymi(
    definicje: Sequence[dict], osie: Sequence[tuple[Os, ...]], wybrane: Sequence[tuple[Os, ...]], podane: dict[str, list]
) -> tuple[tuple[Os, ...], ...]:  # fmt: skip
    """Adds the numbers typed by the user to the chosen values. With many strategies, which happens only from
    the user's own template, they go where there is such an axis and where they fit."""
    from ..szukanie import zakresy

    if any(len(v) > MAKS_WLASNYCH for v in podane.values()):
        raise ZleSzukanie(f"Na jednej liście może być najwyżej {MAKS_WLASNYCH} własnych wartości.", "wlasne")
    jedna = len(definicje) == 1
    if jedna and (obce := set(podane) - {o.klucz for o in osie[0]}):
        raise ZleSzukanie(
            f"Ten szablon nie zmienia już: {', '.join(sorted(obce))}. Wpisz wartości jeszcze raz.", "wlasne"
        )
    w = []
    for d, pelne, jego in zip(definicje, osie, wybrane, strict=True):
        sa = {o.klucz: o for o in jego}
        for o in pelne:
            if not podane.get(o.klucz):
                continue
            try:
                nowe = zakresy.wlasne(d, o, podane[o.klucz])
            except BladUzytkownika:
                if jedna:
                    raise
                continue
            byly = sa[o.klucz].wartosci if o.klucz in sa else ()
            znane = [x["zmiany"] for x in byly]
            sa[o.klucz] = replace(
                o, wartosci=(*byly, *(x for x in nowe.wartosci if x["zmiany"] not in znane))
            )
        w.append(tuple(sa[o.klucz] for o in pelne if o.klucz in sa))
    return tuple(w)


def _na_ekran(osie: Sequence[tuple[Os, ...]], reczne: Sequence[str]) -> list[dict]:
    """What the user may choose from; with many strategies nothing."""
    return [
        {"klucz": o.klucz, "nazwa": o.nazwa, "grupa": o.grupa, "wartosci": [w["opis"] for w in o.wartosci],
         "domyslnie": o.klucz not in reczne, "pole": o.pole}
        for o in osie[0]
    ] if len(osie) == 1 else []  # fmt: skip


def _liczby_z_szablonu(osie: Sequence[tuple[Os, ...]]) -> list[str]:
    """With many strategies there are no fields to show the user's own numbers in, so a sentence names them."""
    moje: dict[str, dict[str, None]] = {}
    for o in (o for oo in osie for o in oo):
        if liczby := [x["opis"] for x in o.wartosci if "liczba" in x]:
            # The rest of the name is about the block, and every strategy may have another one there.
            moje.setdefault(o.nazwa.split(" ▸ ")[-1], {}).update(dict.fromkeys(liczby))
    opisy = "; ".join(f"{nazwa} {_wymien(list(liczby))}" for nazwa, liczby in moje.items())
    return [f"Własne liczby z szablonu, użyte tam, gdzie pasują: {opisy}."] if moje else []


def _przerwa(definicje: Sequence[dict], osie: Sequence[tuple[Os, ...]], u) -> int:  # type: ignore[no-untyped-def]
    """From everything that may be in a plan, so that the years do not depend on its length."""
    dluzsze = [
        {**d, "trzymanie": x["zmiany"]["trzymanie"]}
        for d, oo in zip(definicje, osie, strict=True)
        for o in oo
        for x in o.wartosci
        if "trzymanie" in x["zmiany"]
    ]
    return przerwa(Badana("", (*definicje, *dluzsze), ()), u)


def _nazwa(podane: object, podstawy: Sequence[dict]) -> str:
    n = len(podstawy)
    if podane == WSZYSTKIE:
        return "Wszystkie strategie"
    return podstawy[0]["nazwa"] if n == 1 else f"{n} {odmien(n, 'strategia', 'strategie', 'strategii')}"


def zloz(z: object, *, probny: bool) -> Zlozone:
    """Checks the order before anything is counted, so that a mistake costs no trial."""
    from ..szukanie import siatka

    if not isinstance(z, dict):
        raise ZleSzukanie("Zlecenie: zły zapis.")
    podane, szablon, slowa, moje = _uzupelnij(z, probny)
    limit = podane["limit"]
    ile = _calkowita(limit["konfiguracje"], "Liczba konfiguracji", "limit.konfiguracje", 1, MAKS)
    if limit["minuty"] is not None:
        _calkowita(limit["minuty"], "Najdłuższy czas w minutach", "limit.minuty", 1, MAKS_MINUT)
    _calkowita(podane["finalistow"], "Liczba finalistów", "finalistow", 1, MAKS_FINALISTOW)
    ziarno = _calkowita(podane["ziarno"], "Ziarno", "ziarno", 0, 2**31 - 1)
    dostepne = _dostepne(probny)
    podstawy, bez_danych = _podstawy(podane["strategie"], dostepne)
    definicje = tuple(p["definicja"] for p in podstawy)
    u = testy.przygotuj(
        {**podane, "strategie": [definicje[0]], "pary": _pary(podane["pary"], probny)}, probny=probny
    ).ustawienia
    pary, osobno, jedna = u.zakres.pary, bool(podane["pary_osobno"]), len(podstawy) == 1
    obie = [_osie(json.dumps(d), szablon, dostepne) for d in definicje]
    zwykle, pelne = tuple(o for o, _ in obie), tuple((*o, *r) for o, r in obie)
    osie = tuple(_z_szablonu(o, slowa, moje) for o in pelne)
    reczne = tuple(o.klucz for o in obie[0][1]) if jedna and slowa is None else ()
    z_listy = _wybrane(osie, zwykle if slowa is None else osie, podane["osie"])
    try:
        wybrane = _z_wlasnymi(definicje, pelne, z_listy, podane["wlasne"])
        if not any(wybrane):
            if podane["osie"] is not None:
                raise ZleSzukanie("Wybierz co najmniej jedną wartość do sprawdzenia.", "osie")
            raise ZleSzukanie(
                "Ten szablon nie ma czego zmieniać w wybranych strategiach. Wybierz inny.", "szablon"
            )
    except BladUzytkownika as e:
        raise ZleWartosci(str(e), e.pole, _na_ekran(osie, reczne)) from e
    lata = podziel_lata(u.zakres.od, u.zakres.do, _przerwa(definicje, wybrane, u))
    numery: dict[str, list[int]] | None = None
    if jedna:  # without the user's template the same values can still be named by their numbers
        slowa = None if z_listy == zwykle else {o.klucz: [x["opis"] for x in o.wartosci] for o in z_listy[0]}
        pelna = {o.klucz: o.wartosci for o in pelne[0]}
        if slowa is not None:
            numery = {o.klucz: [pelna[o.klucz].index(w) for w in o.wartosci] for o in z_listy[0]}
    ulozone = siatka.uloz(definicje, wybrane, pary, pary_osobno=osobno, limit=ile, ziarno=ziarno)
    mozliwych = siatka.ile_mozliwych(wybrane, pary=1 + len(pary) if osobno and len(pary) > 1 else 1)
    return Zlozone(
        podane=podane,
        zlecenie={
            **podane, "szablon": szablon if jedna else podane["szablon"], "osie": numery, "pary": list(pary),
            "pary_osobno": osobno, "koszty": _zapis_kosztow(u.koszty),
        },
        szablon=szablon, nazwa=_nazwa(podane["strategie"], podstawy), podstawy=tuple(podstawy), osie=osie,
        reczne=reczne, wartosci=slowa,
        # The product of the axes also counts what is not valid. A plan below the limit has all there is.
        plan=ulozone, mozliwych=mozliwych if len(ulozone) == ile else len(ulozone), lata=lata,
        ostrzezenia=(
            *_ostrzezenia(podstawy, bez_danych, zwykle, dostepne, pary, lata, probny),
            *([] if jedna else _liczby_z_szablonu(wybrane)),
        ),
    )  # fmt: skip


def _ostrzezenia(
    podstawy: Sequence[dict], bez_danych: Sequence[str], osie: Sequence[tuple[Os, ...]], dostepne: frozenset[str],
    pary: Sequence[str], lata: Lata, probny: bool,
) -> tuple[str, ...]:  # fmt: skip
    w = []
    if bez_danych:
        w.append(
            f"Pominięte, bo brakuje im danych: {_wymien(bez_danych)}. Dane pobierzesz na ekranie „Dane”."
        )
    if any(o.grupa == "klocki" for oo in osie for o in oo) and (brak := set(REJESTR) - dostepne):
        w.append(
            f"Klocki bez pobranych danych są pominięte: {_wymien(sorted(REJESTR[k].nazwa for k in brak))}."
        )
    if rzadkie := _rzadkie(podstawy, pary, lata, probny):
        w.append(
            f"Za mało transakcji na sprawdzian: {_wymien(rzadkie)}. W latach sprawdzianu potrzeba ok. "
            f"{_potrzeba():.0f}, więc finalistą może zostać tylko wersja, która handluje częściej."
        )
    return tuple(w)


def _potrzeba() -> float:
    return 1.2 * ocena.PROG_TRANSAKCJI


def _rzadkie(podstawy: Sequence[dict], pary: Sequence[str], lata: Lata, probny: bool) -> list[str]:
    """Strategies that trade too seldom, judged by the last result of each."""
    tempo: dict[str, float] = {}  # trades a year on one pair
    for x in wyniki.lista():
        if (x["dane"] == testy.PROBNE) == probny:
            czesc = len(x["zakres"]["pary"]) * (x["okna"][1] - x["okna"][0]) / ROK
            for s in x["strategie"]:
                tempo.setdefault(s["skrot"], s["n"] / czesc)
    ile = len(pary) * (lata.sprawdzian[1] - lata.sprawdzian[0]) / ROK
    return [
        p["nazwa"]
        for p in podstawy
        if tempo.get(skrot_definicji(p["definicja"]), float("inf")) * ile < _potrzeba()
    ]


# --- what it would cost


def _szacunek(x: Zlozone, procesy: int) -> tuple[float, float, float]:
    """Seconds of the check, of the counting and of the final test on a computer like the one it was measured on."""
    from ..szukanie.pracownik import do_kontroli

    lat = (x.lata.przesiew[1] - x.lata.przesiew[0]) / ROK
    return (
        S_NA_KONTROLE * lat * len(do_kontroli(x.plan)) / procesy,
        S_NA_ROK * lat * sum(len(k.pary) for k in x.plan) / procesy,
        S_NA_FINALISTE * x.zlecenie["finalistow"] / procesy,
    )


def _nowe_proby(x: Zlozone, probny: bool) -> int:
    """How much the trial counter would grow, with the versions without one block that a full test adds."""
    byly = {
        (w["zasady"], w["kod_zasad"], skrot(w["zakres"]))
        for w in testy._licznik(probny).wpisy()
        if w["typ"] == "start" and w["rodzaj"] in PROBY
    }
    moje = {
        (skrot_definicji(k.definicja), kod_zasad(k.definicja), skrot(Zakres(k.pary, *x.lata.przesiew).slownik()))
        for k in x.plan
    }  # fmt: skip
    wersji = 1 + max(len(wersje_bez(Badana("", (p["definicja"],), ("",)))) for p in x.podstawy)
    return len(moje - byly) + wersji * min(x.zlecenie["finalistow"], len(x.plan))


# --- the queue


def _nowy_stan() -> dict:
    return {
        "format": FORMAT, "stan": "czeka", "etap": "", "policzone": 0, "komunikat": None, "naglowek": None,
        "od": None, "sekundy": 0.0, "slad": None, "finalistow": 0,
    }  # fmt: skip


class Kolejka:
    """Searches one after another, on the same terms as every other long job of the program."""

    def __init__(self, praca: Praca, *, probny: bool) -> None:
        self.praca, self.probny = praca, probny
        self._zamek = threading.RLock()
        self._budzik = threading.Event()
        self._watek: threading.Thread | None = None
        self._teraz: str | None = None  # the one being counted
        self._koniec = False
        self._nie_przed = 0.0
        # What is here wins with the disk: with a full disk a failed search would start again and again.
        self._stany: dict[str, dict] = {}
        self._zapisane: dict[str, float] = {}

    # --- the state of one search

    def _moje(self, id_: str) -> dict:
        z = zlecenie(id_)
        if z["dane"] != self._dane():
            raise NieMaSzukania("Nie ma takiego przeszukiwania w tym trybie programu.")
        return z

    def _dane(self) -> str:
        return testy.PROBNE if self.probny else protokol.DANE

    def _stan(self, id_: str) -> dict:
        if id_ not in self._stany:
            try:
                x = {**_nowy_stan(), **_wczytaj(id_, "stan.json")}
            except (NieMaSzukania, pliki.ZlyPlik) as e:
                log.warning("Stan przeszukiwania %s zaczyna od nowa: %s", id_, e)
                x = _nowy_stan() | {
                    "stan": "wstrzymane", "od": 0,
                    "komunikat": "Plik ze stanem był uszkodzony. „Wznów” ruszy od policzonych części.",
                }  # fmt: skip
            self._stany[id_] = x
        return self._stany[id_]

    def _zmien(self, id_: str, *, pilne: bool = True, **pola: object) -> None:
        with self._zamek:
            self._stany[id_] = x = {**self._stan(id_), **pola}
            if pilne or time.monotonic() - self._zapisane.get(id_, 0.0) > ZAPIS_CO_S:
                self._zapisane[id_] = time.monotonic()
                try:
                    pliki.zapisz_json(_plik(id_, "stan.json"), x)
                except pliki.PlikZajety as e:
                    if self._teraz != id_:
                        raise
                    # A backup program holds it for a moment. The state is kept here, results have their own
                    # files, and the next report writes it: no reason to lose the whole night.
                    log.warning("Postęp przeszukiwania %s zapisze się później: %s", id_, e)

    def _pozycja(self, id_: str, z: dict) -> dict:
        with self._zamek:
            s, trwa = self._stan(id_), self._teraz == id_
        # Interrupted by the end of the program: it goes on as soon as its turn comes.
        stan = "trwa" if trwa else "czeka" if s["stan"] == "trwa" else s["stan"]
        return {
            "id": id_, "nazwa": z["nazwa"], "stan": stan, "etap": s["etap"], "policzone": s["policzone"],
            "wszystkich": z["wszystkich"], "zostalo_s": self.praca.stan().get("zostalo_s") if trwa else None,
            "komunikat": s["komunikat"], "naglowek": s["naglowek"], "kiedy": int(z["kiedy"]),
            "ukryty": _plik(id_, "ukryte").exists(),
        }  # fmt: skip

    def pozycja(self, id_: str) -> dict:
        return self._pozycja(id_, self._moje(id_))

    def wynik(self, id_: str) -> dict:
        self._moje(id_)
        if not _jest_wynik(id_):
            raise ZleSzukanie("To przeszukiwanie jeszcze się nie skończyło, więc nie ma wyniku.")
        return wynik(id_)

    def _wszystkie(self) -> tuple[list[tuple[str, dict]], list[dict]]:
        """Orders of this mode from the oldest, and the folders that could not be read."""
        dobre, zle = [], []
        for plik in sorted(_folder().glob("*/zlecenie.json")):
            try:
                z = zlecenie(plik.parent.name)
                if z["dane"] == self._dane():
                    dobre.append((plik.parent.name, z))
            except (BladUzytkownika, OSError) as e:
                zle.append({"folder": str(plik.parent), "powod": wyniki._powod(e)})
        return sorted(dobre, key=lambda x: (x[1]["kiedy"], x[0])), zle

    def ekran(self) -> dict:
        (lista, zle), (moje_szablony, zle_szablony) = self._wszystkie(), szablony()
        return {
            "szablony": moje_szablony, "domyslne": domyslne(self.probny),
            "limity": {"konfiguracje": list(PROGI), "maks": MAKS},
            "pozycje": [self._pozycja(i, z) for i, z in lista],
            "nieczytelne": zle + zle_szablony,
        }  # fmt: skip

    # --- orders of the user

    def podglad(self, z: object) -> dict:
        x = zloz(z, probny=self.probny)
        return {
            "konfiguracji": len(x.plan), "mozliwych": x.mozliwych, "nowych_prob": _nowe_proby(x, self.probny),
            "sekund": round(sum(_szacunek(x, self._procesy())) * self._poprawka()),
            "lata": {"przesiew": list(x.lata.przesiew), "sprawdzian": list(x.lata.sprawdzian)},
            "ostrzezenia": list(x.ostrzezenia),
            "osie": _na_ekran(x.osie, x.reczne),
        }  # fmt: skip

    def _procesy(self) -> int:
        p = self.praca.procesy or rownolegle.rdzenie()
        return max(1, int(min(p, rownolegle.pamiec_gb() / GB_NA_PROCES)))

    def _poprawka(self) -> float:
        """How this computer compares with the estimate, from the searches it has finished."""
        w = [
            s["sekundy"] / z["szacunek"]
            for i, z in self._wszystkie()[0]
            if (s := self._stan(i))["stan"] == "gotowe"
            and s["policzone"] == z["wszystkich"]
            and z["szacunek"]
        ]
        return czas_testu.poprawka(w) or 1.0

    def dodaj(self, z: object) -> str:
        x = zloz(z, probny=self.probny)
        kiedy = zegar.teraz()
        id_ = f"{dt.datetime.fromtimestamp(kiedy, dt.UTC):%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
        kontrola, liczenie, sprawdzian = _szacunek(x, self._procesy())
        razem = kontrola + liczenie + sprawdzian
        konfiguracje = [
            {"nr": k.nr, "podstawa": k.podstawa, "zmiany": k.zmiany, "definicja": k.definicja, "pary": list(k.pary), "opis": k.opis}
            for k in x.plan
        ]  # fmt: skip
        pliki.zapisz_json(_plik(id_, "plan.json"), {"format": FORMAT, "konfiguracje": konfiguracje})
        pliki.zapisz_json(_plik(id_, "stan.json"), _nowy_stan())
        # The last one: a folder without the order is not a search, whatever happened in between.
        pliki.zapisz_json(
            _plik(id_, "zlecenie.json"),
            {
                "format": FORMAT, "nazwa": x.nazwa, "kiedy": kiedy, "dane": self._dane(), "zlecenie": x.zlecenie,
                "podstawy": list(x.podstawy), "wszystkich": len(x.plan), "szacunek": razem,
                "lata": {"przesiew": list(x.lata.przesiew), "sprawdzian": list(x.lata.sprawdzian)},
                "udzialy": [kontrola / razem, (kontrola + liczenie) / razem],
            },
        )  # fmt: skip
        self.ruszaj()
        return id_

    def wstrzymaj(self, id_: str) -> None:
        self._moje(id_)
        with self._zamek:
            trwa = self._teraz == id_
            if trwa:
                self.praca.przerwij()
            elif self._stan(id_)["stan"] in KOLEJKA:
                self._zmien(id_, stan="wstrzymane")
            else:
                raise ZleSzukanie("To przeszukiwanie już nie czeka ani nie trwa.")
            watek = self.praca.watek
        if trwa and watek:  # so that a test ordered right after this does not find the program busy
            watek.join(5)

    def wznow(self, id_: str) -> None:
        self._moje(id_)
        with self._zamek:
            if self._teraz == id_ or self._stan(id_)["stan"] == "gotowe":
                raise ZleSzukanie("Tego przeszukiwania nie trzeba wznawiać.")
            self._zmien(id_, stan="czeka", komunikat=None)
        self.ukryj(id_, False)
        self.ruszaj()

    def ukryj(self, id_: str, ukryte: bool = True) -> None:
        """Only the list gets shorter. Its trials and finalists count like any other."""
        self._moje(id_)
        plik = _plik(id_, "ukryte")
        if not ukryte:
            pliki.usun(plik)
            return
        with self._zamek:
            if self._teraz == id_ or self._stan(id_)["stan"] in KOLEJKA:
                raise ZleSzukanie("Najpierw wstrzymaj to przeszukiwanie, potem je ukryj.")
        pliki.zapisz_bajty(plik, b"")

    def usun(self, id_: str) -> None:
        self._moje(id_)
        with self._zamek:
            if self._teraz == id_ or self._stan(id_)["od"] is not None:
                raise ZleSzukanie(
                    "Usunąć można tylko przeszukiwanie, które jeszcze nie ruszyło. To możesz wstrzymać i ukryć."
                )
            pliki.usun(_plik(id_, "zlecenie.json"))
            self._stany.pop(id_, None)
        shutil.rmtree(_folder() / id_, ignore_errors=True)

    # --- one after another

    def ruszaj(self) -> None:
        with self._zamek:
            self._nie_przed = 0.0
            self._budzik.set()
            if self._watek is None and not self._koniec:
                self._watek = threading.Thread(target=self._prowadz, daemon=True)
                self._watek.start()

    def zakoncz(self) -> None:
        """The program closes: what is being counted stays in the queue for the next start."""
        with self._zamek:
            self._koniec = True
            self._budzik.set()
            if self._teraz and self.praca.przerwana():  # the user has stopped it before closing the program
                self._zmien(self._teraz, stan="wstrzymane")

    def _nastepne(self) -> tuple[str, dict] | None:
        czekaja = [(i, z) for i, z in self._wszystkie()[0] if self._stan(i)["stan"] in KOLEJKA]
        return min(czekaja, key=lambda x: self._stan(x[0])["stan"] != "trwa", default=None)

    def _prowadz(self) -> None:
        while True:
            watek = None
            with self._zamek:
                try:
                    x = None if self._koniec else self._nastepne()
                except Exception:
                    log.exception("Kolejka przeszukiwań stanęła")
                    x = None
                if x is None:
                    self._watek = None
                    return
                self._budzik.clear()
                if self.praca.stan()["stan"] == "trwa":
                    # What this other job says at its end is on the screen only until the next one starts.
                    self._nie_przed = time.monotonic() + ODDECH_S
                elif time.monotonic() >= self._nie_przed:
                    watek = self._zacznij(*x)
            if watek:
                watek.join()
            else:
                self._budzik.wait(CO_ILE_S)

    def _zacznij(self, id_: str, z: dict) -> threading.Thread | None:
        """Call it with the lock: the job waits for it, so nobody sees it running before `_teraz` says so."""
        try:
            self.praca.zacznij("szukanie", f"Przeszukiwanie: {z['nazwa']}", partial(self._policz, id_, z))
        except Zajete:
            return None
        self._teraz = id_
        return self.praca.watek

    def _policz(self, id_: str, z: dict, praca: Praca) -> str:
        pola: dict = {}
        with self._zamek:
            stan = self._stan(id_)
        try:
            if not _jest_wynik(id_):  # it is there when the program ended right after writing it
                self._zmien(id_, stan="trwa", od=stan["od"] or zegar.teraz(), etap="Przygotowanie")
                przeszukaj(id_, z, self._stan(id_), praca, partial(self._zmien, id_), probny=self.probny)
            w = wynik(id_)
            pola = {
                "stan": "gotowe", "etap": "", "policzone": w["policzono"], "naglowek": w["werdykt"]["naglowek"],
                "finalistow": len(w["finalisci"]), "komunikat": None,
            }  # fmt: skip
        except Przerwane:
            pola = {
                "stan": "wstrzymane",
                "policzone": _zapisane(self._stan(id_)["policzone"], z["wszystkich"]),
            }
            self._nie_przed = time.monotonic() + ODDECH_S
            raise
        except BaseException as e:
            pola = {"stan": "blad", "komunikat": po_ludzku(e)}
            raise
        finally:
            with self._zamek:
                try:
                    if pola["stan"] == "gotowe" or not self._koniec:
                        self._zmien(id_, **pola)
                finally:
                    self._teraz = None
        shutil.rmtree(_plik(id_, "czesci"), ignore_errors=True)
        return id_


# --- one search


def _zapisane(policzone: int, n: int) -> int:
    """How many of the counted ones are surely on the disk, so that a break does not count them again."""
    return n if policzone >= n else policzone // TRANSZA * TRANSZA


class Wycinek:
    """A part of the progress bar, for a test that is only one step of a longer job."""

    def __init__(self, praca: Praca, postep: Callable[[str, float], None]) -> None:
        self._praca, self.postep = praca, postep

    @property
    def pula(self) -> Executor:
        return self._praca.pula

    def przerwana(self) -> bool:
        return self._praca.przerwana()


def przeszukaj(
    id_: str, z: dict, stan: dict, praca: Praca, zmien: Callable[..., None], *, probny: bool
) -> None:
    """Counts what is missing and writes the result. `zmien`: remembers how far it is."""
    from ..szukanie import prowadz, wybor

    zl, lata, konfiguracje = z["zlecenie"], _lata(z["lata"]), plan(id_)
    n, start = len(konfiguracje), time.monotonic()
    kod = skrot_zasad(_klocki([k.definicja for k in konfiguracje]))
    definicje = [k.definicja for k in konfiguracje]
    _sprawdz_ceny(z_obok(testy.zrodlo(lata.przesiew[0], lata.sprawdzian[1], probny=probny), definicje), zl["pary"], praca, probny)  # fmt: skip
    zrodlo = z_obok(testy.zrodlo(*lata.przesiew, probny=probny), definicje)
    odcisk = getattr(zrodlo, "odcisk", lambda _: "")
    slad = skrot([kod, WERSJA_SZUKANIA, [odcisk(p) for p in zl["pary"]]])
    if stan["slad"] not in (None, slad):
        shutil.rmtree(_plik(id_, "czesci"), ignore_errors=True)
        stan = {**stan, "od": zegar.teraz(), "policzone": 0, "sekundy": 0.0}
        zmien(
            komunikat="Ceny albo zasady liczenia zmieniły się w czasie przerwy, więc liczenie zaczęło się od nowa.",
            od=stan["od"], policzone=0,
        )  # fmt: skip
    gotowe = _zapisane(stan["policzone"], n)
    zmien(slad=slad, policzone=gotowe)
    # The bar is about this run alone: the estimate of what is left comes from its pace.
    kontrola, przesiew = z["udzialy"]
    kontrola, liczenie = kontrola * (gotowe < n), (przesiew - kontrola) * (n - gotowe) / n
    calosc = kontrola + liczenie + 1 - przesiew

    def pasek(etap: str, czesc: float) -> None:
        praca.postep(etap, czesc / calosc)
        zmien(pilne=False, sekundy=stan["sekundy"] + time.monotonic() - start)

    zrobione = [0.0, 0.0]  # of the guard and of the counting: they take turns, batch after batch

    def postep(etap: str, i: int, z_ilu: int) -> None:
        if etap == STRAZNIK:
            zrobione[0], tekst = i / z_ilu, f"Kontrola, czy strategie nie znają przyszłości: {i} z {z_ilu}"
            zmien(pilne=False, etap="Kontrola, czy strategie nie znają przyszłości")
        else:
            zrobione[1], tekst = max(0, i - gotowe) / max(1, n - gotowe), f"Przesiew: {i} z {n} konfiguracji"
            zmien(pilne=False, etap="Przesiew", policzone=i)
        pasek(tekst, kontrola * zrobione[0] + liczenie * zrobione[1])

    minuty = zl["limit"]["minuty"]
    koszty = Koszty(**zl["koszty"])
    x = prowadz.przesiej(
        konfiguracje, lata, koszty, zrodlo, licznik=testy._licznik(probny), dane=z["dane"], pula=praca.pula,
        folder=_plik(id_, "czesci"), postep=postep, przerwij=praca.przerwana,
        do_kiedy=None if minuty is None else zegar.teraz() + max(0.0, minuty * 60 - stan["sekundy"]),
    )  # fmt: skip
    policzone = konfiguracje[: x.policzone]
    zmien(etap="Sprawdzian finalistów", policzone=len(policzone))
    w = wybor.podsumuj(x, policzone, lata, ziarno=zl["ziarno"], ile=zl["finalistow"])
    notatka = None
    if w["finalisci"]:
        if "notatka" not in stan:  # after a break these very finalists would already be among the old ones
            stan = {**stan, "notatka": _notatka(id_, z, probny)}
            zmien(notatka=stan["notatka"])
        notatka = stan["notatka"]
        _sprawdzian(
            w["finalisci"], {k.nr: k for k in policzone}, zl, lata, int(stan["od"]), praca,
            lambda etap, i: pasek(f"Sprawdzian finalistów. {etap}", kontrola + liczenie + (1 - przesiew) * i),
            {"id": id_, "konfiguracji": len(policzone)}, probny=probny,
        )  # fmt: skip
    naglowek = wybor.werdykt(
        [f["werdykt"] for f in w["finalisci"]], planowano=n, policzono=len(policzone), lata=lata
    )
    zmien(sekundy=stan["sekundy"] + time.monotonic() - start)
    pliki.zapisz_json(
        _plik(id_, "wynik.json"),
        {
            "format": FORMAT, "id": id_, "nazwa": z["nazwa"], "kiedy": int(zegar.teraz()),
            "dane": testy.PROBNE if probny else "prawdziwe", "zlecenie": zl, "lata": z["lata"],
            "podstawy": [{"id": p["id"], "nazwa": p["nazwa"]} for p in z["podstawy"]], "planowano": n,
            "policzono": len(policzone), "werdykt": {"naglowek": naglowek, "notatka": notatka}, "przypadek": w["przypadek"],
            "finalisci": w["finalisci"], "konfiguracje": w["konfiguracje"], "kod_zasad": kod,
            "skroty_danych": dict(sorted(x.skroty_danych.items())),
        },
    )  # fmt: skip


def _sprawdz_ceny(zrodlo: Callable, pary: Iterable[str], praca: Praca, probny: bool) -> None:
    """Missing candles, also of the later years, are reported before a whole night is spent on the earlier ones."""
    praca.postep("Sprawdzam dane", 0.0)
    for p in () if probny else pary:
        zrodlo(p)
        if praca.przerwana():
            raise Przerwane("Przeszukiwanie wstrzymane.")


def _sprawdzian(
    finalisci: list[dict], konfiguracje: dict[int, Konfiguracja], zl: dict, lata: Lata, od: int, praca: Praca,
    pasek: Callable[[str, float], None], szukanie: dict, *, probny: bool,
) -> None:  # fmt: skip
    """The usual full test of the finalists on years the choice has not seen. Adds what came out to each of them.

    A test has one set of pairs, so finalists on other pairs get another test. Until they have their
    own p, they count in Holm's correction as p = 1.
    """
    grupy: dict[tuple[str, ...], list[dict]] = {}
    for f in finalisci:
        grupy.setdefault(konfiguracje[f["nr"]].pary, []).append(f)
    zlecone = [
        (_zlecony([konfiguracje[f["nr"]] for f in fs], zl, lata, probny=probny), fs) for fs in grupy.values()
    ]
    for i, (x, fs) in enumerate(zlecone):
        inne = {skrot_definicji(b.warianty[0]): 1.0 for y, _ in zlecone[i + 1 :] for b in y.badane}
        kawalek = Wycinek(praca, lambda etap, u, i=i: pasek(etap, (i + u) / len(zlecone)))  # type: ignore[misc]
        try:
            id_ = _gotowy(x, od, probny) or testy.wykonaj(
                x, kawalek, probny=probny, inne=inne, szukanie=szukanie
            )
        except CzytaPrzyszlosc as e:
            raise CzytaPrzyszlosc(f"Sprawdzian ({_wymien([b.nazwa for b in x.badane])}). {e}") from e
        w = {
            skrot_definicji(s["definicja"]): (nr, s) for nr, s in enumerate(wyniki.wczytaj(id_)["strategie"])
        }
        for f in fs:
            nr, s = w[skrot_definicji(konfiguracje[f["nr"]].definicja)]
            f |= {"wynik_id": id_, "wynik_nr": nr, "sprawdzian": _miara(s), "werdykt": s["werdykt"]}


def _zlecony(ks: Sequence[Konfiguracja], zl: dict, lata: Lata, *, probny: bool) -> testy.Zlecony:
    x = testy.przygotuj(
        {
            "strategie": [{**k.definicja, "nazwa": f"{k.definicja['nazwa']}, nr {k.nr}"} for k in ks],
            "pary": list(ks[0].pary), "od": czas.tekst_ny(lata.sprawdzian[0])[:10], "do": zl["do"], "koszty": zl["koszty"],
        },
        probny=probny,
    )  # fmt: skip
    # A day of an ordinary test starts at midnight UTC, and these years start in New York.
    u = replace(
        x.ustawienia,
        zakres=Zakres(x.ustawienia.zakres.pary, *lata.sprawdzian),
        okna=(lata.sprawdzian,),
        ziarno=zl["ziarno"],
    )
    return replace(x, ustawienia=u)


def _gotowy(x: testy.Zlecony, od: int, probny: bool) -> str | None:
    """The result of the same test made by this search before a break."""
    szukany = x.skrot(testy.PROBNE if probny else protokol.DANE)
    return next(
        (n["id"] for n in wyniki.lista() if n["zlecenie"] == szukany and (n["kiedy"] or 0) >= od), None
    )


def _miara(s: dict) -> dict:
    p = s["przedzial"]
    return {"n": s["n"], "srednia": s["srednia"], "dol": p["od"], "gora": p["do"], "trafnosc": s["trafne"]}


def _notatka(id_: str, z: dict, probny: bool) -> str | None:
    """Were the years of the final test looked at before? A verdict from such years is worth less."""
    od, do = z["lata"]["sprawdzian"]
    moje = {skrot_definicji(p["definicja"]) for p in z["podstawy"]}
    wpisy = testy._licznik(probny).wpisy()
    koniec = {w["nr"] for w in wpisy if w["typ"] == "koniec" and "blad" not in w["wynik"]}
    dawne = {
        w["zasady"]
        for w in wpisy
        if w["typ"] == "start" and w["nr"] in koniec and w["zasady"] in moje and w["dane"] == z["dane"]
        and w["zakres"]["od"] < do and w["zakres"]["do"] > od
    }  # fmt: skip
    ilu = 0
    for plik in _folder().glob("*/wynik.json"):
        try:
            w = wynik(plik.parent.name)
            a, b = w["lata"]["sprawdzian"]
            if (
                w["dane"] == (testy.PROBNE if probny else "prawdziwe")
                and w["id"] != id_
                and a < do
                and b > od
            ):
                ilu += len(w["finalisci"])
        except (BladUzytkownika, OSError, KeyError, TypeError, ValueError) as e:
            log.warning("Pomijam przeszukiwanie %s: %s", plik.parent.name, type(e).__name__)
    czesci = []
    if dawne:
        ktore = "tę strategię" if len(moje) == 1 else "te strategie" if dawne == moje else "część strategii"
        czesci.append(f"{ktore} testowano na nich już wcześniej")
    if ilu:
        czesci.append(f"sprawdzano na nich {ilu} {odmien(ilu, 'finalistę', 'finalistów', 'finalistów')}")
    if not czesci:
        return None
    return f"Lata sprawdzianu nie są całkiem świeże: {' i '.join(czesci)}. Traktuj werdykt ostrożniej, rozstrzyga sejf."


# --- what can be done with a result


def zapisz_strategie(w: dict, nr: object) -> str:
    """A finalist as a strategy of the user, with the same rules. Asked twice, gives the same one."""
    from ..szukanie import wybor

    f = next((f for f in w["finalisci"] if f["nr"] == nr), None)
    if f is None or isinstance(nr, bool):
        raise ZleSzukanie("Zapisać można tylko finalistę tego przeszukiwania.")
    d = next(k.definicja for k in plan(w["id"]) if k.nr == nr)
    znane = {x["definicja"]["nazwa"]: x for x in strategie.lista({})[0]}
    nazwa = f"{d['nazwa']}, nr {nr}"
    if (x := znane.get(nazwa)) and skrot_definicji({**x["definicja"], "warianty": []}) == skrot_definicji(
        {**d, "warianty": []}
    ):
        return x["id"]
    zdanie = (
        f"Znaleziona przez przeszukiwanie {dt.datetime.fromtimestamp(w['kiedy']):%d.%m.%Y}: nr {nr} z {w['policzono']}, "
        f"sprawdzian {wybor.slownie(tuple(w['lata']['sprawdzian']))}: {f['werdykt']}."
    )
    return strategie.zapisz(
        {**d, "nazwa": _wolne(nazwa, znane, "{} ({})"), "uzasadnienie": f"{d['uzasadnienie']} {zdanie}".strip()}
    )  # fmt: skip


KOLUMNY = ("Nr", "Strategia", "Co zmienione", "Pary", "Transakcje", "Średni R", "Przedział od", "Przedział do", "Trafność", "Dlaczego odrzucona")  # fmt: skip


def jako_csv(w: dict) -> str:
    """For a spreadsheet: semicolons and decimal commas, like the list of trades."""

    def pole(x: object) -> str:
        if x is None:
            return ""
        if isinstance(x, float):
            return f"{x:.5f}".replace(".", ",")
        t = ", ".join(x) if isinstance(x, list) else str(x)
        return f"'{t}" if t[:1] in ("=", "+", "-", "@") else t  # a name must not become a formula

    k, f = w["konfiguracje"], io.StringIO()
    pisz = csv.writer(f, delimiter=";", lineterminator="\r\n")
    pisz.writerow(KOLUMNY)
    for i in range(len(k["nr"])):
        nazwa = w["podstawy"][k["podstawa"][i]]["nazwa"]
        miary = [k[x][i] for x in ("n", "srednia", "dol", "gora", "trafnosc", "powod")]
        pisz.writerow([pole(x) for x in (k["nr"][i], nazwa, k["opis"][i], k["pary"][i], *miary)])
    return "\ufeff" + f.getvalue()
