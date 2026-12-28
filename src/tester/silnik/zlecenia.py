"""Orders passed from the strategy to the engine, as plain arrays."""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np

from .stale import CENA, NIGDY


@dataclass(frozen=True)
class Trzymanie:
    """How long a position may live. Without `weekend` it is closed on Friday at 16:00 New York."""

    dni: int = 5
    weekend: bool = False

    @property
    def sekundy(self) -> int:
        return self.dni * 86400


DO_PIATKU = Trzymanie()


ULAMKOWE = ("limit", "sl", "tp1", "tp2", "udzial1", "sl_min", "sl_max", "tp_min", "tp_max")
BEZ_ZMIAN: dict[str, float] = dict(
    na_zero=0, sl_min=0.0, sl_max=np.inf, tp_min=0.0, tp_max=np.inf, sl_pomin=0, tp_pomin=0
)


class ZlecenieBezPrzyszlosci(Exception):
    """A strategy used something that was not known yet."""


@dataclass(frozen=True)
class Zlecenia:
    sygnal: np.ndarray
    gotowe: np.ndarray
    wazne_do: np.ndarray
    niewazne_od: np.ndarray
    kier: np.ndarray
    limit: np.ndarray  # NaN: market entry
    sl_typ: np.ndarray
    sl: np.ndarray
    tp_typ: np.ndarray
    tp1: np.ndarray
    tp2: np.ndarray
    udzial1: np.ndarray
    # 1: after TP1 the stop of the rest moves to the entry price. Nobody, when it is not given.
    na_zero: np.ndarray = None  # type: ignore[assignment]
    # Smallest and largest distance of SL and of every TP from the entry price; no bounds when not given.
    sl_min: np.ndarray = None  # type: ignore[assignment]
    sl_max: np.ndarray = None  # type: ignore[assignment]
    tp_min: np.ndarray = None  # type: ignore[assignment]
    tp_max: np.ndarray = None  # type: ignore[assignment]
    # 1: an order with a level outside its bounds is dropped, 0: the level moves to the bound.
    sl_pomin: np.ndarray = None  # type: ignore[assignment]
    tp_pomin: np.ndarray = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        for nazwa, brak in BEZ_ZMIAN.items():
            if getattr(self, nazwa) is None:
                object.__setattr__(self, nazwa, np.full(len(self.sygnal), brak))
        for p in fields(self):
            typ = np.float64 if p.name in ULAMKOWE else np.int64
            object.__setattr__(self, p.name, np.asarray(getattr(self, p.name), typ))
        if len({len(getattr(self, p.name)) for p in fields(self)}) != 1:
            raise ValueError("Zlecenia mają pola różnej długości.")
        if (self.gotowe < self.sygnal).any():
            raise ZlecenieBezPrzyszlosci("Zlecenie gotowe przed swoim sygnałem.")
        if (np.isnan(self.tp1) & ~np.isnan(self.tp2)).any():
            raise ValueError("TP2 wymaga TP1.")
        for a, b in ((self.sl_min, self.sl_max), (self.tp_min, self.tp_max)):
            if not ((a >= 0) & (b > 0) & (a <= b)).all():
                raise ValueError("Najmniejsza odległość SL albo TP jest większa niż największa.")

    def __len__(self) -> int:
        return len(self.sygnal)

    def wybierz(self, maska: np.ndarray) -> Zlecenia:
        return Zlecenia(*(getattr(self, p.name)[maska] for p in fields(self)))

    @staticmethod
    def z_listy(lista: list[dict]) -> Zlecenia:
        """Convenience for tests and small cases; missing fields get neutral values."""
        n = float("nan")
        domyslne = dict(
            niewazne_od=NIGDY, limit=n, sl_typ=CENA, tp_typ=CENA, tp1=n, tp2=n, udzial1=1.0, **BEZ_ZMIAN
        )
        w = [{**domyslne, "gotowe": z["sygnal"], **z} for z in lista]
        return Zlecenia(*(np.array([z[p.name] for z in w]) for p in fields(Zlecenia)))


@dataclass(frozen=True)
class Wyjscia:
    """Exit state and trailing stop per closed candle of the signal interval."""

    znane: np.ndarray
    long: np.ndarray
    short: np.ndarray
    sl_long: np.ndarray  # NaN: no level
    sl_short: np.ndarray

    @staticmethod
    def brak() -> Wyjscia:
        b, f = np.empty(0, bool), np.empty(0)
        return Wyjscia(np.empty(0, np.int64), b, b, f, f)

    @staticmethod
    def stany(znane: np.ndarray, long: np.ndarray, short: np.ndarray) -> Wyjscia:
        n = np.full(len(znane), np.nan)
        return Wyjscia(np.asarray(znane, np.int64), np.asarray(long, bool), np.asarray(short, bool), n, n)

    @staticmethod
    def kroczacy(znane: np.ndarray, sl_long: np.ndarray, sl_short: np.ndarray) -> Wyjscia:
        b = np.zeros(len(znane), bool)
        return Wyjscia(
            np.asarray(znane, np.int64), b, b, np.asarray(sl_long, float), np.asarray(sl_short, float)
        )
