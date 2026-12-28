"""ICT blocks against a second version, written by someone who saw only docs/moduly/ict.md."""

from dataclasses import replace

import drugie_ict
import numpy as np
import pytest
from pomoc import bladzenie, sciezka, ze_swiec

from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.silnik.stale import CENA, R
from tester.swiece import zloz

INTERWALY = ("M15", "H1", "H4")

# Copied from the document, so that a different default in the block shows up as a difference.
WSPOLNE = {"min_sl": 10, "cel": "ryzyko", "min_rr": 2}
PRZELAMANIE = {"okno": 24, "korpus": 1, "swing": 5}
DOMYSLNE = {
    "otwarcie": {
        "od": "polnoc", "min_odejscie": 0.15, "maks_odejscie": 0.5, "godzin": 5, "sesja": "nie", "min_sl": 10,
    },
    "cisd": {
        "poziom": "pierwsza", "min_serii": 1, "okno": 24, "korpus": 0, "wejscie": "zamkniecie", "waznosc": 24,
    } | WSPOLNE,
    "breaker": {
        "luka": "tak", "swieca": "przeciwna", "wejscie": "krawedz", "sl": "dolek", "waznosc": 48,
    } | PRZELAMANIE | WSPOLNE,
    "ote": {"poziom": 70.5, "waznosc": 24, "odch": 0} | PRZELAMANIE | WSPOLNE | {"cel": "ruch"},
    "wymiatanie": {
        "zrodlo": "dzien", "poziom_z": "H4", "dni": 20, "powrot": "zamkniecie", "swiec": 4, "min_gl": 2,
        "maks_gl": 0.5, "wczoraj": "dowolny", "aktywne": 24, "odch": 0,
    } | WSPOLNE | {"min_rr": 1},
    "luka": {
        "rodzaj": "zwykla", "korpus": 1, "wysokosc": 0.25, "wejscie": "krawedz", "sl": "swiece", "waznosc": 24,
        "powstanie": "zawsze",
    } | WSPOLNE,
}  # fmt: skip

ODWROCONA = {"rodzaj": "odwrocona"}
PRZEBICIE = {**ODWROCONA, "wejscie": "przebicie"}
PLYNNOSC = {"cel": "plynnosc"}
ZAKRES = {"cel": "zakres", "maks_gl": 2}

