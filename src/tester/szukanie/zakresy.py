"""What the search may change in a strategy, and the values it tries. Rules: docs/moduly/szukanie.md."""

from __future__ import annotations

import copy
import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from ..badanie import opis_zmian
from ..bledy import BladUzytkownika
from ..klocki import REJESTR, Klocek, Parametr
from ..sejf import skrot_definicji
from ..strategia import (
    GRANICE,
    INTERWALY_KLOCKOW,
    ROLE,
    ZlaStrategia,
    klocki,
    po_polsku,
    wczytaj,
)
from ..swiece import INTERWALY
from .umowa import Os

MNOZNIKI, KROKI = (0.5, 0.75, 1.5, 2), (1, 2, 4)
RAZY = (1, 1.5, 2, 3)  # × ATR for SL, × risk for TP
# TP usually stands twice as far as SL, so its bounds do too.
GRANICE_OSI: dict[str, tuple[dict, ...]] = {
    "sl": ({}, {"min": 10}, {"min": 15, "max": 60}), "tp": ({}, {"min": 20}, {"min": 30, "max": 120}),
}  # fmt: skip
NA_ZERO, CZESC = {"na_zero": {"po": 1, "zapas": 1}}, {"czesc": {"po": 1, "procent": 50}}
# One axis for all of it: every value more is one more trial that all strategies have to pay for.
ZARZADZANIE = (
    None, NA_ZERO, CZESC, CZESC | NA_ZERO, {"kroczacy": {"typ": "r", "razy": 1}}, {"kroczacy": {"typ": "swing"}},
)  # fmt: skip
TRZYMANIE = (
    None, {"dni": 1, "weekend": False}, {"dni": 2, "weekend": False}, {"dni": 20, "weekend": True},
)  # fmt: skip
GODZINY = ([], *([[a, b]] for a, b in (("02:00", "05:00"), ("07:00", "10:00"), ("08:30", "11:00"), ("20:00", "00:00"))))  # fmt: skip
# Sunday evening is already Monday's session, so it goes with Monday.
DNI = (None, ["wt", "sr", "cz", "pt"], ["nd", "pn", "wt", "sr", "cz"], ["wt", "sr", "cz"])
# The largest value of a setting that is an hour or a minute: half of an hour of the day means nothing.
GODZINA, MINUTA = 23, 59
# Signals that come at one hour or once a week. Other hours or days would only remove them.
O_JEDNEJ_PORZE, RAZ_W_TYGODNIU = {"pora", "po_ruchu", "tydzien", "luka_weekendowa"}, {"tydzien", "luka_weekendowa"}  # fmt: skip
# Candles an added confirmation gets to come. Strategies 5.1 and 5.2 wait three candles of their signal.
CZEKAJ = 3
SWIECE = Parametr("swiece", "liczba świec", 1, 1, 500)
# How far SL and TP stand when the user types it. The same limits as in a strategy.
ODLEGLOSC = {
    "sl": ("atr", Parametr("razy", "Stop loss", 1.0, 0.1, 20, 0.05, jednostka="× ATR(14)")),
    "tp": ("r", Parametr("razy", "Take profit", 1.0, 0.1, 20, 0.05, jednostka="× ryzyko")),
}


@dataclass(frozen=True)
class Szablon:
    id: str
    nazwa: str
    opis: str
    grupy: tuple[str, ...]


SZABLONY = {
    s.id: s for s in (
        Szablon("wszystko", "Po trochu wszystkiego", "Ustawienia klocków, SL, TP, czas trzymania i jeden inny klocek. Godziny i dni wejścia tylko wtedy, gdy strategia nie ma własnych.",
                ("ustawienia", "interwaly", "wyjscia", "pora", "klocki")),
        Szablon("ustawienia", "Dostrój ustawienia", "Liczby, opcje i interwały klocków, które strategia już ma.", ("ustawienia", "interwaly")),
        Szablon("wyjscia", "Dopasuj SL, TP i czas trzymania", "Odległość SL i TP, ich granice w pipsach, zarządzanie pozycją i najdłuższy czas trzymania.", ("wyjscia",)),
        Szablon("pora", "Dopasuj godziny i dni", "Godziny i dni tygodnia, w których wolno wejść.", ("pora",)),
        Szablon("klocki", "Dodaj albo podmień klocek", "Jeden dodatkowy albo inny kontekst lub potwierdzenie, z ustawieniami domyślnymi.", ("klocki",)),
    )
}  # fmt: skip


