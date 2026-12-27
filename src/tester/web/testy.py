"""What the screen „Test” starts: the same study as in docs/protokol.md, on the user's own choice."""

from __future__ import annotations

from dataclasses import dataclass

from .. import czas, protokol, sciezki
from ..badanie import Badana, Liczenie, Ustawienia, okna_lat, rozwin, zbadaj
from ..dane.jakosc import SKAZONE_OD
from ..licznik import Licznik, licznik_programu
from ..pracownik import Zrodlo
from ..przebieg import Przerwane, Zakres
from ..sejf import SEJF_OD
from ..silnik import Koszty
from ..silnik.koszty import SPREADY
from ..syntetyczne import Syntetyczne
from . import wyniki
from .praca import Praca

PROBNE = "syntetyczne"
OD, DO = "2009-09-25", "2021-01-08"  # the whole period with clean prices
PROBNE_OD, PROBNE_DO = "2012-01-02", "2018-01-01"
PROBNE_CENY = Syntetyczne(7, True, czas.z_utc(PROBNE_OD), czas.z_utc(PROBNE_DO))
LATA_NAUKI = 3
MIN_DNI = 180


__all__ = ["Przerwane"]


class ZlyTest(ValueError):
    pass


@dataclass(frozen=True)
class Zlecony:
    badane: tuple[Badana, ...]
    ustawienia: Ustawienia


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


def _koszty(x: dict | None) -> Koszty:
    x = x or {}
    spread = {**SPREADY, **{p: float(v) for p, v in (x.get("spread") or {}).items()}}
    if set(spread) != set(SPREADY):
        raise ZlyTest("Nieznana para w kosztach.")
    if (
        max(spread.values()) > 50
        or not 0 <= float(x.get("poslizg", 0.5)) <= 50
        or not 0 <= float(x.get("swap", 0.5)) <= 50
    ):
        raise ZlyTest("Koszty podaj w pipsach, od 0 do 50.")
    return Koszty(spread, float(x.get("poslizg", 0.5)), float(x.get("swap", 0.5)))


def przygotuj(z: dict, *, probny: bool) -> Zlecony:
    """Checks the order before anything is counted, so that a mistake costs no trial."""
    definicje = z.get("strategie") or []
    if not 1 <= len(definicje) <= 14:
        raise ZlyTest("Wybierz od 1 do 14 strategii.")
    pary = tuple(p for p in SPREADY if p in set(z.get("pary") or []))
    if not pary:
        raise ZlyTest("Wybierz co najmniej jedną parę.")
    mozliwy = zakres_mozliwy(probny)
    od, do = str(z.get("od") or mozliwy["od"]), str(z.get("do") or mozliwy["do"])
    try:
        t_od, t_do = czas.z_utc(od), czas.z_utc(do)
    except ValueError as e:
        raise ZlyTest("Podaj daty w postaci 2015-01-31.") from e
    if od < mozliwy["min"] or do > mozliwy["maks"]:
        raise ZlyTest(
            f"Daty muszą leżeć między {mozliwy['min']} a {mozliwy['maks']}. Późniejsze lata są w sejfie."
        )
    if t_do - t_od < MIN_DNI * 86400:
        raise ZlyTest("Wybierz co najmniej pół roku danych.")
    badane = tuple(rozwin(d, None if z.get("warianty") else []) for d in definicje)
    if len({b.nazwa for b in badane}) != len(badane):
        raise ZlyTest("Dwie wybrane strategie mają tę samą nazwę. Zmień jedną z nich.")
    okna: tuple[tuple[int, int], ...] = ((t_od, t_do),)
    if any(len(b.warianty) > 1 for b in badane):
        # The first years only teach which variant to choose; the result comes from the rest.
        okna = okna_lat(t_od, t_do, int(od[:4]) + LATA_NAUKI + (od[5:] > "01-05"))
        if not okna or okna[0][0] >= t_do:
            raise ZlyTest(f"Wybór wariantów potrzebuje co najmniej {LATA_NAUKI + 1} lat danych.")
    return Zlecony(badane, Ustawienia(Zakres(pary, t_od, t_do), okna, _koszty(z.get("koszty"))))


def zrodlo(z: Zlecony, *, probny: bool) -> Zrodlo:
    zakres = z.ustawienia.zakres
    if probny:
        return PROBNE_CENY
    return protokol.Prawdziwe(sciezki.dane(), max(czas.z_utc(OD), zakres.od - protokol.ROZGRZEWKA), zakres.do)


def wykonaj(z: Zlecony, praca: Praca, *, probny: bool) -> str:
    u = z.ustawienia
    dane = PROBNE if probny else protokol.DANE
    etapy = {
        "warianty": (0.0, "Strategie i warianty"),
        "koszty, losowe wejścia i wkład klocków": (0.5, "Koszty, losowe wejścia i wkład klocków"),
    }

    def postep(etap: str, i: int, n: int) -> None:
        start, nazwa = etapy.get(etap, (0.0, etap))
        praca.postep(f"{nazwa}: {i} z {n} par", start + 0.5 * i / n)

    zr = zrodlo(z, probny=probny)
    praca.postep("Sprawdzam dane", 0.0)
    if isinstance(zr, protokol.Prawdziwe):
        for p in u.zakres.pary:  # missing candles are reported before the trial is counted
            zr(p)
    licz = Liczenie(
        u, zr, licznik=_licznik(probny), dane=dane, pula=praca.pula, postep=postep, przerwij=praca.przerwana
    )
    praca.postep(f"Strategie i warianty: 0 z {len(u.zakres.pary)} par", 0.02)
    w = zbadaj(z.badane, u, licz, wyniki.rodzina(dane))
    return wyniki.zapisz(
        {
            **w,
            "badane": [
                {"nazwa": b.nazwa, "warianty": list(b.warianty), "opisy": list(b.opisy)} for b in z.badane
            ],
        }
    )


def _licznik(probny: bool) -> Licznik:
    # Trials on made-up prices say nothing about markets, so they have a counter of their own.
    return Licznik(sciezki.wyniki() / "probne") if probny else licznik_programu()


def proby(probny: bool) -> dict:
    l = _licznik(probny)
    return {"proby": l.proby(), "przebiegi": l.przebiegi()}
