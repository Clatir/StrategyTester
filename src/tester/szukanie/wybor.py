"""Which configurations go on to the later years, and how good the best one would look by luck alone."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from math import ceil

import numpy as np

from .. import czas, ocena
from .. import statystyka as st
from ..pracownik import tygodni_razem
from ..strategia import wczytaj
from .umowa import Konfiguracja, Lata, Przesiew

PROG_TRANSAKCJI = 120  # expected in the later years; more than the verdict needs, because the pace may fall
KORELACJA = 0.7  # of weekly results; above it two finalists would be one bet tested twice
RAZEM = 250  # configurations in one multiplication; 5000 of them at once would need gigabytes
KONCOWKA = 60 * 86400  # a shorter rest of a year is counted with the year before, as in `badanie.okna_lat`
BEZ_TRANSAKCJI, ZA_MALO, STRATA, SLABSZA = (
    "bez transakcji", "za mało transakcji", "strata po kosztach", "słabsza od finalistów",
)  # fmt: skip
BLIZNIAK = "prawie to samo co nr {}"


def serie(plan: Sequence[Konfiguracja]) -> np.ndarray:
    """Weeks drawn together for each configuration, as in the usual test."""
    return np.array([tygodni_razem(wczytaj(k.definicja).trzymanie) for k in plan], int)


def _porcje(ktore: np.ndarray) -> Iterator[np.ndarray]:
    return (ktore[i : i + RAZEM] for i in range(0, len(ktore), RAZEM))


def _srednie(suma: np.ndarray, ile: np.ndarray) -> np.ndarray:
    return np.divide(suma, ile, out=np.full(suma.shape, np.nan), where=ile > 0)


def bledy(x: Przesiew, serie: np.ndarray, *, ziarno: int = 0, probki: int = st.PROBKI_OBOK) -> np.ndarray:
    """Three rows: both ends of the interval of the mean and its error. The same as `statystyka.bootstrap`,
    but thousands of configurations share one draw of weeks. NaN when there is no interval.
    """
    w = np.full((3, len(serie)), np.nan)
    for s in np.unique(serie[x.ile.sum(axis=1) >= 2]).tolist():
        wagi = [st._wagi(x.ile.shape[1], probki, ziarno, d).T.astype(float) for d in st._serie(s)]
        for p in _porcje(np.flatnonzero((serie == s) & (x.ile.sum(axis=1) >= 2))):
            srednie = [_srednie(x.suma[p] @ g, x.ile[p].astype(float) @ g) for g in wagi]
            for k, i in enumerate(p):
                od, do, q = st._ostrozniej(st._przedzial(m[k]) for m in srednie)
                w[:, i] = od, do, ocena.blad(st.Niepewnosc(None, od, do, q))
    return w


def przypadek(
    x: Przesiew, blad: np.ndarray, ktore: np.ndarray, *, seria: int = 1, ziarno: int = 0, probki: int = st.PROBKI_OBOK,
) -> dict | None:  # fmt: skip
    """How often the best of configurations without any edge would look at least this good.

    Max test on common weeks (Romano, Wolf 2005, algorithm 4.1), so what configurations share stays shared.
    `ktore`: rows from which the finalists are chosen. `seria`: the longest one among them. Its weeks make
    fixed blocks here and not runs of random length, for which the error in a sample has no simple formula.
    """
    if not len(ktore):
        return None
    p = max(_przypadek(x, blad, ktore, int(d), ziarno, probki) for d in st._serie(seria))
    return {"p": p, "na_100": ceil(round(100 * p, 6))}  # up, so that it never reads "0 of 100"


def _przypadek(
    x: Przesiew, blad: np.ndarray, ktore: np.ndarray, blok: int, ziarno: int, probki: int
) -> float:
    od = np.arange(0, x.ile.shape[1], blok)
    wagi = st._losuj_tygodnie(len(od), probki, ziarno).T.astype(float)
    najlepszy, losowe = -np.inf, np.full(probki, -np.inf)
    for p in _porcje(ktore):
        s, n = (np.add.reduceat(y[p].astype(float), od, axis=1) for y in (x.suma, x.ile))
        ile = n.sum(axis=1, keepdims=True)
        srednia = s.sum(axis=1, keepdims=True) / ile
        ws, wn, wss, wsn, wnn = np.split(np.concatenate([s, n, s * s, s * n, n * n]) @ wagi, 5)
        m = np.divide(ws, wn, out=np.repeat(srednia, probki, axis=1), where=wn > 0)
        # The error is estimated again in every sample. With the one from history, configurations that win
        # little and often passed as an edge in 37% of searches through pure noise instead of 5%.
        reszty = wss - 2 * m * wsn + m**2 * wnn
        razem = ((s - srednia * n) ** 2).sum(axis=1, keepdims=True)
        razy = np.sqrt(np.divide(reszty, razem, out=np.ones_like(m), where=reszty > 1e-9 * razem))
        razy *= ile / np.maximum(wn, 1)
        z = (m - srednia) / (blad[p, None] * razy)
        # A sample without a single loss, better than history and with no error at all, beats everything.
        z[(wn > 0) & (reszty <= 1e-9 * razem) & (m - srednia > 1e-9 * np.abs(srednia))] = np.inf
        losowe = np.maximum(losowe, z.max(axis=0))
        najlepszy = max(najlepszy, (srednia[:, 0] / blad[p]).max())
    return float((1 + (losowe >= najlepszy).sum()) / (1 + probki))


def _korelacje(x: Przesiew, i: int) -> np.ndarray:
    """Of weekly results of every configuration with those of row `i`."""
    y = x.suma - x.suma.mean(axis=1, keepdims=True)
    dlugosci = np.sqrt((y**2).sum(axis=1))
    return y @ y[i] / np.maximum(dlugosci * dlugosci[i], 1e-12)


def finalisci(x: Przesiew, plan: Sequence[Konfiguracja], iloraz: np.ndarray, ile: int) -> list[int]:
    """Rows of the finalists, the best first. `iloraz`: mean over its error, NaN when there are too few trades.

    The mean minus its error would favour configurations with few trades.
    """
    wybrani: list[int] = []
    zajete = ~(iloraz > 0)
    # Rounded, because equal results may differ in the last bit depending on their place in a multiplication.
    for i in sorted(np.flatnonzero(~zajete).tolist(), key=lambda i: (-round(iloraz[i], 9), plan[i].nr)):
        if len(wybrani) < ile and not zajete[i]:
            wybrani.append(i)
            zajete |= _korelacje(x, i) > KORELACJA
    return wybrani


def powody(
    x: Przesiew, plan: Sequence[Konfiguracja], iloraz: np.ndarray, wybrani: list[int]
) -> list[str | None]:
    """Why each configuration was turned down; None for finalists."""
    w = np.select([x.ile.sum(axis=1) == 0, np.isnan(iloraz), iloraz <= 0], [BEZ_TRANSAKCJI, ZA_MALO, STRATA], SLABSZA).astype(object)  # fmt: skip
    for j in reversed(wybrani):  # the best finalist is named last, so it stays
        w[(iloraz > 0) & (_korelacje(x, j) > KORELACJA)] = BLIZNIAK.format(plan[j].nr)
    w[wybrani] = None
    return w.tolist()


def sasiedzi(plan: Sequence[Konfiguracja], i: int) -> list[int]:
    """Rows of the same strategy and pairs that differ from row `i` in one axis. An axis sets one field."""
    a = plan[i]

    def rozne(b: dict) -> int:
        return sum(a.zmiany.get(k, ...) != b.get(k, ...) for k in a.zmiany.keys() | b.keys())

    return [
        j for j, k in enumerate(plan)
        if j != i and (k.podstawa, k.pary) == (a.podstawa, a.pary) and rozne(k.zmiany) == 1
    ]  # fmt: skip


def _na_plusie(x: Przesiew, i: int, zakres: tuple[int, int]) -> dict[str, int]:
    """Years of row `i` with a gain, among those with trades. A week belongs to the year of its Wednesday."""
    sroda = 7 * (x.tydzien_od + np.arange(x.ile.shape[1])) - 1  # days from 1970, as in `czas`
    rok = sroda.astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970
    rok = np.clip(rok, _rok(zakres[0]), _rok(zakres[1] - 1))
    lata = np.unique(rok[x.ile[i] > 0])
    return {"na_plusie": sum(bool(x.suma[i, rok == r].sum() > 0) for r in lata), "wszystkich": len(lata)}


def podsumuj(x: Przesiew, plan: Sequence[Konfiguracja], lata: Lata, *, ziarno: int, ile: int) -> dict:
    """Table of all configurations, finalists and the role of luck. The shape: docs/moduly/szukanie.md."""
    plan = plan[: x.policzone]
    n = x.ile.sum(axis=1)
    srednia, dlugosci = _srednie(x.suma.sum(axis=1), n), serie(plan)
    dol, gora, blad = bledy(x, dlugosci, ziarno=ziarno)
    (od, do), (od2, do2) = lata.przesiew, lata.sprawdzian
    dosc = (n * (do2 - od2) >= PROG_TRANSAKCJI * (do - od)) & (blad > 1e-9)
    iloraz = np.divide(srednia, blad, out=np.full(len(n), np.nan), where=dosc)
    wybrani, ktore = finalisci(x, plan, iloraz, ile), np.flatnonzero(dosc)
    sciagniete = srednia.copy()
    if len(ktore) > 1:  # with one configuration there was no choice, so no luck to take away
        sciagniete[ktore] = st.sciagnij(srednia[ktore], blad[ktore])
    kolumny = {"srednia": srednia, "dol": dol, "gora": gora, "trafnosc": _srednie(x.trafne, n)}
    miary = {"n": n.tolist()} | {
        k: [None if np.isnan(v) else v for v in y.tolist()] for k, y in kolumny.items()
    }

    def finalista(i: int) -> dict:
        obok = sasiedzi(plan, i)
        return {
            "nr": plan[i].nr, "opis": plan[i].opis, "przesiew": {k: v[i] for k, v in miary.items()},
            "sciagnieta": float(sciagniete[i]),
            "sasiedzi": {"na_plusie": int((srednia[obok] > 0).sum()), "wszystkich": len(obok)},
            "lata": _na_plusie(x, i, lata.przesiew),
        }  # fmt: skip

    return {
        "przypadek": przypadek(x, blad, ktore, seria=int(dlugosci[ktore].max(initial=1)), ziarno=ziarno),
        "konfiguracje": {
            "nr": [k.nr for k in plan], "podstawa": [k.podstawa for k in plan], "opis": [k.opis for k in plan],
            "pary": [list(k.pary) for k in plan], **miary, "powod": powody(x, plan, iloraz, wybrani),
        },
        "finalisci": [finalista(i) for i in wybrani],
    }  # fmt: skip


def _rok(t: int) -> int:
    return int(czas.tekst_ny(t)[:4])


def slownie(zakres: tuple[int, int]) -> str:
    """Years for a sentence: 2015–2020 also when the range ends in the first days of 2021."""
    od, do = _rok(zakres[0]), _rok(zakres[1] - KONCOWKA)
    return f"{od}–{do}" if od < do else str(od)


def werdykt(werdykty: Sequence[str], *, planowano: int, policzono: int, lata: Lata) -> str:
    """The answer of the whole search. `werdykty`: of the finalists, from the usual test on the later years."""
    wczesniej, pozniej = slownie(lata.przesiew), slownie(lata.sprawdzian)
    k = list(werdykty).count(ocena.OBIECUJACA)
    if k:
        w = f"Znaleziono: ocenę „{ocena.OBIECUJACA}” ma {k} z {len(werdykty)} finalistów. Wynik utrzymał się w latach {pozniej}, których program nie używał do wyboru. Ostatecznym sprawdzianem jest sejf."
    elif werdykty:
        w = f"Nic nie przeszło sprawdzianu. Najlepsze z {policzono} konfiguracji zarabiały w latach {wczesniej}, ale nie wykazały przewagi w latach {pozniej}. Tak kończy się większość przeszukiwań."
    else:
        w = f"Nie było czego sprawdzać. Żadna z {policzono} konfiguracji nie zarobiła po kosztach w latach {wczesniej} przy wystarczającej liczbie transakcji."
    return w if policzono == planowano else f"{w} Policzono {policzono} z {planowano}, bo minął czas."
