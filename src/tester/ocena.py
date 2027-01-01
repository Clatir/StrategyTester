"""From trades to a verdict. Thresholds come from docs/protokol.md and are not settings."""

from __future__ import annotations

import itertools
import math
from statistics import NormalDist

import numpy as np

from . import statystyka as st
from .czas import DOBA, dzien_tygodnia, lokalny, minuta_doby, numer_tygodnia_fx
from .klocki.narzedzia import MIEJSCA, atr, odmien
from .silnik.realizacja import POWODY
from .swiece import Swiece

PROG_TRANSAKCJI = 100
PROG_SEJFU = 30  # fewer trades in the vault confirm nothing
PROG_LOSOWYCH = 95.0  # per cent of random strategies that have to be worse
MIN_WKLADU = 30  # with fewer trades on either side the difference says nothing
ZA_MALO, BRAK, OBIECUJACA, POTWIERDZONA = (
    "Za mało danych", "Brak przewagi", "Obiecująca", "Potwierdzona w sejfie",
)  # fmt: skip


def _w_dol(x: float) -> str:
    """One decimal, rounded down: 94.96 must not read as the 95 it did not reach."""
    return f"{math.floor(round(x * 10, 6)) / 10:g}".replace(".", ",")


def _transakcji(n: int) -> str:
    return f"{n} {odmien(n, 'transakcja', 'transakcje', 'transakcji')}"


PRZEZ_HOLMA = "wynik nie przechodzi poprawki Holma na liczbę strategii"


def werdykt(
    n: int, niep: st.Niepewnosc, p_holm: float, percentyl: float | None, srednia_x15: float | None
) -> tuple[str, list[str]]:
    """The verdict and every condition that was not met."""
    if n < PROG_TRANSAKCJI:
        return ZA_MALO, [f"{_transakcji(n)}, a potrzeba co najmniej {PROG_TRANSAKCJI}"]
    powody = []
    if niep.od is None or niep.od <= 0:
        powody.append("dolna granica przedziału nie przekracza 0R")
    if percentyl is None or percentyl < PROG_LOSOWYCH:
        powody.append(f"lepsza tylko od {_w_dol(percentyl or 0)}% losowych strategii, a potrzeba 95%")
    if p_holm > st.ALFA:
        powody.append(PRZEZ_HOLMA)
    if srednia_x15 is None or srednia_x15 <= 0:
        powody.append("traci przy kosztach większych o połowę")
    return (BRAK, powody) if powody else (OBIECUJACA, [])


def na_granicy(werdykt: str, powody: list[str], p_holm: float, rodzina: int) -> bool:
    """Could other samples of weeks alone have changed the verdict? Not when something else stands in the way."""
    tylko_holm = werdykt == OBIECUJACA or powody == [PRZEZ_HOLMA]
    return tylko_holm and abs(p_holm - st.ALFA) < st.blad_p(p_holm, rodzina)


def werdykt_z_sejfu(n: int, srednia: float | None, niep_z_testu: st.Niepewnosc) -> tuple[str, list[str]]:
    """Only for strategies that were promising. The vault is never used to improve anything."""
    if srednia is None or srednia <= 0:
        return OBIECUJACA, [f"w sejfie nie zarobiła ({_transakcji(n)})"]
    if n < PROG_SEJFU:
        return OBIECUJACA, [f"w sejfie było za mało transakcji: {n}, a potrzeba co najmniej {PROG_SEJFU}"]
    if (
        niep_z_testu.od is None
        or niep_z_testu.do is None
        or not niep_z_testu.od <= srednia <= niep_z_testu.do
    ):
        return OBIECUJACA, [f"wynik w sejfie leży poza przedziałem z testu ({_transakcji(n)})"]
    return POTWIERDZONA, []


def tygodnie(t: np.ndarray) -> np.ndarray:
    return numer_tygodnia_fx(t).astype(np.int64)


def prog_spreadu(srednie: dict[float, float | None]) -> dict | None:
    """Multiple of the assumed spread at which the mean result falls to zero.

    Straight line between the multiples that were computed. 0: loses even without any spread.
    `wiecej`: still earns at the largest multiple tried, so the answer is somewhere above it.
    """
    x = sorted((k, v) for k, v in srednie.items() if v is not None)
    if not x:
        return None
    if x[0][1] <= 0:
        return {"razy": 0.0, "wiecej": False}
    for (k1, v1), (k2, v2) in itertools.pairwise(x):
        if v2 <= 0:
            return {"razy": k1 + (k2 - k1) * v1 / (v1 - v2), "wiecej": False}
    return {"razy": x[-1][0], "wiecej": True}


