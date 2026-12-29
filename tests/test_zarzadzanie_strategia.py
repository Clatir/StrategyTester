"""What happens to an open position: how a strategy says it, and that the engine hears the same."""

import copy
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, ze_swiec

from tester import pracownik, przebieg
from tester.badanie import rozwin
from tester.czas import z_ny
from tester.pracownik import Praca, Zadanie, policz
from tester.sejf import skrot_definicji
from tester.silnik import BEZ_ZARZADZANIA, Koszty, Zarzadzanie
from tester.silnik.realizacja import POWODY
from tester.strategia import Rynek, ZlaStrategia, wczytaj, zbuduj
from tester.swiece import zloz

STRATEGIE = Path(__file__).parent.parent / "strategie"
OD = z_ny("2020-01-05 17:00")
SWING = {"kroczacy": {"typ": "swing"}}
WSZYSTKO = {"czesc": {"po": 1, "procent": 50}, "na_zero": {"po": 1.5, "zapas": 1}, **SWING}
# Of every shipped strategy, as they were before a position could be managed.
ODCISKI = {
    "5.1": "248cbfb37c28da3d", "5.2": "5f361247cf40c676", "5.3": "9d35e5091fdbcf08", "5.4": "555587ace906365c", "6.1": "8c63d2a0f9269bed",
    "6.2": "c252820234625e6a", "6.3": "ee56e23366622a17", "6.4": "3a976d8b3fdf339f", "6.5": "a08279963c59fbca", "6.6": "9722a4b4cbf781b7",
    "7.1": "9b003c637c827116", "7.2": "22fbd6c3cf798856", "7.3": "02493ab8ca18b8e5", "7.4": "0538d32e26cddda8", "7.5": "5bb2fc125023442f",
    "7.6": "c6890c6a6aeedf62", "7.7": "e11028559f2d10d2", "7.8": "74fa6bbc8e8f77e4", "7.9": "f4c2cbd5892adf36", "7.10": "e90aa37d0ba71492",
    "7.11": "7819992773ca9798", "7.12": "7be47f9727b16cf8", "7.13": "4d026e0a4201e977", "7.14": "aaf39c010cddb852", "7.15": "a5ef9571aacde3cc",
    "7.16": "b62a495170fd7c06", "7.17": "28da4a24431e4f33", "8.1": "b20eccaad09c9cce", "8.2": "f6c0b02b44d48bd1", "8.3": "764b8222150ead1c",
    "8.4": "30c970eabf5e3fc3", "8.5": "c22c82825d0004e8", "8.6": "39483de1e48f6b0d", "8.7": "2b510c15dd903203", "8.8": "d0f979a3a952bcf4",
    "9.1": "ae76dbaf607cf321", "9.2": "37dcdae39e180ce6", "9.3": "74ba9f1fd007303c", "9.4": "175d09aefe31327d", "9.5": "cec39d403ee856de",
    "9.6": "c19bbc0bfca8452c", "9.7": "a0b3b49ccd2dba0b", "9.8": "535b90149e3d58e4", "10.1": "9bbeb7a64fb2ba2b", "10.2": "07d0348539da40ce",
    "10.3": "1c3917e512916aaf", "10.4": "264ce780f9f383e0", "11.1": "823e106d0e90bcf4", "11.2": "ec1faafe651cc818", "11.3": "f05f5fbf9cce9f51",
    "11.4": "0745222714e540a8",
}  # fmt: skip
Z_WARIANTAMI = "8490bbdf2ff453bc"  # all of them together with their variants, in the order of names


def gotowa(nr="5.3"):
    return json.loads(next(STRATEGIE.glob(f"{nr}-*.json")).read_text(encoding="utf-8"))


def strategia(zarzadzanie=None, nr="5.3", **zmiany):
    return wczytaj({**gotowa(nr), "zarzadzanie": zarzadzanie, **zmiany})


# --- the file


