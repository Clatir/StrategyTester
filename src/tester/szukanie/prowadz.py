"""Counts all configurations of a search on the earlier years. Rules: docs/moduly/szukanie.md."""

from __future__ import annotations

import io
import json
import zipfile
from collections import Counter, deque
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, Executor, Future, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .. import zegar
from ..badanie import GB_NA_PROCES, GB_Z_OBOK, STRAZNIK, CenySieZmienily, Postep
from ..historia import skrot
from ..licznik import Licznik, kod_zasad
from ..ocena import tygodnie
from ..pliki import czytaj_bajty, zapisz_bajty
from ..pracownik import Kontrola, Zrodlo
from ..przebieg import Przerwane, Zakres
from ..rownolegle import na_ile_czesci, naraz
from ..sejf import skrot_definicji
from ..silnik import Koszty
from ..strategia import wczytaj
from ..wersja import wersja_metody
from .pracownik import do_kontroli, policz_paczke, skontroluj_paczke, zwolnij
from .umowa import PACZKA, TRANSZA, WERSJA_SZUKANIA, Konfiguracja, Lata, Przesiew

PRZESIEW = "przesiew"  # name of this stage in reports of progress
POLA = ("suma", "ile", "kwadraty", "trafne")


def przesiej(
    plan: Sequence[Konfiguracja], lata: Lata, koszty: Koszty, zrodlo: Zrodlo, *, licznik: Licznik, dane: str,
    pula: Executor | None = None, folder: Path | None = None, postep: Postep | None = None,
    przerwij: Callable[[], bool] | None = None, do_kiedy: float | None = None,
) -> Przesiew:  # fmt: skip
    """Results of the plan in the years of the choice. The later years are cut off before anything is computed.

    `zrodlo`: one for the whole search, from `obok.z_obok`. `folder`: finished parts, so that an interrupted
    search goes on from where it stopped. `do_kiedy`: after this moment (the clock of `zegar`) only the first
    batch would still start. What is ready is the beginning of the plan, the same as with a smaller limit.
    """
    p = _Liczenie(plan, lata, koszty, zrodlo, licznik, dane, pula, folder, postep, przerwij)
    od, do = (int(x) for x in tygodnie(np.array([lata.przesiew[0], lata.przesiew[1] - 1])))
    n, tygodni = len(plan), do - od + 1
    cale: dict[str, np.ndarray] = {
        "suma": np.zeros((n, tygodni)), "ile": np.zeros((n, tygodni), np.int32),
        "kwadraty": np.zeros(n), "trafne": np.zeros(n, np.int64),
    }  # fmt: skip
    policzone = 0
    while policzone < n:
        t = p.transza(policzone)
        if policzone and t.brak and do_kiedy is not None and zegar.teraz() >= do_kiedy:
            break
        for para, w in sorted(p.policz(t).items()):  # a sum of floats depends on the order
            wiersze = policzone + np.array(t.wiersze[para])
            for pole, x in cale.items():
                x[wiersze] += w[pole]
        policzone += len(t.plan)
        if postep and not t.brak:
            postep(PRZESIEW, policzone, n)
    p.zwolnij()
    return Przesiew(
        **{k: x[:policzone] for k, x in cale.items()}, tydzien_od=od, policzone=policzone,
        skroty_danych=dict(sorted(p.skroty.items())),
    )  # fmt: skip


@dataclass
class _Transza:
    od: int
    plan: Sequence[Konfiguracja]
    wiersze: dict[str, list[int]]  # pair -> which configurations of the batch it has
    pliki: dict[str, Path]
    gotowe: dict[str, dict]  # pair -> its finished results

    @property
    def brak(self) -> list[str]:
        return [p for p in self.wiersze if p not in self.gotowe]


