"""The frozen study: what is in strategie/badanie.json, on real prices, in the order of docs/protokol.md."""

from __future__ import annotations

import json
from collections.abc import Callable
from concurrent.futures import Executor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import czas, ocena, pliki, sciezki
from . import statystyka as st
from .badanie import (
    MIN_NAUKI,
    OPOZNIENIA,
    SPREADY,
    STRES,
    Badana,
    Liczenie,
    Postep,
    Ustawienia,
    okna_lat,
    rozwin,
    tabela,
    zbadaj,
)
from .dane import dostep
from .dane import makro as dane_makro
from .dane.jakosc import SKAZONE_DO
from .dane.magazyn import BrakDanych, Magazyn
from .historia import skrot
from .licznik import BezLicznika, licznik_programu
from .makro import Makro
from .obok import ZObok, z_obok
from .pracownik import Praca
from .przebieg import Zakres, skrot_danych
from .sejf import SEJF_OD, Przepustka, SejfZamkniety, sejf_programu, skrot_definicji
from .silnik import Koszty
from .swiece import DaneM1
from .wersja import wersja_metody

DANE = "EODHD M1"
SEJF_DO = czas.z_utc("2026-12-26")
ROZGRZEWKA = 2 * 365 * 86400  # candles before the vault that only warm up the indicators


class NieZamrozone(SejfZamkniety):
    pass


@dataclass(frozen=True)
class Prawdziwe:
    """Source of real candles; can be sent to another process."""

    folder: Path
    od: int
    do: int
    przepustka: Przepustka | None = None
    skrot: str | None = None

    def odcisk(self, para: str) -> str:
        """Changes with any byte of the candles of this pair and with the list of bad days."""
        return Magazyn(self.folder).odcisk(para)

    def __call__(self, para: str) -> DaneM1:
        return dostep.wczytaj(Magazyn(self.folder), para, self.od, self.do, self.przepustka, self.skrot)

    def makro(self) -> Makro:
        return dane_makro.wczytaj(self.folder, self.do)


@dataclass(frozen=True)
class Protokol:
    badane: tuple[Badana, ...]
    ustawienia: Ustawienia
    skrot: str

    def ceny(self) -> Prawdziwe | ZObok:
        """Real candles of the study, with other pairs next to them when a strategy compares pairs."""
        z = self.ustawienia.zakres
        return z_obok(Prawdziwe(sciezki.dane(), z.od, z.do), (w for b in self.badane for w in b.warianty))

    def pilnuj(self, dokument: Path) -> None:
        """No result before the rules are written down: the document names their fingerprint."""
        if not dokument.exists() or self.skrot not in dokument.read_text(encoding="utf-8"):
            raise NieZamrozone(f"Protokół w {dokument} nie opisuje tych zasad (brak skrótu {self.skrot}).")


def wczytaj(folder: Path, plik: str = "badanie.json") -> Protokol:
    d = json.loads((folder / plik).read_text(encoding="utf-8"))
    badane = tuple(rozwin(json.loads((folder / x).read_text(encoding="utf-8"))) for x in d["strategie"])
    zakres = Zakres(tuple(d["pary"]), czas.z_utc(d["od"]), czas.z_utc(d["do"]))
    u = Ustawienia(
        zakres, okna_lat(zakres.od, zakres.do, d["pierwszy_rok_testu"]), Koszty(), d["losowe"], d["ziarno"],
        wczesniej=d.get("wczesniej", 0),
    )  # fmt: skip
    tresc = {
        "strategie": [[skrot_definicji(w) for w in b.warianty] for b in badane], "zakres": zakres.slownik(),
        "okna": u.okna, "koszty": u.koszty.slownik(), "losowe": u.ile_losowych, "ziarno": u.ziarno,
        "wybor": [MIN_NAUKI, u.przerwa], "kontrole": [STRES, SPREADY, OPOZNIENIA], "sejf": [SEJF_OD, SEJF_DO],
        "progi": [ocena.PROG_TRANSAKCJI, ocena.PROG_LOSOWYCH, ocena.PROG_SEJFU, ocena.MIN_WKLADU, st.UFNOSC, st.PROBKI],
        **({"wczesniej": u.wczesniej} if u.wczesniej else {}),
    }  # fmt: skip
    return Protokol(badane, u, skrot(tresc)[:16])


