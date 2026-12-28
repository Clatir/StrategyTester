"""The screen „Dane”: what is stored, what is missing, the key and the download."""

from __future__ import annotations

import datetime as dt
import logging
import re
from collections.abc import Callable

from .. import klucz, pliki, sciezki, zegar
from ..bledy import BladUzytkownika
from ..czas import z_utc
from ..dane import makro, przeglad
from ..dane.eodhd import LIMIT_DOBOWY, MAKS_DNI, KlientEODHD, LicznikWywolan
from ..dane.magazyn import Magazyn, Zakres, ostatnie_zamkniecie
from ..przebieg import Przerwane
from ..silnik.koszty import SPREADY
from .bledy import ZROZUMIALE, po_ludzku
from .praca import Praca

log = logging.getLogger(__name__)
M1_OD, H1_OD = "2009-09-01", "2020-09-01"


class ZleDane(BladUzytkownika):
    pass


def _limit() -> LicznikWywolan:
    return LicznikWywolan(sciezki.dane() / "limit_eodhd.json")


def _data(t: int) -> str:
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%d")


def _czesc[T](f: Callable[[], T], zamiast: T) -> tuple[T, str | None]:
    """One part of the screen. When it fails, the others still show."""
    try:
        return f(), None
    except (*ZROZUMIALE, OSError) as e:
        log.warning("Ekran „Dane”: %s", type(e).__name__)
        return zamiast, po_ludzku(e)


def _para(para: str, stan: dict | None) -> dict:
    m = Magazyn(sciezki.dane())
    pok, blad = _czesc(lambda: m.pokrycie(para), list[Zakres]())
    do = ostatnie_zamkniecie(zegar.teraz())
    braki, blad_brakow = _czesc(lambda: list(m.braki(para, z_utc(M1_OD), do, 3650)), list[Zakres]())
    return {
        "para": para, "pobrane": [[_data(z.od), _data(z.do)] for z in _scal(pok)], "stan": stan,
        "brakuje": [[_data(z.od), _data(z.do)] for z in braki],
        "brakuje_dni": sum(-(-(z.do - z.od) // 86400) for z in braki), "blad": blad or blad_brakow,
    }  # fmt: skip


def _makro() -> dict[str, str]:
    """Last day of every series of yields and reports; empty when any of them is missing."""
    f = sciezki.dane() / "makro"
    pliki_ = {n: f / f"{n}.csv" for n in makro.NAZWY}
    if not all(p.exists() for p in pliki_.values()):
        return {}
    return {n: pliki.czytaj_tekst(p).splitlines()[-1].split(";")[0] for n, p in pliki_.items()}


def ekran(probny: bool) -> dict:
    stany, blad_stanu = (
        ({}, None) if probny else _czesc(lambda: przeglad.stan_par(sciezki.dane()), dict[str, dict]())
    )
    jest, blad_klucza = _czesc(lambda: klucz.odczytaj() is not None, True)
    wywolania, blad_limitu = _czesc(lambda: _limit().zuzyte(), LIMIT_DOBOWY)
    stopy, blad_makro = ({}, None) if probny else _czesc(_makro, dict[str, str]())
    pusta: dict = {"pobrane": [], "stan": None, "brakuje": [], "brakuje_dni": 0, "blad": None}
    return {
        "pary": [{"para": p, **pusta} if probny else _para(p, stany.get(p)) for p in SPREADY],
        "klucz": jest, "blad_klucza": blad_klucza, "wywolania": wywolania, "limit": LIMIT_DOBOWY, "blad_limitu": blad_limitu,
        "blad_stanu": blad_stanu, "makro": stopy, "blad_makro": blad_makro, "folder": str(sciezki.dane()),
    }  # fmt: skip


def _scal(pok: list[Zakres]) -> list[Zakres]:
    w: list[Zakres] = []
    for z in pok:
        if w and z.od <= w[-1].do:
            w[-1] = Zakres(w[-1].od, max(w[-1].do, z.do))
        else:
            w.append(z)
    return w


def sprawdz_i_zapisz_klucz(podany: object) -> None:
    k = str(podany or "").strip()
    if not re.fullmatch(r"[\w.-]{8,200}", k, re.ASCII):
        raise ZleDane("To nie wygląda na klucz EODHD. Skopiuj go jeszcze raz ze swojego konta.", "klucz")
    sroda = int(zegar.teraz()) // 86400 * 86400
    sroda -= ((sroda // 86400 + 1) % 7 or 7) * 86400  # last Wednesday that has ended
    KlientEODHD(k, _limit(), proby=1, limit_s=20).pobierz("EURGBP", "M1", sroda, sroda + 86400)
    klucz.zapisz(k)


def pary_do_pobrania(podane: object) -> list[str]:
    if podane is None:
        return list(SPREADY)
    pary = [p for p in SPREADY if isinstance(podane, list) and p in podane]
    if not pary:
        raise ZleDane("Zaznacz co najmniej jedną parę.", "pary")
    return pary


def pobierz(praca: Praca, pary: list[str]) -> None:
    m, k = Magazyn(sciezki.dane()), KlientEODHD(klucz.odczytaj(), _limit(), czekaj=praca.czekaj)
    do = ostatnie_zamkniecie(zegar.teraz())
    for nazwa, interwal, od, start, ile in (
        ("świece M1", "M1", M1_OD, 0.0, 0.7),
        ("świece H1 do kontroli", "H1", H1_OD, 0.7, 0.1),
    ):

        def postep(
            i: int, n: int, para: str, *, nazwa: str = nazwa, start: float = start, ile: float = ile
        ) -> None:
            praca.postep(f"Pobieram {nazwa}: {para}, {i} z {n}", start + ile * i / n)

        praca.postep(f"Pobieram {nazwa}", start)
        m.pobierz_braki(k, pary, z_utc(od), do, interwal, MAKS_DNI[interwal], postep, praca.przerwana)
        if praca.przerwana():
            raise Przerwane("Przerwano.")
    praca.postep("Sprawdzam jakość i szukam luk", 0.8)
    # The comparison of three pairs needs all of them, also those that were already here.
    wszystkie = [p for p in SPREADY if m.pokrycie(p)]
    przeglad.przejrzyj(sciezki.dane(), wszystkie, do, praca.pula)


def pobierz_makro(praca: Praca) -> None:
    zrobione = 0

    def postep(tekst: str) -> None:
        nonlocal zrobione
        zrobione += 1
        praca.postep(f"Pobrane: {tekst}", zrobione / len(makro.NAZWY))
        if praca.przerwana():
            raise Przerwane("Przerwano.")

    praca.postep("Pobieram stopy procentowe i raporty COT", 0)
    makro.pobierz(sciezki.dane(), postep=postep)