# `min_sl` is 0 where it is not given: more events to compare.
WARIANTY = [
    ("otwarcie", {}),
    ("otwarcie", {"min_sl": 60}),
    ("otwarcie", {"od": "0830"}),
    ("otwarcie", {"sesja": "tak", "maks_odejscie": 2}),
    ("otwarcie", {"od": "0830", "sesja": "tak", "maks_odejscie": 2}),
    ("otwarcie", {"min_odejscie": 0.02, "maks_odejscie": 3, "godzin": 12}),
    ("otwarcie", {"od": "0830", "min_odejscie": 0.3, "maks_odejscie": 1, "godzin": 12}),
    ("otwarcie", {"min_odejscie": 0.05, "maks_odejscie": 0.2, "godzin": 2}),
    ("cisd", {}),
    ("cisd", {"min_sl": 40}),
    ("cisd", {"poziom": "ostatnia"}),
    ("cisd", {"min_serii": 3}),
    ("cisd", {"poziom": "ostatnia", "min_serii": 2, "okno": 6}),
    ("cisd", {"okno": 60, "korpus": 1}),
    ("cisd", PLYNNOSC),
    ("cisd", {"wejscie": "poziom"}),
    ("cisd", {"wejscie": "poziom", "poziom": "ostatnia", "waznosc": 3, "min_sl": 30}),
    ("cisd", {"wejscie": "poziom", "min_rr": 1, **PLYNNOSC}),
    ("breaker", {"luka": "nie"}),
    ("breaker", {"luka": "nie", "min_sl": 40}),
    ("breaker", {"luka": "nie", "swieca": "z_ruchem"}),
    ("breaker", {"luka": "nie", "sl": "blok", "waznosc": 5}),
    ("breaker", {"luka": "nie", "wejscie": "srodek", "korpus": 0, "swing": 3}),
    ("breaker", {"luka": "nie", "korpus": 0, "min_rr": 1, **PLYNNOSC}),
    ("breaker", {"korpus": 0, "okno": 60}),
    ("breaker", {"korpus": 0, "swing": 3, "wejscie": "srodek", "sl": "blok"}),
    ("breaker", {"korpus": 0, "swing": 3, "swieca": "z_ruchem"}),
    ("breaker", {"korpus": 0.5, "swing": 3, "min_rr": 1, **PLYNNOSC}),
    ("ote", {}),
    ("ote", {"min_sl": 30}),
    ("ote", {"poziom": 50, "okno": 60, "korpus": 0}),
    ("ote", {"poziom": 90, "swing": 3, "waznosc": 100}),
    ("ote", {"odch": 0.27, "waznosc": 5}),
    ("ote", {"cel": "ryzyko", "poziom": 79}),
    ("ote", {"korpus": 0, **PLYNNOSC}),
    ("wymiatanie", {"zrodlo": "londyn"}),
    ("wymiatanie", {"zrodlo": "londyn", "min_sl": 40, "maks_gl": 1, "swiec": 12}),
    ("wymiatanie", {"zrodlo": "londyn", "powrot": "cena", "maks_gl": 2}),
    ("wymiatanie", {"zrodlo": "londyn", **ZAKRES}),
    ("wymiatanie", {"zrodlo": "tydzien", "maks_gl": 2, "aktywne": 72}),
    ("wymiatanie", {"zrodlo": "tydzien", "powrot": "cena"}),
    ("wymiatanie", {"zrodlo": "tydzien", "min_gl": 0, "swiec": 12, "min_rr": 0.5, **ZAKRES}),
    ("wymiatanie", {"zrodlo": "dzien", **ZAKRES}),
    ("wymiatanie", {"zrodlo": "dzien", "powrot": "cena", "odch": -0.5, "min_rr": 0.5, **ZAKRES}),
    ("wymiatanie", {"zrodlo": "asia", **ZAKRES}),
    ("wymiatanie", {"zrodlo": "asia", "odch": 1, "min_rr": 4, **ZAKRES}),
    ("wymiatanie", {"zrodlo": "swieca", **ZAKRES}),
    ("wymiatanie", {"zrodlo": "swieca", "powrot": "cena", "odch": 2.5, "min_sl": 40, **ZAKRES}),
    ("wymiatanie", {"zrodlo": "swieca", "poziom_z": "H1", "swiec": 1, "odch": -0.5, **ZAKRES}),
    ("wymiatanie", {"zrodlo": "n_dni", "dni": 5, "min_rr": 0.5, **ZAKRES}),
    ("luka", {"powstanie": "sb"}),
    ("luka", {"powstanie": "sb", "korpus": 0, "wysokosc": 0, "wejscie": "srodek", "sl": "strefa"}),
    ("luka", {"powstanie": "sb_pierwsza", "korpus": 0, "wysokosc": 0}),
    ("luka", {"powstanie": "sb_pierwsza", "korpus": 0, "wejscie": "zamkniecie", "min_sl": 40}),
    ("luka", PRZEBICIE),
    ("luka", {"korpus": 0, "sl": "strefa", "waznosc": 100, "min_sl": 40, **PRZEBICIE}),
    ("luka", {"korpus": 0.5, "wysokosc": 0, "min_rr": 1, **PRZEBICIE, **PLYNNOSC}),
    ("luka", PLYNNOSC),
    ("luka", {"wejscie": "zamkniecie", "min_rr": 0.5, **PLYNNOSC}),
    ("luka", {"wejscie": "srodek", "sl": "strefa", "korpus": 0, "min_rr": 5, **ODWROCONA, **PLYNNOSC}),
]

# What the blocks could do before. A difference here means that the second version got the shared rules wrong.
DOTAD = [
    ("wymiatanie", {}),
    ("wymiatanie", {"min_sl": 40, "swiec": 1, "aktywne": 5}),
    ("wymiatanie", {"wczoraj": "80_20", "maks_gl": 2, "swiec": 50}),
    ("wymiatanie", {"zrodlo": "asia", "maks_gl": 0.3}),
    ("wymiatanie", {"zrodlo": "swieca", "maks_gl": 0.2, "min_gl": 0}),
    ("wymiatanie", {"zrodlo": "swieca", "poziom_z": "H1", "powrot": "cena"}),
    ("wymiatanie", {"zrodlo": "n_dni", "dni": 5, "maks_gl": 2, "swiec": 50}),
    ("luka", {}),
    ("luka", {"wejscie": "srodek", "sl": "strefa", "min_sl": 30}),
    ("luka", {"wejscie": "zamkniecie", "korpus": 0, "wysokosc": 0, "waznosc": 5}),
    ("luka", ODWROCONA),
]