def zmien(baza: dict, zmiany: dict) -> dict | None:
    """The full changed definition, or None when it is not a valid strategy.

    Paths are those of a variant and three more: "sl.granice" (only the bounds), "kontekst.0.klocek"
    (another block in the same place) and "kontekst.dodaj". `badanie.rozwin` refuses the last two, because
    a variant must stay the same strategy. `baza` is a full definition.
    """
    podmienione = tuple(f"{s.removesuffix('klocek')}ustawienia." for s in zmiany if s.endswith(".klocek"))
    if any(s.startswith(podmienione) for s in zmiany):
        return None  # settings of a block that is no longer there
    d = copy.deepcopy(baza)
    for sciezka in sorted(zmiany):  # "sl" before "sl.granice"
        v = zmiany[sciezka]
        *droga, ostatni = sciezka.split(".")
        if ostatni == "granice":
            d[droga[0]] = {k: d[droga[0]][k] for k in ("typ", "razy") if k in d[droga[0]]} | v
            continue
        x: Any = d
        for klucz in droga:
            x = x[int(klucz)] if isinstance(x, list) else x[klucz]
        if ostatni == "dodaj":
            x.append(v)
            continue
        x[ostatni] = v
        if ostatni == "klocek":
            x["ustawienia"] = {}
    if nowe := zmiany.get("potwierdzenie.dodaj"):
        w, i = d["waznosc"], nowe["interwal"]
        if w["swiece"] * INTERWALY[w["interwal"]] < CZEKAJ * INTERWALY[i]:
            d["waznosc"] = {"swiece": CZEKAJ, "interwal": i}
    try:
        return wczytaj(d).slownik()
    except ZlaStrategia:
        return None


def wartosci(p: Parametr, v: Any) -> list:
    """Automatic values of one setting, without the present one."""
    if isinstance(p.domyslna, list):
        w: list = [*([o] for o, _ in p.opcje), [o for o, _ in p.opcje]]
    elif p.opcje:
        w = [o for o, _ in p.opcje]
    elif p.maks == GODZINA:
        w = [(v + i) % 24 for i in (-2, -1, 1, 2)]
    elif p.maks == MINUTA:
        w = [m for i in (-15, -5, 5, 15) if 0 <= (m := v + i) <= MINUTA]
    else:
        # Next to zero a tiny step would change nothing, so the usual value or a part of the range is tried.
        drobny = isinstance(p.domyslna, float) and p.krok * 100 < p.maks
        krok = float(p.domyslna) / 2 or (p.maks / 8 if drobny else p.krok)
        w = [v * m for m in MNOZNIKI] if v else [p.min + k * krok for k in KROKI]
        w = [_na_kroku(p, x) for x in w]
    return [x for i, x in enumerate(w) if x != v and x not in w[:i]]


def _na_kroku(p: Parametr, x: float) -> float:
    """Steps start at the smallest value, as in the editor, so a swing stays odd."""
    x = min(max(x, p.min), p.maks)
    x = min(p.min + round((x - p.min) / p.krok) * p.krok, p.maks)
    return int(x) if isinstance(p.domyslna, int) else round(x, 6)


def tylko_wyjscia(k: Klocek, rola: str) -> set[str]:
    """Settings that say nothing but where SL or TP stands. Outside the signal nobody asks for them."""
    if rola == "sygnal":
        return set()

    def teksty(p: dict) -> tuple[str, str]:
        return k.opis(p), k.opis_poziomu("sl", p) + k.opis_poziomu("tp", p)

    domyslne, w = k.ustawienia(), set()
    for p in k.parametry:
        inne = [teksty({**domyslne, p.klucz: v}) for v in wartosci(p, domyslne[p.klucz])]
        warunek, poziomy = teksty(domyslne)
        if all(a == warunek for a, _ in inne) and any(b != poziomy for _, b in inne):
            w.add(p.klucz)
    return w


def _tekst(p: Parametr, v: Any) -> str:
    if p.opcje:
        return ", ".join(dict(p.opcje)[x] for x in (v if isinstance(v, list) else [v]))
    return po_polsku(f"{v:g}{'' if p.jednostka.startswith('%') else ' '}{p.jednostka}".strip())


def _pole(baza: dict, klucz: str) -> Parametr | None:
    """What may be typed on an axis. `baza`: a full definition."""
    if klucz in ODLEGLOSC:
        return ODLEGLOSC[klucz][1]
    if klucz == "waznosc.swiece":
        return SWIECE
    gdzie, ustawienie, nazwa = klucz.partition(".ustawienia.")
    if not ustawienie:
        return None
    rola, _, nr = gdzie.partition(".")
    x = baza[rola][int(nr)] if nr else baza[rola]
    p = next(p for p in REJESTR[x["klocek"]].parametry if p.klucz == nazwa)
    return None if p.opcje or not isinstance(p.domyslna, int | float) else p


