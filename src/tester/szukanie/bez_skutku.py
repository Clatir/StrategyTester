"""Settings that do nothing in a given strategy, so that the same trades are never counted twice.

A block often keeps such a setting on purpose: the distance of SL when the strategy has its own SL, or the
hour of the exit when the exit is not an hour. Its number stays in the file and in the fingerprint, so two
definitions can differ and still give the very same orders. Every rule here is checked on made-up prices by
tests/test_bez_skutku.py. When in doubt a rule stays out: a strategy counted twice costs a trial, and one
left out without a reason would never be seen.
"""

from __future__ import annotations

import re

from ..klocki import REJESTR
from ..sejf import skrot_definicji
from ..strategia import GRANICE, klocki

# SL of these is `sl_atr` × ATR(14) of their own candles, counted from the entry: the same as one's own SL.
SL_JAK_WLASNY = frozenset(
    ("bollinger", "cci", "ibs", "keltner", "macd", "przeciecie", "przesada", "rsi2", "serie", "tydzien")
)
# What sets only the distance of SL. A block that drops signals by it still reads it: those with SL too close
# (`min_sl`) or with the target too close for that risk.
TYLKO_SL = {
    **dict.fromkeys((*SL_JAK_WLASNY, "donchian", "luka_weekendowa", "po_ruchu", "pora", "zakres"), ("sl_atr",)),
    "okragle": ("sl_pipsy", "sl_atr"), "breaker": ("sl",), "luka": ("sl",), "dzien_nietypowy": ("sl_czesc", "sl_atr"),
}  # fmt: skip
WYJSCIE_O = ("strefa_wyjscia", "wyjscie_g", "wyjscie_m")
# What sets only TP or the exit of the block. Both give way to TP chosen in the strategy.
TYLKO_TP = {
    "cofniecie": ("tp_r", "kroczacy"), "donchian": ("kanal_wyjscia",), "korekta": ("polowa",),
    "luka_weekendowa": ("cel", "wyjscie"), "okragle": ("cel", "tp_r", "wyjscie"), "ote": ("odch",),
    "po_ruchu": ("koniec", *WYJSCIE_O), "pora": ("koniec", *WYJSCIE_O),
}  # fmt: skip
# A target of this kind also drops signals: those that have it too close.
CEL_KTORY_ODSIEWA = {"breaker": "plynnosc", "cisd": "plynnosc", "luka": "plynnosc", "ote": "plynnosc", "struktura": "plynnosc", "wymiatanie": "zakres"}  # fmt: skip
# Settings read only when another one has one of these values.
TYLKO_PRZY: dict[str, tuple[tuple[tuple[str, ...], str, tuple[str, ...]], ...]] = {
    **{k: ((("min_rr",), "cel", (v,)),) for k, v in CEL_KTORY_ODSIEWA.items()},
    "cisd": ((("min_rr",), "cel", ("plynnosc",)), (("waznosc",), "wejscie", ("poziom",))),
    "dzien_nietypowy": ((("sl_czesc",), "tryb", ("w_trakcie",)), (("sl_atr",), "tryb", ("po_dniu", "po_dniu_za"))),
    "luka_weekendowa": ((("prog_atr",), "prog", ("atr",)), (("kwantyl", "min_weekendow"), "prog", ("kwantyl",))),
    "okragle": ((("tp_r",), "cel", ("r",)), (("bufor", "najdalej"), "tryb", ("za",))),
    "ote": ((("min_rr",), "cel", ("plynnosc",)), (("odch",), "cel", ("ruch",))),
    "po_ruchu": ((WYJSCIE_O, "koniec", ("godzina",)),),
    "pora": ((WYJSCIE_O, "koniec", ("godzina",)),),
    "struktura": ((("min_rr",), "cel", ("plynnosc",)), (("okno",), "rodzaj", ("mss",))),
    "wymiatanie": (
        (("min_rr", "odch"), "cel", ("zakres",)), (("poziom_z",), "zrodlo", ("swing", "swieca")), (("dni",), "zrodlo", ("n_dni",)),
    ),
}  # fmt: skip


def _bezczynne(klocek: str, p: dict, *, wlasny_sl: bool, wlasny_tp: bool) -> set[str]:
    w = {x for co, od, przy in TYLKO_PRZY.get(klocek, ()) if p[od] not in przy for x in co}
    cel_odsiewa = klocek in CEL_KTORY_ODSIEWA and p["cel"] == CEL_KTORY_ODSIEWA[klocek]
    if wlasny_sl and not p.get("min_sl") and not cel_odsiewa:
        w |= {*TYLKO_SL.get(klocek, ())}
    if wlasny_tp:
        w |= {*TYLKO_TP.get(klocek, ())}
        if klocek in CEL_KTORY_ODSIEWA and not cel_odsiewa:
            w.add("cel")
    return w


def bezczynne(d: dict) -> set[str]:
    """Paths of settings that change nothing in this strategy. `d`: a full definition."""
    w = set()
    for rola, nr in klocki(d):
        x, droga = (d[rola], rola) if rola == "sygnal" else (d[rola][nr], f"{rola}.{nr}")
        sygnal = rola == "sygnal"
        nic = _bezczynne(
            x["klocek"], REJESTR[x["klocek"]].ustawienia(x["ustawienia"]),
            wlasny_sl=sygnal and d["sl"]["typ"] != "sygnal", wlasny_tp=sygnal and d["tp"]["typ"] != "sygnal",
        )  # fmt: skip
        w |= {f"{droga}.ustawienia.{p}" for p in nic}
    return w


def skutek(d: dict) -> str:
    """The same for two strategies that give the same orders, also when they are written in other words."""
    d = {**d, "sygnal": {**d["sygnal"]}}
    k = REJESTR[d["sygnal"]["klocek"]]
    p = k.ustawienia(d["sygnal"]["ustawienia"])

    def wlasny(co: str, typ: str, razy: float) -> None:
        d[co] = {"typ": typ, "razy": float(razy)} | {
            x: v for x, v in d[co].items() if x in (*GRANICE, "poza")
        }

    if d["sl"]["typ"] == "sygnal" and k.id in SL_JAK_WLASNY:
        wlasny("sl", "atr", p["sl_atr"])
    if d["tp"]["typ"] == "sygnal" and not k.wyjscia and (m := re.fullmatch(r"([\d.]+) × ryzyko", k.opis_poziomu("tp", p))):  # fmt: skip
        wlasny("tp", "r", float(m[1]))
    for co in ("sl", "tp"):
        if "razy" in d[co]:
            d[co] = d[co] | {"razy": float(d[co]["razy"])}
    nic = bezczynne(d)

    def bez(droga: str, x: dict) -> dict:
        pelne = REJESTR[x["klocek"]].ustawienia(x["ustawienia"])
        return {
            **x,
            "ustawienia": {a: None if f"{droga}.ustawienia.{a}" in nic else v for a, v in pelne.items()},
        }

    d["sygnal"] = bez("sygnal", d["sygnal"])
    for rola in ("kontekst", "potwierdzenie"):
        d[rola] = [bez(f"{rola}.{i}", x) for i, x in enumerate(d[rola])]
    return skrot_definicji(d)