@dataclass
class _Liczenie:
    plan: Sequence[Konfiguracja]
    lata: Lata
    koszty: Koszty
    zrodlo: Zrodlo
    licznik: Licznik
    dane: str
    pula: Executor | None
    folder: Path | None
    postep: Postep | None
    przerwij: Callable[[], bool] | None
    skroty: dict[str, str] = field(default_factory=dict)  # pair -> fingerprint of its candles
    kontrole: dict[int, list[Kontrola]] = field(default_factory=dict)  # what the guard has to see, by batch
    sprawdzone: int = 0

    def __post_init__(self) -> None:
        # A configuration that cannot be built has to fail before anything is counted.
        z_obok = any([wczytaj(k.definicja).obok for k in self.plan])
        self.ile = naraz(self.pula, GB_Z_OBOK if z_obok else GB_NA_PROCES) if self.pula else 1
        odcisk = getattr(self.zrodlo, "odcisk", lambda _: "")
        self.odciski = {p: odcisk(p) for p in dict.fromkeys(p for k in self.plan for p in k.pary)}
        self.w_liczniku = {
            _tozsamosc(w["zasady"], w["kod_zasad"], w["zakres"], w["koszty"])
            for w in self.licznik.wpisy()
            if w["typ"] == "start" and w["rodzaj"] == "wariant"
        }

    def _zakres(self, k: Konfiguracja) -> dict:
        return Zakres(k.pary, *self.lata.przesiew).slownik()

    def transza(self, od: int) -> _Transza:
        plan = self.plan[od : od + TRANSZA]
        wiersze = {p: [i for i, k in enumerate(plan) if p in k.pary] for k in plan for p in k.pary}
        zasady = [(skrot_definicji(k.definicja), kod_zasad(k.definicja)) for k in plan]
        pliki = {}
        if self.folder:
            # With the version of the whole method: the guard is not among the rules of a strategy, but a
            # part that only an older guard has passed must not stay.
            for p, nr in wiersze.items():
                klucz = [WERSJA_SZUKANIA, wersja_metody(), self.dane, p, self.odciski[p], self.lata.przesiew, self.koszty.slownik(), [zasady[i] for i in nr]]  # fmt: skip
                pliki[p] = self.folder / f"{od:04d}-{p}-{skrot(klucz)}.npz"
        gotowe = {p: w for p, f in pliki.items() if (w := _z_pliku(f))}
        # Files that outlived the counter would give results nobody counted.
        if not all(_tozsamosc(*z, self._zakres(k), self.koszty.slownik()) in self.w_liczniku for k, z in zip(plan, zasady, strict=True)):  # fmt: skip
            gotowe = {}
        for p, w in gotowe.items():
            self._te_same_ceny(p, str(w["dane"]))
        return _Transza(od, plan, wiersze, pliki, gotowe)

    def policz(self, t: _Transza) -> dict[str, dict]:
        """Results of the batch by pair. All of it is in the counter before the first computation."""
        if not t.brak:
            return t.gotowe
        proby = self.licznik.rozpocznij_wiele(
            [
                {"rodzaj": "wariant", "strategia": k.definicja["nazwa"], "definicja": k.definicja,
                 "zakres": self._zakres(k), "koszty": self.koszty.slownik(), "dane": self.dane}
                for k in t.plan
            ]
        )  # fmt: skip
        try:
            self._skontroluj(t.od)
            wyniki = t.gotowe | self._policz(t, proby)
        except BaseException as e:
            self.licznik.zakoncz_wiele([(q, {"blad": f"{type(e).__name__}: {e}"}) for q in proby])
            raise
        self.licznik.zakoncz_wiele(zip(proby, _krotko(t, wyniki), strict=True))
        return wyniki

    def _skontroluj(self, od: int) -> None:
        """Every block that the batch has and the earlier ones do not, before any new result of the batch.

        Batch by batch, so that the time limit and a break work here too. What stands in the ready parts was
        checked before they were written.
        """
        if not self.kontrole:
            self.kontrole = {o: self._ulozone(o) for o in range(od, len(self.plan), TRANSZA)}
        kontrole, razem = self.kontrole[od], sum(map(len, self.kontrole.values()))
        for nr, dane in self._wykonaj([(skontroluj_paczke, self.zrodlo, k) for k in kontrole]):
            self._te_same_ceny(kontrole[nr].para, dane)
            self.sprawdzone += 1
            if self.postep:
                self.postep(STRAZNIK, self.sprawdzone, razem)

    def _ulozone(self, od: int) -> list[Kontrola]:
        na_pare: dict[str, list[dict]] = {}
        for d, p in do_kontroli(self.plan[od : od + TRANSZA], self.plan[:od]):
            na_pare.setdefault(p, []).append(d)
        # Alike ones together: blocks they share are computed once.
        razem = [
            (p, tuple(d[i : i + PACZKA]))
            for p, x in na_pare.items() for d in [sorted(x, key=_blok)] for i in range(0, len(d), PACZKA)
        ]  # fmt: skip
        n = na_ile_czesci(len(razem), self.ile) if razem else 1
        return [Kontrola(p, d, self.lata.przesiew[1], (i, n)) for p, d in razem for i in range(n)]

    def _policz(self, t: _Transza, proby: Sequence) -> dict[str, dict]:
        # Neighbours differ only in what the blocks do not see, so most of their events are the same.
        kolej = sorted(range(len(t.plan)), key=lambda i: (t.plan[i].podstawa, _blok(t.plan[i].definicja), i))
        paczki = []
        for p in t.brak:  # pair after pair, so that an interrupted batch keeps the finished ones
            moje = [i for i in kolej if p in t.plan[i].pary]
            paczki += [(p, moje[i : i + PACZKA]) for i in range(0, len(moje), PACZKA)]
        zadania = [
            (policz_paczke, self.zrodlo, p, [t.plan[i] for i in w], [proby[i] for i in w], self.koszty,
             *self.lata.przesiew, self.odciski[p])
            for p, w in paczki
        ]  # fmt: skip
        zostalo = Counter(p for p, _ in paczki)
        czesci: dict[str, list[tuple[list[int], dict]]] = {p: [] for p in t.brak}
        gotowe = {}
        for zrobione, (nr, w) in enumerate(self._wykonaj(zadania)):
            p, ktore = paczki[nr]
            self._te_same_ceny(p, w["dane"])
            czesci[p].append((ktore, w))
            zostalo[p] -= 1
            if not zostalo[p]:
                gotowe[p] = _zloz(t.wiersze[p], czesci.pop(p))
                if t.pliki:
                    zapisz_bajty(t.pliki[p], _bajty(gotowe[p]))
            if self.postep:
                self.postep(PRZESIEW, t.od + len(t.plan) * (zrobione + 1) // len(paczki), len(self.plan))
        return gotowe

    def zwolnij(self) -> None:
        """The same processes go on to the finalists and would hold these candles next to the new ones."""
        if self.pula:
            wait([self.pula.submit(zwolnij) for _ in range(getattr(self.pula, "_max_workers", self.ile))])
        else:
            zwolnij()

    def _te_same_ceny(self, para: str, dane: str) -> None:
        if self.skroty.setdefault(para, dane) != dane:
            raise CenySieZmienily("Ceny zmieniły się w trakcie przeszukiwania. Uruchom je jeszcze raz.")

    def _wykonaj(self, zadania: Sequence[tuple]) -> Iterator[tuple[int, Any]]:
        """(number of the task, its result) in the order in which they end, at most `ile` at once."""

        def sprawdz() -> None:
            if self.przerwij and self.przerwij():
                raise Przerwane("Przeszukiwanie przerwane.")

        kolejka = deque(enumerate(zadania))
        if not self.pula:
            for nr, (f, *a) in kolejka:
                sprawdz()
                yield nr, f(*a)
            return
        w_toku: dict[Future, int] = {}
        try:
            while kolejka or w_toku:
                sprawdz()
                while kolejka and len(w_toku) < self.ile:
                    nr, z = kolejka.popleft()
                    w_toku[self.pula.submit(*z)] = nr
                for x in wait(w_toku, timeout=0.5, return_when=FIRST_COMPLETED).done:
                    yield w_toku.pop(x), x.result()
        finally:
            for x in w_toku:
                x.cancel()


def _tozsamosc(zasady: str, kod: str, zakres: dict, koszty: dict) -> tuple[str, ...]:
    return zasady, kod, skrot(zakres), skrot(koszty)


def _blok(d: dict) -> str:
    return json.dumps([d[x] for x in ("sygnal", "kontekst", "potwierdzenie")], sort_keys=True)


def _zloz(wiersze: list[int], czesci: list[tuple[list[int], dict]]) -> dict:
    """Tasks of one pair put together, in the order of the plan."""
    kolej = np.argsort(np.concatenate([w for w, _ in czesci]))
    return {
        "dane": czesci[0][1]["dane"],
        **{pole: np.concatenate([x[pole] for _, x in czesci])[kolej] for pole in POLA},
    }


def _krotko(t: _Transza, wyniki: dict[str, dict]) -> list[dict]:
    """Main figures for the counter."""
    suma, ile = np.zeros(len(t.plan)), np.zeros(len(t.plan), np.int64)
    for p, w in sorted(wyniki.items()):
        suma[t.wiersze[p]] += w["suma"].sum(axis=1)
        ile[t.wiersze[p]] += w["ile"].sum(axis=1)
    return [
        {"transakcje": int(n), "sredni_r": float(s / n) if n else None, "suma_r": float(s)}
        for s, n in zip(suma, ile, strict=True)
    ]


def _bajty(w: dict) -> bytes:
    b = io.BytesIO()
    np.savez_compressed(b, **w)
    return b.getvalue()


def _z_pliku(plik: Path) -> dict | None:
    """A finished part. A damaged one is computed again."""
    try:
        with np.load(io.BytesIO(czytaj_bajty(plik)), allow_pickle=False) as z:
            return {k: z[k] for k in ("dane", *POLA)}
    except (OSError, EOFError, ValueError, KeyError, zipfile.BadZipFile):
        return None
