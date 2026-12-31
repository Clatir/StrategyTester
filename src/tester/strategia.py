"""A strategy file and how its blocks are joined into orders. Rules: docs/moduly/strategia.md."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field, replace

import numpy as np
from numba import njit

from . import czas
from .klocki import REJESTR, Klocek, Zdarzenia
from .klocki.narzedzia import BUFOR, ZA_BLISKO, atr, mieszaj, odmien, swingi
from .silnik import Trzymanie, Wyjscia, Zarzadzanie, Zlecenia
from .silnik.stale import DYSTANS, NIGDY, R
from .silnik.zlecenia import DO_PIATKU
from .swiece import INTERWALY, DaneM1, Gotowe, Swiece, zloz

FORMAT = 1
ROLE = {"kontekst": "Kontekst", "sygnal": "Sygnał", "potwierdzenie": "Potwierdzenie"}
MAKS_DNI = 60
GRANICE, MAKS_PIPSOW = ("min", "max"), 5000
ZARZADZANIE = {"czesc": ("po", "procent"), "na_zero": ("po", "zapas"), "kroczacy": ("typ", "razy")}
SWING = 5  # candles of a swing behind which SL is moved
INTERWALY_KLOCKOW = ("M5", "M15", "M30", "H1", "H4", "D")
# Calendar days in New York, in the order of the market week, with their numbers in `czas.dzien_tygodnia`.
DNI = {
    "nd": (6, "niedziele (od 17:00)"), "pn": (0, "poniedziałki"), "wt": (1, "wtorki"),
    "sr": (2, "środy"), "cz": (3, "czwartki"), "pt": (4, "piątki"),
}  # fmt: skip


class ZlaStrategia(ValueError):
    pass


@dataclass(frozen=True)
class Warunek:
    klocek: Klocek
    interwal: str
    ustawienia: dict
    los: int | None = None  # with random levels: the number of the draw

    def opis(self) -> str:
        return f"{self.interwal}: {self.klocek.opis(self.ustawienia)}"

    @property
    def ma_poziom(self) -> bool:
        """Can its levels be drawn? Not when they are measured from the levels of another block."""
        k = self.klocek
        return k.losowy is not None and not (k.wymaga_sygnalu and k.wymaga_sygnalu(self.ustawienia))


@dataclass(frozen=True)
class Strategia:
    nazwa: str
    uzasadnienie: str
    kontekst: tuple[Warunek, ...]
    sygnal: Warunek
    potwierdzenie: tuple[Warunek, ...]
    waznosc: tuple[int, str]  # candles, interval
    godziny: tuple[tuple[str, str], ...]
    sl: dict
    tp: dict
    trzymanie: Trzymanie = DO_PIATKU
    dni: tuple[str, ...] = ()  # days of entry, empty for all
    zarzadzanie: dict = field(default_factory=dict)  # as in the file, empty for none

    @property
    def z_poziomami(self) -> tuple[Warunek, ...]:
        """Blocks that say „the price is at this level”, where another level can be put to compare."""
        return tuple(w for w in (*self.kontekst, self.sygnal, *self.potwierdzenie) if w.ma_poziom)

    def z_losowymi(self, los: int) -> Strategia:
        """The same strategy with random levels in all those blocks at once. The rest does not change."""

        def inny(w: Warunek) -> Warunek:
            return replace(w, los=los) if w.ma_poziom else w

        return replace(
            self, sygnal=inny(self.sygnal), kontekst=tuple(map(inny, self.kontekst)),
            potwierdzenie=tuple(map(inny, self.potwierdzenie)),
        )  # fmt: skip

    @property
    def silnikowe(self) -> Zarzadzanie:
        """The management of the position in the words of the engine."""
        czesc, na_zero, kroczacy = (self.zarzadzanie.get(k, {}) for k in ZARZADZANIE)
        return Zarzadzanie(
            na_zero_po=float(na_zero.get("po", np.inf)), zapas=float(na_zero.get("zapas", 0)),
            czesc_po=float(czesc.get("po", np.inf)), czesc=czesc.get("procent", 0) / 100,
            kroczacy=float(kroczacy.get("razy", np.inf)),
        )  # fmt: skip

    @property
    def za_swingiem(self) -> bool:
        return self.zarzadzanie.get("kroczacy", {}).get("typ") == "swing"

    @property
    def numery_dni(self) -> tuple[int, ...]:
        """Days of entry as numbers of `czas.dzien_tygodnia`."""
        return tuple(DNI[x][0] for x in self.dni)

    @property
    def okna(self) -> list[tuple[int, int]]:
        return [(_minuty(a), _minuty(b)) for a, b in self.godziny]

    @property
    def kroki(self) -> set[int]:
        """Candle lengths used, in seconds."""
        return {INTERWALY[w.interwal] for w in (*self.kontekst, self.sygnal, *self.potwierdzenie)}

    @property
    def obok(self) -> tuple[str, ...]:
        """Other pairs its blocks look at."""
        return tuple(
            sorted({p for w in (*self.kontekst, self.sygnal, *self.potwierdzenie) for p in w.klocek.obok})
        )

    @property
    def makro(self) -> bool:
        return any(w.klocek.makro for w in (*self.kontekst, self.sygnal, *self.potwierdzenie))

    def slownik(self) -> dict:
        """Full definition with every setting written out, so defaults can change without changing it."""

        def w(x: Warunek) -> dict:
            return {"klocek": x.klocek.id, "interwal": x.interwal, "ustawienia": x.klocek.zapis(x.ustawienia)}

        return {
            "format": FORMAT, "nazwa": self.nazwa, "uzasadnienie": self.uzasadnienie,
            "kontekst": [w(x) for x in self.kontekst], "sygnal": w(self.sygnal),
            "potwierdzenie": [w(x) for x in self.potwierdzenie],
            "waznosc": {"swiece": self.waznosc[0], "interwal": self.waznosc[1]},
            "godziny": [list(x) for x in self.godziny], "sl": self.sl, "tp": self.tp,
            # Left out when it is the usual one, so that older strategies keep their fingerprints.
            **({} if self.trzymanie == DO_PIATKU else {"trzymanie": asdict(self.trzymanie)}),
            **({"dni": list(self.dni)} if self.dni else {}),
            **({"zarzadzanie": self.zarzadzanie} if self.zarzadzanie else {}),
        }  # fmt: skip


def _minuty(g: str) -> int:
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", g):
        raise ZlaStrategia(f"Godzina „{g}” musi mieć postać 07:00.")
    return int(g[:2]) * 60 + int(g[3:])


def _scal(okna: list[tuple[int, int]]) -> tuple[tuple[str, str], ...]:
    """The same hours always written the same way: sorted, joined, and empty for the whole day."""
    m = np.zeros(1441, bool)
    for a, b in okna:
        if a < b:
            m[a:b] = True
        else:
            m[a:1440] = m[:b] = True
    if m[:1440].all() or not okna:
        return ()
    z = np.diff(m.astype(int), prepend=0)
    pary = [list(p) for p in zip(np.flatnonzero(z == 1), np.flatnonzero(z == -1), strict=True)]
    if len(pary) > 1 and pary[0][0] == 0 and pary[-1][1] == 1440:  # one window through midnight
        pary[-1][1] = pary.pop(0)[1]

    def g(x: int) -> str:
        return f"{x // 60 % 24:02d}:{x % 60:02d}"

    return tuple((g(int(a)), g(int(b))) for a, b in pary)


def uloz_dni(x: object) -> tuple[str, ...]:
    """The same days always written the same way: in the order of the week, and empty for all of them."""
    if x is None:
        return ()
    if not isinstance(x, list | tuple) or not all(isinstance(d, str) and d in DNI for d in x):
        raise ZlaStrategia(f"Dni wejścia podaj jako listę skrótów: {', '.join(DNI)}.")
    return () if set(x) == set(DNI) else tuple(d for d in DNI if d in x)


def nazwy_dni(dni: Iterable[str]) -> str:
    """„poniedziałki, środy i piątki”."""
    *przed, ostatni = [DNI[d][1] for d in dni]
    return f"{', '.join(przed)} i {ostatni}" if przed else ostatni


def _poziom(x: object, typy: dict[str, bool], nazwa: str) -> dict:
    """`typy`: allowed kinds and whether each needs a multiplier."""
    if not isinstance(x, dict) or x.get("typ") not in typy or set(x) - {"typ", "razy", *GRANICE, "poza"}:
        raise ZlaStrategia(f"{nazwa}: nieznane ustawienie.")
    if not typy[x["typ"]]:
        return {"typ": x["typ"], **_granice(x, nazwa)}
    razy = x.get("razy")
    if isinstance(razy, bool) or not isinstance(razy, int | float) or not 0.1 <= razy <= 20:
        raise ZlaStrategia(f"{nazwa}: podaj liczbę od 0,1 do 20.")
    return {"typ": x["typ"], "razy": razy, **_granice(x, nazwa)}


def _granice(x: dict, nazwa: str) -> dict:
    """Smallest and largest distance from the entry, in pips. Only what is given, so that older
    strategies keep their fingerprints."""
    w = {k: x[k] for k in GRANICE if x.get(k) is not None}
    for v in w.values():
        if isinstance(v, bool) or not isinstance(v, int | float) or not 1 <= v <= MAKS_PIPSOW:
            raise ZlaStrategia(f"{nazwa}: granice podaj w pipsach, od 1 do {MAKS_PIPSOW}.")
    if len(w) == 2 and w["min"] > w["max"]:
        raise ZlaStrategia(f"{nazwa}: „najmniej” nie może być większe niż „najwięcej”.")
    if (poza := x.get("poza", "przesun")) not in ("przesun", "pomin"):
        raise ZlaStrategia(f"{nazwa}: nieznane ustawienie.")
    return {**w, "poza": "pomin"} if w and poza == "pomin" else w


def _rowne(x: dict) -> bool:
    return set(GRANICE) <= set(x) and x["min"] == x["max"]


def opis_granic(x: dict, *, poza: bool) -> str:
    """„bliżej niż 10 albo dalej niż 30 pipsów” (`poza`) or „nie bliżej niż 10 i nie dalej niż 30 pipsów”."""
    if _rowne(x):
        v = x["min"]
        pipsy = odmien(int(v), "pips", "pipsy", "pipsów") if v == int(v) else "pipsa"
        return f"{'w innej odległości niż' if poza else 'dokładnie'} {v:g} {pipsy}"
    slowa = ("bliżej niż", "dalej niż") if poza else ("nie bliżej niż", "nie dalej niż")
    w = [f"{s} {x[k]:g}" for s, k in zip(slowa, GRANICE, strict=True) if k in x]
    return f"{(' albo ' if poza else ' i ').join(w)} pipsów" if w else ""


def uloz_zarzadzanie(x: object) -> dict:
    """The same management always written the same way: every setting there, and empty for none."""

    def zle(tekst: str) -> ZlaStrategia:
        return ZlaStrategia(f"Zarządzanie pozycją: {tekst}.")

    def nieznane(co: object) -> ZlaStrategia:
        return zle(f"nieznane ustawienie „{co}”")

    def liczba(v: object, od: float, do: float) -> bool:
        return isinstance(v, int | float) and not isinstance(v, bool) and od <= v <= do

    if x is None:
        return {}
    if not isinstance(x, dict):
        raise nieznane(x)
    podane = {}
    for k, v in x.items():
        if k not in ZARZADZANIE or not isinstance(v, dict | None):
            raise nieznane(k)
        if v is not None:
            podane[k] = {a: b for a, b in v.items() if b is not None}
            if obce := [a for a in podane[k] if a not in ZARZADZANIE[k]]:
                raise nieznane(obce[0])
    w: dict[str, dict] = {}
    razy = "od 0,1 do 20 × ryzyko"
    if (c := podane.get("czesc")) is not None:
        if not liczba(c.get("po"), 0.1, 20):
            raise zle(f"próg zamknięcia części musi być {razy}")
        if not liczba(c.get("procent"), 10, 90) or not isinstance(c["procent"], int):
            raise zle("część musi być całą liczbą od 10 do 90%")
        w["czesc"] = {"po": c["po"], "procent": c["procent"]}
    if (z := podane.get("na_zero")) is not None:
        z = {"zapas": 0, **z}
        if not liczba(z.get("po"), 0.1, 20):
            raise zle(f"próg przesunięcia SL na cenę wejścia musi być {razy}")
        if not liczba(z["zapas"], 0, 100):
            raise zle("zapas musi być od 0 do 100 pipsów")
        w["na_zero"] = {"po": z["po"], "zapas": z["zapas"]}
    if (r := podane.get("kroczacy")) is not None:
        if r.get("typ") not in ("r", "swing"):
            raise nieznane(r.get("typ", "kroczacy"))
        if r["typ"] == "swing" and "razy" in r:
            raise nieznane("razy")
        if r["typ"] == "r" and not liczba(r.get("razy"), 0.1, 20):
            raise zle(f"odległość SL musi być {razy}")
        w["kroczacy"] = {k: r[k] for k in ZARZADZANIE["kroczacy"] if k in r}
    return w


def _zarzadzanie(x: object, cel: float | None) -> dict:
    """Refuses also what could never happen. `cel`: how many times the risk TP always is away, if it is known."""
    w = uloz_zarzadzanie(x)
    czesc, na_zero, kroczacy = (w.get(k, {}) for k in ZARZADZANIE)
    progi = (
        ("część zamyka się", czesc.get("po", 0), "mniejszy próg"),
        ("SL przesuwa się na cenę wejścia", na_zero.get("po", 0), "mniejszy próg"),
        ("SL rusza za ceną", kroczacy.get("razy", 0), "mniejszą odległość"),
    )
    for co, prog, rada in progi:
        if cel is not None and prog >= cel:
            raise ZlaStrategia(po_polsku(f"Zarządzanie pozycją: {co} dopiero po {prog:g} × ryzyko, a TP jest na {cel:g} × ryzyko. Ustaw {rada}."))  # fmt: skip
    if na_zero and not na_zero["zapas"] and kroczacy.get("razy", np.inf) <= na_zero["po"]:
        raise ZlaStrategia("Zarządzanie pozycją: SL podążający za ceną wcześniej dojdzie do ceny wejścia. Wyłącz jedno z dwóch.")  # fmt: skip
    return w


def _zapas(pipsy: float) -> str:
    return f"z zapasem {pipsy:g} {'pipsa' if pipsy == 1 or pipsy != int(pipsy) else 'pipsów'}"


def opis_zarzadzania(x: object) -> str:
    """In the few words of a variant."""
    w = uloz_zarzadzanie(x)
    czesci = []
    if c := w.get("czesc"):
        czesci.append(f"{c['procent']}% po {c['po']:g} R")
    if z := w.get("na_zero"):
        czesci.append(f"SL na cenę wejścia po {z['po']:g} R{f' {_zapas(z["zapas"])}' if z['zapas'] else ''}")
    if r := w.get("kroczacy"):
        czesci.append(
            "SL za swingiem" if r["typ"] == "swing" else f"SL w odległości {r['razy']:g} R od najlepszej ceny"
        )
    return po_polsku(f"zarządzanie: {', '.join(czesci)}") if czesci else "bez zarządzania pozycją"


def _zdania_zarzadzania(s: Strategia) -> list[str]:
    w = s.zarzadzanie
    zdania = []
    if c := w.get("czesc"):
        zdania.append(
            f"Po zysku {c['po']:g} × ryzyko zamykam {c['procent']}% otwartej pozycji, a reszta gra dalej."
        )
    if z := w.get("na_zero"):
        cel = f"na cenę wejścia {_zapas(z['zapas'])}" if z["zapas"] else "dokładnie na cenę wejścia"
        zdania.append(f"Po zysku {z['po']:g} × ryzyko przesuwam SL {cel}.")
    if r := w.get("kroczacy"):
        zdania.append(
            f"SL przesuwam za każdy nowy swing z {SWING} świec {s.sygnal.interwal}, jeśli jest bliżej ceny." if r["typ"] == "swing"
            else f"Gdy zysk dojdzie do {r['razy']:g} × ryzyko, SL podąża za ceną w tej odległości i się nie cofa."
        )  # fmt: skip
    nasze = len(set(w) - {"czesc"})
    if nasze:
        zdania.append("Przesunięty SL działa od następnej minuty.")
        k = s.sygnal.klocek.kroczacy
        if nasze > 1 or (s.tp["typ"] == "sygnal" and k and k(s.sygnal.ustawienia)):
            zdania.append("Liczy się ten, który jest najbliżej ceny.")
    return zdania


def _trzymanie(x: object) -> Trzymanie:
    if x is None:
        return DO_PIATKU
    if not isinstance(x, dict) or set(x) != {"dni", "weekend"} or not isinstance(x["weekend"], bool):
        raise ZlaStrategia("Trzymanie: podaj liczbę dni i to, czy pozycja zostaje na weekend.")
    maks = MAKS_DNI if x["weekend"] else DO_PIATKU.dni
    if isinstance(x["dni"], bool) or not isinstance(x["dni"], int) or not 1 <= x["dni"] <= maks:
        raise ZlaStrategia(f"Trzymanie: od 1 do {maks} dni.")
    return Trzymanie(x["dni"], x["weekend"])


def wczytaj(d: dict, *, ablacja: bool = False) -> Strategia:
    """Checks a definition. `ablacja`: a version without one block may use a single interval."""
    if not isinstance(d, dict) or d.get("format", FORMAT) != FORMAT:
        raise ZlaStrategia("To nie jest plik strategii z tego programu.")
    znane = {"format", "nazwa", "uzasadnienie", "opis", "kontekst", "sygnal", "potwierdzenie", "waznosc", "godziny", "sl", "tp", "zarzadzanie", "trzymanie", "dni", "warianty"}  # fmt: skip
    if obce := set(d) - znane:
        raise ZlaStrategia(f"Nieznane pola w pliku strategii: {', '.join(sorted(map(str, obce)))}.")

    def warunek(x: object, rola: str) -> Warunek:
        if not isinstance(x, dict) or set(x) - {"klocek", "interwal", "ustawienia"}:
            raise ZlaStrategia(f"{ROLE[rola]}: zły zapis warunku.")
        k = REJESTR.get(str(x.get("klocek")))
        if k is None or rola not in k.role:
            raise ZlaStrategia(f"{ROLE[rola]}: nie ma takiego klocka („{x.get('klocek')}”).")
        if x.get("interwal") not in INTERWALY_KLOCKOW:
            raise ZlaStrategia(f"{ROLE[rola]}: wybierz interwał {', '.join(INTERWALY_KLOCKOW)}.")
        try:
            return Warunek(k, x["interwal"], k.ustawienia(x.get("ustawienia")))
        except ValueError as e:
            raise ZlaStrategia(str(e)) from e

    def lista(klucz: str) -> list:
        w = d.get(klucz) or []
        if not isinstance(w, list):
            raise ZlaStrategia(f"Pole „{klucz}” musi być listą.")
        return w

    if not isinstance(d.get("nazwa"), str) or not d["nazwa"].strip():
        raise ZlaStrategia("Podaj nazwę strategii.")
    kontekst = tuple(warunek(x, "kontekst") for x in lista("kontekst"))
    sygnal = warunek(d.get("sygnal"), "sygnal")
    potwierdzenie = tuple(warunek(x, "potwierdzenie") for x in lista("potwierdzenie"))
    interwaly = {w.interwal for w in (*kontekst, sygnal, *potwierdzenie)}
    if len(interwaly) < 2 and not ablacja:
        raise ZlaStrategia("Warunki muszą pochodzić z co najmniej dwóch interwałów.")
    for w in potwierdzenie:
        if INTERWALY[w.interwal] > INTERWALY[sygnal.interwal]:
            raise ZlaStrategia("Potwierdzenie nie może mieć wyższego interwału niż sygnał.")
        potrzebny = w.klocek.wymaga_sygnalu(w.ustawienia) if w.klocek.wymaga_sygnalu else None
        if potrzebny and potrzebny != sygnal.klocek.id:
            raise ZlaStrategia(f"To potwierdzenie działa tylko z sygnałem „{REJESTR[potrzebny].nazwa}”.")
    waz = d.get("waznosc")
    if not isinstance(waz, dict) or waz.get("interwal") not in INTERWALY_KLOCKOW:
        raise ZlaStrategia("Podaj ważność sygnału: liczbę świec i interwał.")
    ile = waz.get("swiece")
    if isinstance(ile, bool) or not isinstance(ile, int) or not 1 <= ile <= 500:
        raise ZlaStrategia("Ważność sygnału: od 1 do 500 świec.")
    godziny = []
    for g in lista("godziny"):
        if not isinstance(g, list | tuple) or len(g) != 2:
            raise ZlaStrategia("Godziny wejścia podaj jako pary „od” i „do”.")
        od, do = _minuty(str(g[0])), _minuty(str(g[1]))
        if od == do:
            raise ZlaStrategia(f"Godziny wejścia: początek i koniec to {g[0]}. Zmień jedną z nich albo usuń ten przedział.")  # fmt: skip
        godziny.append((od, do))
    tp = _poziom(d.get("tp", {"typ": "sygnal"}), {"sygnal": False, "r": True, "kontekst": False}, "TP")
    if tp["typ"] == "kontekst" and not kontekst and not ablacja:
        raise ZlaStrategia("TP: żeby wychodzić z końcem kontekstu, strategia musi mieć kontekst.")
    # A version without its signal may end up with one that has no TP; there the bounds just do nothing.
    if set(tp) & set(GRANICE) and not ablacja and (
        tp["typ"] == "kontekst" or (tp["typ"] == "sygnal" and _bez_tp(sygnal))
    ):  # fmt: skip
        raise ZlaStrategia("TP: ta strategia nie ma TP, więc nie ma czego ograniczać. Usuń granice albo wybierz TP jako mnożnik × ryzyko.")  # fmt: skip
    sl = _poziom(d.get("sl", {"typ": "sygnal"}), {"sygnal": False, "atr": True}, "SL")
    k = sygnal.klocek.kroczacy
    # The trailing stop would close the trade where it always did, and only 1R would grow.
    if (
        "min" in sl
        and sl.get("poza") != "pomin"
        and tp["typ"] == "sygnal"
        and k
        and k(sygnal.ustawienia)
        and not ablacja
    ):
        raise ZlaStrategia("SL: ta strategia ma kroczący SL, który od początku stoi tam, gdzie SL z sygnału, więc „najmniej” go nie odsunie. Wybierz „nie wchodź” albo TP jako mnożnik × ryzyko.")  # fmt: skip
    return Strategia(
        d["nazwa"].strip(), str(d.get("uzasadnienie") or ""), kontekst, sygnal, potwierdzenie,
        (ile, waz["interwal"]), _scal(godziny), sl, tp, _trzymanie(d.get("trzymanie")), uloz_dni(d.get("dni")),
        _zarzadzanie(d.get("zarzadzanie"), None if ablacja else _cel_w_ryzyku(tp, sygnal)),
    )  # fmt: skip


def _cel_w_ryzyku(tp: dict, sygnal: Warunek) -> float | None:
    """None also when the least distance in pips can move TP further than that."""
    if "min" in tp and "poza" not in tp:
        return None
    if tp["typ"] == "r":
        return tp["razy"]
    m = re.match(r"([\d.]+) × ryzyko(?:,|$)", sygnal.klocek.opis_poziomu("tp", sygnal.ustawienia))
    return float(m[1]) if m and tp["typ"] == "sygnal" else None


def _bez_tp(w: Warunek) -> bool:
    return w.klocek.opis_poziomu("tp", w.ustawienia).startswith("brak")


def klocki(d: dict) -> list[tuple[str, int]]:
    """(role, index) of every block of a definition, in the order of the description."""
    return [
        *(("kontekst", i) for i in range(len(d["kontekst"]))), ("sygnal", 0),
        *(("potwierdzenie", i) for i in range(len(d["potwierdzenie"]))),
    ]  # fmt: skip


def tylko_godzina(d: dict) -> bool:
    """Whether the signal of a definition is nothing but an hour."""
    k = REJESTR[d["sygnal"]["klocek"]]
    return bool(k.zegar and k.zegar(k.ustawienia(d["sygnal"].get("ustawienia"))))


def bez_klocka(d: dict, rola: str, nr: int) -> dict | None:
    """The definition without one block, to see what the block adds.

    Without its signal a strategy starts from the confirmation with the highest interval. With no
    confirmation there is nothing left to start from: None, and random entries in the same context take
    its place.
    """
    w = {**d, "kontekst": list(d["kontekst"]), "potwierdzenie": list(d["potwierdzenie"])}
    if rola != "sygnal":
        del w[rola][nr]
        return w
    if not w["potwierdzenie"]:
        return None
    zostaly = [_bez_sygnalu(x) for x in w["potwierdzenie"]]
    # Confirmations have no order, so a tie is settled by what they are and not by where they stand.
    pierwszy = max(
        range(len(zostaly)),
        key=lambda i: (INTERWALY[zostaly[i]["interwal"]], json.dumps(zostaly[i], sort_keys=True)),
    )
    w["sygnal"], w["potwierdzenie"] = zostaly.pop(pierwszy), zostaly
    return w


def _bez_sygnalu(x: dict) -> dict:
    k = REJESTR[x["klocek"]]
    p = k.ustawienia(x.get("ustawienia"))
    return (
        {**x, "ustawienia": k.bez_sygnalu(p)}
        if k.bez_sygnalu and k.wymaga_sygnalu and k.wymaga_sygnalu(p)
        else x
    )


def opisz(s: Strategia) -> str:
    """The whole strategy in plain language, shown under the editor and in reports."""
    zdania = []
    if s.kontekst:
        zdania.append(
            "Szukam transakcji tylko wtedy, gdy " + " oraz ".join(w.opis() for w in s.kontekst) + "."
        )
    zdania.append(f"Sygnał daje {s.sygnal.opis()}.")
    n, interwal = s.waznosc
    if s.potwierdzenie:
        zdania.append(
            f"Potem w ciągu {n} {'świecy' if n == 1 else 'świec'} {interwal} musi przyjść "
            + " oraz ".join(w.opis() for w in s.potwierdzenie)
            + "."
        )
    else:
        zdania.append(f"Sygnał jest ważny przez {n} {odmien(n, 'świecę', 'świece', 'świec')} {interwal}.")
    okna = " i ".join(f"{a}–{b}" for a, b in s.godziny)
    pora = f"w godzinach {okna} czasu nowojorskiego" if okna else "przez całą dobę"
    zdania.append(
        f"Wchodzę {pora}{f', tylko {"we" if s.dni[0] == "wt" else "w"} {nazwy_dni(s.dni)}' if s.dni else ''}."
    )
    k, p = s.sygnal.klocek, s.sygnal.ustawienia
    sl = k.opis_poziomu("sl", p) if s.sl["typ"] == "sygnal" else f"{s.sl['razy']:g} × ATR(14) od wejścia"
    tp = {
        "sygnal": lambda: k.opis_poziomu("tp", p), "r": lambda: f"{s.tp['razy']:g} × ryzyko",
        "kontekst": lambda: "brak, wychodzę, gdy kontekst przestaje być spełniony",
    }[s.tp["typ"]]()  # fmt: skip
    if s.trzymanie.weekend:
        tp = tp.removesuffix(", trzymam do piątku")  # how long it stays open is said below
    zdania.append(f"SL: {sl}. TP: {tp}.")
    for nazwa, x in (("SL", s.sl), ("TP", s.tp)):
        g = opis_granic(x, poza=True)
        if g and _rowne(x) and x.get("poza") != "pomin":
            zdania.append(f"{nazwa} jest zawsze {opis_granic(x, poza=False)} od wejścia.")
        elif g:
            skutek = "nie ma transakcji" if x.get("poza") == "pomin" else "przesuwam go do tej granicy"
            zdania.append(f"Gdy {nazwa} wypada {g} od wejścia, {skutek}.")
        # A target that is a multiple of the risk moves together with the stop. One from the chart does not.
        if nazwa == "SL" and g and x.get("poza") != "pomin" and s.tp["typ"] == "sygnal" and not re.match(r"brak|[\d.]+ ?(× ryzyko|R)", tp):  # fmt: skip
            zdania.append("TP z wykresu zostaje wtedy na swoim miejscu, więc stosunek zysku do ryzyka może być inny niż w opisie.")  # fmt: skip
    if p.get("min_sl"):
        zdania.append(f"Gdy SL z sygnału wypada bliżej niż {p['min_sl']:g} pipsów, nie ma transakcji.")
    zdania += _zdania_zarzadzania(s)
    dni = f"{s.trzymanie.dni} {odmien(s.trzymanie.dni, 'dzień', 'dni', 'dni')}"
    if s.trzymanie.weekend:
        zdania.append(f"Pozycję trzymam także przez weekend, najdłużej {dni}.")
    else:
        zdania.append("W piątek o 16:00 czasu nowojorskiego zamykam pozycję.")
        if s.trzymanie != DO_PIATKU:
            zdania.append(
                f"Zamykam ją też po {s.trzymanie.dni} {odmien(s.trzymanie.dni, 'dniu', 'dniach', 'dniach')}."
            )
    if not (k.zegar and k.zegar(p)):  # a strategy that is only an hour has one direction, chosen in advance
        zdania.append("Dla short wszystko działa odwrotnie.")
    return po_polsku(" ".join(zdania))


def po_polsku(tekst: str) -> str:
    """Decimal commas instead of points."""
    return re.sub(r"(\d)\.(\d)", r"\1,\2", tekst)


@dataclass(frozen=True)
class Plan:
    """Orders of one pair with links to the events they came from."""

    zlecenia: Zlecenia
    wyjscia: Wyjscia
    sygnaly: Zdarzenia
    konteksty: tuple[Zdarzenia, ...]
    potwierdzenia: tuple[Zdarzenia, ...]
    nr_sygnalu: np.ndarray
    nr_kontekstu: np.ndarray  # orders x contexts
    nr_potwierdzenia: np.ndarray  # orders x confirmations; -1: confirmed by the signal itself
    lejek: dict[str, int] = field(default_factory=dict)
    za_swingiem: Wyjscia | None = None  # levels for SL moved behind each new swing

    def od(self, chwila: int) -> Plan:
        """Only orders with a signal from `chwila` on; earlier candles just warm up the indicators."""
        m = self.zlecenia.sygnal >= chwila
        lejek = {**self.lejek, "przed zakresem": int((~m).sum()), "zlecenia": int(m.sum())}
        nr = (self.nr_sygnalu[m], self.nr_kontekstu[m], self.nr_potwierdzenia[m])
        return Plan(
            self.zlecenia.wybierz(m), self.wyjscia, self.sygnaly, self.konteksty, self.potwierdzenia, *nr, lejek, self.za_swingiem
        )  # fmt: skip


class Rynek:
    """Candles of one pair, built once and shared by all blocks and variants."""

    def __init__(self, m1: DaneM1) -> None:
        self.m1 = m1
        self._swiece: dict[str, Swiece] = {}
        self._zdarzenia: dict[tuple, Zdarzenia] = {}
        self._obok = {x.para: Rynek(x) for x in m1.obok}
        self._gotowe: Gotowe | None = None

    def do(self, chwila: int) -> Rynek:
        """The market as known at `chwila`. What closed candles say is cut, not computed again."""
        if self._gotowe is None:
            self._gotowe = Gotowe(self.m1)
        return Rynek(self._gotowe.do(chwila))

    def swiece(self, interwal: str) -> Swiece:
        if interwal not in self._swiece:
            self._swiece[interwal] = zloz(self.m1, interwal)
        return self._swiece[interwal]

    def zdarzenia(self, w: Warunek) -> Zdarzenia:
        if w.los is not None:  # each draw is used once, so keeping it would only take memory
            assert w.klocek.losowy
            return w.klocek.losowy(self.swiece(w.interwal), self.m1, w.ustawienia, w.los)
        klucz = (w.klocek.id, w.interwal, repr(sorted(w.ustawienia.items())))
        if klucz not in self._zdarzenia:
            obok = ({p: self._z_obok(p).swiece(w.interwal) for p in w.klocek.obok if p != self.m1.para},)
            self._zdarzenia[klucz] = w.klocek.zdarzenia(
                self.swiece(w.interwal), self.m1, w.ustawienia, *(obok if w.klocek.obok else ())
            )
        return self._zdarzenia[klucz]

    def _z_obok(self, para: str) -> Rynek:
        if para not in self._obok:
            raise ValueError(f"Ta strategia porównuje pary, a brakuje cen {para}.")
        return self._obok[para]


@njit(cache=True)
def _aktywny(kiedy, kier, od, do, e_znane, e_niewazne, e_kier, e_od, e_do):
    """Latest event of the same direction, active at `kiedy`, whose zone overlaps the signal's zone."""
    w = np.full(len(kiedy), -1)
    for a in range(len(kiedy)):
        for e in range(np.searchsorted(e_znane, kiedy[a], side="right") - 1, -1, -1):
            if e_niewazne[e] > kiedy[a] and e_kier[e] == kier[a] and e_od[e] <= do[a] and e_do[e] >= od[a]:
                w[a] = e
                break
    return w