def test_odciski_gotowych_strategii_bez_zmian():
    odciski = {
        p.stem.split("-")[0]: [
            skrot_definicji(w) for w in rozwin(json.loads(p.read_text(encoding="utf-8"))).warianty
        ]
        for p in STRATEGIE.glob("[0-9]*.json")
    }
    assert {nr: odciski[nr][0] for nr in ODCISKI} == ODCISKI
    razem = "|".join(x for nr in sorted(ODCISKI) for x in odciski[nr])
    assert hashlib.sha256(razem.encode()).hexdigest()[:16] == Z_WARIANTAMI


@pytest.mark.parametrize("puste", [None, {}, {"czesc": None, "na_zero": None, "kroczacy": None}])
def test_puste_zarzadzanie_to_brak_pola(puste):
    d = wczytaj(gotowa()).slownik()
    s = strategia(puste)
    assert s.zarzadzanie == {} and s.slownik() == d and s == wczytaj(d)


def test_zapis_jest_pelny_i_zawsze_taki_sam():
    pelne = {
        "czesc": {"po": 1, "procent": 50}, "na_zero": {"po": 0.5, "zapas": 0}, "kroczacy": {"typ": "r", "razy": 1.5},
    }  # fmt: skip
    podane = {
        "kroczacy": {"razy": 1.5, "typ": "r"}, "na_zero": {"zapas": None, "po": 0.5}, "czesc": {"procent": 50, "po": 1},
    }  # fmt: skip
    kopia = copy.deepcopy(podane)
    s = strategia(podane, tp={"typ": "r", "razy": 2})
    assert json.dumps(s.slownik()["zarzadzanie"]) == json.dumps(pelne) and podane == kopia
    assert wczytaj(json.loads(json.dumps(s.slownik()))) == s
    assert strategia({"kroczacy": {"typ": "swing", "razy": None}}).zarzadzanie == SWING
    inne = [None, *({k: v} for k, v in pelne.items()), pelne, SWING]
    assert len({skrot_definicji(strategia(z).slownik()) for z in inne}) == len(inne)


@pytest.mark.parametrize(("zarzadzanie", "komunikat"), [
    ({"nic": {}}, "nieznane ustawienie „nic”."),
    (5, "nieznane ustawienie „5”."),
    ([{"czesc": None}], "nieznane ustawienie „[{'czesc': None}]”."),
    ({"czesc": 1}, "nieznane ustawienie „czesc”."),
    ({"czesc": {"po": 1, "procent": 50, "raz": 1}}, "nieznane ustawienie „raz”."),
    ({"kroczacy": {"typ": "atr", "razy": 1}}, "nieznane ustawienie „atr”."),
    ({"kroczacy": {"razy": 1}}, "nieznane ustawienie „kroczacy”."),
    ({"kroczacy": {"typ": "swing", "razy": 1}}, "nieznane ustawienie „razy”."),
    *(({"czesc": {"po": x, "procent": 50}}, "próg zamknięcia części musi być od 0,1 do 20 × ryzyko.") for x in (0, 0.09, 20.1, "1", True, None, float("nan"))),
    *(({"czesc": {"po": 1, "procent": x}}, "część musi być całą liczbą od 10 do 90%.") for x in (9, 91, 50.5, True, None, "50")),
    *(({"na_zero": {"po": x}}, "próg przesunięcia SL na cenę wejścia musi być od 0,1 do 20 × ryzyko.") for x in (0, 21, None)),
    *(({"na_zero": {"po": 1, "zapas": x}}, "zapas musi być od 0 do 100 pipsów.") for x in (-1, 100.5, "1", True)),
    *(({"kroczacy": {"typ": "r", "razy": x}}, "odległość SL musi być od 0,1 do 20 × ryzyko.") for x in (0, 20.5, None)),
])  # fmt: skip
def test_zle_ustawienie_ma_swoj_komunikat(zarzadzanie, komunikat):
    with pytest.raises(ZlaStrategia) as e:
        strategia(zarzadzanie)
    assert str(e.value) == f"Zarządzanie pozycją: {komunikat}"