DNI = np.array(["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"])
# New York time. The day starts with the first session, at 17:00.
SESJE = ((0, "Azja (17–3)"), (10, "Londyn (3–8)"), (15, "Nowy Jork (8–12)"), (19, "popołudnie NY (12–17)"))
SL_SPREADY = ((0, "do 5 spreadów"), (5, "5–10 spreadów"), (10, "10–20 spreadów"), (20, "ponad 20 spreadów"))


def _przedzialy(x: np.ndarray, granice: tuple[tuple[int, str], ...]) -> tuple[np.ndarray, list[str]]:
    nazwy = [n for _, n in granice]
    return np.array(nazwy)[np.searchsorted([g for g, _ in granice], x, side="right") - 1], nazwy


def podzial(t: dict[str, np.ndarray]) -> dict[str, list[dict]]:
    """Results by what was known at the entry, and by the way of closing."""
    rok = lokalny(t["wejscie_t"]).astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970
    grupy = {
        "rok": rok, "para": t["para"], "godzina": minuta_doby(t["wejscie_t"]) // 60,
        "kierunek": np.where(t["kier"] > 0, "long", "short"),
    }  # fmt: skip
    kolej: dict[str, list[str]] = {"dzien": list(DNI[[6, 0, 1, 2, 3, 4, 5]])}
    grupy["dzien"] = DNI[dzien_tygodnia(t["wejscie_t"])]
    grupy["sesja"], kolej["sesja"] = _przedzialy((minuta_doby(t["wejscie_t"]) // 60 - 17) % 24, SESJE)
    if "powod" in t:
        grupy["powod"], kolej["powod"] = np.array(POWODY)[t["powod"]], list(POWODY)
    if "koszt_spread" in t:
        # Spread in R is the spread divided by the distance to SL.
        with np.errstate(divide="ignore"):
            grupy["sl_spready"], kolej["sl_spready"] = _przedzialy(1 / t["koszt_spread"], SL_SPREADY)
    return {
        nazwa: [
            {"grupa": g.item() if hasattr(g, "item") else g, "n": int((x == g).sum()), "srednia": float(t["r"][x == g].mean()),
             "suma": float(t["r"][x == g].sum())}
            for g in (np.unique(x) if nazwa not in kolej else [k for k in kolej[nazwa] if (x == k).any()])
        ]
        for nazwa, x in grupy.items()
    }  # fmt: skip


# States of a pair, by number, and what they are measured with. Like every figure below, only a description.
ZMIENNOSC = ("spokojne", "zwykłe", "nerwowe", "bez historii")
OKRES_ATR, HISTORIA, MIN_HISTORII = 14, 250, 100  # day candles
# An interval from fewer trades, or from fewer weeks, would look more certain than it is. Whole weeks are drawn,
# so two of them give an interval that holds the true mean half of the time instead of 95%.
MIN_PRZEDZIALU, MIN_TYGODNI = 30, 10


def trzecie_czesci(x: np.ndarray) -> np.ndarray:
    """Per value: in which third of the `HISTORIA` values before it, as a number in `ZMIENNOSC`.

    The thresholds come from the past of the pair, never from the trades: thirds of the trades themselves
    would depend on days that were still ahead. Equal values count as half lower, so a pair that does not
    change stays in the middle.
    """
    if not len(x):
        return np.empty(0, np.int64)
    okna = np.lib.stride_tricks.sliding_window_view(np.r_[np.full(HISTORIA, np.nan), x], HISTORIA + 1)
    przed, teraz = okna[:, :-1], okna[:, -1:]
    ile = (~np.isnan(przed)).sum(axis=1)
    # In whole numbers, because a third has no exact fraction.
    polowki = 2 * (przed < teraz).sum(axis=1) + (przed == teraz).sum(axis=1)
    stan = 1 - (3 * polowki < 2 * ile).astype(np.int64) + (3 * polowki > 4 * ile)
    return np.where((ile < MIN_HISTORII) | np.isnan(x), ZMIENNOSC.index("bez historii"), stan)


def zmiennosc_dni(d: Swiece) -> tuple[np.ndarray, np.ndarray]:
    """Close times of day candles, and the state after none, one, two... of them have closed."""
    stany = trzecie_czesci(atr(d.h, d.l, d.c, OKRES_ATR).round(MIEJSCA))
    return d.znane, np.r_[ZMIENNOSC.index("bez historii"), stany]


def w_chwili(dni: tuple[np.ndarray, np.ndarray], t: np.ndarray) -> np.ndarray:
    """The state as known at `t`: from the last candle closed by then."""
    znane, stany = dni
    return stany[np.searchsorted(znane, t, side="right")]


def wedlug_zmiennosci(
    r: np.ndarray, tydzien: np.ndarray, stan: np.ndarray, tyg: tuple[int, int], *, ziarno: int = 0, seria: float = 1
) -> list[dict]:  # fmt: skip
    """Results in calm, usual and lively days. Trades without enough history are apart, when there are any."""
    w = []
    for i, nazwa in enumerate(ZMIENNOSC):
        m = stan == i
        n = int(m.sum())
        if not n and nazwa == "bez historii":
            continue
        x = st.Niepewnosc(float(r[m].mean()) if n else None, None, None, 1.0)
        if n >= MIN_PRZEDZIALU and len(np.unique(tydzien[m])) >= MIN_TYGODNI:
            x = st.bootstrap(r[m], tydzien[m], *tyg, ziarno=ziarno, seria=seria)
        w.append({"grupa": nazwa, "n": n, "srednia": x.srednia, "od": x.od, "do": x.do})
    return w


def serie(t: dict[str, np.ndarray], od: int, do: int) -> dict:
    """What living with the strategy would feel like: losses in a row, pace and the longest wait for a new high."""
    if not len(t["r"]):
        return {"straty": 0, "naraz": 0, "na_miesiac": 0.0, "bez_szczytu_dni": None}
    straty = biezace = 0
    for r in t["r"]:
        biezace = biezace + 1 if r < 0 else 0
        straty = max(straty, biezace)
    k = np.cumsum(t["r"])
    # One leaving in the minute in which another enters does not overlap with it.
    chwile = np.r_[t["wejscie_t"], np.maximum(t["wyjscie_t"], t["wejscie_t"] + 1)]
    zmiana = np.repeat([1, -1], len(t["r"]))[np.lexsort((np.repeat([1, 0], len(t["r"])), chwile))]
    szczyty = t["wyjscie_t"][k >= np.maximum(np.maximum.accumulate(k), 0)]
    return {
        "straty": straty, "naraz": int(np.cumsum(zmiana).max()), "na_miesiac": len(t["r"]) / ((do - od) / (365.25 * 86400 / 12)),
        "bez_szczytu_dni": int(np.diff(np.r_[od, szczyty, do]).max() // 86400),
    }  # fmt: skip


def odpornosc(t: dict[str, np.ndarray]) -> dict:
    """Where the result comes from. Shown next to the verdict, never part of it."""
    r = t["r"]
    if len(r) < 2:
        return {}
    rok = lokalny(t["wejscie_t"]).astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970

    def bez(grupy: np.ndarray) -> dict:
        """Mean without the one group that earned the most."""
        nazwy, ktora = np.unique(grupy, return_inverse=True)
        g = int(np.bincount(ktora, r).argmax())
        reszta = r[ktora != g]
        return {"grupa": nazwy[g].item(), "srednia": float(reszta.mean()) if len(reszta) else None}

    def czesc(m: np.ndarray) -> dict:
        return {"n": int(m.sum()), "srednia": float(r[m].mean()) if m.any() else None}

    pol = (t["wejscie_t"][0] + t["wejscie_t"][-1]) / 2
    najlepsze = np.sort(r)[:-5]
    return {
        "polowy": [czesc(t["wejscie_t"] < pol), czesc(t["wejscie_t"] >= pol)],
        "bez_roku": bez(rok), "bez_tygodnia": {"srednia": bez(tygodnie(t["wejscie_t"]))["srednia"]},
        "bez_pieciu": float(najlepsze.mean()) if len(najlepsze) else None,
        # Dates from the list of trades (T69). Results of older versions have `dni`: market days from 17:00.
        "dni_ny": len(np.unique(lokalny(t["wejscie_t"]) // DOBA)), "tygodnie": len(np.unique(tygodnie(t["wejscie_t"]))),
    }  # fmt: skip


def blad(niep: st.Niepewnosc) -> float | None:
    """Standard error of the mean, read from its interval."""
    if niep.od is None or niep.do is None:
        return None
    return (niep.do - niep.od) / (2 * NormalDist().inv_cdf(1 - st.ALFA / 2))


def sciagniete(niep: list[st.Niepewnosc], n: list[int]) -> list[float | None]:
    """What to expect of every strategy given all the others. None when there are too few to compare."""
    b = [blad(x) for x in niep]
    i = [k for k, x in enumerate(b) if x and n[k] >= PROG_TRANSAKCJI]
    w: list[float | None] = [None] * len(niep)
    if len(i) >= 5:
        y = st.sciagnij(np.array([niep[k].srednia for k in i], float), np.array([b[k] for k in i], float))
        for k, v in zip(i, y, strict=True):
            w[k] = float(v)
    return w


def _co_najmniej(k: int, srednio: float) -> float:
    """Chance of at least `k` trades when `srednio` are expected (Poisson)."""
    return 1 - sum(math.exp(i * math.log(srednio) - srednio - math.lgamma(i + 1)) for i in range(k))


def szansa_w_sejfie(niep: st.Niepewnosc, czesc: float, n: int) -> dict | None:
    """Chance that the vault confirms: with the mean of the test unchanged, and with no edge at all.

    `czesc`: length of the vault as part of the test, `n`: trades of the test. To be read before the
    vault is opened, since it says how much its answer will be worth.
    """
    b = blad(niep)
    if not b or niep.srednia is None or niep.od is None or niep.do is None:
        return None
    norm, w_sejfie, dosc = NormalDist(), b / math.sqrt(czesc), _co_najmniej(PROG_SEJFU, n * czesc)
    dol, gora = max(0.0, niep.od), niep.do

    def szansa(prawda: float) -> float:
        return dosc * max(0.0, norm.cdf((gora - prawda) / w_sejfie) - norm.cdf((dol - prawda) / w_sejfie))

    return {"przewaga": szansa(niep.srednia), "bez_przewagi": szansa(0.0)}


def wykrywalna(niep: st.Niepewnosc, rodzina: int) -> float | None:
    """The true mean that a test this wide would call significant in 80% of cases.

    A smaller edge most likely stays unnoticed. With many strategies the first one has to pass the
    level divided by their number, so each strategy added to the study makes this larger.
    """
    b, z = blad(niep), NormalDist().inv_cdf
    return b and b * (z(1 - st.ALFA / 2 / rodzina) + z(0.8))


def ustawienia(warianty: list[dict], okna: list[dict]) -> dict:
    """Does the result hang on one lucky setting? Description only: it depends on which variants were listed."""
    s = [w["srednia"] for w in warianty if w["n"]]
    razem = [o for o in okna if o["n"] and o["nauka_n"]]
    n = sum(o["n"] for o in razem)
    return {
        "ile": len(s), "bez_transakcji": len(warianty) - len(s), "nad_zerem": sum(x > 0 for x in s),
        "mediana": float(np.median(s)) if s else None,
        "nauka": sum(o["nauka_srednia"] * o["n"] for o in razem) / n if n else None,
        "test": sum(o["srednia"] * o["n"] for o in razem) / n if n else None,
    }  # fmt: skip


NIEPEWNE = "ale bez kosztów różnica nie jest pewna"


def wklad(n: int, bez_n: int, r: st.Niepewnosc, r_bez_kosztow: st.Niepewnosc | None = None) -> str:
    """Plain words for what a block adds, given the difference of mean results.

    `r_bez_kosztow`: the same difference without costs. A version with a wider SL pays less in R for the
    same spread, so without this check a block would seem to help only by moving the SL away.
    """
    b = r_bez_kosztow
    if r.od is None or r.do is None or min(n, bez_n) < MIN_WKLADU:
        return "za mało transakcji, żeby ocenić"
    if r.od > 0:
        return "poprawia wynik" if b is None or (b.od or 0) > 0 else f"poprawia wynik, {NIEPEWNE}"
    if r.do < 0:
        return "pogarsza wynik" if b is None or (b.do or 0) < 0 else f"pogarsza wynik, {NIEPEWNE}"
    if n < 0.9 * bez_n:
        return "tylko zmniejsza liczbę transakcji"
    return "bez wyraźnego wpływu"
