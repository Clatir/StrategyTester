"""Blocks that compare pairs. Prices are made up on purpose; expected values are worked out by hand."""

from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie, zdarzenia

from tester import czas
from tester.klocki import REJESTR
from tester.klocki.pary import KOSZYK, PARTNER
from tester.obok import z_obok
from tester.strategia import Rynek, wczytaj, zbuduj
from tester.swiece import DaneM1, Swiece, zloz

OD = czas.z_ny("2024-01-08 17:00")


def swiece(para: str, c, h=None, l=None) -> Swiece:
    c = np.array(c, float)
    h, l = (c if x is None else np.array(x, float) for x in (h, l))
    t = OD + 3600 * np.arange(len(c))
    z = np.zeros(len(c), np.int64)
    return Swiece(para, "H1", t, t + 3600, c, h, l, c, z + 60, t, t)


def sila(para: str, ceny: dict[str, list[float]], **p) -> list[tuple[int, int, int]]:
    k = REJESTR["sila_walut"]
    p = k.ustawienia({"krotki": 1, "sredni": 1, "dlugi": 1, "zgodnosc": "sredni", **p})
    s = swiece(para, ceny[para])
    z = k.zdarzenia(s, None, p, {x: swiece(x, c) for x, c in ceny.items() if x != para})
    return [
        ((a - OD) // 3600, k, (n - OD) // 3600 if n < 2**60 else -1)
        for a, k, n in zip(z.znane, z.kier, z.niewazne, strict=True)
    ]


STALE = {"EURUSD": [1.1, 1.1], "AUDUSD": [0.7, 0.7], "USDCHF": [0.9, 0.9], "EURGBP": [0.85, 0.85]}


def test_dolar_slaby_do_wszystkich_i_euro_mocne_daje_long():
    # Euro +2%, Aussie and franc +1%, pound +1%: euro is above the rest, the dollar below.
    c = {
        "EURUSD": [1.1, 1.1 * 1.02],
        "AUDUSD": [0.7, 0.7 * 1.01],
        "USDCHF": [0.9, 0.9 / 1.01],
        "EURGBP": [0.85, 0.85 * 1.02 / 1.01],
    }
    assert sila("EURUSD", c) == [(2, 1, -1)]
    # The same prices from the other side: the franc rises against the dollar, so USDCHF is a short.
    assert sila("USDCHF", {**c, "USDCHF": [0.9, 0.9 / 1.03]}) == [(2, -1, -1)]


def test_ruch_jednej_waluty_nie_wystarczy():
    # The dollar falls against everyone by 1% and the euro does nothing special: no direction.
    c = {
        "EURUSD": [1.1, 1.1 * 1.01],
        "AUDUSD": [0.7, 0.7 * 1.02],
        "USDCHF": [0.9, 0.9 / 1.02],
        "EURGBP": [0.85, 0.85 * 1.01 / 1.02],
    }
    assert sila("EURUSD", c) == []


def test_para_spoza_koszyka_bierze_swoja_walute_z_wlasnej_ceny():
    # The yen falls by 1% against the dollar while the others rise by 1%: dollar below, yen lower still.
    c = {
        "EURUSD": [1.1, 1.1 * 1.01],
        "AUDUSD": [0.7, 0.7 * 1.01],
        "USDCHF": [0.9, 0.9 / 1.01],
        "EURGBP": [0.85, 0.85],
        "USDJPY": [100, 101],
    }
    assert sila("USDJPY", c) == []  # both are weaker than the rest
    c = {**STALE, "USDJPY": [100, 101]}
    assert sila(
        "USDJPY",
        {**c, "EURUSD": [1.1, 1.1 / 1.005], "AUDUSD": [0.7, 0.7 / 1.005], "USDCHF": [0.9, 0.9 * 1.005]},
    ) == [(2, 1, -1)]


def test_bez_cen_sasiada_nie_ma_kierunku():
    k = REJESTR["sila_walut"]
    p = k.ustawienia({"krotki": 1, "sredni": 1, "dlugi": 1, "zgodnosc": "sredni"})
    obok = {x: swiece(x, c) for x, c in STALE.items() if x != "EURUSD"}
    pusty = obok["AUDUSD"].pierwsze(0)
    assert len(k.zdarzenia(swiece("EURUSD", [1.1, 1.2]), None, p, {**obok, "AUDUSD": pusty})) == 0


def minuty(para: str, od: int, ceny: tuple, kiedy: int) -> DaneM1:
    """Two candles of M1 in every hour. The one at minute `kiedy` makes the high and the low, the other is flat."""
    c, h, l = (np.repeat(np.array(x, float), 2) for x in ceny)
    t = np.repeat(od + 3600 * np.arange(len(c) // 2), 2)
    t[1::2] += 50 * 60
    plaska = np.arange(len(c)) % 2 == (kiedy == 0)
    h, l = np.where(plaska, c, h), np.where(plaska, c, l)
    return DaneM1(para, t, c, h, l, c, od + 1800 * len(c), False, np.zeros(len(c), bool))


def smt(para: str, wlasne: tuple, partner: tuple, od="2024-01-08 19:00", kiedy=(0, 0), **p):
    k, od = REJESTR["smt"], czas.z_ny(od)
    m1 = minuty(para, od, wlasne, kiedy[0])
    m1 = replace(m1, obok=(minuty(PARTNER[para][0], od, partner, kiedy[1]),))
    s = zloz(m1, "H1")
    return s, zdarzenia(k, s, m1, k.ustawienia({"swing": 3, **p}))


#            0     1     2     3     4     5     6
SZCZYT = [1.10, 1.12, 1.10, 1.09, 1.10, 1.13, 1.10]  # second high is higher
RAZEM = [0.70, 0.72, 0.70, 0.69, 0.70, 0.73, 0.70]
OSOBNO = [0.70, 0.72, 0.70, 0.69, 0.70, 0.71, 0.70]  # second high is lower


def plaskie(h):
    h = np.array(h)
    return h - 0.005, h, h - 0.01


def test_wyzszy_szczyt_bez_potwierdzenia_partnera_to_short():
    assert PARTNER["AUDUSD"] == ("EURUSD", 1)
    s, z = smt("AUDUSD", plaskie(RAZEM), plaskie(OSOBNO))
    short = z.kier == -1
    assert z.znane[short].tolist() == [s.znane[6]]  # known when the candle after the high closes
    assert z.sl[short][0] == pytest.approx(0.73 + 2 * s.pip)
    assert z.strefa_do[short][0] == pytest.approx(0.73)


def test_gdy_partner_potwierdza_nie_ma_sygnalu():
    _, z = smt("AUDUSD", plaskie(RAZEM), plaskie(SZCZYT))
    assert not (z.kier == -1).any()


def test_gdy_to_partner_robi_nowy_szczyt_tez_jest_short():
    _, z = smt("AUDUSD", plaskie(OSOBNO), plaskie(SZCZYT))
    assert (z.kier == -1).sum() == 1
    _, z = smt("AUDUSD", plaskie(OSOBNO), plaskie(SZCZYT), kto="ta")
    assert not (z.kier == -1).any()


def test_partner_odwrotny_porownuje_szczyt_z_dolkiem():
    assert PARTNER["EURUSD"] == ("USDCHF", -1)

    def odwrotnie(h):
        l = 1.6 - np.array(h)
        return l + 0.005, l + 0.01, l

    _, z = smt("EURUSD", plaskie(SZCZYT), odwrotnie(RAZEM))
    assert not (z.kier == -1).any()  # lower low of USDCHF confirms the higher high of EURUSD
    _, z = smt("EURUSD", plaskie(SZCZYT), odwrotnie(OSOBNO))
    assert (z.kier == -1).sum() == 1


@pytest.mark.parametrize("falszywy", [0, 1], ids=["na_swojej_parze", "na_partnerze"])
def test_dolek_z_minut_szerokiego_spreadu_nie_tworzy_dywergencji(falszywy):
    """At 16:50 New York the bid falls away from the middle, which no trade on the other pair confirms."""

    def ceny(poziom, dolek):
        c = poziom + np.array([0.0, -0.01, 0.0, 0.01, 0.0, -0.005, 0.0])
        l = c - 0.001
        l[5] -= dolek
        return c, c + 0.001, l

    pary = [ceny(0.7, 0), ceny(1.1, 0)]
    pary[falszywy] = ceny((0.7, 1.1)[falszywy], 0.02)
    kiedy = [0, 0]
    kiedy[falszywy] = 50
    _, z = smt("AUDUSD", *pary, "2024-01-08 19:00", kiedy)
    assert (z.kier == 1).sum() == 1  # the same low at midnight is real
    _, z = smt("AUDUSD", *pary, "2024-01-09 11:00", kiedy)
    assert not (z.kier == 1).any()


@pytest.fixture(scope="module")
def razem():
    ceny = {p: bladzenie(OD, 40, 30 + i, p, krok=0.0002) for i, p in enumerate((*KOSZYK, "EURAUD"))}

    def dla(para):
        return replace(ceny[para], obok=tuple(x for p, x in ceny.items() if p != para and p in KOSZYK))

    return dla


@pytest.mark.parametrize(
    ("klocek", "p"), [("sila_walut", {"krotki": 3, "sredni": 8, "dlugi": 20}), ("smt", {})]
)
def test_para_spoza_koszyka_zna_wszystko_na_czas(razem, klocek, p):
    k = REJESTR[klocek]
    p, dane = k.ustawienia(p), razem("EURAUD")

    def licz(m):
        return k.zdarzenia(zloz(m, "H1"), m, p, {x.para: zloz(x, "H1") for x in m.obok})

    pelne = licz(dane)
    assert len(pelne) > 5
    chwile = set(zloz(dane, "H1").znane[30::3].tolist()) | {
        int(t) + d for t in pelne.znane[:60] for d in (-60, 0, 60)
    }
    for t in sorted(chwile):
        obciete = licz(dane.do(t))
        assert not (obciete.znane > t).any()
        assert pelne.rowne_do(obciete, t), (klocek, t)


D = {
    "nazwa": "x", "kontekst": [{"klocek": "sila_walut", "interwal": "H4", "ustawienia": {"krotki": 3, "sredni": 6, "dlugi": 12}}],
    "sygnal": {"klocek": "donchian", "interwal": "H1", "ustawienia": {"kanal": 8}}, "waznosc": {"swiece": 3, "interwal": "H1"},
}  # fmt: skip


def test_rynek_uciety_w_chwili_ucina_tez_sasiadow(razem):
    dane, s = razem("EURUSD"), wczytaj(D)
    r = Rynek(dane)
    assert len(zbuduj(s, r).zlecenia) > 3
    t = int(dane.t[25000])
    skrot, od_nowa = zbuduj(s, r.do(t)).konteksty[0], zbuduj(s, Rynek(dane.do(t))).konteksty[0]
    assert skrot.rowne_do(od_nowa, t) and len(skrot) == len(od_nowa)
    assert all(x.wiedza_do == t and x.t[-1] < t for x in dane.do(t).obok)


def test_bez_potrzebnej_pary_jest_blad_a_nie_cichy_brak_sygnalow(razem):
    with pytest.raises(ValueError, match="brakuje cen"):
        zbuduj(wczytaj(D), Rynek(replace(razem("EURUSD"), obok=())))


def test_zrodlo_dolacza_pary_tylko_gdy_strategia_ich_potrzebuje(razem):
    zwykla = {**D, "kontekst": [{"klocek": "trend", "interwal": "H4"}]}
    assert z_obok(razem, [zwykla]) is razem
    zr = z_obok(razem, [zwykla, D])
    assert [x.para for x in zr("EURAUD").obok] == sorted(KOSZYK)
    assert "EURUSD" not in [x.para for x in zr("EURUSD").obok]
