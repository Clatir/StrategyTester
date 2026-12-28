"""Candles around one trade, with the trailing stop the engine really used."""

from __future__ import annotations

import json
from dataclasses import replace
from functools import lru_cache

import numpy as np

from .. import czas, sciezki
from ..bledy import BladUzytkownika
from ..dane.dostep import wczytaj as wczytaj_m1
from ..dane.magazyn import BrakDanych, Magazyn
from ..obok import z_obok
from ..sejf import SEJF_OD
from ..silnik import Wyjscia
from ..strategia import Rynek, wczytaj, zbuduj
from ..swiece import INTERWALY, DaneM1, Swiece, zloz
from . import testy

DLUGI = 400  # most candles in the first view of a trade
MAKS_SWIEC = 2000  # on each side, when the user moves along the chart
KROKI = {**INTERWALY, "W1": czas.TYDZIEN}


class ZlyWykres(BladUzytkownika):
    pass


@lru_cache(2)
def _probne(para: str) -> DaneM1:
    return testy.PROBNE_CENY(para)


def _m1(para: str, od: int, do: int, probny: bool) -> DaneM1:
    if probny:
        return _probne(para).do(do)
    m = Magazyn(sciezki.dane())
    koniec = max((z.do for z in m.pokrycie(para)), default=do)
    # The candles after the trade are only a background; they must not ask for the vault or for a download.
    return wczytaj_m1(m, para, max(od, czas.z_utc(testy.OD)), min(do, koniec, SEJF_OD))


def tygodniowe(m1: DaneM1) -> Swiece:
    """Weeks from Sunday 17:00 to Friday 17:00 New York time, built from the daily candles."""
    d = zloz(m1, "D")
    if not len(d):
        return d
    nr = czas.numer_tygodnia_fx(d.t)
    poz = np.flatnonzero(np.r_[True, nr[1:] != nr[:-1]])
    konce = np.r_[poz[1:], len(nr)] - 1
    lokalny = (nr[poz] * 7 - 3) * czas.DOBA - czas.PRZESUNIECIE_DOBY
    t, znane = czas.z_lokalnego(lokalny), czas.z_lokalnego(lokalny + 5 * czas.DOBA)
    h, l = np.maximum.reduceat(d.h, poz), np.minimum.reduceat(d.l, poz)
    w = replace(
        d, interwal="W1", t=t, znane=znane, o=d.o[poz], h=h, l=l, c=d.c[konce], n=np.add.reduceat(d.n, poz), h_t=t, l_t=t,
    )  # fmt: skip
    # As with every candle: known only after its close, and never built from a cut first week.
    cale = np.flatnonzero((znane <= m1.wiedza_do) & (t >= m1.wiedza_od))
    return w.okno(int(t[cale[0]]), int(t[cale[-1]]) + 1) if len(cale) else w.pierwsze(0)


def _swiece(m1: DaneM1, interwal: str) -> Swiece:
    return tygodniowe(m1) if interwal == "W1" else zloz(m1, interwal)


def _kalendarzowo(swiec: int, krok: int) -> int:
    """Time that surely holds so many candles in spite of weekends."""
    return swiec * krok * 7 // 5 + 4 * czas.DOBA


def _pierwszy_widok(x: dict, krok: int) -> tuple[int, int]:
    poczatek = min(
        [x["sygnal_t"], *(p[1] for w in x["warunki"] if w["rola"] != "kontekst" for p in w["punkty"])]
    )
    do = x["wyjscie_t"] + 25 * krok
    # The older end gives way: the trade itself always stays in view.
    return max(poczatek - 40 * krok, do - DLUGI * krok - 3 * czas.DOBA), do


def _przesuniety(x: dict, interwal: str, przed: int, po: int, probny: bool) -> Swiece:
    """Exactly `przed` candles before the one with the entry and `po` after the one with the exit."""
    krok = KROKI[interwal]
    do = x["wyjscie_t"] + _kalendarzowo(po + 1, krok)
    wstecz = _kalendarzowo(przed + 1, krok)
    najwczesniej = czas.z_utc(testy.OD)
    while True:
        od = x["wejscie_t"] - wstecz
        s = _swiece(_m1(x["para"], od, do, probny), interwal)
        a, b = (int(i) - 1 for i in np.searchsorted(s.t, [x["wejscie_t"], x["wyjscie_t"]], side="right"))
        # Whole days can be missing, so the first guess may be too short.
        if a >= przed or od <= najwczesniej or probny:
            return s._wytnij(max(0, a - przed), b + po + 1)
        wstecz *= 2


