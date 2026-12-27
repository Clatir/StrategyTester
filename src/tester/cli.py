"""Command line entry point. Every number in the report comes from one of these commands."""

from __future__ import annotations

import argparse
import datetime as dt
import sys

import numpy as np

from . import __version__, sciezki
from .dane.eodhd import MAKS_DNI, BladEODHD, KlientEODHD, LicznikWywolan
from .dane.magazyn import BrakDanych, Magazyn
from .rownolegle import pula
from .swiece import oczysc

PARY = ("EURUSD", "AUDUSD", "EURAUD", "EURGBP", "USDCHF")


def _klient() -> KlientEODHD:
    return KlientEODHD(licznik=LicznikWywolan(sciezki.dane() / "limit_eodhd.json"))


def proba(_: argparse.Namespace) -> int:
    dzis = dt.datetime.now(dt.UTC).date()
    dzien = dzis - dt.timedelta(days=(dzis.weekday() - 2) % 7 or 7)  # last Wednesday
    od = int(dt.datetime.combine(dzien, dt.time(), dt.UTC).timestamp())
    s = _klient().pobierz("EURGBP", "M1", od, od + 86400)
    print(f"EODHD działa: EURGBP, {dzien}, {len(s)} świec M1.")
    return 0 if len(s) else 1


def _dzien(tekst: str) -> int:
    return int(dt.datetime.fromisoformat(tekst).replace(tzinfo=dt.UTC).timestamp())


def pobierz(a: argparse.Namespace) -> int:
    m = Magazyn(sciezki.dane())

    def postep(i: int, n: int, para: str) -> None:
        print(f"{i}/{n} {para}", flush=True)

    maks = MAKS_DNI[a.interwal]
    n = m.pobierz_braki(_klient(), a.pary, _dzien(a.od), _dzien(a.do), a.interwal, maks, postep)
    print(f"Pobrano {n} zakresów.")
    return 0


def _zapisz(nazwa: str, tekst: str) -> None:
    plik = sciezki.wyniki() / nazwa
    plik.parent.mkdir(parents=True, exist_ok=True)
    plik.write_text(tekst, encoding="utf-8")
    print(f"Zapisano: {plik}")


def _data(t: int) -> str:
    return dt.datetime.fromtimestamp(int(t), dt.UTC).strftime("%Y-%m-%d %H:%M")