@njit(cache=True)
def _pierwsze_po(znane, wazne_do, kier, dotyk, limit, e_znane, e_kier, e_start_t, e_start_c):
    """First event strictly after the signal and not later than its expiry.

    A measured move has to start at the signal's level or beyond it, not before the touch.
    """
    w = np.full(len(znane), -1)
    for a in range(len(znane)):
        for e in range(np.searchsorted(e_znane, znane[a], side="right"), len(e_znane)):
            if e_znane[e] > wazne_do[a]:
                break
            if e_kier[e] != kier[a]:
                continue
            wczesny = e_start_t[e] <= dotyk[a] or kier[a] * (e_start_c[e] - limit[a]) > 1e-9
            if e_start_t[e] and not np.isnan(limit[a]) and wczesny:
                continue
            w[a] = e
            break
    return w


@njit(cache=True)
def _w_kontekscie(t, cena, e_znane, e_niewazne, e_kier, e_od, e_do, kier):
    w = np.zeros(len(t), np.bool_)
    for e in range(len(e_znane)):
        if e_kier[e] != kier:
            continue
        for i in range(np.searchsorted(t, e_znane[e]), len(t)):
            if t[i] >= e_niewazne[e]:
                break
            w[i] = w[i] or e_od[e] <= cena[i] <= e_do[e]
    return w


