"""The whole study of one or more strategies: from the variants to the verdict. Rules: docs/protokol.md.

The program uses the same code. A strategy without variants has nothing to choose, so its whole range
is the test; with variants every test window uses the variant that was best before it.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import pickle
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, Executor, Future, wait
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path

import numpy as np

from . import czas, ocena
from . import statystyka as st
from .bledy import BladUzytkownika
from .historia import skrot
from .klocki import REJESTR
from .klocki.narzedzia import odmien
from .licznik import Licznik, kod_zasad
from .pliki import czytaj_bajty, zapisz_bajty
from .pracownik import ILE_POZIOMOW, Kontrola, Praca, Zadanie, Zrodlo, policz, skontroluj, tygodni_razem
from .przebieg import Przerwane, Zakres
from .rownolegle import na_ile_czesci, naraz
from .sejf import Przepustka, skrot_definicji
from .silnik import Koszty
from .silnik.realizacja import POWODY
from .silnik.zlecenia import DO_PIATKU
from .strategia import (  # fmt: skip
    GRANICE,
    bez_klocka,
    klocki,
    nazwy_dni,
    opis_granic,
    opis_zarzadzania,
    opisz,
    tylko_godzina,
    uloz_dni,
    wczytaj,
)
from .wersja import wersja_kodu, wersja_metody

MIN_NAUKI = 30  # fewer trades than this say nothing about which variant is better
PRZERWA = 7 * 86400  # between learning and test; longer than the longest possible trade
SPREADY = (0.0, 0.5, 2.0, 3.0)
MIN_NA_POZIOMACH = 10  # trades of a version with random levels, on average, to compare its mean
STRES = 1.5
OPOZNIENIA = (5, 15, 60)  # minutes: does it still work when a person needs time to react?
# Apart, because the frozen protocols have the list above in their fingerprints.
WSZYSTKIE_OPOZNIENIA = (1, *OPOZNIENIA)
MAKS_WARIANTOW = 20
STRAZNIK = "strażnik przyszłości"  # name of this stage in reports of progress
GB_NA_PROCES, GB_Z_OBOK = 1.5, 3.0  # memory of one process, without and with candles of other pairs

Postep = Callable[[str, int, int], None]


@dataclass(frozen=True)
class Badana:
    """A strategy with its variants. The first one is the strategy exactly as defined."""

    nazwa: str
    warianty: tuple[dict, ...]
    opisy: tuple[str, ...]


@dataclass(frozen=True)
class Ustawienia:
    zakres: Zakres
    okna: tuple[tuple[int, int], ...]
    koszty: Koszty = field(default_factory=Koszty)
    ile_losowych: int = 1000
    ziarno: int = 0
    przerwa: int = PRZERWA
    wklad: bool = True
    straznik: bool = True
    wczesniej: int = 0  # strategies judged in earlier studies; in Holm's correction each counts as p = 1


def przerwa(b: Badana, u: Ustawienia) -> int:
    """Longer by as much as a trade of this strategy may last longer than the usual one."""
    return u.przerwa + max(wczytaj(w).trzymanie.sekundy for w in b.warianty) - DO_PIATKU.sekundy


def opis_zmian(d: dict, zmiany: dict, podstawa: dict) -> str:
    """What a variant changes, in the words of the editor. `d`: the variant, `podstawa`: what it changes."""
    czesci: dict[str, list[str]] = {}
    for sciezka, v in zmiany.items():
        if ".ustawienia." in sciezka:
            gdzie, _, klucz = sciezka.partition(".ustawienia.")
            rola, _, nr = gdzie.partition(".")
            w = d[rola][int(nr)] if nr else d[rola]
            klocek = REJESTR[w["klocek"]]
            p = next(x for x in klocek.parametry if x.klucz == klucz)
            liczba = (
                f"„{dict(p.opcje).get(v, v)}”" if isinstance(v, str)
                else ", ".join(str(dict(p.opcje).get(x, x)) for x in v) if isinstance(v, list)
                else f"{v:g}".replace(".", ",")
            )  # fmt: skip
            tekst = f"{p.nazwa[0].lower() if p.nazwa[1:2].islower() else p.nazwa[0]}{p.nazwa[1:]} {liczba}{'' if p.jednostka.startswith('%') else ' '}{p.jednostka}"
            czesci.setdefault(f"{klocek.nazwa} {w['interwal']}: ", []).append(tekst.strip())
        elif sciezka == "godziny":
            czesci[f"godziny {' i '.join('–'.join(o) for o in v)}" if v else "cała doba"] = []
        elif sciezka == "dni":
            czesci[f"tylko {nazwy_dni(dni)}" if (dni := uloz_dni(v)) else "wszystkie dni"] = []
        elif sciezka == "trzymanie":
            koniec = "także przez weekend" if v and v["weekend"] else "najpóźniej do piątku"
            czesci[
                f"trzymanie najdłużej {v['dni']} {odmien(v['dni'], 'dzień', 'dni', 'dni')}, {koniec}" if v else "trzymanie do piątku"
            ] = []  # fmt: skip
        elif sciezka == "zarzadzanie":
            czesci[opis_zarzadzania(v)] = []
        elif sciezka == "waznosc.swiece":
            czesci[f"ważność {v} {odmien(v, 'świeca', 'świece', 'świec')} {d['waznosc']['interwal']}"] = []
        elif sciezka in ("sl", "tp"):
            jak = "× ATR(14)" if sciezka == "sl" else "R"
            x = {k: y for k, y in v.items() if y is not None}
            pomin = x.get("poza") == "pomin"
            if granice := opis_granic(x, poza=pomin):
                granice = f", bez transakcji, gdy {granice}" if pomin else f", {granice}"
            elif x["typ"] != "kontekst" and set(podstawa.get(sciezka, {})) & set(GRANICE):
                granice = ", bez granic"
            czesci[
                (
                    f"{sciezka.upper()} według sygnału" if x["typ"] == "sygnal"
                    else "wyjście z końcem kontekstu zamiast TP" if x["typ"] == "kontekst"
                    else f"{sciezka.upper()} {x['razy']:g} {jak}"
                ).replace(".", ",") + granice.replace(".", ",")
            ] = []  # fmt: skip
        elif sciezka.endswith(".interwal") and (rola := sciezka.split("."))[0] in (
            "kontekst",
            "sygnal",
            "potwierdzenie",
        ):
            w = d[rola[0]][int(rola[1])] if len(rola) == 3 else d[rola[0]]
            czesci[f"{REJESTR[w['klocek']].nazwa} na {v}"] = []
        else:
            czesci[f"{sciezka} {v}"] = []
    return "; ".join(k + ", ".join(v) for k, v in czesci.items())


def rozwin(podstawa: dict, zmiany: Iterable[dict] | None = None) -> Badana:
    """`zmiany`: per variant {"sygnal.ustawienia.prog": 25, ...}; "kontekst.0..." picks from a list.

    Without `zmiany`: the variants written in the strategy itself.
    """
    warianty, opisy = [wczytaj(podstawa).slownik()], ["bez zmian"]
    for z in podstawa.get("warianty", []) if zmiany is None else zmiany:
        d = copy.deepcopy(warianty[0])
        for sciezka, v in z.items():
            *droga, ostatni = sciezka.split(".")
            if ostatni in ("klocek", "kontekst", "sygnal", "potwierdzenie"):
                raise ValueError(
                    "Wariant może zmieniać ustawienia, a nie zestaw klocków. To już inna strategia."
                )
            x = d
            for k in droga:
                x = x[int(k)] if isinstance(x, list) else x[k]
            znane = set(x) if droga else {*x, "dni", "trzymanie", "zarzadzanie"}
            if droga[-1:] == ["ustawienia"]:  # like the days, some are left out while they have their default
                w = d[droga[0]][int(droga[1])] if len(droga) == 3 else d[droga[0]]
                znane |= {p.klucz for p in REJESTR[w["klocek"]].parametry}
            if ostatni not in znane:
                raise ValueError(f"Nie ma ustawienia „{sciezka}” w strategii „{podstawa['nazwa']}”.")
            x[ostatni] = v
        warianty.append(wczytaj(d).slownik())
        opisy.append(opis_zmian(d, z, warianty[0]))
    if len({skrot_definicji(w) for w in warianty}) != len(warianty):
        raise ValueError(f"Warianty strategii „{podstawa['nazwa']}” się powtarzają.")
    if len(warianty) > MAKS_WARIANTOW:
        raise ValueError(f"Najwyżej {MAKS_WARIANTOW} wariantów na strategię.")
    return Badana(warianty[0]["nazwa"], tuple(warianty), tuple(opisy))


def okna_lat(od: int, do: int, pierwszy: int) -> tuple[tuple[int, int], ...]:
    """Calendar years (New York) from `pierwszy`; days left after the last full year join it."""
    granice = [g for r in range(pierwszy, 2200) if od < (g := czas.z_ny(f"{r}-01-01 00:00")) < do]
    if len(granice) > 1 and do - granice[-1] < 60 * 86400:
        granice.pop()
    return tuple(itertools.pairwise([*granice, do]))


CENY_INNE = "Ceny zmieniły się w trakcie badania. Uruchom je jeszcze raz."


class CenySieZmienily(BladUzytkownika):
    pass


def wersje_bez(b: Badana) -> dict[str, dict]:
    """By fingerprint: versions without one block. Which of them are counted depends on the chosen variants."""
    bez = (bez_klocka(d, *k) for d in b.warianty for k in klocki(d))
    return {skrot_definicji(d): d for d in bez if d is not None}


def _z_pliku(plik: Path) -> dict | None:
    """A finished partial result. A damaged one is computed again."""
    try:
        return pickle.loads(czytaj_bajty(plik))
    except (
        OSError,
        EOFError,
        ValueError,
        KeyError,
        AttributeError,
        ImportError,
        IndexError,
        pickle.UnpicklingError,
    ):
        return None


class Liczenie:
    """Runs computations on all pairs, writes them to the counter first and keeps partial results."""

    def __init__(
        self, u: Ustawienia, zrodlo: Zrodlo, *, licznik: Licznik | None, dane: str, pula: Executor | None = None,
        folder: Path | None = None, przepustka: Przepustka | None = None, postep: Postep | None = None,
        przerwij: Callable[[], bool] | None = None,
    ) -> None:  # fmt: skip
        self.u, self.zrodlo, self.licznik, self.dane, self.pula = u, zrodlo, licznik, dane, pula
        self.folder, self.przepustka, self.postep, self.przerwij = folder, przepustka, postep, przerwij
        self.skroty: dict[str, str] = {}
        self.odciski: dict[str, str] = {}
        self._zostalo_kontroli = 0

    def _plik(self, z: Zadanie) -> Path | None:
        if not self.folder:
            return None
        if z.para not in self.odciski:
            self.odciski[z.para] = getattr(self.zrodlo, "odcisk", lambda _: "")(z.para)
        klucz = (
            z.para, z.prace, z.od, z.do, z.test_od, z.ile, self.dane, self.odciski[z.para], wersja_metody(), z.kontrole,
        )  # fmt: skip
        return (
            self.folder / f"{z.para}-{hashlib.blake2b(pickle.dumps(klucz), digest_size=12).hexdigest()}.pkl"
        )

    def __call__(
        self, etap: str, prace: Sequence[tuple[str, str, Praca]], potem: Iterable[tuple[str, dict]] = ()
    ) -> list[dict[str, dict]]:
        """`prace`: (kind for the counter, strategy, computation). Returns pair -> result for each.

        `potem`: (strategy, definition) of versions that a later stage will count without the guard. They
        are checked now, together with the other versions, because they are made of the same blocks.
        """
        u = self.u
        grupy: dict[str, dict[str, dict]] = {}
        for nazwa, d in (*((n, x.definicja) for _, n, x in prace if x.do_kontroli), *potem):
            grupy.setdefault(nazwa, {})[skrot_definicji(d)] = d
        zadania = {
            p: Zadanie(
                p, tuple(x for _, _, x in prace), u.zakres.od, u.zakres.do, u.okna[0][0], u.ile_losowych, self.przepustka,
                tuple(tuple(g.values()) for g in grupy.values()),
            )
            for p in u.zakres.pary
        }  # fmt: skip
        pliki = {p: self._plik(z) for p, z in zadania.items()}
        gotowe = {p: w for p, f in pliki.items() if f and (w := _z_pliku(f))}
        if not self._w_liczniku(prace):
            gotowe = {}  # files that outlived the counter would give results nobody counted
        brak = [p for p in zadania if p not in gotowe]
        if brak:
            gotowe |= self._policz(etap, prace, {p: zadania[p] for p in brak}, pliki, gotowe)
        nowe = {p: gotowe[p]["dane"] for p in zadania}
        if any(self.skroty.get(p, s) != s for p, s in nowe.items()):
            raise CenySieZmienily(CENY_INNE)
        self.skroty |= nowe
        return [{p: gotowe[p]["wyniki"][i] for p in zadania} for i in range(len(prace))]

    def _w_liczniku(self, prace: Sequence[tuple[str, str, Praca]]) -> bool:
        if not self.licznik:
            return True
        byly = {
            (w["rodzaj"], w["zasady"], w["kod_zasad"], skrot(w["koszty"]), w.get("opoznienie", 0))
            for w in self.licznik.wpisy()
            if w["typ"] == "start" and w["zakres"] == self.u.zakres.slownik()
        }
        moje = {
            (r, skrot_definicji(d), kod_zasad(d), skrot(p.koszty.slownik()), p.opoznienie)
            for r, _, p in prace
            for d in (_pelna(p.definicja),)
        }
        return moje <= byly

    def _policz(
        self, etap: str, prace: Sequence, zadania: dict[str, Zadanie], pliki: dict, dawne: dict[str, dict]
    ) -> dict:
        proby = [self._zapisz(*x) for x in prace]
        wynik: dict[str, dict] = {}
        blad = None
        try:
            zad = {
                p: replace(z, prace=tuple(replace(x, proba=q) for x, q in zip(z.prace, proby, strict=True)))
                for p, z in zadania.items()
            }
            for i, (p, w) in enumerate(self._po_kolei(zad)):
                wynik[p] = w
                if f := pliki[p]:
                    zapisz_bajty(f, pickle.dumps(w))
                if self.postep and not self._zostalo_kontroli:
                    self.postep(etap, i + 1, len(zad))
            return wynik
        except BaseException as e:
            blad = {"blad": f"{type(e).__name__}: {e}"}
            raise
        finally:
            for i, q in enumerate(proby):
                if q and self.licznik:
                    self.licznik.zakoncz(
                        # Pairs come back in any order, and a sum of floats depends on it.
                        q,
                        blad or _krotko([w["wyniki"][i] for _, w in sorted((dawne | wynik).items())]),
                    )

    def _zapisz(self, rodzaj: str, strategia: str, p: Praca):
        if not self.licznik:
            return None
        return self.licznik.rozpocznij(
            rodzaj, strategia, _pelna(p.definicja), zakres=self.u.zakres.slownik(),
            koszty=p.koszty.slownik(), dane=self.dane, ziarno=p.ziarno, opoznienie=p.opoznienie,
        )  # fmt: skip

    def _po_kolei(self, zad: dict[str, Zadanie]) -> Iterator[tuple[str, dict]]:
        """A pair is computed when the future guard has passed all its versions there."""
        strategii = max((len(z.kontrole) for z in zad.values()), default=0)
        definicje = (
            d for z in zad.values() for d in (*(p.definicja for p in z.prace), *itertools.chain(*z.kontrole))
        )
        z_obok = any(wczytaj(d, ablacja=True).obok for d in definicje)
        ile = naraz(self.pula, GB_Z_OBOK if z_obok else GB_NA_PROCES) if self.pula else 1
        n = na_ile_czesci(len(zad) * strategii, ile) if strategii else 1
        # Pair after pair, so that an interrupted study keeps the finished ones.
        kolejka: deque[tuple[str, Kontrola | None]] = deque(
            (p, Kontrola(p, g, z.do, (i, n))) for p, z in zad.items() for i in range(n) for g in z.kontrole
        )
        zostalo = Counter(p for p, _ in kolejka)
        wszystkie = self._zostalo_kontroli = len(kolejka)
        kolejka.extend((p, None) for p in zad if not zostalo[p])
        for p, k, w in self._wykonaj(kolejka, zad, ile):
            if k is None:
                yield p, w
                continue
            if self.skroty.setdefault(p, w) != w:
                raise CenySieZmienily(CENY_INNE)
            zostalo[p] -= 1
            if not zostalo[p]:
                kolejka.appendleft((p, None))
            self._zostalo_kontroli -= 1
            if self.postep:
                self.postep(STRAZNIK, wszystkie - self._zostalo_kontroli, wszystkie)

    def _wykonaj(self, kolejka: deque[tuple[str, Kontrola | None]], zad: dict[str, Zadanie], ile: int):
        """Does what is in the queue, at most `ile` tasks at once. The queue may grow on the way."""

        def sprawdz() -> None:
            if self.przerwij and self.przerwij():
                raise Przerwane("Test przerwany.")

        def co(p: str, k: Kontrola | None) -> tuple:
            if k:
                return skontroluj, self.zrodlo, k
            z = zad[p]  # checked by now, so the process does not have to do it again
            return policz, self.zrodlo, replace(z, prace=tuple(replace(x, straznik=False) for x in z.prace))

        if not self.pula:
            while kolejka:
                sprawdz()
                p, k = kolejka.popleft()
                f, *a = co(p, k)
                yield p, k, f(*a)
            return
        w_toku: dict[Future, tuple[str, Kontrola | None]] = {}
        try:
            while kolejka or w_toku:
                sprawdz()
                while kolejka and len(w_toku) < ile:
                    p, k = kolejka.popleft()
                    w_toku[self.pula.submit(*co(p, k))] = p, k
                for f in wait(w_toku, timeout=0.5, return_when=FIRST_COMPLETED).done:
                    yield *w_toku.pop(f), f.result()
        finally:
            for f in w_toku:
                f.cancel()


def _pelna(d: dict) -> dict:
    return wczytaj(d, ablacja=True).slownik()


def _krotko(wyniki: list[dict]) -> dict:
    """Main figures for the counter."""
    if "kolumny" not in wyniki[0]:
        return {"transakcje": sum(len(w["wejscie_t"]) for w in wyniki)}
    r = np.concatenate([w["kolumny"]["r"] for w in wyniki])
    return {"transakcje": len(r), "sredni_r": float(r.mean()) if len(r) else None, "suma_r": float(r.sum())}


def tabela(w: dict[str, dict]) -> dict[str, np.ndarray]:
    """Trades of all pairs in the order they were closed."""
    kol = {p: x["kolumny"] for p, x in w.items()}
    t = {k: np.concatenate([x[k] for x in kol.values()]) for k in next(iter(kol.values()))}
    t["para"] = np.repeat(list(kol), [len(x["r"]) for x in kol.values()])
    return _uloz(t)


def _uloz(t: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    kolej = np.lexsort((t["para"], t["wejscie_t"], t["wyjscie_t"]))
    return {k: v[kolej] for k, v in t.items()}


def wybierz(tabele: Sequence[dict], okna: Sequence[tuple[int, int]], przerwa: int = PRZERWA) -> list[int]:
    """For every test window: the variant with the best past, otherwise the first.

    Compared is the mean result minus its standard error, so that a few lucky trades do not win with
    a long record.
    """
    wybor = []
    for od, _ in okna:
        srednie = []
        for t in tabele:
            r = t["r"][t["wejscie_t"] < od - przerwa]
            srednie.append(
                float(r.mean() - r.std(ddof=1) / np.sqrt(len(r))) if len(r) >= MIN_NAUKI else -np.inf
            )
        wybor.append(int(np.argmax(srednie)) if len(tabele) > 1 else 0)  # a tie keeps the earlier variant
    return wybor


def sklej(tabele: Sequence[dict], okna: Sequence[tuple[int, int]], wybor: Sequence[int]) -> dict:
    """Trades of the chosen variants, each from its own window.

    One position per pair holds also across windows: a trade of the new variant that would start
    before the old one is closed drops out. Within one variant the engine has already seen to it.
    """
    czesci: list[dict] = []
    zajete: dict[str, tuple[int, int]] = {}  # pair -> last exit and its variant
    for (od, do), v in zip(okna, wybor, strict=True):
        t = tabele[v]
        m = (t["wejscie_t"] >= od) & (t["wejscie_t"] < do)
        for p, (koniec, dawny) in zajete.items():
            if dawny != v:
                m &= (t["para"] != p) | (t["wejscie_t"] > koniec)
        for p in np.unique(t["para"][m]):
            zajete[p] = int(t["wyjscie_t"][m & (t["para"] == p)].max()), v
        czesci.append({**{k: x[m] for k, x in t.items()}, "wariant": np.full(int(m.sum()), v)})
    return _uloz({k: np.concatenate([c[k] for c in czesci]) for k in czesci[0]})


def _liczby(n: st.Niepewnosc) -> dict:
    return {"srednia": n.srednia, "od": n.od, "do": n.do, "p": n.p}


def _srednia(t: dict) -> float | None:
    return float(t["r"].mean()) if len(t["r"]) else None


def zbadaj(
    badane: Sequence[Badana], u: Ustawienia, licz: Liczenie, inne_p: dict[str, float] | None = None,
    proby: int | None = None,
) -> dict:  # fmt: skip
    """Runs everything and returns the full result as plain data.

    `inne_p`: p of strategies tested before, by fingerprint; they count in Holm's correction too.
    `proby`: number of trials to assume when an old result is computed again; the counter has grown since.
    """
    if len({b.nazwa for b in badane}) != len(badane):
        raise ValueError("Każda strategia musi mieć inną nazwę.")
    bez = [(b.nazwa, d) for b in badane for d in wersje_bez(b).values()] if u.wklad else []
    for _, d in bez:  # a version that cannot be built has to fail before anything is counted
        wczytaj(d, ablacja=True)
    gdzie = [(i, v) for i, b in enumerate(badane) for v in range(len(b.warianty))]
    surowe = licz(
        "warianty",
        [("wariant", badane[i].nazwa, Praca("przebieg", badane[i].warianty[v], u.koszty, u.straznik)) for i, v in gdzie],
        bez if u.straznik else (),
    )  # fmt: skip
    tabele: dict[int, list[dict]] = {i: [] for i in range(len(badane))}
    for (i, _), w in zip(gdzie, surowe, strict=True):
        tabele[i].append(tabela(w))
    wybor = {i: wybierz(t, u.okna, przerwa(badane[i], u)) for i, t in tabele.items()}
    wyniki = {i: sklej(t, u.okna, wybor[i]) for i, t in tabele.items()}

    prace: dict[tuple, tuple[str, str, Praca]] = {}
    for i, b in enumerate(badane):
        uzyte = sorted(set(wybor[i]))
        poziomy = bool(_z_poziomami(b, uzyte))
        for v in uzyte:
            for klucz, rodzaj, p in _dodatkowe(b.warianty[v], wyniki[i], v, u, poziomy):
                prace.setdefault((i, *klucz), (rodzaj, b.nazwa, p))
    dodatkowe = dict(zip(prace, licz("koszty, losowe wejścia i wkład klocków", list(prace.values())), strict=True)) if prace else {}  # fmt: skip

    tyg_od, tyg_do = (int(x) for x in ocena.tygodnie(np.array([u.okna[0][0], u.okna[-1][1] - 1])))
    sharpe = [
        st.sharpe(_tygodniowe(t, tyg_od, tyg_do))
        for t in (*itertools.chain(*tabele.values()), *(tabela(dodatkowe[k]) for k in prace if k[1] == "bez"))
    ]
    proby = proby or (licz.licznik.proby() if licz.licznik else len(sharpe))
    strategie = [
        _strategia(b, i, u, tabele[i], wybor[i], wyniki[i], surowe, gdzie, dodatkowe, (tyg_od, tyg_do), sharpe, proby)
        for i, b in enumerate(badane)
    ]  # fmt: skip
    skroty = [skrot_definicji(b.warianty[0]) for b in badane]
    moje_p = {
        s: x["przedzial"]["p"] if x["n"] >= ocena.PROG_TRANSAKCJI else 1.0
        for s, x in zip(skroty, strategie, strict=True)
    }
    # Another result of a strategy tested before is one more hypothesis; the same result is not.
    dawne = {
        f"{s}, wcześniej" if s in moje_p else s: p for s, p in (inne_p or {}).items() if moje_p.get(s) != p
    }
    dawne |= {f"wcześniejsze badanie {i + 1}": 1.0 for i in range(u.wczesniej)}
    holm = st.holm(dawne | moje_p)
    p_seriami = {
        s: x["seriami"]["p"] if moje_p[s] < 1 else 1.0 for s, x in zip(skroty, strategie, strict=True)
    }
    seriami = st.holm(dawne | p_seriami)
    for s, x in zip(skroty, strategie, strict=True):
        x["p_holm"] = holm[s]
        x["werdykt"], x["powody"] = ocena.werdykt(
            x["n"],
            st.Niepewnosc(**x["przedzial"]),
            x["p_holm"],
            x["losowe"]["lepsza_od"],
            x["koszty"]["razy_1_5"],
        )
        x["wykrywalna"] = ocena.wykrywalna(st.Niepewnosc(**x["przedzial"]), len(holm))
        x["na_granicy"] = ocena.na_granicy(x["werdykt"], x["powody"], x["p_holm"], len(holm))
        x["seriami"]["p_holm"] = seriami[s]
    sciagniete = ocena.sciagniete(
        [st.Niepewnosc(**x["przedzial"]) for x in strategie], [x["n"] for x in strategie]
    )
    for x, y in zip(strategie, sciagniete, strict=True):
        x["sciagniete"] = y
    return {
        "strategie": strategie, "zakres": u.zakres.slownik(), "okna": [list(o) for o in u.okna],
        "koszty": u.koszty.slownik(), "ile_losowych": u.ile_losowych, "ziarno": u.ziarno, "dane": licz.dane,
        "skroty_danych": dict(sorted(licz.skroty.items())), "kod": wersja_kodu(), "metoda": wersja_metody(), "proby": proby,
        "rodzina": len(holm), "przebiegi": licz.licznik.przebiegi() if licz.licznik else None,
    }  # fmt: skip


def _z_poziomami(b: Badana, uzyte: Iterable[int]) -> list[str]:
    """Blocks whose levels are drawn in the chosen variants. Some variants may have none: 5.1 has both kinds."""
    return list(dict.fromkeys(w.klocek.id for v in uzyte for w in wczytaj(b.warianty[v]).z_poziomami))


def _dodatkowe(d: dict, wynik: dict, v: int, u: Ustawienia, poziomy: bool) -> Iterable[tuple[tuple, str, Praca]]:  # fmt: skip
    """Checks of one chosen variant: (key, kind for the counter, computation).

    `poziomy`: some chosen variant has levels to draw. The others then come in with their own trades.
    """
    moje = wynik["wariant"] == v
    wejscia = {p: np.sort(wynik["wejscie_t"][moje & (wynik["para"] == p)]) for p in u.zakres.pary}
    yield ("losowe", v), "losowe", Praca("losowe", d, u.koszty, wejscia=wejscia, ziarno=u.ziarno)
    yield ("stres", v), "koszty", Praca("przebieg", d, u.koszty.razy(STRES), False)
    if not u.wklad:
        return
    yield ("zero", v), "koszty", Praca("przebieg", d, Koszty.zero(u.koszty.wykres), False)
    for k in SPREADY:
        yield ("spread", v, k), "koszty", Praca("przebieg", d, u.koszty.ze_spreadem_razy(k), False)
    for m in WSZYSTKIE_OPOZNIENIA:
        yield ("pozniej", v, m), "opoznienie", Praca("przebieg", d, u.koszty, False, opoznienie=m)
    if poziomy:
        yield ("poziomy", v), "losowe", Praca("poziomy", d, u.koszty, False)
    for rola, nr in klocki(d):
        bez = bez_klocka(d, rola, nr)
        if bez is not None:
            # Variants that differ only in the removed block leave the same rest: counted once.
            s = skrot_definicji(bez)
            yield ("bez", s), "ablacja", Praca("przebieg", bez, u.koszty, False)  # checked with the variants
            yield ("bez0", s), "koszty", Praca("przebieg", bez, Koszty.zero(u.koszty.wykres), False)
        elif d["kontekst"]:
            yield ("kontekst", v), "losowe", Praca("kontekst", d, u.koszty, wejscia=wejscia, ziarno=u.ziarno)


def _tygodniowe(t: dict, od: int, do: int) -> np.ndarray:
    tyg = ocena.tygodnie(t["wejscie_t"])
    m = (tyg >= od) & (tyg <= do)
    return st.tygodniowe(t["r"][m], tyg[m], od, do)


def _strategia(
    b: Badana, i: int, u: Ustawienia, tabele: list[dict], wybor: list[int], x: dict, surowe: list, gdzie: list,
    dod: dict, tyg: tuple[int, int], sharpe: list[float], proby: int,
) -> dict:  # fmt: skip
    r, t = x["r"], ocena.tygodnie(x["wejscie_t"])
    seria = max(tygodni_razem(wczytaj(w).trzymanie) for w in b.warianty)
    niep = st.bootstrap(r, t, *tyg, ziarno=u.ziarno, seria=seria)
    uzyte = sorted(set(wybor))

    def sklejone(klucz: Callable[[int], tuple]) -> dict:
        """The same choice of variants in the same windows, but from other runs."""
        inne = {v: tabela(dod[(i, *klucz(v))]) for v in uzyte}
        return sklej([inne.get(v, {}) for v in range(len(tabele))], u.okna, wybor)

    tygodniowe = st.tygodniowe(r, t, *tyg)
    wynik: dict = {
        "nazwa": b.nazwa, "definicja": b.warianty[0], "opis": opisz(wczytaj(b.warianty[0])),
        "n": len(r), "przedzial": _liczby(niep), "srednia": niep.srednia, "suma": float(r.sum()),
        "trafne": float((r > 0).mean()) if len(r) else None, "obsuniecie": st.obsuniecie(r),
        "sharpe_tyg": st.sharpe(tygodniowe), "dsr": st.dsr(tygodniowe, np.array(sharpe), proby),
        "obsuniecie_mozliwe": st.mozliwe_obsuniecie(r, t, *tyg, ziarno=u.ziarno),
        "seriami": _seriami(r, t, tyg, u.ziarno),
        "prog_przerwania": st.prog_przerwania(r, t, *tyg, ziarno=u.ziarno),
        "losowe": _losowe(r, [w for v in uzyte for w in dod[i, "losowe", v].values()], tylko_godzina(b.warianty[0])),
        "koszty": {"razy_1_5": _srednia(sklejone(lambda v: ("stres", v))), "srednio_w_r": _koszt(x),
                   "sl_najgorzej": float((r - x["sl_gorzej"]).mean()) if len(r) else None},
        "okna": [
            {"od": od, "do": do, "wariant": v, "opis": b.opisy[v], **_okno(tabele[v], x, od, do, przerwa(b, u))}
            for (od, do), v in zip(u.okna, wybor, strict=True)
        ],
        "warianty": [
            {
                "opis": b.opisy[v], "definicja": b.warianty[v], "n": len(tabele[v]["r"]), "srednia": _srednia(tabele[v]),
                "odrzucone": _dodaj([w["odrzucone"] for w in surowe[k].values()]),
                "lejek": _dodaj([w["lejek"] for w in surowe[k].values()]),
                "otwarte": sum(w["otwarta"] is not None for w in surowe[k].values()),
            }
            for k, (j, v) in enumerate(gdzie) if j == i
        ],
        "podzial": ocena.podzial(x) if len(r) else {},
        "odpornosc": ocena.odpornosc(x),
        "serie": ocena.serie(x, u.okna[0][0], u.okna[-1][1]),
        "transakcje": _transakcje(
            x, {v: dod[i, "losowe", v] for v in uzyte}, any("zarzadzanie" in w for w in b.warianty)
        ),
        "wklad": [], "pozniej": [], "zmiennosc": [],
        # What the same rule of choice would trade after the last window: the version for the vault.
        "koncowy": wybierz(tabele, [(u.zakres.do, 0)], 0)[0], "seria": seria,
    }  # fmt: skip
    if u.wklad:
        spready = {1.0: niep.srednia} | {k: _srednia(sklejone(partial(_klucz, "spread", k))) for k in SPREADY}
        wynik["koszty"] |= {
            "bez": _srednia(sklejone(lambda v: ("zero", v))), "spready": sorted(spready.items()),
            "prog_spreadu": ocena.prog_spreadu(spready),
        }  # fmt: skip
        for m in WSZYSTKIE_OPOZNIENIA:
            y = sklejone(partial(_klucz, "pozniej", m))
            wynik["pozniej"].append({"minuty": m, "n": len(y["r"]), "srednia": _srednia(y)})
        if len(r):
            stan = _stan(x, [dod[i, "losowe", v] for v in uzyte])
            wynik["zmiennosc"] = ocena.wedlug_zmiennosci(r, t, stan, tyg, ziarno=u.ziarno, seria=seria)
        if z_poziomami := _z_poziomami(b, uzyte):
            wynik["poziomy"] = {
                "klocki": z_poziomami,
                **_poziomy({v: dod[i, "poziomy", v] for v in uzyte}, u.okna, wybor),
            }
        wynik["wklad"] = _wklad(b, i, u, x, t, tyg, wybor, dod, sklejone, seria)
    wynik["ustawienia"] = ocena.ustawienia(wynik["warianty"], wynik["okna"])
    return wynik


def _losowe(r: np.ndarray, los: list[dict], zegar: bool) -> dict:
    """Per cent of random strategies with a lower mean, and what they earned.

    `zegar`: random strategies trade at other hours, where prices move more or less than at the hour of
    the strategy. Means are then divided by their errors; otherwise luck at a lively hour would beat the
    small numbers of quiet ones, and an edge at a quiet hour would be lost among lively ones.
    """
    if not len(r):
        return {"lepsza_od": None, "srednia": None, "kwantyle": None}
    suma: np.ndarray = np.sum([w["suma"] for w in los], axis=0)
    ile: np.ndarray = np.sum([w["n"] for w in los], axis=0)
    x = suma / np.maximum(ile, 1)
    gorsze = x < r.mean()
    if zegar:
        kwadraty: np.ndarray = np.sum([w["kwadraty"] for w in los], axis=0)
        gorsze = _przez_blad(x, kwadraty, ile) < _przez_blad(r.mean(), (r**2).sum(), len(r))
    return {
        "lepsza_od": float(gorsze.mean() * 100), "srednia": float(x.mean()),
        "kwantyle": [float(q) for q in np.quantile(x, [0.05, 0.5, 0.95])],
    }  # fmt: skip


def _poziomy(los: dict[int, dict[str, dict]], okna: Sequence[tuple[int, int]], wybor: list[int]) -> dict:
    """Mean of the strategy among its versions with random levels, each glued from the same windows.

    `los`: per variant and pair, trades of all versions one after another, the strategy first.
    """
    koniec = {(v, p): np.r_[0, np.cumsum(y["ile"])] for v, pary in los.items() for p, y in pary.items()}
    wyniki = []
    for j in range(1 + ILE_POZIOMOW):
        tabele: list[dict] = [{} for _ in range(max(wybor) + 1)]
        for v, pary in los.items():
            tabele[v] = tabela({
                p: {"kolumny": {k: y[k][koniec[v, p][j] : koniec[v, p][j + 1]] for k in ("r", "wejscie_t", "wyjscie_t")}}
                for p, y in pary.items()
            })  # fmt: skip
        wyniki.append(sklej(tabele, okna, wybor)["r"])
    ta, *losowe = wyniki
    n = float(np.mean([len(x) for x in losowe]))
    losowe = [x for x in losowe if len(x)]
    s = np.array([x.mean() for x in losowe])
    srednia = float(ta.mean()) if len(ta) else None
    # Versions with a few trades differ by luck alone, and those without any would drop out of the count.
    dosc = (
        min(n, len(ta)) >= MIN_NA_POZIOMACH
        and max(n, len(ta)) <= 2 * min(n, len(ta))
        and len(s) >= 0.9 * ILE_POZIOMOW
    )
    od, do = (float(q) for q in np.quantile(s, [0.05, 0.95])) if len(s) else (None, None)
    return {
        "ile": ILE_POZIOMOW, "n": n, "srednia": float(s.mean()) if len(s) else None,
        "od": od, "do": do, "n_prawdziwych": len(ta), "srednia_prawdziwych": srednia,
        "lepsza_od": _gorsze(s, np.array([len(x) for x in losowe]), srednia, len(ta)) if dosc and srednia is not None else None,
    }  # fmt: skip


def _gorsze(s: np.ndarray, ile: np.ndarray, x: float, n: int) -> int:
    """How many in 100 did worse than `x`, the mean of `n` trades. `s`: their means, `ile`: their trades.

    The more trades, the less a mean strays by luck, so each distance from the middle counts in its own
    luck. An equal one is half: a zone as wide as the move has nowhere to go. The answer is whole, so that
    the number on the screen never disagrees with the sentence made from it.
    """
    srodek = s.mean()
    s, x = (s - srodek) * np.sqrt(ile), (x - srodek) * np.sqrt(n)
    rowne = np.isclose(s, x, rtol=0, atol=1e-9)
    return int(((s < x) & ~rowne).mean() * 100 + rowne.mean() * 50 + 0.5)


def _przez_blad(srednia, kwadraty, n):  # type: ignore[no-untyped-def]
    """Mean divided by its standard error."""
    n = np.maximum(n, 1)
    return srednia / np.sqrt(np.maximum(kwadraty / n - srednia**2, 1e-12) / n)


def _klucz(co: str, k: float, v: int) -> tuple:
    return co, v, k


def _klucz_bez(b: Badana, rola: str, nr: int, v: int, *, co: str = "bez") -> tuple:
    bez = bez_klocka(b.warianty[v], rola, nr)
    assert bez is not None
    return co, skrot_definicji(bez)


def _wklad(b: Badana, i: int, u: Ustawienia, x: dict, t: np.ndarray, tyg: tuple, wybor: list[int], dod: dict, sklejone, seria: int) -> list[dict]:  # fmt: skip
    """Mean result with every block minus the mean without one of them."""
    w = []
    baza = b.warianty[0]
    zero = sklejone(lambda v: ("zero", v))
    for rola, nr in klocki(baza):
        warunek = baza[rola] if rola == "sygnal" else baza[rola][nr]
        losowo = bez_klocka(baza, rola, nr) is None
        if losowo:
            zrodlo = "kontekst" if baza["kontekst"] else "losowe"
            pary = [
                (y["wejscie_t"], y["srednie"]) for v in sorted(set(wybor)) for y in dod[i, zrodlo, v].values()
            ]
            czas_t, r = (np.concatenate(z) for z in zip(*pary, strict=True))
            jest = ~np.isnan(r)
            bez, bez_t = r[jest], ocena.tygodnie(czas_t[jest])
        else:
            y = sklejone(partial(_klucz_bez, b, rola, nr))
            bez, bez_t = y["r"], ocena.tygodnie(y["wejscie_t"])
        roznica = st.roznica((x["r"], t), (bez, bez_t), *tyg, ziarno=u.ziarno, seria=seria)
        bez_kosztow = None  # random moments keep the SL, so they pay the same in R
        if not losowo:
            inna = sklejone(partial(_klucz_bez, b, rola, nr, co="bez0"))
            bez_kosztow = st.roznica(
                (zero["r"], ocena.tygodnie(zero["wejscie_t"])), (inna["r"], ocena.tygodnie(inna["wejscie_t"])), *tyg,
                ziarno=u.ziarno, seria=seria,
            )  # fmt: skip
        w.append(
            {
                "rola": rola, "klocek": warunek["klocek"], "interwal": warunek["interwal"], "losowo": losowo,
                "bez_n": len(bez), "bez_srednia": float(bez.mean()) if len(bez) else None, "roznica": _liczby(roznica),
                "roznica_bez_kosztow": _liczby(bez_kosztow) if bez_kosztow else None,
                "ocena": ocena.wklad(len(x["r"]), len(bez), roznica, bez_kosztow),
            }
        )  # fmt: skip
    return w


def _seriami(r: np.ndarray, t: np.ndarray, tyg: tuple[int, int], ziarno: int) -> dict:
    """Does the result stand when weeks are drawn in runs? `dlugosc`: how long the runs seem to be."""
    dlugosc = st.dlugosc_serii(st.tygodniowe(r, t, *tyg)) if len(r) else 1.0
    return {**_liczby(st.bootstrap_seriami(r, t, *tyg, ziarno=ziarno)), "dlugosc": dlugosc}


def _stan(x: dict, losowe: list[dict[str, dict]]) -> np.ndarray:
    """Per trade: the state of its pair at the entry, see `ocena.ZMIENNOSC`."""
    stany = {
        (p, t): s for w in losowe for p, y in w.items()
        for t, s in zip(y["wejscie_t"].tolist(), y["zmiennosc"].tolist(), strict=True)
    }  # fmt: skip
    return np.array([stany[k] for k in zip(x["para"].tolist(), x["wejscie_t"].tolist(), strict=True)])


def _okno(t: dict, x: dict, od: int, do: int, przerwa: int) -> dict:
    nauka = t["r"][t["wejscie_t"] < od - przerwa]
    test = x["r"][(x["wejscie_t"] >= od) & (x["wejscie_t"] < do)]
    return {
        "nauka_n": len(nauka), "nauka_srednia": float(nauka.mean()) if len(nauka) else None,
        "n": len(test), "srednia": float(test.mean()) if len(test) else None,
    }  # fmt: skip


def _koszt(x: dict) -> dict[str, float] | None:
    if not len(x["r"]):
        return None
    return {k: float(x[f"koszt_{k}"].mean()) for k in ("spread", "poslizg", "swap")}


def _dodaj(slowniki: list[dict[str, int]]) -> dict[str, int]:
    return {k: sum(int(s.get(k, 0)) for s in slowniki) for k in dict.fromkeys(k for s in slowniki for k in s)}


def _transakcje(x: dict, losowe: dict[int, dict], zarzadzanie: bool) -> list[dict]:
    """`zarzadzanie`: some variant manages its positions, so all trades say what became of theirs."""
    pominiete = {"zlecenie", "powod", "sl_gorzej", *(() if zarzadzanie else ("czesc_t", "czesc", "limitem"))}
    warunki: dict[tuple, list] = {
        (v, p, int(t)): w
        for v, pary in losowe.items() for p, y in pary.items() for t, w in zip(y["wejscie_t"], y["warunki"], strict=True)
    }  # fmt: skip
    wynik = []
    for a in range(len(x["r"])):
        w = {}
        for k, v in x.items():
            if k in pominiete:
                continue
            y = v[a].item() if hasattr(v[a], "item") else v[a]
            w[k] = None if isinstance(y, float) and not np.isfinite(y) else y
        w["powod"] = POWODY[int(x["powod"][a])]
        w["warunki"] = warunki[w["wariant"], w["para"], w["wejscie_t"]]
        wynik.append(w)
    return wynik