def wykonaj(
    p: Protokol, folder: Path, pula: Executor | None, postep: Postep | None, proby: int | None = None
) -> dict:
    """`folder`: partial results, so that an interrupted study goes on from where it stopped."""
    u = p.ustawienia
    zrodlo = p.ceny()
    licz = Liczenie(u, zrodlo, licznik=licznik_programu(), dane=DANE, pula=pula, folder=folder, postep=postep)
    w = zbadaj(p.badane, u, licz, proby=proby)
    for x in w["strategie"]:
        if x["werdykt"] == ocena.OBIECUJACA:
            # Entries in the vault start only after the months with contaminated prices.
            czesc = (SEJF_DO - max(SEJF_OD, SKAZONE_DO)) / (u.okna[-1][1] - u.okna[0][0])
            x["szansa_w_sejfie"] = ocena.szansa_w_sejfie(st.Niepewnosc(**x["przedzial"]), czesc, x["n"])
    return {**w, "protokol": p.skrot}


def pilnuj_wyniku(p: Protokol, wynik: dict) -> None:
    """Only the result of these very rules, counted by this very code, may lead to the vault."""
    if wynik.get("protokol") != p.skrot:
        raise SejfZamkniety("Ten wynik policzono innym protokołem. Policz badanie jeszcze raz.")
    pilnuj_metody(wynik)
    z = p.ustawienia.zakres
    pilnuj_swiec(z, wynik, Prawdziwe(sciezki.dane(), z.od, z.do))


def pilnuj_metody(wynik: dict) -> None:
    if wynik["metoda"] != wersja_metody():
        raise SejfZamkniety("Ten wynik policzyła inna wersja programu. Uruchom test jeszcze raz.")


def pilnuj_swiec(z: Zakres, wynik: dict, zrodlo: Callable[[str], DaneM1]) -> None:
    """`zrodlo`: the same range of candles, with the warm-up, as in the test."""
    if wynik["skroty_danych"] != {x: skrot_danych(zrodlo(x).do(z.do)) for x in z.pary}:
        raise SejfZamkniety("Ceny zmieniły się od czasu tego wyniku. Uruchom test jeszcze raz.")


def obiecujace(p: Protokol, wynik: dict) -> dict[str, dict]:
    """Final version of every promising strategy: the variant the same rule would trade next."""
    b = {x.nazwa: x for x in p.badane}
    return {
        x["nazwa"]: b[x["nazwa"]].warianty[x["koncowy"]]
        for x in wynik["strategie"]
        if x["werdykt"] == ocena.OBIECUJACA
    }


def zamroz(p: Protokol, wynik: dict) -> dict[str, dict]:
    d = obiecujace(p, wynik)
    for nazwa, definicja in d.items():
        sejf_programu().zamroz(nazwa, definicja)
    return d


def sprawdz_dane_sejfu(p: Protokol) -> None:
    """Missing candles have to be reported before the only opening is used up."""
    m = Magazyn(sciezki.dane())
    for para in p.ustawienia.zakres.pary:
        braki = list(m.braki(para, SEJF_OD - ROZGRZEWKA, SEJF_DO, 3650))
        if braki:
            raise BrakDanych(f"Brakuje świec M1 dla {para}. Pobierz je na ekranie „Dane”, potem otwórz sejf.")
        m.zle_dni(para, SEJF_DO)


def otworz_sejf(p: Protokol, wynik: dict, folder: Path, *, powtorka: bool = False) -> dict:
    """Opened once, for all promising strategies together. Changes only their verdicts."""
    d = obiecujace(p, wynik)
    if not d:
        return wynik
    sprawdz_dane_sejfu(p)
    licznik = licznik_programu()
    if not all(licznik.policzona(x) for x in d.values()):
        raise BezLicznika(
            "Tej strategii nie policzono jeszcze obecną wersją programu. Uruchom najpierw test."
        )
    s = sejf_programu()
    przepustka = (s.powtorz if powtorka else s.otworz)(d)
    zakres = Zakres(p.ustawienia.zakres.pary, SEJF_OD, SEJF_DO)
    u = Ustawienia(zakres, ((SEJF_OD, SEJF_DO),), p.ustawienia.koszty, ziarno=p.ustawienia.ziarno)
    zrodlo = z_obok(
        Prawdziwe(
            sciezki.dane(), SEJF_OD - ROZGRZEWKA, SEJF_DO, przepustka, skrot_definicji(next(iter(d.values())))
        ),
        d.values(),
    )
    licz = Liczenie(
        u,
        zrodlo,
        licznik=licznik,
        dane=DANE,
        folder=None if powtorka else folder,
        przepustka=przepustka,
    )
    w = licz("sejf", [("sejf", n, Praca("przebieg", x, u.koszty)) for n, x in d.items()])
    sejf = {n: _z_sejfu(tabela(y), u) for n, y in zip(d, w, strict=True)}

    def ze_sejfem(x: dict) -> dict:
        if x["nazwa"] not in sejf:
            return x
        y = sejf[x["nazwa"]]
        werdykt, powody = ocena.werdykt_z_sejfu(y["n"], y["srednia"], st.Niepewnosc(**x["przedzial"]))
        return {**x, "werdykt": werdykt, "powody": powody, "sejf": {**y, "definicja": d[x["nazwa"]]}}

    strategie = [ze_sejfem(x) for x in wynik["strategie"]]
    return {**wynik, "strategie": strategie, "sejf": {"od": SEJF_OD, "do": SEJF_DO, "strategie": list(d)}}