def test_granice_zakresow_sa_dozwolone():
    for po, procent, zapas in ((0.1, 10, 0), (20, 90, 100)):
        strategia(
            {"czesc": {"po": po, "procent": procent}, "na_zero": {"po": po, "zapas": zapas}, "kroczacy": {"typ": "r", "razy": 20}},
            tp={"typ": "sygnal"},
        )  # fmt: skip


@pytest.mark.parametrize(("zarzadzanie", "komunikat"), [
    ({"czesc": {"po": 2, "procent": 50}}, "część zamyka się dopiero po 2 × ryzyko, a TP jest na 2 × ryzyko. Ustaw mniejszy próg."),
    ({"na_zero": {"po": 2.5}}, "SL przesuwa się na cenę wejścia dopiero po 2,5 × ryzyko, a TP jest na 2 × ryzyko. Ustaw mniejszy próg."),
    ({"kroczacy": {"typ": "r", "razy": 3}}, "SL rusza za ceną dopiero po 3 × ryzyko, a TP jest na 2 × ryzyko. Ustaw mniejszą odległość."),
])  # fmt: skip
def test_prog_nie_blizej_niz_tp_jest_bledem_tylko_przy_tp_w_ryzyku(zarzadzanie, komunikat):
    with pytest.raises(ZlaStrategia) as e:
        strategia(zarzadzanie, tp={"typ": "r", "razy": 2})
    assert str(e.value) == f"Zarządzanie pozycją: {komunikat}"
    strategia(zarzadzanie, tp={"typ": "r", "razy": 3.1})
    strategia(zarzadzanie, tp={"typ": "r", "razy": 2, "min": 30})  # moved further when it is too close
    with pytest.raises(ZlaStrategia):
        strategia(zarzadzanie, tp={"typ": "r", "razy": 2, "min": 30, "poza": "pomin"})
    for typ in ("sygnal", "kontekst"):  # nobody knows in advance where it will be
        strategia(zarzadzanie, tp={"typ": typ})


def test_na_zero_ktorego_nigdy_nie_widac_jest_bledem():
    def z(po, zapas, razy):
        return strategia({"na_zero": {"po": po, "zapas": zapas}, "kroczacy": {"typ": "r", "razy": razy}})

    for po, razy in ((1, 1), (1.5, 1)):
        with pytest.raises(ZlaStrategia) as e:
            z(po, 0, razy)
        assert str(e.value) == (
            "Zarządzanie pozycją: SL podążający za ceną wcześniej dojdzie do ceny wejścia. Wyłącz jedno z dwóch."
        )
        z(po, 1, razy)  # the margin puts SL further than the trailing one does
    z(1, 0, 1.5)
    strategia({"na_zero": {"po": 1}, **SWING})


# --- in the words of the engine


def test_silnikowe():
    assert strategia().silnikowe == BEZ_ZARZADZANIA == strategia(SWING).silnikowe
    assert strategia({"czesc": {"po": 1, "procent": 30}}).silnikowe == Zarzadzanie(czesc_po=1, czesc=0.3)
    assert strategia({"na_zero": {"po": 2}}).silnikowe == Zarzadzanie(na_zero_po=2)
    calosc = {
        "czesc": {"po": 1, "procent": 50}, "na_zero": {"po": 2, "zapas": 3}, "kroczacy": {"typ": "r", "razy": 4},
    }  # fmt: skip
    s = strategia(calosc).silnikowe
    assert s == Zarzadzanie(na_zero_po=2, zapas=3, czesc_po=1, czesc=0.5, kroczacy=4)
    # Another type would make Numba compile the engine once more.
    assert all(type(x) is float for x in vars(s).values())


