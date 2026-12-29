"""One interface for every block: candles of one interval and settings in, events out."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, fields, replace

import numpy as np

from ..silnik.stale import CENA, NIGDY
from ..silnik.zlecenia import Wyjscia
from ..swiece import Swiece


@dataclass(frozen=True)
class Zdarzenia:
    """Events sorted by `znane`, the moment each of them becomes known (known_at).

    As a context an event is active in [znane, niewazne). `strefa_*` is the price zone it is about;
    infinite edges mean that the event does not point to any price.
    """

    znane: np.ndarray
    kier: np.ndarray
    strefa_od: np.ndarray
    strefa_do: np.ndarray
    niewazne: np.ndarray
    sl_typ: np.ndarray
    sl: np.ndarray
    tp_typ: np.ndarray
    tp1: np.ndarray
    tp2: np.ndarray
    udzial1: np.ndarray
    na_zero: np.ndarray  # 1: after TP1 the stop of the rest moves to the entry price
    limit: np.ndarray  # level known before the event that an order could wait on; NaN: none
    start_t: np.ndarray  # where the measured move begins, for rules relative to another block
    start_c: np.ndarray
    rodzaj: np.ndarray  # index into `rodzaje`
    pkt_t: np.ndarray  # chart points, one column per name in `punkty`
    pkt_c: np.ndarray
    rodzaje: tuple[str, ...] = ("",)
    punkty: tuple[str, ...] = ()
    pominiete: dict[str, int] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.znane)

    def wybierz(self, maska: np.ndarray) -> Zdarzenia:
        zmiany = {
            p.name: getattr(self, p.name)[maska]
            for p in fields(self)
            if p.name not in ("rodzaje", "punkty", "pominiete")
        }
        return Zdarzenia(**zmiany, rodzaje=self.rodzaje, punkty=self.punkty, pominiete=self.pominiete)

    def bez_strefy(self) -> Zdarzenia:
        n = len(self)
        return replace(self, strefa_od=np.full(n, -np.inf), strefa_do=np.full(n, np.inf))

    def rowne_do(self, inne: Zdarzenia, chwila: int) -> bool:
        """Same events known up to `chwila`? A later invalidation counts as not known yet."""
        a, b = self.wybierz(self.znane <= chwila), inne.wybierz(inne.znane <= chwila)
        if len(a) != len(b):
            return False
        for p in fields(self):
            if p.name in ("rodzaje", "punkty", "pominiete"):
                continue
            x, y = getattr(a, p.name), getattr(b, p.name)
            if p.name == "niewazne":
                x, y = (np.where(v > chwila, NIGDY, v) for v in (x, y))
            if not np.array_equal(x, y, equal_nan=x.dtype.kind == "f"):
                return False
        return True


def zdarzenia(
    znane: np.ndarray,
    kier: np.ndarray,
    *,
    punkty: dict[str, tuple[np.ndarray, np.ndarray]] | None = None,
    rodzaje: tuple[str, ...] = ("",),
    pominiete: dict[str, int] | None = None,
    **pola: np.ndarray | float | int,
) -> Zdarzenia:
    """Builds events from the fields a block cares about, with neutral values for the rest."""
    n = len(znane)
    nan = np.nan
    domyslne: dict = dict(
        strefa_od=-np.inf, strefa_do=np.inf, niewazne=NIGDY, sl_typ=CENA, sl=nan, tp_typ=CENA, tp1=nan, tp2=nan,
        udzial1=1.0, na_zero=0, limit=nan, start_t=0, start_c=nan, rodzaj=0,
    )  # fmt: skip
    if obce := set(pola) - set(domyslne):
        raise ValueError(f"Nieznane pola zdarzenia: {obce}")
    calkowite = {"niewazne", "sl_typ", "tp_typ", "na_zero", "start_t", "rodzaj"}
    p = {
        k: np.array(np.broadcast_to(pola.get(k, v), n), np.int64 if k in calkowite else np.float64)
        for k, v in domyslne.items()
    }
    pkt = punkty or {}
    pkt_t = (
        np.stack([np.asarray(t, np.int64) for t, _ in pkt.values()], 1) if pkt else np.empty((n, 0), np.int64)
    )
    pkt_c = np.stack([np.asarray(c, float) for _, c in pkt.values()], 1) if pkt else np.empty((n, 0))
    w = Zdarzenia(
        np.asarray(znane, np.int64), np.asarray(kier, np.int64), **p, pkt_t=pkt_t, pkt_c=pkt_c,
        rodzaje=rodzaje, punkty=tuple(pkt), pominiete=pominiete or {},
    )  # fmt: skip
    return w.wybierz(np.lexsort((np.arange(n), -w.kier, w.znane)))


@dataclass(frozen=True)
class Parametr:
    klucz: str
    nazwa: str
    domyslna: float | int | str | list
    min: float = 0
    maks: float = 1e9
    krok: float = 1
    opcje: tuple[tuple[str, str], ...] = ()  # value, label
    jednostka: str = ""
    podpowiedz: str = ""  # one sentence for the editor: what a bigger or smaller value does
    # Added after strategies had been saved and counted: left out of the full definition while it has its
    # default, so that their fingerprints stay the same.
    dodany: bool = False


@dataclass(frozen=True)
class Klocek:
    id: str
    nurt: str
    nazwa: str
    role: tuple[str, ...]  # "kontekst", "sygnal", "potwierdzenie"
    parametry: tuple[Parametr, ...]
    # Blocks with `obok` get a fourth argument: candles of the same interval of these pairs.
    zdarzenia: Callable[..., Zdarzenia]
    opis: Callable[[dict], str]  # plain-language phrase for the strategy description
    wyjscia: Callable[[Swiece, dict], Wyjscia] | None = None
    # As a confirmation judged at the signal: moment of confirmation per signal, -1 when it fails.
    # Returns None when the block should be looked for after the signal, like any other.
    wzgledem_sygnalu: Callable[[Swiece, dict, Zdarzenia], np.ndarray | None] | None = None
    # Id of the only signal block these settings make sense with, or None.
    wymaga_sygnalu: Callable[[dict], str | None] | None = None
    bez_sygnalu: Callable[[dict], dict] | None = None  # settings of the same block when that signal is gone
    # As a signal the event stands at a price, as a context it only says what has happened before.
    kontekst_bez_strefy: bool = False
    # True: the signal is only an hour that comes every working day. Random strategies then draw other
    # hours, because the same hour in another week would be the same strategy.
    zegar: Callable[[dict], bool] | None = None
    # True: the signal is a moment good for both directions and the contexts choose between them. When
    # they do not, a coin decides, because the engine would always open the long one first.
    obie_strony: bool = False
    sprawdz: Callable[[dict], None] | None = None  # raises ValueError when settings contradict each other
    obok: tuple[str, ...] = ()  # other pairs the block looks at
    makro: bool = False  # reads `DaneM1.makro`: yields or futures positions
    # True: the exits hold a trailing SL that stands at the SL of the signal from the first minute.
    kroczacy: Callable[[dict], bool] | None = None
    # The same block with its levels put where the chart gives no reason for them: the arguments of
    # `zdarzenia` and the number of the draw, or `NA_MIEJSCU`. It answers whether this level is worth more
    # than any other.
    # The draw may use only what is known at the event, like the block itself.
    losowy: Callable[..., Zdarzenia] | None = None
    opis_sl: str | Callable[[dict], str] = ""  # a function when one sentence does not fit every setting
    opis_tp: str | Callable[[dict], str] = ""

    def opis_poziomu(self, ktory: str, p: dict) -> str:
        """`ktory`: "sl" or "tp"."""
        x = self.opis_sl if ktory == "sl" else self.opis_tp
        return x.format(**p) if isinstance(x, str) else x(p)

    def ustawienia(self, podane: dict | None = None) -> dict:
        """Defaults overridden by given settings, checked against the allowed range."""
        w = {p.klucz: p.domyslna for p in self.parametry}
        for k, v in (podane or {}).items():
            p = next((p for p in self.parametry if p.klucz == k), None)
            if p is None:
                raise ValueError(f"Klocek „{self.nazwa}” nie ma ustawienia „{k}”.")
            if p.opcje:
                dobre = {o[0] for o in p.opcje}
                if not (set(v) <= dobre and v if isinstance(p.domyslna, list) else v in dobre):
                    raise ValueError(f"„{p.nazwa}”: wybierz spośród {', '.join(sorted(dobre))}.")
            elif isinstance(v, bool) or not isinstance(v, int | float) or not p.min <= v <= p.maks:
                raise ValueError(f"„{p.nazwa}” musi być liczbą od {p.min:g} do {p.maks:g}.")
            elif isinstance(p.domyslna, int) and int(v) != v:
                raise ValueError(f"„{p.nazwa}” musi być liczbą całkowitą.")
            w[k] = int(v) if isinstance(p.domyslna, int) else v
        if self.sprawdz:
            self.sprawdz(w)
        return w

    def zapis(self, p: dict) -> dict:
        """Settings as they stand in a definition."""
        pomin = {x.klucz for x in self.parametry if x.dodany and p[x.klucz] == x.domyslna}
        return {k: v for k, v in p.items() if k not in pomin}


REJESTR: dict[str, Klocek] = {}


def zarejestruj(k: Klocek) -> Klocek:
    if k.id in REJESTR:
        raise ValueError(f"Klocek {k.id} już istnieje.")
    REJESTR[k.id] = k
    return k