def z_dziurami(d, ziarno):
    """Breaks from a few minutes to a few days, some of them close to the limits used by the rules."""
    g = np.random.default_rng(ziarno)
    zostaje = np.ones(len(d), bool)
    for ile, dlugosc in ((40, (2, 45)), (10, (60, 400)), (2, (1000, 5000))):
        for _ in range(ile):
            od = g.integers(3000, len(d) - 3000)
            zostaje[od : od + g.integers(*dlugosc)] = False
    return replace(d, **{x: getattr(d, x)[zostaje] for x in ("t", "o", "h", "l", "c", "zakaz")})


def jako_listy(d, s):
    m1 = list(zip(*(x.tolist() for x in (d.t, d.o, d.h, d.l, d.c)), strict=True))
    pola = ("t", "znane", "o", "h", "l", "c")
    swiece = [
        dict(zip(pola, x, strict=True)) for x in zip(*(getattr(s, q).tolist() for q in pola), strict=True)
    ]
    return m1, swiece


class Dane:
    def __init__(self, ziarno, para, krok, miejsca, dziury):
        # Two time changes are inside: in New York on 10 March, in London on 31 March.
        d = bladzenie(z_ny("2024-02-01 03:00"), 62, ziarno, para, krok)
        # Real prices have five digits, and both versions must agree on what is equal.
        d = replace(d, **{x: np.round(getattr(d, x), miejsca) for x in "ohlc"})
        self.d = z_dziurami(d, ziarno) if dziury else d
        self.swiece = {iv: zloz(self.d, iv) for iv in INTERWALY}
        self.m1 = jako_listy(self.d, self.swiece["H4"])[0]
        self.listy = {iv: jako_listy(self.d, s)[1] for iv, s in self.swiece.items()}
        self.policzone = {}

    def drugie(self, klocek, iv, podane):
        klucz = klocek, iv, tuple(sorted(podane.items()))
        if klucz not in self.policzone:
            p = {**DOMYSLNE[klocek], "min_sl": 0, **podane, "pip": self.d.pip}
            self.policzone[klucz] = getattr(drugie_ict, klocek)(self.m1, self.listy[iv], p)
        return self.policzone[klucz]


@pytest.fixture(scope="module")
def dane():
    return [
        Dane(1, "EURUSD", 0.0002, 5, dziury=False),
        Dane(2, "EURGBP", 0.0003, 5, dziury=True),
        Dane(3, "USDCHF", 0.0003, 4, dziury=True),
    ]


def interwaly(klocek, p):
    """Without candles that begin before the level is known: the old block has its own rule for them."""
    nierowno = klocek == "wymiatanie" and (p.get("zrodlo") == "asia" or p.get("poziom_z") == "H1")
    return INTERWALY[:2] if nierowno else INTERWALY


def pomin_brakujace(klocek, podane):
    if klocek not in REJESTR:
        pytest.skip(f"nie ma jeszcze klocka {klocek}")
    parametry = {x.klucz: x for x in REJESTR[klocek].parametry}
    for k, v in podane.items():
        if k not in parametry or (parametry[k].opcje and v not in {o[0] for o in parametry[k].opcje}):
            pytest.skip(f"klocek {klocek} nie ma jeszcze ustawienia {k}: {v}")


def klucz(x):
    ceny = (None if x[k] is None else round(x[k], 9) for k in ("limit", "sl", "tp", "od", "do"))
    return x["znane"], x["kier"], *ceny, x["niewazne"]


