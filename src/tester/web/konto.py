"""How often an account reaches its target before a limit, from the closed trades of a finished result.

It reads no prices and checks no rule on them, so it is not a trial and writes nothing.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from math import ceil
from sys import float_info
from typing import Any, NamedTuple

import numpy as np

from .. import ocena
from .. import statystyka as st
from ..bledy import BladUzytkownika
from ..czas import DOBA, TYDZIEN, lokalny, numer_doby_fx, numer_tygodnia_fx

PODEJSC = 4000  # one attempt: from the starting balance to the target or to a broken limit
PORCJA = 250  # of attempts; all at once they do not fit in the cache of the processor
TYGODNI = 104  # of an attempt without a deadline
RYZYKA = (0.25, 0.5, 1.0, 2.0)  # per cent, shown next to the user's own
MALO_STRAT = 3  # when so few usual losses reach a limit, positions still open may decide about it
TOL = 1e-6  # in R
NOWY_JORK, POLSKA = "nowy_jork", "polska"
KONCE = ("cel", "dzienny", "calkowity", "nic")


class ZleKonto(BladUzytkownika):
    pass


@dataclass(frozen=True)
class Zasady:
    """Rules of an account, in per cent of the starting balance. The risk is a constant part of it too."""

    ryzyko: float
    cel: float
    dzienny: float | None
    calkowity: float
    podaza: bool
    dni_handlu: int
    termin: int | None
    doba: str


class Dni(NamedTuple):
    """Every day of the test in R: weeks by days, Sunday to Saturday, also the empty ones."""

    zmiana: np.ndarray
    dol: np.ndarray  # lowest balance of the day against the one at its start, never above 0
    gora: np.ndarray
    wejscia: np.ndarray  # whether anything was opened


# --- the rules from the screen


def _liczba(z: dict, pole: str, od: float, do: float, tekst: str) -> float:
    x = z.get(pole)
    # Not a number and infinity fail the comparison too.
    if not isinstance(x, int | float) or isinstance(x, bool) or not od <= x <= do:
        raise ZleKonto(tekst, pole)
    return float(x)


def _calkowita(z: dict, pole: str, od: int, do: int, tekst: str) -> int | None:
    if z.get(pole) is None:
        return None
    x = _liczba(z, pole, od, do, tekst)
    if x % 1:
        raise ZleKonto(tekst, pole)
    return int(x)


def _wybor(z: dict, pole: str, mozliwe: tuple) -> Any:
    x = z.get(pole)
    if type(x) is not type(mozliwe[0]) or x not in mozliwe:  # 0 is equal to False
        raise ZleKonto("Wybierz jedną z możliwości.", pole)
    return x


def zasady(z: dict) -> Zasady:
    od_do = "Wpisz liczbę od 0,1 do 100"
    return Zasady(
        ryzyko=_liczba(z, "ryzyko", float_info.min, 10, "Wpisz liczbę większą od 0 i nie większą niż 10."),
        cel=_liczba(z, "cel", 0.1, 100, f"{od_do}."),
        dzienny=None if z.get("dzienny") is None else _liczba(z, "dzienny", 0.1, 100, f"{od_do} albo zostaw puste."),
        calkowity=_liczba(z, "calkowity", 0.1, 100, f"{od_do}."),
        podaza=_wybor(z, "podaza", (True, False)),
        dni_handlu=_calkowita(z, "dni_handlu", 0, 60, "Wpisz całą liczbę od 0 do 60.") or 0,
        termin=_calkowita(z, "termin", 1, 730, "Wpisz całą liczbę dni od 1 do 730 albo zostaw puste."),
        doba=_wybor(z, "doba", (POLSKA, NOWY_JORK)),
    )  # fmt: skip


# --- from trades to days


def na_srednia(r: np.ndarray, m: float) -> np.ndarray:
    """The same trades with the mean `m`: only gains change.

    Shifting every trade would make each loss larger than the risk, and a daily limit would then break
    far too often.
    """
    zyski = r[r > 0].sum()
    if not zyski:
        return r + (m - r.mean())
    return np.where(r > 0, r * ((m * len(r) - r[r < 0].sum()) / zyski), r)


def _numer_doby(t: np.ndarray, doba: str) -> np.ndarray:
    return numer_doby_fx(t) if doba == NOWY_JORK else lokalny(t, "Europe/Warsaw") // DOBA


def tabela_dni(
    wejscie_t: np.ndarray, wyjscie_t: np.ndarray, r: np.ndarray, od: int, do: int, doba: str
) -> Dni:
    """A trade counts on the day it closes: a balance knows nothing about open positions."""
    # Of trades closed in the same minute the loss goes first, like SL before TP in one candle.
    kolej = np.lexsort((r, wyjscie_t))
    r = r[kolej]
    tygodnie = numer_tygodnia_fx(np.r_[od, do - 1])
    niedziela = 7 * int(tygodnie[0]) - 4
    zamkniecia = _numer_doby(wyjscie_t[kolej], doba) - niedziela
    # The last trades may close after the end of the test.
    n = max(int(tygodnie[1] - tygodnie[0]), int(zamkniecia.max(initial=0)) // 7) + 1
    zmiana, dol, gora, wejscia = np.zeros((4, n * 7))
    dzien, pierwsze = np.unique(zamkniecia, return_index=True)
    saldo = np.cumsum(r)
    przed = np.r_[0.0, saldo][pierwsze]
    zmiana[dzien] = np.add.reduceat(r, pierwsze)
    dol[dzien] = np.minimum(np.minimum.reduceat(saldo, pierwsze) - przed, 0)
    gora[dzien] = np.maximum(np.maximum.reduceat(saldo, pierwsze) - przed, 0)
    wejscia[_numer_doby(wejscie_t, doba) - niedziela] = 1
    return Dni(*(x.reshape(n, 7) for x in (zmiana, dol, gora, wejscia)))


# --- attempts


def ile_tygodni(termin: int | None) -> int:
    """The first day of an attempt is a Monday, so its last day falls in this week."""
    return TYGODNI if termin is None else termin // 7 + 1


def wylosuj(n: int, tygodni: int, seria: float, ziarno: int, podejsc: int = PODEJSC) -> np.ndarray:
    """Weeks of every attempt in runs of random length, `seria` on average (Politis, Romano 1994).

    Single weeks would break up streaks of bad weeks and make every limit look safer than it is.
    """
    g = np.random.default_rng(ziarno)
    nowa = g.random((podejsc, tygodni)) < 1 / seria
    nowa[:, 0] = True
    start = np.maximum.accumulate(np.where(nowa, np.arange(tygodni), 0), axis=1)
    return (
        np.take_along_axis(g.integers(0, n, (podejsc, tygodni)), start, axis=1) + np.arange(tygodni) - start
    ) % n


def szanse(dni: Dni, losowane: np.ndarray, z: Zasady, ryzyka: Iterable[float]) -> list[dict]:
    """How the attempts end at each risk, and how long the ones that reach the target take."""
    # Days on which nothing ever happens change nothing, so only their numbers are kept.
    kolumny = np.flatnonzero(((dni.wejscia > 0) | (dni.gora > dni.dol)).any(axis=0))
    numer = (np.arange(losowane.shape[1])[:, None] * 7 + kolumny).ravel()
    if z.termin is not None:
        numer = numer[numer <= z.termin]
    ryzyka = tuple(ryzyka)
    porcje = [
        _podejscia(Dni(*(x[:, kolumny] for x in dni)), losowane[i : i + PORCJA], len(numer), z, ryzyka)
        for i in range(0, len(losowane), PORCJA)
    ]
    wynik = []
    for cel, dzienny, calkowity, koniec in (np.concatenate(x, axis=1) for x in zip(*porcje, strict=True)):
        trwa = np.maximum(numer[koniec[cel > 0]], 1)  # Sunday evening belongs to the first Monday
        udzialy = [float(x.mean()) for x in (cel, dzienny, calkowity, cel + dzienny + calkowity == 0)]
        wynik.append(
            dict(zip(KONCE, udzialy, strict=True))
            | {"dni": [round(float(q)) for q in np.quantile(trwa, [0.25, 0.5, 0.75])] if len(trwa) else None}
        )
    return wynik


def _podejscia(dni: Dni, x: np.ndarray, ile: int, z: Zasady, ryzyka: tuple[float, ...]) -> list[np.ndarray]:
    """For each risk: did it reach the target, break the daily or the total limit, and on which day.

    Running maxima stay below a threshold until the day it is reached, so counting them finds that day
    for every risk without going through the days again.
    """
    zmiana, dol, gora, wejscia = (y[x].reshape(len(x), -1)[:, :ile] for y in dni)
    przed = np.cumsum(zmiana, axis=1) - zmiana
    szczyt = np.maximum.accumulate(przed + gora, axis=1)
    punkt = np.maximum.accumulate(przed, axis=1) if z.podaza else 0.0
    spadek = np.maximum.accumulate(punkt - przed - dol, axis=1)
    spadek_dnia = np.maximum.accumulate(-dol, axis=1)
    dosc_dni = (np.cumsum(wejscia, axis=1) < z.dni_handlu).sum(axis=1)

    def kiedy(co: np.ndarray, prog: float | None, ryzyko: float) -> np.ndarray:
        return np.full(len(co), ile) if prog is None else (co < prog / ryzyko - TOL).sum(axis=1)

    wynik = []
    for ryzyko in ryzyka:
        cel, dzienny, calkowity = (
            kiedy(co, prog, ryzyko)
            for co, prog in ((szczyt, z.cel), (spadek_dnia, z.dzienny), (spadek, z.calkowity))
        )
        limit = np.minimum(dzienny, calkowity)
        doszlo, zlamane = cel < limit, (limit <= cel) & (limit < ile)
        koniec = np.maximum(cel, dosc_dni)
        wynik.append(
            np.array([doszlo & (koniec < ile), zlamane & (dzienny <= calkowity), zlamane & (calkowity < dzienny), koniec])
        )  # fmt: skip
    return wynik


# --- the answer


def _tryb(r: np.ndarray, werdykt: str, sejf: bool) -> str:
    if len(r) < ocena.MIN_WKLADU:
        return "brak"
    if len(r) < ocena.PROG_TRANSAKCJI:
        return "malo"
    # The verdict stays „Obiecująca” also when the vault says no, and then the edge is not to be counted on.
    if sejf and werdykt == ocena.OBIECUJACA:
        return "sejf"
    if werdykt in (ocena.OBIECUJACA, ocena.POTWIERDZONA):
        return "przewaga"
    return "strata" if r.mean() <= 0 else "szczescie"


def symuluj(w: dict, s: dict, z: Zasady, podejsc: int = PODEJSC) -> dict:
    """`w`: the whole result, `s`: one strategy of it."""
    od, do = w["okna"][0][0], w["okna"][-1][1]
    t = {k: np.array([x[k] for x in s["transakcje"]], np.int64) for k in ("wejscie_t", "wyjscie_t")}
    r = np.array([x["r"] for x in s["transakcje"]], float)
    tryb = _tryb(r, s["werdykt"], bool(s.get("sejf")))
    naraz = ocena.serie({**t, "r": r}, od, do)["naraz"]
    wynik = {
        "tryb": tryb, "n": len(r), "srednia": float(r.mean()) if len(r) else None, "naraz": naraz, "seria": st.KROTKA_SERIA,
        "podejsc": podejsc, "dni_najdalej": z.termin or 7 * TYGODNI, "wiersze": [],
    }  # fmt: skip
    if tryb == "brak":
        return wynik
    tygodniowe = tabela_dni(**t, r=r, od=od, do=do, doba=z.doba).zmiana.sum(axis=1)
    najdluzsza = int((t["wyjscie_t"] - t["wejscie_t"]).max())
    seria = max(st.KROTKA_SERIA, st.dlugosc_serii(tygodniowe), 2.0 * ceil(najdluzsza / TYDZIEN))
    losowane = wylosuj(len(tygodniowe), ile_tygodni(z.termin), seria, abs(w["ziarno"]), podejsc)
    ryzyka = sorted({*RYZYKA, z.ryzyko})

    def przy(x: np.ndarray) -> list[dict]:
        return szanse(tabela_dni(**t, r=x, od=od, do=do, doba=z.doba), losowane, z, ryzyka)

    def sam_cel(srednia: float | None) -> list[float | None]:
        # Only a file from elsewhere may have no interval with so many trades.
        return [None if srednia is None else x["cel"] for x in przy(na_srednia(r, srednia or 0.0))]

    puste: list = [None] * len(ryzyka)
    test, dol, gora = (
        (puste, puste, puste)
        if tryb == "malo"
        else (przy(r), sam_cel(s["przedzial"]["od"]), sam_cel(s["przedzial"]["do"]))
    )
    limit = min(z.calkowity, z.dzienny or z.calkowity)
    wynik["seria"] = seria
    wynik["wiersze"] = [
        {
            "ryzyko": x, "twoje": x == z.ryzyko, "mniej_dokladne": x * max(MALO_STRAT, naraz) >= limit - TOL,
            "test": a, "dol": b, "gora": c, "zero": d,
        }
        for x, a, b, c, d in zip(ryzyka, test, dol, gora, przy(na_srednia(r, 0)), strict=True)
    ]  # fmt: skip
    return wynik