def _za_swingiem_powoli(s):
    """Candle by candle from the rules: moment -> (level for long, level for short)."""
    w, zakres, srednia = {}, [], None
    for i in range(len(s)):
        pc = s.c[max(i - 1, 0)]
        zakres.append(max(s.h[i], pc) - min(s.l[i], pc))
        if i == 13:
            srednia = sum(zakres) / 14
        elif i > 13:
            srednia = (13 * srednia + zakres[-1]) / 14
        if srednia is None:
            continue
        p = i - 2  # the middle one of the last five candles
        przed, po = (p - 2, p - 1), (p + 1, p + 2)
        dol = all(s.l[p] <= s.l[k] for k in przed) and all(s.l[p] < s.l[k] for k in po)
        gora = all(s.h[p] >= s.h[k] for k in przed) and all(s.h[p] > s.h[k] for k in po)
        if dol or gora:
            w[int(s.znane[i])] = (
                s.l[p] - 0.1 * srednia if dol else np.nan,
                s.h[p] + 0.1 * srednia if gora else np.nan,
            )
    return w


@pytest.mark.parametrize("interwal", ["M15", "H1", "H4"])
def test_poziomy_za_swingiem_zgodne_z_wolnym_liczeniem(interwal):
    d = strategia(SWING).slownik()
    d["sygnal"]["interwal"] = d["waznosc"]["interwal"] = interwal
    d["kontekst"][0]["interwal"] = "D"
    m1 = bladzenie(OD, 60, 3, krok=0.0002)
    w = zbuduj(wczytaj(d), Rynek(m1)).za_swingiem
    wzor = _za_swingiem_powoli(zloz(m1, interwal))
    assert w.znane.tolist() == list(wzor) and len(wzor) > 20
    long, short = np.array(list(wzor.values())).T
    assert np.allclose(w.sl_long, long, 0, 1e-12, equal_nan=True)
    assert np.allclose(w.sl_short, short, 0, 1e-12, equal_nan=True)
    assert np.isnan(long).any() and np.isnan(short).any()
    assert not w.long.any() and not w.short.any()  # levels only, never a way out of its own


def test_swing_jest_znany_po_drugiej_swiecy_za_nim():
    """By hand: ATR is 10 pips all the time, so SL stands 1 pip behind the low of 1.0990."""
    zwykla, dolek = (1.1, 1.1005, 1.0995, 1.1), (1.1, 1.1, 1.099, 1.1)
    od = z_ny("2020-01-06 00:00")
    m1 = ze_swiec(od, [zwykla] * 4 + [dolek] + [zwykla] * 15 + [dolek] + [zwykla] * 3)
    s = strategia(SWING, nr="5.4")
    assert s.sygnal.interwal == "H1"
    r = Rynek(m1)
    w = zbuduj(s, r).za_swingiem
    znany = od + 23 * 3600  # the swing is candle 20, counted from zero; the one before has no ATR yet
    assert w.znane.tolist() == [znany]
    assert w.sl_long == pytest.approx([1.0989], abs=1e-12) and np.isnan(w.sl_short).all()
    assert len(zbuduj(s, r.do(znany - 60)).za_swingiem.znane) == 0
    assert zbuduj(s, r.do(znany)).za_swingiem.znane.tolist() == [znany]


def test_plan_ma_poziomy_tylko_gdy_strategia_o_nie_prosi():
    r = Rynek(bladzenie(OD, 60, 3, krok=0.0002))
    r2 = {"typ": "r", "razy": 4}
    for z in (None, {"kroczacy": {"typ": "r", "razy": 1}}, {"czesc": {"po": 1, "procent": 50}}):
        assert zbuduj(strategia(z, tp=r2), r).za_swingiem is None
    plan = zbuduj(strategia(WSZYSTKO, tp=r2), r)
    assert plan.od(OD + 30 * 86400).za_swingiem is plan.za_swingiem is not None