@lru_cache(32)
def _wyjscia(definicja: str, para: str, od: int, do: int, probny: bool) -> Wyjscia:
    d = json.loads(definicja)
    m1 = z_obok(testy.zrodlo(od, do, probny=probny), [d])(para).do(do)
    return zbuduj(wczytaj(d), Rynek(m1)).wyjscia


def _kroczacy(w: dict, s: dict, x: dict, probny: bool) -> list[list]:
    """[moment, level] of the stop from the entry to the exit, each level from the moment it was known.

    The same candles as in the test, because an average remembers where its data began. Where the
    trailing level is worse than the first SL, the engine keeps the first one, and so does this list.
    """
    d = s["warianty"][x["wariant"]]["definicja"]
    strategia = wczytaj(d)
    z_sygnalu = strategia.sygnal.klocek.wyjscia and strategia.tp["typ"] == "sygnal"
    if strategia.sl["typ"] in ("sygnal", "atr") and not z_sygnalu:
        return []  # most strategies have none, and finding out from the plan takes seconds
    wy = _wyjscia(json.dumps(d, sort_keys=True), x["para"], w["zakres"]["od"], w["zakres"]["do"], probny)
    k, sl = x["kier"], x["sl"]
    poziomy = wy.sl_long if k > 0 else wy.sl_short
    if not np.isfinite(poziomy).any():
        return []
    a, b = (int(i) for i in np.searchsorted(wy.znane, [x["wejscie_t"], x["wyjscie_t"]], side="right"))
    lista = [[x["wejscie_t"], sl]]
    for j in range(max(a - 1, 0), b):
        cena = float(poziomy[j]) if k * (poziomy[j] - sl) > 0 else sl
        if cena != lista[-1][1]:
            lista.append([max(int(wy.znane[j]), x["wejscie_t"]), round(cena, 6)])
    if len(lista) > 1 and lista[1][0] == lista[0][0]:
        del lista[0]
    return lista


def wykres(
    w: dict, s: dict, x: dict, interwal: str = "", przed: int | None = None, po: int | None = None, *, probny: bool
) -> dict:  # fmt: skip
    syg = next(z for z in x["warunki"] if z["rola"] == "sygnal")
    interwal = interwal or syg["interwal"]
    if interwal not in KROKI:
        raise ZlyWykres(f"Nie ma takiego interwału. Wybierz jeden z: {', '.join(KROKI)}.", "interwal")
    if przed is None and po is None:
        od, do = _pierwszy_widok(x, KROKI[interwal])
        sw = _swiece(_m1(x["para"], od - 5 * czas.DOBA, do, probny), interwal)
        sw = sw._wytnij(int(np.searchsorted(sw.t, od)), len(sw))
    else:
        for nazwa, ile in (("przed", przed), ("po", po)):
            if ile is not None and not 0 <= ile <= MAKS_SWIEC:
                raise ZlyWykres(f"Liczba świec musi być od 0 do {MAKS_SWIEC}.", nazwa)
        sw = _przesuniety(x, interwal, przed or 0, po or 0, probny)
    try:
        kroczacy = _kroczacy(w, s, x, probny)
    except BrakDanych:  # the chart itself needs fewer candles than the whole test
        kroczacy = []
    return {
        "transakcja": x, "interwal": interwal, "pip": sw.pip, "kroczacy": kroczacy, "strefa_pl": (czas.lokalny(sw.t, "Europe/Warsaw") - czas.lokalny(sw.t)).tolist(),
        "swiece": {"t": sw.t.tolist(), "znane": sw.znane.tolist(), **{k: getattr(sw, k).round(6).tolist() for k in "ohlc"}},
    }  # fmt: skip
