"""What the screen „Test” starts: the same study as in docs/protokol.md, on the user's own choice."""

from __future__ import annotations

import datetime as dt
import pickle
import re
import shutil
import time
from collections.abc import Callable
from concurrent.futures import Executor
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .. import czas, protokol, sciezki, zegar
from ..badanie import STRAZNIK, Badana, Liczenie, Ustawienia, _dodatkowe, okna_lat, zbadaj
from ..bledy import BladUzytkownika
from ..dane.jakosc import SKAZONE_OD
from ..licznik import PROBY, Licznik, _klocki, licznik_programu
from ..obok import z_obok
from ..pracownik import Zrodlo
from ..przebieg import Przerwane, Zakres
from ..sejf import SEJF_OD, skrot_definicji
from ..silnik import Koszty
from ..silnik.koszty import SPREADY
from ..strategia import wczytaj
from ..syntetyczne import Syntetyczne
from ..wersja import skrot_zasad, wersja_metody
from . import czas_testu, strategie, wyniki
from .praca import Praca

PROBNE = wyniki.PROBNE
OD, DO = "2009-09-25", "2021-01-08"  # the whole period with clean prices
PROBNE_OD, PROBNE_DO = "2012-01-02", "2018-01-01"
PROBNE_CENY = Syntetyczne(7, True, czas.z_utc(PROBNE_OD), czas.z_utc(PROBNE_DO))
LATA_NAUKI = 3
MIN_DNI = 180
MAKS_STRATEGII = 60  # all the shipped ones fit in one test
MIN_SPREAD, MAKS_KOSZT = 0.1, 50
CZESCIOWE_DNI = 14  # an interrupted test can be taken up again for so long


__all__ = ["Przerwane"]


class ZlyTest(BladUzytkownika):
    pass


@dataclass(frozen=True)
class Zlecony:
    badane: tuple[Badana, ...]
    ustawienia: Ustawienia

    def skrot(self, dane: str) -> str:
        """The same as in the header of its result."""
        u = self.ustawienia
        return wyniki.zlecenie(
            [list(b.warianty) for b in self.badane],
            {"zakres": u.zakres.slownik(), "okna": [list(o) for o in u.okna], "koszty": u.koszty.slownik(),
             "ile_losowych": u.ile_losowych, "ziarno": u.ziarno, "dane": dane, "metoda": wersja_metody()},
        )  # fmt: skip


def zakres_mozliwy(probny: bool) -> dict:
    if probny:
        return {"od": PROBNE_OD, "do": PROBNE_DO, "min": PROBNE_OD, "maks": PROBNE_DO}
    return {
        "od": OD,
        "do": DO,
        "min": OD,
        "maks": czas.tekst_ny(SEJF_OD)[:10],
        "skazone_od": czas.tekst_ny(SKAZONE_OD)[:10],
    }


def dzien_pl(iso: str) -> str:
    return ".".join(reversed(iso.split("-")))


# --- the order


def _slownik(x: object, co: str) -> dict:
    if not isinstance(x, dict):
        raise ZlyTest(f"{co}: zły zapis.")
    return x


def _pipsy(x: object, nazwa: str, pole: str, od: float = 0) -> float:
    # Not a number and infinity fail the comparison too.
    if not isinstance(x, int | float) or isinstance(x, bool) or not od <= x <= MAKS_KOSZT:
        zakres = f"od {od} do {MAKS_KOSZT}".replace(".", ",")
        raise ZlyTest(f"{nazwa}: wpisz liczbę pipsów {zakres}, na przykład 1,2.", pole)
    return float(x)


def _koszty(x: object) -> Koszty:
    x = _slownik(x, "Koszty")
    spread = _slownik(x.get("spread", {}), "Spread")
    for p in spread:
        if p not in SPREADY:
            raise ZlyTest(f"Nieznana para w kosztach: {str(p)[:20]}.", "pary")
    # A verdict without costs would mean nothing, and it would open the vault.
    moj = {
        p: _pipsy(spread.get(p, v), f"Spread {p}", f"koszty.spread.{p}", MIN_SPREAD)
        for p, v in SPREADY.items()
    }
    zwykle = Koszty()
    return Koszty(
        moj,
        _pipsy(x.get("poslizg", zwykle.poslizg), "Poślizg", "koszty.poslizg"),
        _pipsy(x.get("swap", zwykle.swap), "Swap za noc", "koszty.swap"),
    )