@pytest.mark.parametrize("zarzadzanie", [None, {"czesc": {"po": 1, "procent": 50}}, SWING, WSZYSTKO])
def test_silnik_i_losowe_wejscia_dostaja_to_samo(monkeypatch, zarzadzanie):
    podane = []

    def podsluchaj(modul, nazwa):
        prawdziwa = getattr(modul, nazwa)

        def f(*a, **k):
            podane.append((nazwa, k["zarzadzanie"], k["za_swingiem"]))
            return prawdziwa(*a, **k)

        monkeypatch.setattr(modul, nazwa, f)

    for modul, nazwa in ((przebieg, "symuluj"), (pracownik, "symuluj"), (pracownik, "losowe")):
        podsluchaj(modul, nazwa)
    m1 = bladzenie(OD, 200, 3, krok=0.0002)
    s = strategia(zarzadzanie)
    d, koniec = s.slownik(), m1.wiedza_do
    prace = [Praca("przebieg", d, Koszty(), straznik=False, opoznienie=m) for m in (0, 15)]
    zadanie = Zadanie("EURUSD", tuple(prace), OD, koniec, OD, 5)
    wejscia = policz(lambda _: m1, zadanie)["wyniki"][0]["kolumny"]["wejscie_t"]
    assert len(wejscia) > 5
    losowe = [Praca(r, d, Koszty(), wejscia={"EURUSD": wejscia}) for r in ("losowe", "kontekst")]
    policz(lambda _: m1, Zadanie("EURUSD", tuple(losowe), OD, koniec, OD, 5))
    assert [x[0] for x in podane] == ["symuluj"] * 2 + ["symuluj", "losowe"] * 2
    wzor = zbuduj(s, Rynek(m1)).za_swingiem
    for _, z, swing in podane:
        assert z == s.silnikowe and (swing is None) == (wzor is None) == (
            "kroczacy" not in d.get("zarzadzanie", {})
        )
        if swing is not None:
            assert np.array_equal(swing.znane, wzor.znane) and np.array_equal(
                swing.sl_long, wzor.sl_long, equal_nan=True
            )


def test_zarzadzanie_dziala_w_calej_drodze():
    m1 = bladzenie(OD, 200, 3, krok=0.0002)
    czesto = {
        "kontekst": [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 10, "wolna": 30}}],
        "sygnal": {"klocek": "pin_bar", "interwal": "H1", "ustawienia": {}}, "godziny": [], "tp": {"typ": "r", "razy": 3},
    }  # fmt: skip

    def policz_(zarzadzanie):
        w = przebieg.policz_pare(strategia(zarzadzanie, **czesto), m1, Koszty())
        x = w.transakcje
        return w.plan, x, np.array(POWODY)[x.powod], x.kier * (x.wejscie - x.sl)

    _, bez, powody, _ = policz_(None)
    assert set(powody) <= {"SL", "TP", "weekend"} and not bez.czesc_t.any()
    _, x, _, ryzyko = policz_({"czesc": {"po": 1, "procent": 50}})
    m = x.czesc_t > 0
    assert 5 < m.sum() < len(x) and x.czesc[m] == pytest.approx((x.wejscie + x.kier * ryzyko)[m])
    _, x, powody, _ = policz_({"na_zero": {"po": 1, "zapas": 2}})
    m = powody == "SL na cenie wejścia"
    # 2 pips of the margin less 0.5 of slippage; a minute that opens beyond SL gives even less.
    zysk = (x.kier * (x.wyjscie - x.wejscie))[m] / m1.pip
    assert m.sum() > 5 and zysk.max() == pytest.approx(1.5) and np.median(zysk) == pytest.approx(1.5)
    plan, x, powody, _ = policz_(SWING)
    s, gorzej = plan.za_swingiem, []
    for i in np.flatnonzero(powody == "SL kroczący"):
        kiedy = (s.znane > x.wejscie_t[i]) & (s.znane <= x.wyjscie_t[i])
        najblizszy = np.nanmax(x.kier[i] * (s.sl_long if x.kier[i] > 0 else s.sl_short)[kiedy])
        gorzej.append((najblizszy - x.kier[i] * x.wyjscie[i]) / m1.pip)
    assert len(gorzej) > 5 and min(gorzej) == pytest.approx(0.5) and np.median(gorzej) == pytest.approx(0.5)