def sejf_byl_otwarty(p: Protokol, wynik: dict) -> bool:
    otwarte = {s for z in sejf_programu().otwarcia() for s in z["skroty"].values()}
    d = obiecujace(p, wynik)
    return bool(d) and {skrot_definicji(x) for x in d.values()} <= otwarte


def sejf_raz(p: Protokol, wynik: dict, folder: Path) -> dict:
    """The only opening. If it was already recorded for the same rules, counts the same result again.

    The program may have stopped after the opening and before saving what came out. Without this the
    result would be lost for good. The repeat goes to the history too.
    """
    return otworz_sejf(p, wynik, folder, powtorka=sejf_byl_otwarty(p, wynik))


def _z_sejfu(t: dict, u: Ustawienia) -> dict:
    tyg = ocena.tygodnie(t["wejscie_t"])
    od, do = (int(x) for x in ocena.tygodnie(np.array([SEJF_OD, SEJF_DO - 1])))
    n = st.bootstrap(t["r"], tyg, od, do, ziarno=u.ziarno)
    return {
        "n": len(t["r"]), "srednia": n.srednia, "od": n.od, "do": n.do, "obsuniecie": st.obsuniecie(t["r"]),
        "suma": float(t["r"].sum()),
    }  # fmt: skip


def te_same(a: object, b: object, gdzie: str = "wynik") -> list[str]:
    """Places where two results differ. Only the number of runs may grow."""
    if isinstance(a, dict) and isinstance(b, dict):
        klucze = {k for k in (*a, *b) if k not in ("przebiegi",)}
        return [z for k in sorted(klucze, key=str) for z in te_same(a.get(k), b.get(k), f"{gdzie}.{k}")]
    if isinstance(a, list | tuple) and isinstance(b, list | tuple) and len(a) == len(b):
        return [z for i, (x, y) in enumerate(zip(a, b, strict=True)) for z in te_same(x, y, f"{gdzie}[{i}]")]
    return [] if a == b else [gdzie]


def zapisz(plik: Path, tresc: str) -> None:
    pliki.zapisz_tekst(plik, tresc)


def csv(transakcje: list[dict], kropka: Callable[[float], str] = "{:.5f}".format) -> str:
    """Trades for a spreadsheet: semicolons, one line per trade, times in New York."""
    kolumny = {
        "para": "Para", "kier": "Kierunek", "wejscie_t": "Wejście (NY)", "wejscie": "Cena wejścia", "sl": "SL", "tp1": "TP1",
        "tp2": "TP2", "wyjscie1_t": "TP1 osiągnięty (NY)", "wyjscie_t": "Wyjście (NY)", "wyjscie": "Cena wyjścia",
        "powod": "Powód wyjścia", "r": "Wynik w R", "koszt_spread": "Spread w R", "koszt_poslizg": "Poślizg w R",
        "koszt_swap": "Swap w R",
    }  # fmt: skip
    if any(t.get("czesc_t") for t in transakcje):  # most strategies close the whole position at once
        i = list(kolumny).index("wyjscie_t")
        czesc = {"czesc_t": "Część zamknięta (NY)", "czesc": "Cena części"}
        kolumny = dict([*list(kolumny.items())[:i], *czesc.items(), *list(kolumny.items())[i:]])

    def pole(k: str, x: object) -> str:
        if x is None or (k in ("wyjscie1_t", "czesc_t") and not x):
            return ""
        if k == "kier":
            return "long" if x == 1 else "short"
        if k.endswith("_t"):
            return czas.tekst_ny(int(x))  # type: ignore[call-overload]
        return kropka(x).replace(".", ",") if isinstance(x, float) else str(x)

    wiersze = [";".join(kolumny.values())]
    wiersze += [";".join(pole(k, t[k]) for k in kolumny) for t in transakcje]
    return "\ufeff" + "\r\n".join(wiersze) + "\r\n"