def _dzien(z: dict, klucz: str, domyslny: str) -> str:
    """A missing key means the usual range. An empty or wrong text never does: the trial stays for good."""
    if klucz not in z:
        return domyslny
    x, nazwa = z[klucz], f"Data „{klucz.capitalize()}”"
    if not isinstance(x, str) or not x.strip():
        raise ZlyTest(f"{nazwa} jest pusta. Wpisz dzień, na przykład {dzien_pl(domyslny)}.", klucz)
    t = x.strip()
    if m := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", t):
        t = f"{m[3]}-{m[2]:0>2}-{m[1]:0>2}"
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", t):
            raise ValueError
        dt.date.fromisoformat(t)
    except ValueError:
        raise ZlyTest(
            f"{nazwa} musi być dniem w postaci {dzien_pl(domyslny)}, który jest w kalendarzu.", klucz
        ) from None
    return t


def _zakres_dat(z: dict, probny: bool) -> tuple[str, str]:
    m = zakres_mozliwy(probny)
    od, do = _dzien(z, "od", m["od"]), _dzien(z, "do", m["do"])
    zakres = f"Daty muszą leżeć między {dzien_pl(m['min'])} a {dzien_pl(m['maks'])}."
    for klucz, x in (("od", od), ("do", do)):
        if x < m["min"]:
            raise ZlyTest(f"{zakres} Wcześniej nie ma cen.", klucz)
        if x > m["maks"]:
            raise ZlyTest(zakres + ("" if probny else " Późniejsze lata są w sejfie."), klucz)
    if do <= od:
        raise ZlyTest("Data „Do” musi być późniejsza niż data „Od”.", "do")
    if czas.z_utc(do) - czas.z_utc(od) < MIN_DNI * 86400:
        raise ZlyTest("Wybierz co najmniej pół roku danych.", "do")
    return od, do


def przygotuj(z: dict, *, probny: bool) -> Zlecony:
    """Checks the order before anything is counted, so that a mistake costs no trial."""
    definicje = z.get("strategie")
    if not isinstance(definicje, list) or not 1 <= len(definicje) <= MAKS_STRATEGII:
        raise ZlyTest(f"Wybierz od 1 do {MAKS_STRATEGII} strategii.")
    podane = z.get("pary")
    pary = tuple(p for p in SPREADY if isinstance(podane, list) and p in podane)
    if not pary:
        raise ZlyTest("Wybierz co najmniej jedną parę.", "pary")
    od, do = _zakres_dat(z, probny)
    koszty = _koszty(z.get("koszty", {}))
    badane = tuple(_badana(d, bool(z.get("warianty"))) for d in definicje)
    if len({b.nazwa for b in badane}) != len(badane):
        raise ZlyTest("Dwie wybrane strategie mają tę samą nazwę. Zmień jedną z nich.")
    t_od, t_do = czas.z_utc(od), czas.z_utc(do)
    okna: tuple[tuple[int, int], ...] = ((t_od, t_do),)
    if any(len(b.warianty) > 1 for b in badane):
        # The first years only teach which variant to choose; the result comes from the rest.
        rok = int(od[:4]) + LATA_NAUKI + (od[5:] > "01-05")
        okna = okna_lat(t_od, t_do, rok)
        if not okna or okna[0][0] >= t_do:
            raise ZlyTest(
                f"Przy wyborze wariantów pierwsze lata ({LATA_NAUKI} albo więcej) służą tylko do nauki, a wynik liczy się tu od 01.01.{rok}. "
                "Ustaw „Do” na późniejszy dzień, najlepiej co najmniej rok później.", "do",
            )  # fmt: skip
    return Zlecony(badane, Ustawienia(Zakres(pary, t_od, t_do), okna, koszty))


def _badana(d: object, z_wariantami: bool) -> Badana:
    try:
        return strategie.pelna(d, None if z_wariantami else [])[1]
    except strategie.ZlaStrategia as e:
        nazwa = d.get("nazwa") if isinstance(d, dict) else None
        raise ZlyTest(f"Strategia „{nazwa or 'bez nazwy'}”: {e}", getattr(e, "pole", None)) from e


# --- what the test would cost