def z_programu(z):
    w = []
    for i in range(len(z)):
        assert z.sl_typ[i] == CENA
        assert z.tp_typ[i] == CENA or (z.tp_typ[i], z.tp1[i]) == (R, 2)
        w.append(
            {
                "znane": int(z.znane[i]),
                "kier": int(z.kier[i]),
                "limit": None if np.isnan(z.limit[i]) else float(z.limit[i]),
                "sl": float(z.sl[i]),
                "tp": float(z.tp1[i]) if z.tp_typ[i] == CENA else None,
                "od": float(z.strefa_od[i]),
                "do": float(z.strefa_do[i]),
                "niewazne": int(z.niewazne[i]),
            }
        )
    return w


def nazwa(x):
    return "-".join(map(str, x.values())) or "domyslne" if isinstance(x, dict) else x


@pytest.mark.parametrize(("klocek", "podane"), WARIANTY + DOTAD, ids=nazwa)
def test_jak_w_drugiej_wersji(dane, klocek, podane):
    pomin_brakujace(klocek, podane)
    k = REJESTR[klocek]
    p = k.ustawienia({"min_sl": 0, **podane})
    for x in dane:
        for iv in interwaly(klocek, podane):
            program = [klucz(z) for z in z_programu(k.zdarzenia(x.swiece[iv], x.d, p))]
            drugie = [klucz(z) for z in x.drugie(klocek, iv, podane)]
            assert sorted(program, key=str) == sorted(drugie, key=str), (x.d.para, iv)


@pytest.mark.parametrize(("klocek", "podane"), WARIANTY + DOTAD, ids=nazwa)
def test_jest_co_porownac(dane, klocek, podane):
    ile = sum(len(x.drugie(klocek, iv, podane)) for x in dane for iv in interwaly(klocek, podane))
    assert ile >= 10


@pytest.mark.parametrize("klocek", DOMYSLNE)
def test_kazda_opcja_jest_w_wariantach(klocek):
    if klocek not in REJESTR:
        pytest.skip(f"nie ma jeszcze klocka {klocek}")
    sprawdzone = {(k, v) for n, p in WARIANTY + DOTAD if n == klocek for k, v in p.items()}
    sprawdzone |= set(DOMYSLNE[klocek].items())
    # The second version leaves these two to the tests of round 1.
    sprawdzone |= {("zrodlo", "swing"), ("powrot", "nastepny_dzien")}
    for x in REJESTR[klocek].parametry:
        assert x.domyslna == DOMYSLNE[klocek][x.klucz], x.klucz
        for opcja, _ in x.opcje:
            assert (x.klucz, opcja) in sprawdzone


# --- examples from the document, prices in pips above 1.1000 ---

SPOKOJ = [(45, 55, 35, 45)] * 14  # ATR(14) = 20, no colour and no swing
WTOREK = z_ny("2024-01-16 19:00")


def cena(pipsy):
    return 1.1 + pipsy * 1e-4


def ma(klocek, podane):
    try:
        pomin_brakujace(klocek, podane)
    except pytest.skip.Exception:
        return False
    return True


def policz(klocek, d, iv, **podane):
    """Events of the second version in pips. The block has to give the same, once it is there."""
    s = zloz(d, iv)
    m1, swiece = jako_listy(d, s)
    podane = {"min_sl": 0, **podane}
    z = getattr(drugie_ict, klocek)(m1, swiece, {**DOMYSLNE[klocek], **podane, "pip": d.pip})
    if ma(klocek, podane):
        program = z_programu(REJESTR[klocek].zdarzenia(s, d, REJESTR[klocek].ustawienia(podane)))
        assert sorted(map(klucz, program), key=str) == sorted(map(klucz, z), key=str)
    pipsy = ("limit", "sl", "tp", "od", "do")
    return [{**x, **{k: None if x[k] is None else round((x[k] - 1.1) * 1e4, 6) for k in pipsy}} for x in z]


def m15(swiece, przed=SPOKOJ):
    return ze_swiec(WTOREK, [tuple(map(cena, x)) for x in [*przed, *swiece]], 15)


def po(ile):
    """Close of a candle of the example, counted from 1."""
    return WTOREK + (len(SPOKOJ) + ile) * 15 * 60


def long(z):
    return [x for x in z if x["kier"] > 0]


def atr(*zakresy):
    a = 20.0
    for x in zakresy:
        a = (a * 13 + x) / 14
    return a