def maski_kontekstu(plan: Plan, m1: DaneM1) -> dict[int, np.ndarray]:
    """Per direction: minutes at whose open every context is active and price is in its zone."""
    w = {}
    for kier in (1, -1):
        w[kier] = np.ones(len(m1), bool)
        for k in plan.konteksty:
            w[kier] &= _w_kontekscie(
                m1.t, m1.o, k.znane, k.niewazne, k.kier, k.strefa_od, k.strefa_do, kier
            )  # fmt: skip
    return w


def _koniec_kontekstu(konteksty: tuple[Zdarzenia, ...], m1: DaneM1) -> Wyjscia:
    """The way out opens for a direction when any of its contexts is over. Zones do not count here."""
    if not len(m1) or not konteksty:
        return Wyjscia.brak()
    chwile = np.unique(
        np.concatenate([m1.t[:1], *(np.r_[k.znane, k.niewazne[k.niewazne < NIGDY]] for k in konteksty)])
    )
    stan = {}
    for kier in (1, -1):
        trwa = np.ones(len(chwile), bool)
        for k in konteksty:
            m = k.kier == kier
            # How many events have begun by each moment, less those that are over.
            zaczete = np.searchsorted(np.sort(k.znane[m]), chwile, side="right")
            trwa &= zaczete > np.searchsorted(
                np.sort(np.maximum(k.niewazne[m], k.znane[m])), chwile, side="right"
            )
        stan[kier] = ~trwa
    return Wyjscia.stany(chwile, stan[1], stan[-1])


