"""Review of downloaded prices: coverage, gaps, clock, days with prices that cannot be trusted."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from concurrent.futures import Executor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .. import pliki
from ..czas import z_utc
from ..swiece import oczysc
from . import jakosc, kontrola
from .magazyn import Magazyn

log = logging.getLogger(__name__)
TROJKAT = ("EURAUD", "EURUSD", "AUDUSD")


@dataclass(frozen=True)
class Przeglad:
    raport: str
    zegar_zgodny: bool
    stan: dict[str, dict]


def _data(t: int) -> str:
    return dt.datetime.fromtimestamp(int(t), dt.UTC).strftime("%Y-%m-%d %H:%M")


def _para(folder: Path, para: str, do: int) -> tuple[list[str], list[int], bool, dict]:
    m = Magazyn(folder)
    s = kontrola.surowe_utc(m, para, do)
    x = oczysc(para, s, do)
    l, lata = kontrola.luki(x), np.unique(kontrola.rok(x.t))
    rok_luki = kontrola.rok(np.array([y.od for y in l]))
    czyste = float((~x.zakaz).sum()) / (60 * 24 * 5 * 52.1)
    w = [f"## {para}", f"- świece M1: {len(x)}, od {_data(x.t[0])} do {_data(x.t[-1])}"]
    w += [f"- lata z danymi: {len(lata)}, w tym zdatne do wejść: {czyste:.1f}"]
    for dz in kontrola.DNI_PROBNE:
        q = z_utc(dz)
        w += [f"  - {dz}: {int(((x.t >= q) & (x.t < q + 86400)).sum())} świec M1"]
    dlugie = sum(y.minuty >= 240 for y in l)
    w += [f"- luki od {kontrola.LUKA_MIN} minut w tygodniu handlu: {len(l)}, od 4 godzin: {dlugie}"]
    w += ["  - wg lat: " + ", ".join(f"{r}: {int((rok_luki == r).sum())}" for r in lata)]
    naj = sorted(l, key=lambda y: -y.minuty)[:8]
    w += ["  - najdłuższe: " + "; ".join(f"{_data(y.od)} ({y.minuty} min)" for y in naj)]
    dobrze = True
    for nazwa, od, dd in (
        ("przed 8.01.2021 (po poprawce zegara)", z_utc("2020-10-12"), jakosc.SKAZONE_OD),
        ("8.01.2021 - 31.07.2024 (okres skażony)", jakosc.SKAZONE_OD, jakosc.SKAZONE_DO),
        ("od 1.08.2024", jakosc.SKAZONE_DO, do),
    ):
        z = kontrola.zgodnosc_h1(m, x, od, dd)
        w += [
            f"- H1 z EODHD, {nazwa}: tygodnie {z.tygodnie} (pominięte {z.pominiete}), zegar przesunięty: {z.zle_przesuniete or 'żaden'}"
        ]
        w += [
            f"  - tygodnie różnych zegarów USA i Europy: {z.tygodnie_zmian}, "
            f"zły zegar: {z.zle_zmiany or 'żaden'}"
        ]
        w += [f"  - korelacja zwrotów {z.korelacja:.3f}, mediana różnicy w pipsach: "
              + ", ".join(f"{k} {v:.2f}" for k, v in z.roznica.items())]  # fmt: skip
        dobrze &= z.tygodnie > 0 and not z.zle_przesuniete
    zle = set(kontrola.dni_sprzeczne_z_h1(m, x, do)) | set(jakosc.dni_z_kolcami(s, x.pip))
    stan = {
        "swiece": len(x), "od": int(x.t[0]), "do": int(x.t[-1]), "lata_do_wejsc": round(czyste, 1), "sprawdzone_do": do,
        "luki_wg_lat": {int(r): int((rok_luki == r).sum()) for r in lata},
        "luki": [{"od": int(y.od), "minuty": int(y.minuty)} for y in sorted(l, key=lambda y: -y.minuty)[:50]],
        "luki_razem": len(l), "dni_niepewne": len(zle),
    }  # fmt: skip
    return w, sorted(zle), dobrze, stan


def _trojkat(folder: Path, do: int) -> tuple[list[str], list[int]]:
    m = Magazyn(folder)
    a, b, c = (oczysc(p, kontrola.surowe_utc(m, p, do), do) for p in ("EURAUD", "EURUSD", "AUDUSD"))
    x = kontrola.Trojkat.licz(a, b, c)
    w = ["## Bid czy mid", "Mediana EURAUD − EURUSD/AUDUSD w pipsach (0 oznacza mid, wyraźny minus bid):"]
    w += [f"- {r}: {o:.2f}" for r, o in x.mediany_lat().items()]
    return w, x.zle_dni()


def przejrzyj(folder: Path, pary: Sequence[str], do: int, procesy: Executor) -> Przeglad:
    """Writes the days without entries and the state of every pair next to the data."""
    m = Magazyn(folder)
    # A pair may end earlier than the others. What is not here yet must not be noted as checked.
    konce = {p: min(do, max((z.do for z in m.pokrycie(p)), default=do)) for p in pary}
    troj = (
        procesy.submit(_trojkat, folder, min(konce[p] for p in TROJKAT))
        if set(TROJKAT) <= set(pary)
        else None
    )
    wyn = {p: f.result() for p, f in {p: procesy.submit(_para, folder, p, konce[p]) for p in pary}.items()}
    wt, dni_t = troj.result() if troj else ([], [])
    zle, w = {}, ["# Kontrola danych M1 z EODHD", ""]
    for p, (linie, dni, _, stan) in wyn.items():
        zle[p] = sorted(set(dni) | (set(dni_t) if p in TROJKAT else set()))
        stan["dni_niepewne"] = len(zle[p])
        w += [
            *linie,
            f"- dni z niepewnymi cenami od 2021 (bez wejść, razem z wcześniejszymi dniami tygodnia): {len(zle[p])}",
            "",
        ]
    for p, dni in zle.items():
        m.zapisz_zle_dni(konce[p], {p: dni})
    stany = {**stan_par(folder), **{p: x[3] for p, x in wyn.items()}}
    zapisz_stan(folder, stany)
    return Przeglad("\n".join([*w, *wt]) + "\n", all(x[2] for x in wyn.values()), stany)


def stan_par(folder: Path) -> dict[str, dict]:
    """Empty also when the file is damaged: the next check writes it again."""
    plik = folder / "stan_danych.json"
    try:
        return pliki.czytaj_slownik(plik) if plik.exists() else {}
    except pliki.ZlyPlik as e:
        log.warning("%s", e)
        return {}


def zapisz_stan(folder: Path, stany: dict[str, dict]) -> None:
    pliki.zapisz_json(folder / "stan_danych.json", stany)