def bez_minut(d, od, do):
    return replace(
        d, **{x: getattr(d, x)[(d.t < od) | (d.t >= do)] for x in ("t", "o", "h", "l", "c", "zakaz")}
    )


CISD = [
    (45, 51, 44, 50),
    (50, 52, 40, 42),
    (42, 44, 30, 32),
    (32, 33, 20, 24),
    (24, 38, 22, 36),
    (36, 55, 35, 53),
]


def test_cisd_przyklad():
    (x,) = long(policz("cisd", m15(CISD), "M15"))
    sl = 20 - 0.1 * atr(7, 12, 14, 13, 16, 20)
    assert (x["znane"], x["limit"], x["tp"], x["od"], x["do"]) == (po(6), None, None, 20, 50)
    assert x["sl"] == pytest.approx(sl)

    (x,) = long(policz("cisd", m15(CISD), "M15", poziom="ostatnia"))
    assert (x["znane"], x["od"], x["do"]) == (po(5), 20, 32)
    assert not long(policz("cisd", m15(CISD), "M15", min_serii=4))
    assert long(policz("cisd", m15(CISD), "M15", min_serii=3))
    assert not long(policz("cisd", m15([*CISD[:5], (36, 55, 35, 49)]), "M15"))

    powrot = m15([*CISD, (53, 54, 48, 52)])
    (x,) = long(policz("cisd", powrot, "M15", wejscie="poziom"))
    assert (x["znane"], x["limit"]) == (po(6) + 120, 50)
    assert x["sl"] == pytest.approx(sl)


def test_cisd_seria_konczy_sie_tuz_przed_dolkiem():
    """The low may be made by an up candle, but then the falling one stands right before it."""
    spadek, dolek = (
        [(45, 51, 44, 50), (50, 52, 30, 32)],
        [(32, 40, 20, 36), (36, 38, 30, 35), (35, 55, 34, 53)],
    )
    (x,) = long(policz("cisd", m15(spadek + dolek), "M15"))
    assert (x["znane"], x["od"], x["do"]) == (po(5), 20, 50)
    przerwa = bez_minut(m15([*spadek, (32, 32, 32, 32), *dolek]), po(2), po(3))
    assert not long(policz("cisd", przerwa, "M15"))


def test_cisd_w_szerokim_spreadzie():
    """A candle of 16:45–18:00 gives no signal and still counts as the first close above the level."""

    def licz(*dalej):
        przed = [(50, 60, 40, 50)] * 14
        spadek = [(50, 52, 40, 42), (42, 44, 30, 32), (32, 33, 20, 24)]
        # The falling candles end at 16:45.
        d = ze_swiec(z_ny("2024-01-16 12:30"), [tuple(map(cena, x)) for x in [*przed, *spadek, *dalej]], 15)
        return long(policz("cisd", d, "M15"))

    assert not licz((24, 55, 22, 53), *[(53, 53, 53, 53)] * 4, (53, 60, 52, 58))
    (x,) = licz(*[(24, 24, 24, 24)] * 5, (24, 55, 22, 53))
    assert x["znane"] == z_ny("2024-01-16 18:15")


UNICORN = [
    (60, 62, 55, 57), (57, 58, 45, 47), (47, 48, 30, 33), (33, 44, 32, 43), (43, 55, 40, 54), (54, 70, 52, 68),
    (68, 69, 50, 52), (52, 53, 33, 35), (35, 36, 20, 24), (24, 45, 23, 44), (44, 74, 43, 73), (73, 85, 71, 83),
    (83, 84, 69, 75),
]  # fmt: skip
PRZED_UNICORN = [(60, 70, 50, 60)] * 14


def unicorn(zmiany=None, dalej=()):
    swiece = [(zmiany or {}).get(i, x) for i, x in enumerate(UNICORN, 1)]
    return m15([*swiece, *dalej], PRZED_UNICORN)


def test_breaker_przyklad():
    (x,) = long(policz("breaker", unicorn(), "M15"))
    assert (x["znane"], x["limit"], x["od"], x["do"]) == (po(12) + 120, 70, 52, 70)
    zakresy = (7, 13, 18, 12, 15, 18, 19, 20, 16, 22, 31, 14)
    assert x["sl"] == pytest.approx(20 - 0.1 * atr(*zakresy))
    # Candle 13 comes down only to 69 and the middle of the zone is at 61.
    assert not long(policz("breaker", unicorn(), "M15", wejscie="srodek"))


