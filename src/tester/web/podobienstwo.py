"""Which of the compared strategies earn and lose together, from the closed trades of finished results.

It reads no prices and checks no rule on them, so it is not a trial, writes nothing and changes no verdict.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Any

import numpy as np

from .. import ocena
from .. import statystyka as st
from ..bledy import BladUzytkownika
from ..czas import numer_doby_fx
from ..silnik.koszty import SPREADY
from . import razem

MAKS_STRATEGII = 60  # as many as fit in one test
MIN_TYGODNI = 30  # in which both had trades
# At 0.3 two strategies swing like 1.5 independent ones, at 0.7 like 1.2.
PRAWIE_TO_SAMO, PODOBNE = 0.7, 0.3
NUMER_PARY = {para: i for i, para in enumerate(SPREADY)}


class ZlePorownanie(BladUzytkownika):
    pass


@dataclass(frozen=True)
class Handel:
    """The tested period of one strategy and its trades by the moment of entry."""

    od: int
    do: int
    wejscie_t: np.ndarray
    wyjscie_t: np.ndarray
    tydzien: np.ndarray
    strona: np.ndarray  # the same number: the same pair and direction
    zaklad: np.ndarray  # the same number: also on the same FX day
    r: np.ndarray


def wybrane(z: dict) -> list[tuple[str, int]]:
    """What the screen asks about: results and the numbers of strategies in them."""
    lista = z.get("strategie")
    if not isinstance(lista, list) or len(lista) < 2:
        raise ZlePorownanie("Wybierz co najmniej dwie strategie.", "strategie")
    if len(lista) > MAKS_STRATEGII:
        raise ZlePorownanie(
            f"Podobieństwo liczymy najwyżej dla {MAKS_STRATEGII} strategii naraz. Zaznaczono {len(lista)}.",
            "strategie",
        )
    pary = []
    for x in lista:
        w, nr = (x.get("wynik"), x.get("nr")) if isinstance(x, dict) else (None, None)
        if not isinstance(w, str) or type(nr) is not int:
            raise ZlePorownanie(
                "Program nie zrozumiał, które strategie porównać. Odśwież stronę.", "strategie"
            )
        pary.append((w, nr))
    if len(set(pary)) < len(pary):
        raise ZlePorownanie("Ta sama strategia jest na liście dwa razy.", "strategie")
    return pary


def z_wyniku(w: dict, s: dict) -> Handel:
    """`w`: the whole result, `s`: one strategy of it."""
    t, wyjscie_t, r, kier = (
        np.array([x[k] for x in s["transakcje"]], typ)
        for k, typ in (("wejscie_t", np.int64), ("wyjscie_t", np.int64), ("r", float), ("kier", np.int64))
    )
    strona = np.array([NUMER_PARY[x["para"]] for x in s["transakcje"]], np.int64) * 2 + (kier > 0)
    zaklad = numer_doby_fx(t) * 2 * len(NUMER_PARY) + strona
    return Handel(w["okna"][0][0], w["okna"][-1][1], t, wyjscie_t, ocena.tygodnie(t), strona, zaklad, r)


def korelacja(x: np.ndarray, y: np.ndarray) -> float | None:
    x, y = x - x.mean(), y - y.mean()
    if min(np.abs(x).max(), np.abs(y).max()) < 1e-9:  # the same result every week: rounding errors are left
        return None
    return float(np.clip(x @ y / np.sqrt((x @ x) * (y @ y)), -1, 1))


def slowo(korelacja: float) -> str:
    if korelacja >= PRAWIE_TO_SAMO:
        return "prawie"
    if korelacja >= PODOBNE:
        return "podobne"
    return "odwrotne" if korelacja <= -PODOBNE else "rozne"


def ile_roznych(k: np.ndarray) -> float:
    """How many independent strategies would swing as much as these ones played together.

    The mean of n equal bets with correlations K has the variance sum(K) / n², and of m independent ones
    1 / m, so m = n² / sum(K). Negative ones count as 0: a strategy and its opposite are no more than two.
    """
    return float(k.size / np.maximum(k, 0).sum())


def _para(a: Handel, b: Handel) -> tuple[float | None, dict]:
    od, do = max(a.od, b.od), min(a.do, b.do)
    if od >= do:
        return None, {"tygodni": 0, "razem": 0, "powod": "okres", "wspolne": None}
    pierwszy, ostatni = (int(x) for x in ocena.tygodnie(np.array([od, do - 1])))
    # By the moment and not by the week: one test may begin in the middle of a week of the other.
    ma, mb = ((x.wejscie_t >= od) & (x.wejscie_t < do) for x in (a, b))
    sumy = [st.tygodniowe(x.r[m], x.tydzien[m], pierwszy, ostatni) for x, m in ((a, ma), (b, mb))]
    razem = len(np.intersect1d(a.tydzien[ma], b.tydzien[mb]))
    w = {"tygodni": ostatni - pierwszy + 1, "razem": razem}
    ile = None if razem < MIN_TYGODNI else korelacja(*sumy)
    if ile is None:
        return None, {**w, "powod": "malo" if razem < MIN_TYGODNI else "stale", "wspolne": None}
    za, zb = a.zaklad[ma], b.zaklad[mb]
    wspolne = (np.isin(za, zb).sum() + np.isin(zb, za).sum()) / (len(za) + len(zb))
    return ile, {**w, "powod": None, "wspolne": float(wspolne)}


def _policzone(k: np.ndarray, badane: list[Handel]) -> list[int]:
    """The strategies that have a number with each other. The one missing the most numbers goes first."""
    zostaja = list(range(len(k)))
    while (braki := np.isnan(k[np.ix_(zostaja, zostaja)]).sum(axis=1)).any():
        zostaja.pop(max(range(len(zostaja)), key=lambda i: (braki[i], -len(badane[zostaja[i]].r), i)))
    return zostaja if len(zostaja) > 1 else []


def porownaj(badane: list[Handel]) -> dict[str, Any]:
    k, pary = np.eye(len(badane)), []
    for a, b in combinations(range(len(badane)), 2):
        ile, reszta = _para(badane[a], badane[b])
        k[a, b] = k[b, a] = np.nan if ile is None else ile
        # The word goes by the number that is shown, so that the two never disagree.
        liczba = None if ile is None else round(ile, 2)
        pary.append(
            {"a": a, "b": b, "korelacja": liczba, "jak": None if liczba is None else slowo(liczba), **reszta}
        )
    pary.sort(key=lambda p: -np.inf if np.isnan(k[p["a"], p["b"]]) else k[p["a"], p["b"]], reverse=True)
    policzone = _policzone(k, badane)
    return {
        "strategii": len(badane), "policzone": policzone, "min_tygodni": MIN_TYGODNI, "pary": pary,
        "roznych": ile_roznych(k[np.ix_(policzone, policzone)]) if policzone else None,
        "razem": razem.policz(badane),
    }  # fmt: skip
