"""One run of one strategy: counter first, then the future guard, then the engine."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, fields, replace

import numpy as np

from . import sejf, statystyka
from .licznik import Licznik, Proba, pilnuj
from .przyszlosc import Wersja, sprawdz
from .silnik import Koszty, Tasma, Transakcje, symuluj
from .strategia import Budowniczy, Plan, Rynek, Strategia, zbuduj
from .swiece import DaneM1


class Przerwane(Exception):
    pass


@dataclass(frozen=True)
class Zakres:
    pary: tuple[str, ...]
    od: int
    do: int

    def __post_init__(self) -> None:
        if not self.pary or len(set(self.pary)) != len(self.pary):
            raise ValueError("Podaj co najmniej jedną parę, każdą tylko raz.")
        if self.od >= self.do:
            raise ValueError("Początek zakresu musi być wcześniejszy niż koniec.")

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
        if p.name == "skrot":
            continue
        if p.name == "obok":
            # Nothing is added without other pairs, so fingerprints of older results stay the same.
            h.update("".join(skrot_danych(x) for x in v).encode())
        elif p.name == "makro":
            h.update(v.odcisk().encode() if v else b"")
        else:
            h.update(v.tobytes() if isinstance(v, np.ndarray) else repr(v).encode())
    return h.hexdigest()


def policz_pare(
    s: Strategia,
    m1: DaneM1,
    koszty: Koszty,
    *,
    proba: Proba | None = None,
    przepustka: sejf.Przepustka | None = None,
    ziarno: int = 0,
    rynek: Rynek | None = None,
    buduj: Budowniczy | None = None,
    straznik: bool = True,
    od: int | None = None,
    tasma: Tasma | None = None,
    dane: str | None = None,
    opoznienie: int = 0,
) -> WynikPary:
    """`od`: signals count from here, earlier candles only warm up the indicators.

    `buduj` replaces the blocks with own code; the guard and the engine stay the same.
    `tasma`, `rynek`, `dane`: already computed for the same candles.
    `opoznienie`: minutes between the last condition and the entry.
    `straznik=False` only when the same plan was already checked, for example with other costs.
    """
    if buduj and m1.prawdziwe:
        raise ValueError("Własny kod zamiast klocków działa tylko na danych syntetycznych.")
    skrot = sejf.skrot_definicji(s.slownik())
    sejf.pilnuj(m1.wiedza_do, m1.prawdziwe, przepustka, skrot)
    rynek = rynek or Rynek(m1)
    plan = buduj(m1) if buduj else zbuduj(s, rynek)
    if straznik:
        jeszcze_raz = (lambda r: buduj(r.m1)) if buduj else (lambda r: zbuduj(s, r))
        sprawdz([Wersja(plan, jeszcze_raz, s.kroki)], rynek, ziarno=ziarno)
    if od is not None:
        plan = plan.od(od)
    if opoznienie:
        z = plan.zlecenia
        # Validity moves too, otherwise the answer would be about expired signals and not about being late.
        plan = replace(
            plan,
            zlecenia=replace(z, gotowe=z.gotowe + 60 * opoznienie, wazne_do=z.wazne_do + 60 * opoznienie),
        )
    if m1.prawdziwe:  # the engine asks too, but it does not know about the delay
        pierwszy = int(plan.zlecenia.sygnal.min(initial=m1.wiedza_do))
        pilnuj(proba, zasady=skrot, koszty=koszty.slownik(), para=m1.para, od=pierwszy, do=m1.wiedza_do, opoznienie=opoznienie)  # fmt: skip
    t = symuluj(
        tasma or Tasma.z(m1),
        plan.zlecenia,
        koszty,
        plan.wyjscia,
        s.okna,
        przepustka=przepustka,
        skrot=skrot,
        proba=proba,
        ziarno=ziarno,
        trzymanie=s.trzymanie,
        dni=s.numery_dni,
        zarzadzanie=s.silnikowe,
        za_swingiem=plan.za_swingiem,
    )
    return WynikPary(m1.para, t, plan, dane or skrot_danych(m1))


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
    """Runs on every pair. The trial is counted even when it fails or is interrupted.

    `zrodlo` may return earlier candles than the range: they warm up the indicators. Trades start
    from signals inside the range and nothing after its end is used.
    """
    zapis = licznik.rozpocznij(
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
            m1 = zrodlo(para)
            if m1.wiedza_do < zakres.do:
                raise ValueError(f"Dane {para} kończą się przed końcem zakresu testu.")
            m1 = m1.do(zakres.do)
            wyniki.append(
                policz_pare(s, m1, koszty, proba=zapis, przepustka=przepustka, ziarno=ziarno, od=zakres.od)
            )
        w = Wynik(zapis.nr, s, zakres, koszty, tuple(wyniki))
        licznik.zakoncz(zapis, {**w.skrot(), "dane": {x.para: x.dane for x in wyniki}})
        return w
    except BaseException as e:
        licznik.zakoncz(zapis, {"blad": f"{type(e).__name__}: {e}"})
        raise