def test_breaker_z_ruchem():
    # The first gap that has a part in common with [30, 48] is the one from candles 9–11, [36, 43].
    spada = [(75, 76, 34, 40)]
    (x,) = long(policz("breaker", unicorn(dalej=spada), "M15", swieca="z_ruchem"))
    assert (x["limit"], x["od"], x["do"]) == (43, 36, 43)


@pytest.mark.parametrize(
    "zmiany",
    [{9: (35, 36, 31, 32), 10: (32, 45, 32, 44)}, {12: (73, 85, 69, 83)}],
    ids=["L2 nad L1", "strefa dotknięta przed czasem"],
)
def test_breaker_nic(zmiany):
    assert not long(policz("breaker", unicorn(zmiany), "M15"))


def z_minuta(d, t, *ceny):
    i = int(np.searchsorted(d.t, t))
    zmiany = {x: getattr(d, x).copy() for x in "ohlc"}
    for x, c in zip("ohlc", ceny, strict=True):
        zmiany[x][i] = cena(c)
    return replace(d, **zmiany)


def test_ote_bez_spokojnej_minuty_po_dolku():
    przed = [(50, 60, 40, 50)] * 14
    szczyt = [(50, 58, 46, 55), (55, 62, 50, 60), (60, 80, 55, 65), (65, 70, 55, 58), (58, 60, 48, 50)]
    dalej = [(50, 52, 44, 45), (45, 85, 45, 85), *[(85, 85, 85, 85)] * 9]
    od = z_ny("2024-01-16 11:30")
    d = ze_swiec(od, [tuple(map(cena, x)) for x in przed + szczyt + dalej], 15)
    # The last calm minute before the wide spread makes the low and closes above the high.
    d = z_minuta(d, z_ny("2024-01-16 16:44"), 85, 85, 20, 85)
    d = z_minuta(d, z_ny("2024-01-16 18:00"), 85, 90, 30, 88)
    d = z_minuta(d, z_ny("2024-01-16 18:01"), 88, 88, 40, 60)
    (x,) = long(policz("ote", d, "M15"))
    assert (x["znane"], x["limit"], x["tp"]) == (z_ny("2024-01-16 18:02"), 40.65, 90)


def test_ote_przyklad():
    do_mss = {13: (83, 84, 35, 40)}
    (x,) = long(policz("ote", unicorn(do_mss), "M15"))
    assert (x["znane"], x["limit"], x["tp"]) == (po(12) + 120, 39.175, 85)
    assert (x["od"], x["do"]) == (85 - 0.79 * 65, 85 - 0.62 * 65)
    (x,) = long(policz("ote", unicorn(do_mss), "M15", odch=0.27))
    assert x["tp"] == 102.55

    # The high of the minute that comes down to the level is not known when the order waits.
    naraz = z_minuta(unicorn(), po(12) + 300, 75, 90, 39, 75)
    (x,) = long(policz("ote", naraz, "M15"))
    assert (x["znane"], x["limit"], x["tp"]) == (po(12) + 360, 39.175, 85)

    # Without the higher candle 12 the level comes from the high of the break.
    (x,) = long(policz("ote", unicorn({12: (73, 74, 35, 40)}), "M15"))
    assert (x["limit"], x["tp"]) == (35.93, 74)


def dzien_otwarcia(start, punkty):
    """Sixteen days with a range of 60 pips and the day of the example; hours are counted from 17:00."""
    sciezka_cen = []
    for dzien in range(16):
        sciezka_cen += [(24 * dzien + g, c) for g, c in ((0, 100), (2, 130), (4, 70), (6, 100))]
    sciezka_cen += [(24 * 16 + g, c) for g, c in ((0, 100), (7, 100), *punkty, (24, punkty[-1][1]))]
    return sciezka(z_ny(start), [(g, cena(c)) for g, c in sciezka_cen])


