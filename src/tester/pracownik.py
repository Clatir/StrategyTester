"""Everything a study computes for one pair, done in one process so that candles are loaded once."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, fields, replace
from math import ceil

import numpy as np

from . import ocena
from .klocki.narzedzia import NA_MIEJSCU
from .licznik import Proba
from .przebieg import policz_pare, skrot_danych
from .przyszlosc import sprawdz, wersje
from .sejf import Przepustka, skrot_definicji
from .silnik import Koszty, Tasma, Transakcje, Trzymanie, symuluj
from .silnik.losowe import losowe
from .strategia import Plan, Rynek, Strategia, maski_kontekstu, wczytaj, zbuduj
from .swiece import DaneM1, Gotowe

Zrodlo = Callable[[str], DaneM1]
ILE_POZIOMOW = 100  # versions of a strategy with random levels


@dataclass(frozen=True)
class Praca:
    """One computation on every pair.

    `rodzaj`: "przebieg" gives trades; "losowe" gives random entries in place of the trades listed in
    `wejscia`; "kontekst" does the same, but only where the contexts of the strategy hold; "poziomy"
    gives trades of the same strategy with random levels.
    """

    rodzaj: str
    definicja: dict
    koszty: Koszty
    straznik: bool = True
    wejscia: dict[str, np.ndarray] = field(default_factory=dict)  # pair -> entry times
    ziarno: int = 0
    opoznienie: int = 0  # minutes added before the entry
    proba: Proba | None = None

    @property
    def do_kontroli(self) -> bool:
        """Random entries repeat a strategy that has given its trades, so it was checked before them."""
        return self.straznik and self.rodzaj == "przebieg"


@dataclass(frozen=True)
class Kontrola:
    """Some of the checks of the future guard: one pair and versions of one strategy."""

    para: str
    definicje: tuple[dict, ...]
    do: int
    czesc: tuple[int, int] = (0, 1)


@dataclass(frozen=True)
class Zadanie:
    para: str
    prace: tuple[Praca, ...]
    od: int  # signals count from here
    do: int
    test_od: int  # random entries are drawn from here
    ile: int
    przepustka: Przepustka | None = None
    # Per strategy: what the guard has to pass on this pair before there is any result.
    kontrole: tuple[tuple[dict, ...], ...] = ()


def _dane(zrodlo: Zrodlo, para: str, do: int) -> DaneM1:
    m1 = zrodlo(para)
    if m1.wiedza_do < do:
        raise ValueError(f"Dane {para} kończą się przed końcem zakresu testu.")
    return m1.do(do)


def skontroluj(zrodlo: Zrodlo, k: Kontrola) -> str:
    """Raises `CzytaPrzyszlosc`. Returns the fingerprint of the candles it has seen."""
    m1 = _dane(zrodlo, k.para, k.do)
    rynek = Rynek(m1)
    sprawdz(wersje((wczytaj(d, ablacja=True) for d in k.definicje), rynek), rynek, czesc=k.czesc)
    return skrot_danych(m1)


def policz(zrodlo: Zrodlo, z: Zadanie) -> dict:
    """Results of all computations of the task, in the same order."""
    m1 = _dane(zrodlo, z.para, z.do)
    rynek, tasma, dane = Rynek(m1), Tasma.z(m1), skrot_danych(m1)
    # Once per pair, and only next to the random entries: those are counted for the chosen variants alone.
    dni = ocena.zmiennosc_dni(rynek.swiece("D")) if any(p.rodzaj == "losowe" for p in z.prace) else None
    # A hundred versions ask for the same candles and the same clock.
    z_pamiecia = Rynek(Gotowe(m1).do(m1.wiedza_do)) if any(p.rodzaj == "poziomy" for p in z.prace) else rynek
    wyniki = []
    for p in z.prace:
        s = wczytaj(p.definicja, ablacja=True)
        if p.rodzaj == "poziomy":
            wyniki.append(_losowe_poziomy(s, p, z, z_pamiecia, tasma))
            continue
        if p.rodzaj != "przebieg":
            wyniki.append(_nasladuj(s, p, z, rynek, tasma))
            if dni and p.rodzaj == "losowe":
                wyniki[-1]["zmiennosc"] = ocena.w_chwili(dni, wyniki[-1]["wejscie_t"])
            continue
        w = policz_pare(
            s, m1, p.koszty, proba=p.proba, przepustka=z.przepustka, rynek=rynek, tasma=tasma, od=z.od,
            straznik=p.straznik, ziarno=p.ziarno, dane=dane, opoznienie=p.opoznienie,
        )  # fmt: skip
        x = w.transakcje
        wyniki.append(
            {"kolumny": x.kolumny(), "odrzucone": x.odrzucone, "lejek": w.plan.lejek, "otwarta": x.otwarta_od}
        )
    return {"para": z.para, "dane": dane, "wyniki": wyniki}


def tygodni_razem(t: Trzymanie) -> int:
    """Weeks that random entries and resampling keep together: twice the longest trade, one when it ends on Friday."""
    return 2 * ceil(t.dni / 7) if t.weekend else 1


def _nasladuj(s: Strategia, p: Praca, z: Zadanie, rynek: Rynek, tasma: Tasma) -> dict:
    plan = zbuduj(s, rynek).od(z.od)
    wspolne: dict = dict(
        przepustka=z.przepustka, skrot=skrot_definicji(s.slownik()), proba=p.proba,
        zarzadzanie=s.silnikowe, za_swingiem=plan.za_swingiem,
    )  # fmt: skip
    x = symuluj(
        tasma,
        plan.zlecenia,
        p.koszty,
        plan.wyjscia,
        s.okna,
        trzymanie=s.trzymanie,
        dni=s.numery_dni,
        **wspolne,
    )
    x = _wybierz(x, np.isin(x.wejscie_t, p.wejscia[z.para]))
    zlec = plan.zlecenia.wybierz(x.zlecenie)
    r = losowe(
        tasma, x, zlec.udzial1, ~np.isnan(zlec.limit), p.koszty, plan.wyjscia, s.okna, od=z.test_od, do=z.do,
        ile=z.ile, ziarno=p.ziarno, zegar=bool(s.sygnal.klocek.zegar and s.sygnal.klocek.zegar(s.sygnal.ustawienia)),
        na_czas=s.tp["typ"] == "kontekst", na_zero=zlec.na_zero, trzymanie=s.trzymanie, dni=s.numery_dni, blok=tygodni_razem(s.trzymanie),
        maski=maski_kontekstu(plan, rynek.m1) if p.rodzaj == "kontekst" else None,
        **wspolne,
    )  # fmt: skip
    jest = ~np.isnan(r)
    ile = jest.sum(axis=1)
    suma = np.where(jest, r, 0.0)
    return {
        "suma": suma.sum(axis=0), "kwadraty": (suma**2).sum(axis=0), "n": jest.sum(axis=0), "wejscie_t": x.wejscie_t,
        # What a trade like this one gives on average when only its moment is random.
        "srednie": np.divide(suma.sum(axis=1), ile, out=np.full(len(x), np.nan), where=ile > 0),
        "warunki": _warunki(s, plan, x.zlecenie) if p.rodzaj == "losowe" else None,
    }  # fmt: skip


def _losowe_poziomy(s: Strategia, p: Praca, z: Zadanie, rynek: Rynek, tasma: Tasma) -> dict:
    """Trades of the versions with random levels, one version after another; `ile`: how many each of them has.

    The first one is the strategy itself, but only with those of its levels that could have been drawn.
    The guard does not see them: they are made of the same blocks, and a test of every such block checks
    that its draws do not know the future either.
    """
    skrot = skrot_definicji(s.slownik())
    czesci: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    for los in (NA_MIEJSCU, *range(ILE_POZIOMOW)):
        if czesci and not s.z_poziomami:  # nothing to draw: every version is the same
            czesci.append(czesci[0])
            continue
        plan = zbuduj(s.z_losowymi(los), rynek).od(z.od)
        x = symuluj(
            tasma, plan.zlecenia, p.koszty, plan.wyjscia, s.okna, przepustka=z.przepustka, skrot=skrot, proba=p.proba,
            trzymanie=s.trzymanie, dni=s.numery_dni, zarzadzanie=s.silnikowe, za_swingiem=plan.za_swingiem,
        )  # fmt: skip
        m = x.wejscie_t >= z.test_od
        czesci.append((x.r[m], x.wejscie_t[m], x.wyjscie_t[m]))
    r, wejscie, wyjscie = (np.concatenate(k) for k in zip(*czesci, strict=True))
    return {"r": r, "wejscie_t": wejscie, "wyjscie_t": wyjscie, "ile": np.array([len(c[0]) for c in czesci])}


def _wybierz(x: Transakcje, m: np.ndarray) -> Transakcje:
    return replace(
        x, **{f.name: getattr(x, f.name)[m] for f in fields(x) if f.name not in ("odrzucone", "otwarta_od")}
    )


def _warunki(s: Strategia, plan: Plan, zlecenia: np.ndarray) -> list[list[dict]]:
    """Per trade: the events it came from, with their chart points."""
    zrodla = [
        *(("kontekst", w, z, plan.nr_kontekstu[:, i]) for i, (w, z) in enumerate(zip(s.kontekst, plan.konteksty, strict=True))),
        ("sygnal", s.sygnal, plan.sygnaly, plan.nr_sygnalu),
        *(("potwierdzenie", w, z, plan.nr_potwierdzenia[:, i]) for i, (w, z) in enumerate(zip(s.potwierdzenie, plan.potwierdzenia, strict=True))),
    ]  # fmt: skip

    def jeden(rola: str, w, z, e: int) -> dict:
        strefa = [float(z.strefa_od[e]), float(z.strefa_do[e])]
        return {
            "rola": rola, "klocek": w.klocek.id, "nazwa": w.klocek.nazwa, "interwal": w.interwal,
            "rodzaj": z.rodzaje[int(z.rodzaj[e])], "znane": int(z.znane[e]),
            "strefa": strefa if np.isfinite(strefa).all() else None,
            "punkty": [
                [n, int(t), float(c)] for n, t, c in zip(z.punkty, z.pkt_t[e], z.pkt_c[e], strict=True) if np.isfinite(c)
            ],
        }  # fmt: skip

    # A confirmation given by the signal itself has no event of its own.
    return [[jeden(r, w, z, int(nr[a])) for r, w, z, nr in zrodla if nr[a] >= 0] for a in zlecenia]