def wlasne(d: dict, o: Os, liczby: Sequence[object]) -> Os:
    """The axis with nothing but the numbers that the user has typed.

    One that fits only together with another change, such as a fast average longer than the present slow
    one, stays: the plan leaves out what is not a valid strategy.
    """
    baza = wczytaj(d).slownik()
    p = _pole(baza, o.klucz)
    if p is None:
        raise BladUzytkownika(f"{o.nazwa}: tu nie da się wpisać własnych liczb.", "wlasne")
    w: list[dict] = []
    for x in liczby:
        v = _na_kroku(p, x) if isinstance(x, int | float) and math.isfinite(x) else None
        if v is None or isinstance(x, bool) or abs(v - x) > 1e-9:  # type: ignore[operator]
            raise BladUzytkownika(
                po_polsku(f"{o.nazwa}: wpisz liczby od {p.min:g} do {p.maks:g}, co {p.krok:g}."),
                f"wlasne.{o.klucz}",
            )
        zmiana: Any = v
        if o.klucz in ODLEGLOSC:
            granice = {k: g for k, g in baza[o.klucz].items() if k in (*GRANICE, "poza")}
            zmiana = {"typ": ODLEGLOSC[o.klucz][0], "razy": v} | granice
        w.append({"zmiany": {o.klucz: zmiana}, "opis": _tekst(p, v), "liczba": v})
    return replace(o, wartosci=tuple(x for i, x in enumerate(w) if x not in w[:i]))


def _osie(d: dict, dostepne: Collection[str]) -> list[tuple[Os, bool]]:
    """Every axis of a strategy and whether it changes only when the user asks for it."""
    baza = wczytaj(d).slownik()
    w: list[tuple[Os, bool]] = []

    def dodaj(klucz: str, nazwa: str, grupa: str, mozliwe: Iterable[tuple[Any, str]], reczna: bool = False) -> None:  # fmt: skip
        znane, dobre = {skrot_definicji(baza)}, []
        for v, opis in mozliwe:
            zmieniona = zmien(baza, {klucz: v})
            if zmieniona and (s := skrot_definicji(zmieniona)) not in znane:
                znane.add(s)
                dobre.append({"zmiany": {klucz: v}, "opis": opis})
        if dobre:
            p = _pole(baza, klucz)
            pole = None
            if p:
                pole = {"min": p.min, "maks": p.maks, "krok": p.krok, "jednostka": p.jednostka}
            w.append((Os(klucz, nazwa, grupa, tuple(dobre), pole), reczna))

    def jak_wariant(klucz: str, mozliwe: Iterable[Any]) -> list[tuple[Any, str]]:
        return [(v, opis_zmian(baza, {klucz: v}, baza)) for v in mozliwe]

    warunki = []
    for rola, nr in klocki(baza):
        droga = rola if rola == "sygnal" else f"{rola}.{nr}"
        x = baza[rola] if rola == "sygnal" else baza[rola][nr]
        k = REJESTR[x["klocek"]]
        warunki.append((rola, droga, f"{ROLE[rola]} ▸ {k.nazwa} {x['interwal']}", x, k))

    for rola, droga, nazwa, x, k in warunki:
        ustawienia, zbedne = k.ustawienia(x["ustawienia"]), tylko_wyjscia(k, rola)
        for p in k.parametry:
            if p.klucz not in zbedne:
                zegar = p.maks in (GODZINA, MINUTA) or "UTC" in dict(p.opcje)  # another hour is another idea
                dodaj(f"{droga}.ustawienia.{p.klucz}", f"{nazwa} ▸ {p.nazwa}", "ustawienia",
                      ((v, _tekst(p, v)) for v in wartosci(p, ustawienia[p.klucz])), zegar)  # fmt: skip
    if baza["potwierdzenie"] or baza["godziny"] or baza.get("dni"):  # otherwise no order ever waits
        swiece = jak_wariant("waznosc.swiece", wartosci(SWIECE, baza["waznosc"]["swiece"]))
        dodaj("waznosc.swiece", f"Ważność ▸ {SWIECE.nazwa}", "ustawienia", swiece)
    for _, droga, nazwa, x, _ in warunki:
        i = INTERWALY_KLOCKOW.index(x["interwal"])
        sasiednie = (*INTERWALY_KLOCKOW[max(i - 1, 0) : i], *INTERWALY_KLOCKOW[i + 1 : i + 2])
        dodaj(f"{droga}.interwal", f"{nazwa} ▸ interwał", "interwaly", ((v, v) for v in sasiednie))

    for co, nazwa, typ in (("sl", "Stop loss", "atr"), ("tp", "Take profit", "r")):
        stare = {k: v for k, v in baza[co].items() if k in (*GRANICE, "poza")}
        typy: list[dict] = [{"typ": "sygnal"}, *({"typ": typ, "razy": r} for r in RAZY)]
        # A signal without TP has nothing to bound.
        typy = [v | stare if zmien(baza, {co: v | stare}) else v for v in typy]
        dodaj(co, nazwa, "wyjscia", jak_wariant(co, typy))
        sam_typ = {k: v for k, v in baza[co].items() if k not in stare}
        poza = {k: v for k, v in stare.items() if k == "poza"}
        granice = [g and g | poza for g in GRANICE_OSI[co]]
        opisane = [(g, opis) for g in granice for _, opis in jak_wariant(co, [sam_typ | g])]
        dodaj(f"{co}.granice", f"{nazwa} ▸ granice", "wyjscia", opisane)
    dodaj("zarzadzanie", "Zarządzanie pozycją", "wyjscia", jak_wariant("zarzadzanie", ZARZADZANIE))
    dodaj("trzymanie", "Jak długo trzymać pozycję", "wyjscia", jak_wariant("trzymanie", TRZYMANIE))
    sygnal = baza["sygnal"]
    dodaj("godziny", "Godziny wejścia", "pora", jak_wariant("godziny", GODZINY), sygnal["klocek"] in O_JEDNEJ_PORZE)  # fmt: skip
    dodaj("dni", "Dni wejścia", "pora", jak_wariant("dni", DNI), sygnal["klocek"] in RAZ_W_TYGODNIU)

    # Blocks that need extra data come last: once the data are there, the numbers of the others stay the same.
    nowe = sorted((k for k in REJESTR.values() if k.id in dostepne), key=lambda k: (k.makro, bool(k.obok)))
    uzyte = {(x["klocek"], x["interwal"]) for *_, x, _ in warunki}
    wyzszy = "H4" if INTERWALY[sygnal["interwal"]] < INTERWALY["H4"] else "D"
    for rola, nazwa, interwal in (("kontekst", "Dodaj kontekst", wyzszy), ("potwierdzenie", "Dodaj potwierdzenie", sygnal["interwal"])):  # fmt: skip
        dodaj(f"{rola}.dodaj", nazwa, "klocki", (
            ({"klocek": k.id, "interwal": interwal, "ustawienia": {}}, f"{k.nazwa} na {interwal}")
            for k in nowe if rola in k.role and (k.id, interwal) not in uzyte
        ))  # fmt: skip
    for rola, droga, nazwa, x, _ in warunki:
        if rola != "sygnal":
            dodaj(f"{droga}.klocek", f"{nazwa} ▸ inny klocek", "klocki", (
                (k.id, k.nazwa) for k in nowe if rola in k.role and (k.id, x["interwal"]) not in uzyte
            ))  # fmt: skip
    return w