# Time in New York changes on 10 March and 3 November.
@pytest.mark.parametrize(
    ("start", "dzien"),
    [
        ("2024-01-07 17:00", "2024-01-30"),
        ("2024-02-25 17:00", "2024-03-19"),
        ("2024-10-20 17:00", "2024-11-12"),
    ],
)
def test_otwarcie_przyklad(start, dzien):
    def licz(*punkty, **p):
        z = policz("otwarcie", dzien_otwarcia(start, punkty), "M5", **p)
        return [x for x in z if x["znane"] > z_ny(f"{dzien} 00:00")]

    dolek, powrot = 9 + 10 / 60, 9 + 35 / 60
    (x,) = licz((dolek, 88), (powrot, 101))
    assert (x["kier"], x["znane"], x["od"], x["do"]) == (1, z_ny(f"{dzien} 02:35"), 88, 100)
    assert 80 < x["sl"] < 88 and x["niewazne"] == z_ny(f"{dzien} 17:00")

    (x,) = licz((8, 110), (8.3, 100), (dolek, 88), (powrot, 101))
    assert (x["kier"], x["od"], x["do"]) == (-1, 100, 110)
    assert not licz((dolek, 69), (powrot, 101))
    assert licz((dolek, 88), (12 - 5 / 60, 99.9), (12, 101))
    assert not licz((dolek, 88), (12, 99.9), (12 + 5 / 60, 101))

    # The last candle that may come back closes at 16:45.
    pozno = {"od": "0830", "godzin": 12}
    (x,) = licz((15.5, 100), (17, 88), (23.6, 99), (23.75, 101), **pozno)
    assert (x["znane"], x["niewazne"]) == (z_ny(f"{dzien} 16:45"), z_ny(f"{dzien} 17:00"))
    assert not licz((15.5, 100), (17, 88), (23.75, 99), (23.8, 101), **pozno)


NIEDZIELA = z_ny("2024-01-07 17:00")
CO_H4 = (40, 55, 25, 40)


def h4(zmiany):
    """Three weeks and two days of six candles from 17:00; `zmiany`: (calendar day, candle) → other prices."""
    # Weekend candles only keep the calendar, `oczysc` drops them.
    swiece = [zmiany.get((d, i), CO_H4) for d in range(23) for i in range(6)]
    return ze_swiec(NIEDZIELA, [tuple(map(cena, x)) for x in swiece], 240)


@pytest.mark.parametrize(
    ("p", "szczyt", "tp"),
    [
        ({}, 45, 60),
        ({"odch": -0.5}, 45, 40),
        ({"odch": 1}, 45, 100),
        ({}, 61, None),
        ({"min_rr": 3}, 45, None),
    ],
)
def test_wymiatanie_do_drugiej_strony_zakresu(p, szczyt, tp):
    d = h4({(22, 1): (40, 60, 20, 40), (22, 2): (40, szczyt, 14, 25)})
    z = policz("wymiatanie", d, "H4", zrodlo="swieca", poziom_z="H4", cel="zakres", **p)
    z = [x for x in z if x["znane"] == z_ny("2024-01-30 05:00")]
    assert [(x["kier"], x["od"], x["do"], x["tp"]) for x in z] == ([] if tp is None else [(1, 14, 20, tp)])


def test_wymiatanie_tygodnia():
    # The week from 21 January has the range [20, 60], and on Tuesday the 30th its low is swept.
    d = h4({(15, 2): (40, 60, 20, 40), (22, 2): (40, 45, 14, 25)})
    calosc = policz("wymiatanie", d, "H4", zrodlo="tydzien", cel="zakres")
    (x,) = [x for x in calosc if x["znane"] > z_ny("2024-01-28 17:00")]
    assert (x["kier"], x["znane"], x["od"], x["do"], x["tp"]) == (1, z_ny("2024-01-30 05:00"), 14, 20, 60)

    bez_piatku = bez_minut(d, z_ny("2024-01-25 17:00"), z_ny("2024-01-26 17:00"))
    (y,) = [
        x
        for x in policz("wymiatanie", bez_piatku, "H4", zrodlo="tydzien", cel="zakres")
        if x["znane"] > z_ny("2024-01-28 17:00")
    ]
    assert (y["znane"], y["od"], y["do"], y["tp"]) == (x["znane"], 14, 20, 60)

    dwie_doby = bez_minut(d, z_ny("2024-01-23 17:00"), z_ny("2024-01-26 17:00"))
    z = policz("wymiatanie", dwie_doby, "H4", zrodlo="tydzien", cel="zakres")
    assert not [x for x in z if x["znane"] > z_ny("2024-01-28 17:00")]


