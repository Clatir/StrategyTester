"""What one account would have gone through playing all compared strategies, from their closed trades.

It reads no prices and checks no rule on them, so it is not a trial, writes nothing and changes no verdict.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from .. import ocena
from .. import statystyka as st
from ..silnik.koszty import SPREADY

if TYPE_CHECKING:
    from .podobienstwo import Handel

MIN_TYGODNI = 30  # of the common period; a shorter one shows hardly any fall
PARY = tuple(SPREADY)


def _spadki(wyjscie_t: np.ndarray, r: np.ndarray, od: int, do: int) -> dict:
    """The balance by closing time. Of trades closed in the same minute the loss goes first, as in T96."""
    kolej = np.lexsort((r, wyjscie_t))
    t, r = wyjscie_t[kolej], r[kolej]
    tydzien = ocena.tygodnie(t)
    pierwszy, ostatni = (int(x) for x in ocena.tygodnie(np.array([od, do - 1])))
    # The last trades may close after the end of the test.
    tygodnie = st.tygodniowe(r, tydzien, pierwszy, max(ostatni, int(tydzien.max())))
    return {
        "suma": float(r.sum()), "obsuniecie": st.obsuniecie(r), "najgorszy_tydzien": float(tygodnie.min()),
        "krzywa": {"t": t.tolist(), "r": r.tolist()},
    }  # fmt: skip


def _naraz(wejscie_t: np.ndarray, wyjscie_t: np.ndarray) -> tuple[int, int]:
    """The most positions open at once, and since when. One closed in the minute of an entry is gone by then."""
    # One that opened and closed in the same minute was open too.
    t = np.r_[np.maximum(wyjscie_t, wejscie_t + 1), wejscie_t]
    zmiana = np.r_[np.full(len(wyjscie_t), -1), np.ones(len(wejscie_t), int)]
    kolej = np.lexsort((zmiana, t))
    ile = np.cumsum(zmiana[kolej])
    i = int(ile.argmax())
    return int(ile[i]), int(t[kolej][i])


def _zawezaja(badane: list[Handel], od: int, do: int) -> list[int]:
    """Without these ones the common period would be longer. None when all tests cover the same time."""
    pierwszy, ostatni = min(x.od for x in badane), max(x.do for x in badane)
    return [i for i, x in enumerate(badane) if (x.od == od > pierwszy) or (x.do == do < ostatni)]


def policz(badane: list[Handel]) -> dict[str, Any]:
    """Each strategy takes an equal part of the risk, so the set risks as much as one of them alone."""
    od, do = max(x.od for x in badane), min(x.do for x in badane)
    if od >= do:
        return {"powod": "okres", "zawezaja": _zawezaja(badane, od, do)}
    pierwszy, ostatni = (int(x) for x in ocena.tygodnie(np.array([od, do - 1])))
    wspolny = {"od": od, "do": do, "tygodni": ostatni - pierwszy + 1}
    if wspolny["tygodni"] < MIN_TYGODNI:
        return {
            "powod": "krotko", "min_tygodni": MIN_TYGODNI, "zawezaja": _zawezaja(badane, od, do), **wspolny
        }  # fmt: skip
    maski = [(x.wejscie_t >= od) & (x.wejscie_t < do) for x in badane]
    if puste := [i for i, m in enumerate(maski) if not m.any()]:
        return {"powod": "puste", "puste": puste, **wspolny}
    osobno = [_spadki(x.wyjscie_t[m], x.r[m], od, do) for x, m in zip(badane, maski, strict=True)]
    wejscie_t, wyjscie_t, r, strona = (
        np.concatenate([getattr(x, pole)[m] for x, m in zip(badane, maski, strict=True)])
        for pole in ("wejscie_t", "wyjscie_t", "r", "strona")
    )
    ile, kiedy = _naraz(wejscie_t, wyjscie_t)
    takie = [(*_naraz(wejscie_t[m], wyjscie_t[m]), int(s)) for s in np.unique(strona) for m in [strona == s]]
    ile_takich, od_kiedy, s = max(takie, key=lambda x: (x[0], -x[1]))
    return {
        "powod": None, **wspolny, "n": len(r), "razem": _spadki(wyjscie_t, r / len(badane), od, do),
        "osobno": {k: float(np.mean([x[k] for x in osobno])) for k in ("obsuniecie", "najgorszy_tydzien")}
        | {"najplytsze": min(x["obsuniecie"] for x in osobno)},
        "naraz": {"ile": ile, "kiedy": kiedy},
        "takie_same": {"ile": ile_takich, "kiedy": od_kiedy, "para": PARY[s // 2], "kier": 1 if s % 2 else -1},
    }  # fmt: skip