def _za_swingiem(s: Swiece) -> Wyjscia:
    """Levels a bit behind each swing, from the close of the candle that confirms it."""
    sw = swingi(s.h, s.l, SWING)
    i, typ = sw[:, 0], sw[:, 1]
    znany = i + SWING // 2
    bufor = BUFOR * atr(s.h, s.l, s.c, 14)
    # The same candle may be a high and a low, and the engine takes one row per moment.
    long, short = np.full(len(s), np.nan), np.full(len(s), np.nan)
    long[znany[typ < 0]] = (s.l[i] - bufor[znany])[typ < 0]
    short[znany[typ > 0]] = (s.h[i] + bufor[znany])[typ > 0]
    cos = ~np.isnan(long) | ~np.isnan(short)
    return Wyjscia.kroczacy(s.znane[cos], long[cos], short[cos])


def _moneta(t: np.ndarray) -> np.ndarray:
    """1 or -1 for every moment: looks random, but is the same in every run and on every pair."""
    return np.where((mieszaj(t) >> np.uint64(33)) & np.uint64(1), 1, -1)


def zbuduj(s: Strategia, rynek: Rynek) -> Plan:
    """Joins the blocks: context at the signal, then confirmations, then one order per signal."""
    syg = rynek.zdarzenia(s.sygnal)
    za_blisko = syg.pominiete.get(ZA_BLISKO, 0)
    lejek = {**({ZA_BLISKO: za_blisko} if za_blisko else {}), "sygnały": len(syg)}
    dotyk = syg.znane - 60  # start of the minute in which a level was touched
    z_poziomu = ~np.isnan(syg.limit) & (not s.potwierdzenie)
    # A waiting order must rest on what was known before the touch.
    kiedy = np.where(z_poziomu, dotyk, syg.znane)
    ok = np.ones(len(syg), bool)
    konteksty = tuple(
        rynek.zdarzenia(w).bez_strefy() if w.klocek.kontekst_bez_strefy else rynek.zdarzenia(w)
        for w in s.kontekst
    )
    nr_k = np.full((len(syg), len(konteksty)), -1)
    for i, k in enumerate(konteksty):
        nr_k[:, i] = _aktywny(
            kiedy,
            syg.kier,
            syg.strefa_od,
            syg.strefa_do,
            k.znane,
            k.niewazne,
            k.kier,
            k.strefa_od,
            k.strefa_do,
        )
        ok &= nr_k[:, i] >= 0
    lejek["bez kontekstu"] = int((~ok).sum())
    sl_typ, sl = syg.sl_typ, syg.sl
    if s.sl["typ"] == "atr":
        sw = rynek.swiece(s.sygnal.interwal)
        a = np.r_[np.nan, atr(sw.h, sw.l, sw.c, 14)]
        sl_typ = np.full(len(syg), DYSTANS)
        sl = s.sl["razy"] * a[np.searchsorted(sw.znane, kiedy, side="right")]
    ok &= ~np.isnan(sl)
    if s.sygnal.klocek.obie_strony:
        # Before the confirmations: which of them will come is not known yet when the coin is tossed.
        moneta = _moneta(syg.znane)
        zbedne = ok & np.isin(syg.znane, np.intersect1d(syg.znane[ok & (syg.kier > 0)], syg.znane[ok & (syg.kier < 0)])) & (syg.kier != moneta)  # fmt: skip
        lejek["druga strona tej samej chwili"] = int(zbedne.sum())
        ok &= ~zbedne
    ile, interwal = s.waznosc
    wazne_do = czas.dodaj_minuty_rynku(syg.znane, ile * INTERWALY[interwal] // 60)
    gotowe, niewazne = kiedy.copy(), syg.niewazne.copy()
    potw = tuple(rynek.zdarzenia(w) for w in s.potwierdzenie)
    nr_p = np.full((len(syg), len(potw)), -1)
    for i, (w, p) in enumerate(zip(s.potwierdzenie, potw, strict=True)):
        wzgledem = w.klocek.wzgledem_sygnalu
        chwile = wzgledem(rynek.swiece(w.interwal), w.ustawienia, syg) if wzgledem else None
        if chwile is not None:  # judged at the signal itself
            jest = chwile >= 0
            gotowe = np.maximum(gotowe, chwile)
        else:
            nr_p[:, i] = _pierwsze_po(
                syg.znane, wazne_do, syg.kier, dotyk, syg.limit, p.znane, p.kier, p.start_t, p.start_c
            )
            jest = nr_p[:, i] >= 0
            if len(p):
                gotowe = np.where(jest, np.maximum(gotowe, p.znane[nr_p[:, i]]), gotowe)
                niewazne = np.where(jest, np.minimum(niewazne, p.niewazne[nr_p[:, i]]), niewazne)
        lejek["bez potwierdzenia"] = lejek.get("bez potwierdzenia", 0) + int((ok & ~jest).sum())
        ok &= jest
    tp_typ, tp1, tp2, udzial1 = syg.tp_typ, syg.tp1, syg.tp2, syg.udzial1
    na_zero = syg.na_zero if s.tp["typ"] == "sygnal" else np.zeros(len(syg), np.int64)
    wyjscia = Wyjscia.brak()
    if s.tp["typ"] == "r":
        n = len(syg)
        tp_typ, tp1, tp2, udzial1 = (
            np.full(n, R),
            np.full(n, float(s.tp["razy"])),
            np.full(n, np.nan),
            np.ones(n),
        )
    elif s.tp["typ"] == "kontekst":
        n = len(syg)
        tp1, tp2, udzial1 = np.full(n, np.nan), np.full(n, np.nan), np.ones(n)
        wyjscia = _koniec_kontekstu(konteksty, rynek.m1)
    elif s.sygnal.klocek.wyjscia:
        wyjscia = s.sygnal.klocek.wyjscia(rynek.swiece(s.sygnal.interwal), s.sygnal.ustawienia)
    limit = np.where(z_poziomu, syg.limit, np.nan)
    z = Zlecenia(
        kiedy, gotowe, wazne_do, niewazne, syg.kier, limit, sl_typ, sl, tp_typ, tp1, tp2, udzial1, na_zero,
        *(
            np.full(len(syg), x.get(k, brak) * rynek.m1.pip)
            for x in (s.sl, s.tp) for k, brak in zip(GRANICE, (0.0, np.inf), strict=True)
        ),
        *(np.full(len(syg), int(x.get("poza") == "pomin")) for x in (s.sl, s.tp)),
    )  # fmt: skip
    nr = np.flatnonzero(ok)
    lejek["zlecenia"] = len(nr)
    swing = _za_swingiem(rynek.swiece(s.sygnal.interwal)) if s.za_swingiem else None
    return Plan(z.wybierz(nr), wyjscia, syg, konteksty, potw, nr, nr_k[nr], nr_p[nr], lejek, swing)


Budowniczy = Callable[[DaneM1], Plan]


__all__ = [
    "Budowniczy", "Plan", "Rynek", "Strategia", "Warunek", "ZlaStrategia", "bez_klocka", "klocki",
    "maski_kontekstu", "opisz", "tylko_godzina", "wczytaj", "zbuduj",
]  # fmt: skip
