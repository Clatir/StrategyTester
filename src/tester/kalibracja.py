"""Does the whole method cry wolf? The study runs on made-up prices whose answer is known.

Noise: prices without memory of direction, so no strategy can have an edge. Edge: the same noise
with slow trends added, so following them has to pay. Broken: noise again, but the choice of a variant
sees the years it is tested on. The calibration has to catch that, otherwise it would prove nothing.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from concurrent.futures import as_completed
from dataclasses import replace
from functools import lru_cache, partial
from pathlib import Path

import numpy as np

from . import czas, ocena, protokol, sciezki
from .badanie import PRZERWA, Badana, Liczenie, Ustawienia, okna_lat, rozwin, zbadaj
from .obok import z_obok
from .przebieg import Zakres
from .rownolegle import pula
from .silnik import Koszty
from .syntetyczne import Syntetyczne
from .wersja import FOLDER, wersja_metody_dla

OD, DO = czas.z_ny("2010-01-03 17:00"), czas.z_ny("2016-01-03 17:00")
PIERWSZY_ROK = 2012
PARY = ("EURUSD", "AUDUSD")


def _strategia(nazwa: str, kontekst: tuple, sygnal: tuple, **reszta: object) -> dict:
    def w(x: tuple) -> dict:
        return {"klocek": x[0], "interwal": x[1], "ustawienia": x[2] if len(x) > 2 else {}}

    return {
        "nazwa": nazwa, "kontekst": [w(kontekst)], "sygnal": w(sygnal), "potwierdzenie": [],
        "waznosc": {"swiece": 4, "interwal": "H1"}, "godziny": [], **reszta,
    }  # fmt: skip


@lru_cache(1)
def badane() -> tuple[Badana, ...]:
    """Busy strategies with variants, so that choosing the best one is tested too.

    The gap waits with an order at a price, so its random entries pay no slippage. The last one is only
    an hour, because such strategies are compared with random ones in another way.
    """
    trend = ("trend", "H4", {"szybka": 20, "wolna": 50})
    return (
        rozwin(_strategia("wybicie", trend, ("donchian", "H1")), [{"sygnal.ustawienia.kanal": 40}, {"sygnal.ustawienia.sl_atr": 4}]),
        rozwin(_strategia("pin bar", trend, ("pin_bar", "H1")), [{"sygnal.ustawienia.knot": 75}, {"tp": {"typ": "r", "razy": 2}}]),
        rozwin(_strategia("poziom", ("poziom", "H4"), ("objecie", "H1")), [{"kontekst.0.ustawienia.odbicia": 3}, {"tp": {"typ": "r", "razy": 1}}]),
        rozwin(_strategia("średnie", trend, ("przeciecie", "H1", {"szybka": 10, "wolna": 30})), [{"sygnal.ustawienia.wolna": 50}, {"sygnal.ustawienia.sl_atr": 3}]),
        rozwin(_strategia("rsi", ("poziom", "H4"), ("rsi", "H1", {"prog": 40})), [{"sygnal.ustawienia.prog": 35}, {"sygnal.ustawienia.okres": 7}]),
        rozwin(_strategia("luka", trend, ("luka", "H1")), [{"sygnal.ustawienia.wejscie": "srodek"}, {"sygnal.ustawienia.sl": "strefa"}]),
        rozwin(_strategia("godzina", ("dzien", "D"), ("pora", "H1")), [{"sygnal.ustawienia.wyjscie_g": 17}, {"sygnal.ustawienia.sl_atr": 2}]),
    )  # fmt: skip


def _zakres(runda: int) -> tuple[tuple[Badana, ...], Ustawienia]:
    """The usual set, or the whole study of a round: its own strategies, pairs and years."""
    if not runda:
        return badane(), Ustawienia(Zakres(PARY, OD, DO), okna_lat(OD, DO, PIERWSZY_ROK))
    p = protokol.wczytaj(sciezki.wbudowane(), f"runda-{runda}.json")
    return p.badane, p.ustawienia


def zestaw(
    ziarno: int,
    przewaga: bool,
    z_kosztami: bool,
    zepsuta: bool = False,
    wklad: bool = False,
    ile_losowych: int = 300,
    runda: int = 0,
) -> list[dict]:
    """One set of prices through the whole study. The future guard is tested elsewhere."""
    lista, u = _zakres(runda)
    z = u.zakres
    u = replace(
        u, koszty=Koszty() if z_kosztami else Koszty.zero(), ile_losowych=ile_losowych, ziarno=ziarno,
        wklad=wklad, straznik=False, przerwa=z.od - z.do if zepsuta else PRZERWA,
    )  # fmt: skip
    zrodlo = z_obok(Syntetyczne(ziarno, przewaga, z.od, z.do), (w for b in lista for w in b.warianty))
    w = zbadaj(lista, u, Liczenie(u, zrodlo, licznik=None, dane="syntetyczne"))
    pola = ("nazwa", "n", "srednia", "przedzial", "p_holm", "losowe", "werdykt", "dsr")
    return [{**{k: x[k] for k in pola}, "wklad": [y["ocena"] for y in x["wklad"]]} for x in w["strategie"]]


WPLYW = ("poprawia wynik", "pogarsza wynik")


def _czestosc(ocena_wkladu: str, x: dict) -> float:
    """Share of blocks judged this way."""
    return float(np.mean([o == ocena_wkladu for o in x["wklad"]] or [0.0]))


def podsumuj(zestawy: list[list[dict]]) -> dict:
    """Share of sets with at least one promising strategy, and how often single conditions are met."""
    s = [x for z in zestawy for x in z]
    dosc = [x for x in s if x["n"] >= ocena.PROG_TRANSAKCJI]

    def miara(f: Callable[[dict], float]) -> dict:
        """Mean with its error, one number per set: strategies on the same prices are not independent."""
        x = [
            np.mean([f(y) for y in d])
            for z in zestawy
            if (d := [y for y in z if y["n"] >= ocena.PROG_TRANSAKCJI])
        ]
        return (
            {"srednia": float(np.mean(x)), "blad": float(np.std(x, ddof=1) / np.sqrt(len(x)))}
            if len(x) > 1
            else {"srednia": 0.0, "blad": 1.0}
        )

    warunki: dict[str, Callable[[dict], float]] = {
        "przedzial_nad_zerem": lambda x: (x["przedzial"]["od"] or -1) > 0,
        "bije_losowe": lambda x: x["losowe"]["lepsza_od"] >= ocena.PROG_LOSOWYCH,
    }
    return {
        "zestawy": len(zestawy), "strategie": len(s), "z_dosc_transakcji": len(dosc),
        "z_obiecujaca": sum(any(x["werdykt"] == ocena.OBIECUJACA for x in z) for z in zestawy) / len(zestawy),
        "obiecujace": {n: sum(x["werdykt"] == ocena.OBIECUJACA for x in s if x["nazwa"] == n) / len(zestawy) for n in dict.fromkeys(x["nazwa"] for x in s)},
        **{k: miara(f) for k, f in warunki.items()},
        **{k: miara(partial(_czestosc, k)) for k in WPLYW},
        "wiecej_niz_losowe": miara(lambda x: x["srednia"] - x["losowe"]["srednia"]),
        "przedzial_pod_zerem": float(np.mean([(x["przedzial"]["do"] or 1) < 0 for x in dosc])) if dosc else None,
        "losowe_sredni_r": float(np.mean([x["losowe"]["srednia"] for x in dosc])) if dosc else None,
        "sredni_r": float(np.mean([x["srednia"] for x in dosc])) if dosc else None,
        "transakcje": float(np.mean([x["n"] for x in s])),
        # A comparison that is too easy for one kind of strategy could drown in the mean of all of them.
        "osobno": {
            n: {"zestawy": len(d), "transakcje": float(np.mean([x["n"] for x in d]))} | {
                k: float(np.mean([f(x) for x in d])) for k, f in warunki.items()
            }
            for n in dict.fromkeys(x["nazwa"] for x in dosc) if (d := [x for x in dosc if x["nazwa"] == n])
        },
    }  # fmt: skip


def uwagi(w: dict, *, przewaga: bool, z_kosztami: bool) -> list[str]:
    """What the method failed; empty when it passed.

    Without costs noise gives exactly zero, so any gain there is a leak of the future or a comparison
    that is too easy. Costs would hide both.
    """
    if w["z_dosc_transakcji"] < 0.5 * w["strategie"]:
        return ["za mało transakcji, żeby cokolwiek sprawdzić"]
    if przewaga:
        return [] if w["z_obiecujaca"] >= 0.8 else ["dodana przewaga nie została znaleziona"]
    u = ["za często „Obiecująca” na szumie"] if w["z_obiecujaca"] > 0.05 else []
    granice = {"wiecej_niz_losowe": 0.0, **dict.fromkeys(WPLYW, 0.025)}
    if not z_kosztami:
        sama = {"bije_losowe": 0.05, "przedzial_nad_zerem": 0.025}
        granice |= sama
        u += [
            f"{n}: {k} w {x[k]:.1%} zestawów, a powinno być najwyżej {g:.1%}"
            for n, x in w["osobno"].items() for k, g in sama.items()
            if x["zestawy"] >= 30 and x[k] > g + 3 * np.sqrt(g * (1 - g) / x["zestawy"])
        ]  # fmt: skip
    return u + [
        f"{k}: {w[k]['srednia']:.4f} ± {w[k]['blad']:.4f}, a powinno być najwyżej {g}"
        for k, g in granice.items() if w[k]["srednia"] - 3 * w[k]["blad"] > g
    ]  # fmt: skip


def _uzyte(d: dict) -> list[dict]:
    return [*d["kontekst"], d["sygnal"], *d["potwierdzenie"]]


def wersja(runda: int = 0) -> str:
    klocki = {k["klocek"] for b in _zakres(runda)[0] for v in b.warianty for k in _uzyte(v)}
    h = hashlib.sha256(wersja_metody_dla(klocki).encode())
    if runda:
        h.update(protokol.wczytaj(sciezki.wbudowane(), f"runda-{runda}.json").skrot.encode())
    for n in ("kalibracja.py", "syntetyczne.py"):
        h.update((FOLDER / n).read_bytes())
    return h.hexdigest()[:12]


def policz(
    ile: int,
    przewaga: bool,
    z_kosztami: bool,
    plik: Path,
    procesy: int | None,
    postep: Callable[[int, int], None],
    zepsuta: bool = False,
    wklad: bool = False,
    runda: int = 0,
) -> dict:
    """Runs `ile` sets, keeps each finished one in `plik` and picks up where it stopped."""
    gotowe, kod = {}, wersja(runda)
    if plik.exists():
        for wiersz in plik.read_text(encoding="utf-8").splitlines():
            try:
                x = json.loads(wiersz)
            except json.JSONDecodeError:
                continue  # the last line of an interrupted run
            if x["kod"] == kod:
                gotowe[x["ziarno"]] = x["wynik"]
    brak = [z for z in range(ile) if z not in gotowe]
    plik.parent.mkdir(parents=True, exist_ok=True)
    with pula(procesy) as p, plik.open("a", encoding="utf-8") as f:
        if plik.stat().st_size and not plik.read_bytes().endswith(b"\n"):
            f.write("\n")  # an interrupted run left half a line
        w_toku = {p.submit(zestaw, z, przewaga, z_kosztami, zepsuta, wklad, runda=runda): z for z in brak}
        for x in as_completed(w_toku):
            gotowe[w_toku[x]] = x.result()
            f.write(json.dumps({"kod": kod, "ziarno": w_toku[x], "wynik": x.result()}) + "\n")
            f.flush()
            postep(sum(z < ile for z in gotowe), ile)
    return podsumuj([gotowe[z] for z in range(ile)])