def podglad(z: dict, *, probny: bool, procesy: int | None = None) -> dict:
    """How much the trial counter would grow and how long it would take. Starts nothing.

    With variants the checks without one block depend on which variants win, so the number is the
    highest possible one and `najmniej` the lowest.
    """
    x = przygotuj(z, probny=probny)
    dane = PROBNE if probny else protokol.DANE
    skrot = x.skrot(dane)
    juz = next((n["id"] for n in wyniki.lista() if n["zlecenie"] == skrot), None)
    najmniej, najwiecej = _nowe_proby(x, _licznik(probny))
    if juz and not najmniej:  # counted here before, so the same variants win and nothing new is tried
        najwiecej = 0
    razy = czas_testu.poprawka_komputera()
    ile = _szacunek(x, procesy, len(_gotowe_pary(skrot)), probny=probny) * (razy or 1.0)
    return {
        "nowe_proby": najwiecej, "najmniej": najmniej, "warianty": sum(len(b.warianty) for b in x.badane),
        "strategie": len(x.badane), "juz_liczony": juz, "sekund": round(ile), "pierwszy_szacunek": razy is None,
        "uwagi": [f"{b.nazwa}: {u}" for b in x.badane for u in strategie.uwagi(b)],
    }  # fmt: skip


def _szacunek(x: Zlecony, procesy: int | None, gotowe_pary: int = 0, *, probny: bool) -> float:
    return czas_testu.szacunek(x, _swiece_od(x.ustawienia.zakres.od, probny=probny), procesy, gotowe_pary)


def _nowe_proby(x: Zlecony, licznik: Licznik) -> tuple[int, int]:
    u = x.ustawienia
    zakres = u.zakres.slownik()
    byly = {
        (w["zasady"], w["kod_zasad"])
        for w in licznik.wpisy()
        if w["typ"] == "start" and w["rodzaj"] in PROBY and w["zakres"] == zakres
    }

    def nowe(definicje: list[dict]) -> set[tuple[str, str]]:
        pelne = [wczytaj(d, ablacja=True).slownik() for d in definicje]
        return {(skrot_definicji(d), skrot_zasad(_klocki(d))) for d in pelne} - byly

    pusty = {"wariant": np.empty(0, int), "para": np.empty(0, "U6"), "wejscie_t": np.empty(0, np.int64)}
    na_pewno: set[tuple[str, str]] = set()
    moze: set[tuple[str, str]] = set()
    najmniej = 0
    for b in x.badane:
        na_pewno |= nowe(list(b.warianty))
        # The list of checks comes from the study itself, so the two cannot drift apart.
        bez = [
            nowe([p.definicja for _, rodzaj, p in _dodatkowe(d, pusty, i, u) if rodzaj in PROBY])
            for i, d in enumerate(b.warianty)
        ]
        if len(bez) == 1:
            na_pewno |= bez[0]
        else:
            moze = moze.union(*bez)
            najmniej += min(len(y - na_pewno) for y in bez)
    return len(na_pewno) + (najmniej if len(x.badane) == 1 else 0), len(na_pewno | moze)


# --- the run


def _swiece_od(od: int, *, probny: bool) -> int:
    """The first candle of a test: earlier ones than its range warm up the indicators."""
    return PROBNE_CENY.od if probny else max(czas.z_utc(OD), od - protokol.ROZGRZEWKA)


def zrodlo(od: int, do: int, *, probny: bool) -> Zrodlo:
    """Candles of a test with this range, with the earlier ones that warm up the indicators."""
    if probny:
        return PROBNE_CENY
    return protokol.Prawdziwe(sciezki.dane(), _swiece_od(od, probny=False), do)


def _korzen_czesciowych() -> Path:
    return sciezki.wyniki() / "czesciowe"


def _gotowe_pary(skrot: str) -> set[str]:
    """Pairs that an interrupted run of the same test has already checked."""
    return {p.name.partition("-")[0] for p in (_korzen_czesciowych() / skrot).glob("*.pkl")}


def _czesciowe(skrot: str) -> Path:
    """Finished pairs of an interrupted test. Old ones go: nobody will come back for them."""
    korzen = _korzen_czesciowych()
    for p in korzen.iterdir() if korzen.exists() else ():
        if p.name != skrot and p.stat().st_mtime < zegar.teraz() - CZESCIOWE_DNI * 86400:
            shutil.rmtree(p, ignore_errors=True)
    return korzen / skrot