LUKA_W_GORE = [(50, 52, 45, 50), (50, 80, 50, 80), (80, 90, 60, 85), (85, 86, 58, 70)]


def m5(pierwsza, swiece):
    """Quiet candles from 08:00 and then `swiece` from `pierwsza`."""
    od, start = z_ny("2024-01-17 08:00"), z_ny(f"2024-01-17 {pierwsza}")
    spokoj = [(50, 60, 40, 50)] * ((start - od) // 300)
    return ze_swiec(od, [tuple(map(cena, x)) for x in spokoj + swiece], 5)


@pytest.mark.parametrize(
    ("pierwsza", "jest"), [("09:55", True), ("10:45", True), ("10:50", False), ("09:50", False)]
)
def test_luka_w_godzinie_silver_bullet(pierwsza, jest):
    z = policz("luka", m5(pierwsza, LUKA_W_GORE), "M5", powstanie="sb")
    assert [(x["kier"], x["limit"]) for x in z] == ([(1, 60)] if jest else [])


def test_tylko_pierwsza_luka_w_godzinie():
    druga = [(70, 72, 65, 70), (70, 110, 70, 110), (110, 115, 85, 100), (100, 101, 80, 90)]
    w_dol = [(90, 92, 88, 90), (90, 90, 50, 50), (50, 75, 45, 60), (60, 90, 60, 70)]
    d = m5("09:55", LUKA_W_GORE + druga + w_dol)
    kazda = policz("luka", d, "M5", powstanie="sb")
    assert [(x["kier"], x["limit"]) for x in kazda] == [(1, 60), (1, 85), (-1, 75)]
    pierwsza = policz("luka", d, "M5", powstanie="sb_pierwsza")
    assert [(x["kier"], x["limit"]) for x in pierwsza] == [(1, 60), (-1, 75)]


@pytest.mark.parametrize(("korpus", "jest"), [(0.9, False), (1.0, True)])
def test_przebicie_luki(korpus, jest):
    luka = [(50, 55, 48, 50), (50, 50, 20, 20), (20, 40, 15, 30)]
    c = 30 + korpus * atr(7, 30, 25)
    d = m15([*luka, (30, c, 29, c), (c, c, 44, 46)], [(50, 60, 40, 50)] * 14)
    z = long(policz("luka", d, "M15", **PRZEBICIE))
    assert [(x["znane"], x["limit"], x["od"], x["do"]) for x in z] == (
        [(po(4), None, 40, 48)] if jest else []
    )


def test_przebicie_bez_korpusu():
    """With `korpus` 0 the price may jump over the gap between two candles."""
    luka = [(50, 55, 48, 50), (50, 50, 20, 20), (20, 40, 15, 30), (49, 52, 47, 49)]
    d = m15(luka, [(50, 60, 40, 50)] * 14)
    (x,) = long(policz("luka", d, "M15", korpus=0, **PRZEBICIE))
    assert (x["znane"], x["od"], x["do"]) == (po(4), 40, 48)
    assert not long(policz("luka", d, "M15", korpus=0.1, wysokosc=0, **PRZEBICIE))


def test_przebicie_w_szerokim_spreadzie_zuzywa_luke():
    luka = [(50, 55, 48, 50), (50, 50, 20, 20), (20, 40, 15, 30)]
    przebicie = (30, 60, 29, 58)

    def licz(*dalej):
        # The gap is ready at 16:45.
        swiece = [*[(50, 60, 40, 50)] * 14, *luka, *dalej]
        d = ze_swiec(z_ny("2024-01-16 12:30"), [tuple(map(cena, x)) for x in swiece], 15)
        return long(policz("luka", d, "M15", **PRZEBICIE))

    assert not licz(przebicie, *[(58, 58, 58, 58)] * 4, (58, 58, 30, 30), przebicie)
    (x,) = licz(*[(30, 30, 30, 30)] * 5, przebicie)
    assert x["znane"] == z_ny("2024-01-16 18:15")