def wszystkie(d: dict, *, dostepne: Collection[str]) -> tuple[Os, ...]:
    """Every axis of a strategy, also those that no template changes. Numbers in the user's choice count here."""
    return tuple(o for o, _ in _osie(d, dostepne))


def _w_szablonie(d: dict, szablon: Szablon, znane: Sequence[tuple[Os, bool]]) -> list[tuple[Os, bool]]:
    """Axes of the template. Hours and days that the user gave the strategy stay as they are until the user asks
    for others, also by choosing the template that looks for nothing else."""
    pilnowane = () if szablon.grupy == ("pora",) else ("godziny", "dni")
    baza = wczytaj(d).slownik()
    trzymane = {k for k in pilnowane if baza.get(k)}
    return [(o, reczna or o.klucz in trzymane) for o, reczna in znane if o.grupa in szablon.grupy]


def reczne(d: dict, szablon: Szablon, *, dostepne: Collection[str]) -> tuple[Os, ...]:
    """Axes that fit the template but change the idea, such as the hour of a strategy that is one hour."""
    return tuple(o for o, reczna in _w_szablonie(d, szablon, _osie(d, dostepne)) if reczna)


def osie(
    d: dict, szablon: Szablon, *, dostepne: Collection[str], wybor: Mapping[str, Sequence[int]] | None = None
) -> tuple[Os, ...]:
    """`dostepne`: ids of blocks that have data. `wybor`: numbers of values per axis, used instead of the template."""
    znane = _osie(d, dostepne)
    if wybor is None:
        return tuple(o for o, reczna in _w_szablonie(d, szablon, znane) if not reczna)
    ile = {o.klucz: len(o.wartosci) for o, _ in znane}

    def pasuje(klucz: str, numery: object) -> bool:
        return klucz in ile and isinstance(numery, list | tuple) and all(type(i) is int and 0 <= i < ile[klucz] for i in numery)  # fmt: skip

    if not all(pasuje(*x) for x in wybor.items()):
        raise BladUzytkownika(
            "Strategia ma już inne ustawienia niż przy wyborze osi, wybierz osie jeszcze raz.", "osie"
        )
    return tuple(
        replace(o, wartosci=tuple(o.wartosci[i] for i in sorted(set(wybor[o.klucz]))))
        for o, _ in znane if wybor.get(o.klucz)
    )  # fmt: skip