class Pasek(Protocol):
    """What a test needs from `Praca`; it may also be only one step of a longer job."""

    @property
    def pula(self) -> Executor: ...
    @property
    def postep(self) -> Callable[[str, float], None]: ...
    def przerwana(self) -> bool: ...


def wykonaj(
    z: Zlecony, praca: Pasek, *, probny: bool, inne: dict[str, float] | None = None, szukanie: dict | None = None
) -> str:  # fmt: skip
    """`inne`: p of strategies that wait for a test of their own, by fingerprint; they already count in Holm's
    correction. `szukanie`: the search that chose these strategies, written into the result."""
    u = z.ustawienia
    dane = PROBNE if probny else protokol.DANE
    etapy = {
        STRAZNIK: (0.02, 0.6, "Kontrola, czy strategia nie zna przyszłości: {} z {}"),
        "warianty": (0.62, 0.13, "Strategie i warianty: {} z {} par"),
        "koszty, losowe wejścia i wkład klocków": (0.75, 0.25, "Koszty, losowe wejścia i wkład klocków: {} z {} par"),
    }  # fmt: skip

    def postep(etap: str, i: int, n: int) -> None:
        start, ile, opis = etapy[etap]
        praca.postep(opis.format(i, n), start + ile * i / n)

    zr = z_obok(zrodlo(u.zakres.od, u.zakres.do, probny=probny), (w for b in z.badane for w in b.warianty))
    praca.postep("Sprawdzam dane", 0.0)
    if not probny:
        for p in u.zakres.pary:  # missing candles are reported before the trial is counted
            zr(p)
            if praca.przerwana():
                raise Przerwane("Test przerwany.")
    folder = _czesciowe(z.skrot(dane))
    licz = Liczenie(
        u, zr, licznik=_licznik(probny), dane=dane, pula=praca.pula, folder=folder, postep=postep, przerwij=praca.przerwana,
    )  # fmt: skip
    praca.postep("Kontrola, czy strategia nie zna przyszłości", 0.02)
    rodzina = wyniki.rodzina(dane)
    rodzina |= {s: max(p, rodzina.get(s, 0.0)) for s, p in (inne or {}).items()}
    try:
        w = zbadaj(z.badane, u, licz, rodzina)
    except (pickle.UnpicklingError, EOFError) as e:
        shutil.rmtree(folder, ignore_errors=True)
        raise ZlyTest(
            "Zapisane wcześniej części tego testu były uszkodzone i zostały usunięte. Uruchom test jeszcze raz."
        ) from e
    id_ = wyniki.zapisz(
        {
            **w,
            "badane": [
                {"nazwa": b.nazwa, "warianty": list(b.warianty), "opisy": list(b.opisy)} for b in z.badane
            ],
            **({"szukanie": szukanie} if szukanie else {}),
        }
    )
    shutil.rmtree(folder, ignore_errors=True)
    return id_


def wykonaj_i_zmierz(z: Zlecony, praca: Praca, *, probny: bool) -> str:
    """A test ordered on its own. How long it took makes the next estimates better."""
    # What is left of an interrupted test is quick, and would teach that whole tests are.
    dokonczenie = bool(_gotowe_pary(z.skrot(PROBNE if probny else protokol.DANE)))
    ile, start = _szacunek(z, praca.procesy, probny=probny), time.monotonic()
    id_ = wykonaj(z, praca, probny=probny)
    if not dokonczenie:
        czas_testu.zapamietaj(ile, time.monotonic() - start)
    return id_


def _licznik(probny: bool) -> Licznik:
    # Trials on made-up prices say nothing about markets, so they have a counter of their own.
    return Licznik(sciezki.wyniki() / "probne") if probny else licznik_programu()


_POLICZONE: dict[bool, tuple[tuple, dict]] = {}


def proby(probny: bool) -> dict:
    """Asked every second by the open page, so it is counted again only when the history has changed."""
    l = _licznik(probny)
    slad = (str(l.historia.plik), l.historia.slad())
    if (znane := _POLICZONE.get(probny)) and znane[0] == slad:
        return dict(znane[1])
    w = {"proby": l.proby(), "przebiegi": l.przebiegi()}
    _POLICZONE[probny] = slad, w
    return dict(w)