def _kontrola_pary(para: str, do: int) -> tuple[list[str], list[int], bool]:
    from .dane import jakosc, kontrola

    m = Magazyn(sciezki.dane())
    s = kontrola.surowe_utc(m, para, do)
    x = oczysc(para, s, do)
    l, lata = kontrola.luki(x), np.unique(kontrola.rok(x.t))
    rok_luki = kontrola.rok(np.array([y.od for y in l]))
    czyste = float((~x.zakaz).sum()) / (60 * 24 * 5 * 52.1)
    w = [f"## {para}", f"- świece M1: {len(x)}, od {_data(x.t[0])} do {_data(x.t[-1])}"]
    w += [f"- lata z danymi: {len(lata)}, w tym zdatne do wejść: {czyste:.1f}"]
    for dz in kontrola.DNI_PROBNE:
        q = _dzien(dz)
        w += [f"  - {dz}: {int(((x.t >= q) & (x.t < q + 86400)).sum())} świec M1"]
    dlugie = sum(y.minuty >= 240 for y in l)
    w += [f"- luki od {kontrola.LUKA_MIN} minut w tygodniu handlu: {len(l)}, od 4 godzin: {dlugie}"]
    w += ["  - wg lat: " + ", ".join(f"{r}: {int((rok_luki == r).sum())}" for r in lata)]
    naj = sorted(l, key=lambda y: -y.minuty)[:8]
    w += ["  - najdłuższe: " + "; ".join(f"{_data(y.od)} ({y.minuty} min)" for y in naj)]
    dobrze = True
    for nazwa, od, dd in (
        ("przed 8.01.2021 (po poprawce zegara)", _dzien("2020-10-12"), jakosc.SKAZONE_OD),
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
    return w, sorted(zle), dobrze


def _kontrola_trojkata(do: int) -> tuple[list[str], list[int]]:
    from .dane import kontrola

    m = Magazyn(sciezki.dane())
    a, b, c = (oczysc(p, kontrola.surowe_utc(m, p, do), do) for p in ("EURAUD", "EURUSD", "AUDUSD"))
    x = kontrola.Trojkat.licz(a, b, c)
    w = ["## Bid czy mid", "Mediana EURAUD − EURUSD/AUDUSD w pipsach (0 oznacza mid, wyraźny minus bid):"]
    w += [f"- {r}: {o:.2f}" for r, o in x.mediany_lat().items()]
    return w, x.zle_dni()


def kontrola_danych(a: argparse.Namespace) -> int:
    """Coverage, gaps, agreement with H1, conflicting days. The report goes to the private folder."""
    do = _dzien(a.do)
    with pula(3) as procesy:
        troj = procesy.submit(_kontrola_trojkata, do)
        pary = {p: procesy.submit(_kontrola_pary, p, do) for p in PARY}
        wt, dni_t = troj.result()
        wyn = {p: f.result() for p, f in pary.items()}
    zle = {}
    w = ["# Kontrola danych M1 z EODHD", ""]
    for p, (linie, dni, _) in wyn.items():
        zle[p] = sorted(set(dni) | (set(dni_t) if p in ("EURAUD", "EURUSD", "AUDUSD") else set()))
        w += [
            *linie,
            f"- dni z niepewnymi cenami od 2021 (bez wejść, razem z wcześniejszymi dniami tygodnia): {len(zle[p])}",
            "",
        ]
    Magazyn(sciezki.dane()).zapisz_zle_dni(do, zle)
    _zapisz("kontrola_danych.md", "\n".join([*w, *wt]) + "\n")
    dobrze = all(x[2] for x in wyn.values())
    print(
        "Zegar M1 i H1 zgodny we wszystkich tygodniach."
        if dobrze
        else "UWAGA: zegar niezgodny lub niesprawdzony w części tygodni."
    )
    return 0


def przyklady(a: argparse.Namespace) -> int:
    """Random examples of every block on real candles, for checking by eye."""
    from .przyklady import PRZYKLADY, narysuj

    folder = sciezki.wyniki() / "przyklady"
    wybrane = [x for x in PRZYKLADY if not a.klocki or x[0] in a.klocki]
    with pula(4) as procesy:
        prace = [procesy.submit(narysuj, *x, PARY, a.ziarno, folder) for x in wybrane]
        for f in prace:
            w = f.result()
            print(
                f"{w['klocek']} {w['interwal']}: {w['zdarzen']} zdarzeń; pominięte: {w['pominiete'] or 'brak'}",
                flush=True,
            )
    print(f"Zapisano: {folder}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tester", description="Tester strategii na parach walutowych")
    p.add_argument("--version", action="version", version=__version__)
    pod = p.add_subparsers(dest="polecenie", required=True)
    pod.add_parser("proba", help="zapytanie próbne do EODHD").set_defaults(f=proba)
    x = pod.add_parser("pobierz", help="pobierz brakujące świece z EODHD")
    x.add_argument("--pary", nargs="+", default=list(PARY))
    x.add_argument("--interwal", choices=list(MAKS_DNI), default="M1")
    x.add_argument("--od", default="2009-01-01")
    x.add_argument("--do", default="2026-12-26")
    x.set_defaults(f=pobierz)
    x = pod.add_parser("kontrola-danych", help="zasięg, luki, zgodność z H1, bid czy mid")
    x.add_argument("--do", default="2026-12-26")
    x.set_defaults(f=kontrola_danych)
    x = pod.add_parser("przyklady", help="losowe przykłady każdego klocka na prawdziwych świecach")
    x.add_argument("--klocki", nargs="+")
    x.add_argument("--ziarno", type=int, default=1)
    x.set_defaults(f=przyklady)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except (BladEODHD, BrakDanych) as e:
        print(f"Błąd: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
