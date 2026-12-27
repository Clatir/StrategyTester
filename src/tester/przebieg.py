"""One run of one strategy: counter first, then the future guard, then the engine."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, fields

import numpy as np

from . import sejf, statystyka
from .licznik import Licznik
from .przyszlosc import KONTROLE, sprawdz
from .silnik import Koszty, Tasma, Transakcje, symuluj
from .strategia import Budowniczy, Plan, Rynek, Strategia, budowniczy, zbuduj
from .swiece import DaneM1


class Przerwane(Exception):
    pass


@dataclass(frozen=True)
class Zakres:
    pary: tuple[str, ...]
    od: int
    do: int

    def slownik(self) -> dict:
        return {"pary": sorted(self.pary), "od": self.od, "do": self.do}


@dataclass(frozen=True)
class WynikPary:
    para: str
    transakcje: Transakcje
    plan: Plan
    dane: str  # fingerprint of the candles used


@dataclass(frozen=True)
class Wynik:
    nr: int
    strategia: Strategia
    zakres: Zakres
    koszty: Koszty
    pary: tuple[WynikPary, ...]

    def tabela(self) -> dict[str, np.ndarray]:
        """All trades of all pairs in the order they were closed."""
        kol = [w.transakcje.kolumny() for w in self.pary]
        t = {k: np.concatenate([x[k] for x in kol]) for k in kol[0]} if kol else {}
        t["para"] = np.repeat([w.para for w in self.pary], [len(w.transakcje) for w in self.pary])
        kolej = np.lexsort((t["para"], t["wejscie_t"], t["wyjscie_t"]))
        return {k: v[kolej] for k, v in t.items()}

    def skrot(self) -> dict:
        """Main figures, written to the counter next to the settings."""
        r = self.tabela()["r"]
        return {
            "transakcje": len(r), "sredni_r": float(r.mean()) if len(r) else None, "suma_r": float(r.sum()),
            "obsuniecie_r": statystyka.obsuniecie(r),
        }  # fmt: skip


def skrot_danych(d: DaneM1) -> str:
    h = hashlib.blake2b(digest_size=8)
    for p in fields(d):
        v = getattr(d, p.name)
        h.update(v.tobytes() if isinstance(v, np.ndarray) else repr(v).encode())
    return h.hexdigest()


def policz_pare(
    s: Strategia,
    m1: DaneM1,
    koszty: Koszty,
    *,
    przepustka: sejf.Przepustka | None = None,
    ziarno: int = 0,
    rynek: Rynek | None = None,
    buduj: Budowniczy | None = None,
    kontrole: int = KONTROLE,
) -> WynikPary:
    """`buduj` replaces the blocks with own code; the guard and the engine stay the same."""
    skrot = sejf.skrot_definicji(s.slownik())
    sejf.pilnuj(m1.wiedza_do, m1.prawdziwe, przepustka, skrot)
    rynek = rynek or Rynek(m1)
    plan = buduj(m1) if buduj else zbuduj(s, rynek)
    sprawdz(buduj or budowniczy(s), m1, plan, ile=kontrole, ziarno=ziarno)
    t = symuluj(
        Tasma.z(m1),
        plan.zlecenia,
        koszty,
        plan.wyjscia,
        s.okna,
        przepustka=przepustka,
        skrot=skrot,
        ziarno=ziarno,
    )
    return WynikPary(m1.para, t, plan, skrot_danych(m1))


def uruchom(
    s: Strategia,
    zrodlo: Callable[[str], DaneM1],
    zakres: Zakres,
    koszty: Koszty,
    licznik: Licznik,
    *,
    rodzaj: str = "wariant",
    dane: str = "EODHD M1",
    przepustka: sejf.Przepustka | None = None,
    ziarno: int = 0,
    postep: Callable[[int, int, str], None] | None = None,
    przerwij: Callable[[], bool] | None = None,
) -> Wynik:
    """Runs on every pair. The trial is counted even when it fails or is interrupted."""
    nr = licznik.rozpocznij(
        rodzaj,
        s.nazwa,
        s.slownik(),
        zakres=zakres.slownik(),
        koszty=koszty.slownik(),
        dane=dane,
        ziarno=ziarno,
    )
    try:
        wyniki = []
        for i, para in enumerate(zakres.pary):
            if przerwij and przerwij():
                raise Przerwane("Test przerwany.")
            if postep:
                postep(i, len(zakres.pary), para)
            wyniki.append(policz_pare(s, zrodlo(para), koszty, przepustka=przepustka, ziarno=ziarno))
        w = Wynik(nr, s, zakres, koszty, tuple(wyniki))
        licznik.zakoncz(nr, {**w.skrot(), "dane": {x.para: x.dane for x in wyniki}})
        return w
    except BaseException as e:
        licznik.zakoncz(nr, {"blad": f"{type(e).__name__}: {e}"})
        raise
