"""Command line entry point. Every number in the report comes from one of these commands."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
from concurrent.futures import Executor, as_completed
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from . import __version__, sciezki
from .dane.eodhd import MAKS_DNI, BladEODHD, KlientEODHD, LicznikWywolan
from .dane.magazyn import BrakDanych, Magazyn
from .licznik import BezLicznika
from .rownolegle import pula
from .sejf import SejfZamkniety, skrot_definicji

if TYPE_CHECKING:
    from .protokol import Protokol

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


def kontrola_danych(a: argparse.Namespace) -> int:
    """Coverage, gaps, agreement with H1, conflicting days. The report goes to the private folder."""
    from .dane.przeglad import przejrzyj

    with pula(3) as procesy:
        p = przejrzyj(sciezki.dane(), PARY, _dzien(a.do), procesy)
    _zapisz("kontrola_danych.md", p.raport)
    print(
        "Zegar M1 i H1 zgodny we wszystkich tygodniach."
        if p.zegar_zgodny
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


def kalibracja(a: argparse.Namespace) -> int:
    """Made-up prices with a known answer: how often does the method see an edge?"""
    from .kalibracja import policz, uwagi

    tryb = "zepsuta" if a.zepsuta else "przewaga" if a.przewaga else "szum"
    z_kosztami = not (a.bez_kosztow or a.zepsuta)
    tryb += ("" if z_kosztami else "_bez_kosztow") + ("_wklad" if a.wklad else "")
    tryb += f"_runda{a.runda}" if a.runda else ""

    def postep(i: int, n: int) -> None:
        if i % 10 == 0 or i == n:
            print(f"{i}/{n}", flush=True)

    plik = sciezki.wyniki() / "kalibracja" / f"{tryb}.jsonl"
    w = policz(
        a.zestawy, a.przewaga, z_kosztami, plik, a.procesy or None, postep, a.zepsuta, a.wklad, a.runda
    )
    _zapisz(f"kalibracja/{tryb}.json", json.dumps(w, ensure_ascii=False, indent=1))
    print(json.dumps(w, ensure_ascii=False, indent=1))
    print(f"Dane syntetyczne. Zestawy z werdyktem „Obiecująca”: {w['z_obiecujaca']:.1%} z {w['zestawy']}.")
    zle = uwagi(w, przewaga=a.przewaga, z_kosztami=z_kosztami)
    print("Metoda przeszła." if not zle else "Metoda nie przeszła: " + "; ".join(zle))
    return int(bool(zle)) if not a.zepsuta else int(not zle)  # a spoiled method must not pass


PACZKA = 6  # versions checked by one process at a time, so that an interrupted check loses little
KROCEJ = {"ile": 4, "gesto": 8}  # for versions made only of blocks that passed the full check elsewhere


def _bez_wiedzy(p: Protokol, para: str, definicje: list[dict], ile_kontroli: dict[str, int]) -> None:
    """The check that `przebieg.policz_pare` does before each result, without the result."""
    from . import protokol
    from .przyszlosc import sprawdz
    from .strategia import Rynek, budowniczy, wczytaj, zbuduj

    u = p.ustawienia
    m1 = protokol.Prawdziwe(sciezki.dane(), u.zakres.od, u.zakres.do)(para).do(u.zakres.do)
    rynek = Rynek(m1)
    for d in definicje:
        s = wczytaj(d, ablacja=True)
        szybko = partial(lambda s, chwila: zbuduj(s, rynek.do(chwila)), s)
        sprawdz(budowniczy(s), m1, zbuduj(s, rynek), szybko=szybko, kroki=s.kroki, **ile_kontroli)


def _warunki(d: dict) -> list[dict]:
    return [*d["kontekst"], d["sygnal"], *d["potwierdzenie"]]


def _do_sprawdzenia(p: Protokol) -> tuple[dict[str, dict], dict[str, dict]]:
    """Every version the study may count, by fingerprint: those for the full check, and the rest.

    The rest are variants without one block. Their blocks were all checked in the full version and are
    joined by the same code, so a shorter check is enough. A block that changes its settings when the
    signal is gone is new, and gets the full one.
    """
    from .strategia import bez_klocka, klocki

    pelne = {skrot_definicji(d): d for b in p.badane for d in b.warianty}
    znane = {json.dumps(x, sort_keys=True) for d in pelne.values() for x in _warunki(d)}
    krotkie: dict[str, dict] = {}
    for d in list(pelne.values()):
        for k in klocki(d):
            if bez := bez_klocka(d, *k):
                nowy = any(json.dumps(x, sort_keys=True) not in znane for x in _warunki(bez))
                (pelne if nowy else krotkie).setdefault(skrot_definicji(bez), bez)
    return pelne, {s: d for s, d in krotkie.items() if s not in pelne}


def _straznik(p: Protokol, plik: Path, procesy: Executor | None) -> int:
    """Only the guard against knowing the future. It takes most of the time of a study and shows no result,
    so it can run before the rules are frozen."""
    from . import protokol
    from .wersja import wersja_metody

    ceny = protokol.Prawdziwe(sciezki.dane(), p.ustawienia.zakres.od, p.ustawienia.zakres.do)
    zapis = json.loads(plik.read_text(encoding="utf-8")) if plik.exists() else {}
    if zapis.get("metoda") != wersja_metody():
        zapis = {"metoda": wersja_metody(), "pary": {}}
    pelne, krotkie = _do_sprawdzenia(p)
    prace: list[tuple[str, dict[str, dict], dict[str, int]]] = []
    for wersje, ile in ((pelne, {}), (krotkie, KROCEJ)):
        for para in p.ustawienia.zakres.pary:
            x = zapis["pary"].get(para)
            if not x or x["odcisk"] != ceny.odcisk(para):
                x = zapis["pary"][para] = {"odcisk": ceny.odcisk(para), "sprawdzone": []}
            zostaly = [(s, d) for s, d in wersje.items() if s not in x["sprawdzone"]]
            prace += [(para, dict(zostaly[i : i + PACZKA]), ile) for i in range(0, len(zostaly), PACZKA)]

    def gotowe(i: int, para: str, wersje: dict[str, dict]) -> None:
        zapis["pary"][para]["sprawdzone"] += wersje
        protokol.zapisz(plik, json.dumps(zapis, indent=1))
        print(f"strażnik: {i}/{len(prace)} {para}", flush=True)

    if procesy is None:
        for i, (para, wersje, ile) in enumerate(prace):
            _bez_wiedzy(p, para, list(wersje.values()), ile)
            gotowe(i + 1, para, wersje)
    else:
        w_toku = {procesy.submit(_bez_wiedzy, p, x[0], list(x[1].values()), x[2]): x for x in prace}
        for i, f in enumerate(as_completed(w_toku)):
            f.result()
            gotowe(i + 1, *w_toku[f][:2])
    print(f"Żadna z {len(pelne) + len(krotkie)} wersji strategii nie czyta przyszłości.")
    return 0


def _sprawdzone(p: Protokol, plik: Path) -> bool:
    """Did the guard already pass everything here, with this very method and on these very candles?"""
    from . import protokol
    from .wersja import wersja_metody

    if not plik.exists():
        return False
    zapis = json.loads(plik.read_text(encoding="utf-8"))
    ceny = protokol.Prawdziwe(sciezki.dane(), p.ustawienia.zakres.od, p.ustawienia.zakres.do)
    wszystkie = set().union(*_do_sprawdzenia(p))
    return zapis["metoda"] == wersja_metody() and all(
        (x := zapis["pary"].get(para))
        and x["odcisk"] == ceny.odcisk(para)
        and wszystkie <= set(x["sprawdzone"])
        for para in p.ustawienia.zakres.pary
    )


def badanie(a: argparse.Namespace) -> int:
    """The frozen study. Results stay in the private folder."""
    from . import protokol, raport_badania
    from .licznik import licznik_programu
    from .wersja import wersja_metody

    repo = Path(a.repo)
    # A later round is a study of its own: other strategies, other rules on paper, its own results.
    if a.runda and (a.zamroz or a.sejf):
        raise SejfZamkniety("Sejf jest tylko dla strategii z pierwszego badania.")
    nazwa = f"runda-{a.runda}" if a.runda else "badanie"
    p = protokol.wczytaj(repo / "strategie", f"{nazwa}.json")
    folder = sciezki.wyniki() / nazwa
    if a.straznik:
        with pula(a.procesy or None) as procesy:
            return _straznik(p, folder / "straznik.json", procesy)
    dokument = repo / (f"docs/{nazwa}.md" if a.runda else "docs/protokol.md")
    p.pilnuj(dokument)
    if wersja_metody() not in dokument.read_text(encoding="utf-8"):
        # Otherwise a block could be corrected after the results are seen, with the same rules on paper.
        raise protokol.NieZamrozone(
            f"Protokół w {dokument} opisuje inną wersję metody niż ta ({wersja_metody()}). Zmiana metody to aneks."
        )
    plik = folder / "wynik.json"
    # Only for the study itself: versions going to the vault are always checked again.
    q = p
    if _sprawdzone(p, folder / "straznik.json"):
        print("Strażnik przyszłości sprawdził te strategie i ceny wcześniej.")
        q = replace(p, ustawienia=replace(p.ustawienia, straznik=False))

    def postep(etap: str, i: int, n: int) -> None:
        print(f"{etap}: {i}/{n} par", flush=True)

    def zapisz(w: dict) -> None:
        if plik.exists():
            dawny = json.loads(plik.read_text(encoding="utf-8"))
            if (dawny["metoda"], dawny["protokol"]) != (w["metoda"], w["protokol"]):
                obok = folder / "dawne" / f"{dawny['metoda']}-{dawny['protokol']}"
                for x in (plik, folder / "raport.html"):
                    if x.exists():
                        protokol.zapisz(obok / x.name, x.read_text(encoding="utf-8"))
        protokol.zapisz(plik, json.dumps(w, ensure_ascii=False, allow_nan=False))
        protokol.zapisz(folder / "raport.html", raport_badania.html(w, a.runda))
        for x in w["strategie"]:
            protokol.zapisz(
                folder / "transakcje" / f"{x['nazwa'].split()[0]}.csv", protokol.csv(x["transakcje"])
            )
        print(f"Zapisano: {folder}")

    with pula(a.procesy or None) as procesy:
        if a.odtworz:
            dawny = json.loads(plik.read_text(encoding="utf-8"))
            with tempfile.TemporaryDirectory() as t:
                nowy = protokol.wykonaj(q, Path(t), procesy, postep, dawny["proby"])
                if "sejf" in dawny:
                    nowy = protokol.otworz_sejf(p, nowy, Path(t), powtorka=True)
            roznice = protokol.te_same(json.loads(json.dumps(nowy)), dawny)
            print(
                "Wynik odtworzony co do bitu."
                if not roznice
                else f"Różnice: {len(roznice)}, np. {roznice[:5]}"
            )
            return 1 if roznice else 0
        if a.zamroz or a.sejf:
            w = json.loads(plik.read_text(encoding="utf-8"))
            protokol.pilnuj_wyniku(p, w)
            if a.zamroz:
                print(json.dumps(protokol.zamroz(p, w), ensure_ascii=False, indent=1))
                return 0
            if "sejf" in w:
                raise SejfZamkniety("Sejf był już otwarty. Można to zrobić raz.")
            zapisz(protokol.sejf_raz(p, w, folder / "czesciowe"))
            return 0
        if plik.exists() and "sejf" in json.loads(plik.read_text(encoding="utf-8")):
            raise SejfZamkniety(
                "To badanie ma już otwarty sejf, więc jego wynik jest ostateczny. Powtórka: --odtworz."
            )
        zapisz(protokol.wykonaj(q, folder / "czesciowe", procesy, postep))
    protokol.zapisz(folder / "licznik_publiczny.json", json.dumps(licznik_programu().bez_wynikow(), indent=1))
    return 0


def serwer(a: argparse.Namespace) -> int:
    from .web.start import uruchom

    return uruchom(
        port=a.port, probny=a.probny, przegladarka=not a.bez_przegladarki, procesy=a.procesy or None
    )


def zamknij(_: argparse.Namespace) -> int:
    from .web.start import zamknij

    return zamknij()


def sprawdz_program(a: argparse.Namespace) -> int:
    from .web.start import sprawdz

    return sprawdz(Path(a.plik) if a.plik else None)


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
    x = pod.add_parser("kalibracja", help="badanie na sztucznym szumie albo z dodaną przewagą")
    x.add_argument("--zestawy", type=int, default=200)
    x.add_argument("--przewaga", action="store_true")
    x.add_argument("--bez-kosztow", action="store_true")
    x.add_argument(
        "--zepsuta", action="store_true", help="wybór wariantu widzi okno testu; to musi zostać wykryte"
    )
    x.add_argument("--wklad", action="store_true", help="sprawdź też ocenę wkładu klocków, dużo wolniej")
    x.add_argument("--runda", type=int, default=0, help="całe badanie tej rundy zamiast zwykłego zestawu")
    x.add_argument("--procesy", type=int, default=0, help="0: tyle, ile rdzeni")
    x.set_defaults(f=kalibracja)
    x = pod.add_parser("badanie", help="całe badanie według zamrożonego protokołu")
    x.add_argument(
        "--odtworz", action="store_true", help="policz wszystko od nowa i porównaj z zapisanym wynikiem"
    )
    x.add_argument(
        "--straznik",
        action="store_true",
        help="sprawdź tylko, czy żadna strategia nie czyta przyszłości; bez wyników, można przed badaniem",
    )
    x.add_argument(
        "--runda", type=int, help="późniejsza runda pomysłów: strategie/runda-N.json i docs/runda-N.md"
    )
    x.add_argument("--zamroz", action="store_true", help="zamroź ostateczne wersje strategii obiecujących")
    x.add_argument("--sejf", action="store_true", help="otwórz sejf, jeden raz, dla strategii obiecujących")
    x.add_argument("--repo", default=".", help="folder z plikami strategie/ i docs/protokol.md")
    x.add_argument("--procesy", type=int, default=0, help="0: tyle, ile rdzeni")
    x.set_defaults(f=badanie)
    x = pod.add_parser("serwer", help="program w przeglądarce")
    x.add_argument("--port", type=int, default=8765)
    x.add_argument("--probny", action="store_true", help="sztuczne ceny zamiast prawdziwych")
    x.add_argument("--bez-przegladarki", action="store_true")
    x.add_argument("--procesy", type=int, default=0, help="0: tyle, ile rdzeni")
    x.set_defaults(f=serwer)
    pod.add_parser("zamknij", help="zamknij działający program, jeśli niczego nie liczy").set_defaults(
        f=zamknij
    )
    x = pod.add_parser("sprawdz-program", help="samosprawdzenie programu na sztucznych cenach")
    x.add_argument("--plik", default="")
    x.set_defaults(f=sprawdz_program)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except (BladEODHD, BrakDanych, SejfZamkniety, BezLicznika) as e:
        print(f"Błąd: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
