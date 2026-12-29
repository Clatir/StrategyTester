"""What the search changes and in which order. No prices here, only definitions."""

import copy
import hashlib
import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tester.badanie import rozwin
from tester.bledy import BladUzytkownika
from tester.klocki import REJESTR, Parametr
from tester.sejf import skrot_definicji
from tester.strategia import INTERWALY_KLOCKOW, ZlaStrategia, wczytaj
from tester.szukanie import siatka, zakresy
from tester.szukanie.zakresy import SZABLONY, osie, wartosci, wszystkie, zmien

STRATEGIE = Path(__file__).parent.parent / "strategie"
PLIKI = sorted(STRATEGIE.glob("[0-9]*.json"))
PARY = ("AUDUSD", "EURUSD")
WSZYSTKIE = frozenset(REJESTR)


def gotowa(nr):
    return json.loads(next(STRATEGIE.glob(f"{nr}-*.json")).read_text(encoding="utf-8"))


def definicja(**zmiany):
    return {
        "nazwa": "x", "kontekst": [{"klocek": "trend", "interwal": "D"}],
        "sygnal": {"klocek": "pin_bar", "interwal": "H1"}, "potwierdzenie": [],
        "waznosc": {"swiece": 4, "interwal": "H1"}, "godziny": [], **zmiany,
    }  # fmt: skip


def os_(d, klucz, dostepne=WSZYSTKIE):
    o = next(o for o in wszystkie(d, dostepne=dostepne) if o.klucz == klucz)
    return [x["zmiany"][klucz] for x in o.wartosci]


def klucze(d, szablon="wszystko", dostepne=WSZYSTKIE):
    return {o.klucz for o in osie(d, SZABLONY[szablon], dostepne=dostepne)}


def plan(definicje, szablon="wszystko", limit=300, ziarno=0, pary=PARY, pary_osobno=False):
    o = [osie(d, SZABLONY[szablon], dostepne=WSZYSTKIE) for d in definicje]
    return siatka.uloz(definicje, o, pary, pary_osobno=pary_osobno, limit=limit, ziarno=ziarno)


# --- values


def parametr(klocek, klucz):
    return next(p for p in REJESTR[klocek].parametry if p.klucz == klucz)


@pytest.mark.parametrize(("p", "v", "w"), [
    (parametr("donchian", "kanal"), 20, [10, 15, 30, 40]),
    (parametr("donchian", "sl_atr"), 2.0, [1, 1.5, 3, 4]),
    (parametr("dywergencja", "swing"), 5, [3, 7, 11]),  # odd numbers only, as in the editor
    (parametr("sar", "krok"), 0.02, [0.01, 0.015, 0.03, 0.04]),
    (parametr("pin_bar", "knot"), 66.66666666666667, [50, 95]),  # cut to the allowed range
    (parametr("sciesnienie", "swiece"), 1, [2]),
    (parametr("cofniecie", "kroczacy"), 0, [1, 2, 4]),
    (parametr("okragle", "bufor"), 0, [2.5, 5, 10]),  # around the usual 5
    (parametr("ote", "odch"), 0.0, [0.25, 0.5, 1]),  # not 0.01, which changes nothing
    (parametr("struktura", "wejscie"), "luka", ["zamkniecie", "srodek"]),
    (parametr("pora", "wejscie_g"), 23, [21, 22, 0, 1]),
    (parametr("pora", "wejscie_m"), 0, [5, 15]),
    (Parametr("x", "x", ["a", "b"], opcje=(("a", "A"), ("b", "B"), ("c", "C"))), ["a", "b"], [["a"], ["b"], ["c"], ["a", "b", "c"]]),
])  # fmt: skip
def test_automatyczne_wartosci(p, v, w):
    assert wartosci(p, v) == w


def z_klockiem(klocek, rola, ustawienia=None):
    d = definicja(
        kontekst=[{"klocek": "heikin", "interwal": "D"}], sl={"typ": "sygnal", "min": 5, "poza": "pomin"}
    )
    w = {"klocek": klocek, "interwal": "M30", "ustawienia": ustawienia or {}}
    if rola == "sygnal":
        return {**d, "sygnal": w}
    return {**d, rola: [*d[rola], w]}


@pytest.mark.parametrize("klocek", REJESTR.values(), ids=lambda k: k.id)
def test_kazda_wartosc_kazdego_klocka_daje_poprawna_i_inna_strategie(klocek):
    for rola in klocek.role:
        d = z_klockiem(klocek.id, rola)
        pelna = wczytaj(d).slownik()
        w = wszystkie(d, dostepne=WSZYSTKIE)
        assert len({o.klucz for o in w}) == len(w)
        for o in w:
            assert o.wartosci and o.nazwa
            for x in o.wartosci:
                assert list(x["zmiany"]) == [o.klucz] and x["opis"]
                zmieniona = zmien(pelna, x["zmiany"])
                assert zmieniona == wczytaj(zmieniona).slownik()
                assert skrot_definicji(zmieniona) != skrot_definicji(d)
        droga = rola if rola == "sygnal" else f"{rola}.{len(pelna[rola]) - 1}"
        nastawne = {p.klucz for p in klocek.parametry} - zakresy.tylko_wyjscia(klocek, rola)
        zmieniane = {o.klucz.rpartition(".")[2] for o in w if o.klucz.startswith(f"{droga}.ustawienia.")}
        assert zmieniane <= nastawne
        for p in (p for p in klocek.parametry if p.klucz in nastawne - zmieniane):
            for v in wartosci(p, p.domyslna):  # nothing fits the other settings
                with pytest.raises(ZlaStrategia):
                    wczytaj(z_klockiem(klocek.id, rola, {p.klucz: v}))


NA_ZERO, CZESC = {"na_zero": {"po": 1, "zapas": 1}}, {"czesc": {"po": 1, "procent": 50}}
ZARZADZANIE = [
    NA_ZERO, CZESC, CZESC | NA_ZERO, {"kroczacy": {"typ": "r", "razy": 1}}, {"kroczacy": {"typ": "swing"}},
]  # fmt: skip


def test_wartosci_wspolnych_osi():
    d = definicja()
    atr = [{"typ": "atr", "razy": x} for x in (1, 1.5, 2, 3)]
    assert os_(d, "sl") == atr
    assert os_(d, "tp") == [{"typ": "r", "razy": x} for x in (1, 1.5, 2, 3)]
    assert os_(d, "sl.granice") == [{"min": 10}, {"min": 15, "max": 60}]
    assert os_(d, "tp.granice") == [{"min": 20}, {"min": 30, "max": 120}]
    assert os_(d, "zarzadzanie") == ZARZADZANIE
    assert os_(d, "trzymanie") == [{"dni": 1, "weekend": False}, {"dni": 2, "weekend": False}, {"dni": 20, "weekend": True}]  # fmt: skip
    assert os_(d, "godziny") == [[[a, b]] for a, b in (("02:00", "05:00"), ("07:00", "10:00"), ("08:30", "11:00"), ("20:00", "00:00"))]  # fmt: skip
    assert os_(d, "dni") == [["wt", "sr", "cz", "pt"], ["nd", "pn", "wt", "sr", "cz"], ["wt", "sr", "cz"]]
    assert os_(d, "sygnal.interwal") == ["M30", "H4"]
    assert os_(d, "kontekst.0.interwal") == ["H4"]
    zmieniona = {**d, "sl": atr[1], "trzymanie": {"dni": 1, "weekend": False}, "godziny": [["02:00", "05:00"]], "dni": ["wt", "sr", "cz"]}  # fmt: skip
    assert os_(zmieniona, "sl") == [{"typ": "sygnal"}, atr[0], *atr[2:]]
    assert os_(zmieniona, "trzymanie")[0] is None and os_(zmieniona, "godziny")[0] == []
    assert os_(zmieniona, "dni")[0] is None


def test_os_zarzadzania():
    """One axis, because every value more is one more trial for all strategies."""
    o = next(o for o in osie(definicja(), SZABLONY["wyjscia"], dostepne=WSZYSTKIE) if o.klucz == "zarzadzanie")  # fmt: skip
    assert (o.nazwa, o.grupa) == ("Zarządzanie pozycją", "wyjscia")
    assert [x["opis"] for x in o.wartosci] == [
        "zarządzanie: SL na cenę wejścia po 1 R z zapasem 1 pipsa", "zarządzanie: 50% po 1 R",
        "zarządzanie: 50% po 1 R, SL na cenę wejścia po 1 R z zapasem 1 pipsa",
        "zarządzanie: SL w odległości 1 R od najlepszej ceny", "zarządzanie: SL za swingiem",
    ]  # fmt: skip
    assert sum(k.startswith("zarzadzanie") for k in klucze(definicja())) == 1


def test_os_zarzadzania_gdy_strategia_juz_je_ma():
    """Its own value never comes back as a change, and there is a way to try without it."""
    assert os_(definicja(zarzadzanie=NA_ZERO), "zarzadzanie") == [None, *ZARZADZANIE[1:]]
    assert os_(definicja(zarzadzanie={"na_zero": {"po": 2}}), "zarzadzanie") == [None, *ZARZADZANIE]
    d = wczytaj(definicja(zarzadzanie=NA_ZERO)).slownik()
    assert "zarzadzanie" not in zmien(d, {"zarzadzanie": None})
    assert opis(d, {"zarzadzanie": None}) == "bez zarządzania pozycją"


def test_zarzadzanie_nie_laczy_sie_z_tp_ktory_jest_blizej():
    d = definicja()
    o = osie(d, SZABLONY["wyjscia"], dostepne=WSZYSTKIE, wybor={"tp": [0, 1, 2, 3], "zarzadzanie": [0, 1, 2, 3, 4]})  # fmt: skip
    p = siatka.uloz([d], [o], PARY, pary_osobno=False, limit=99, ziarno=0)
    assert len(p) == 1 + 4 + 5 + 4 * 5 - 4  # with TP 1 R only SL behind a swing makes sense
    z_tp1 = [k.definicja for k in p if len(k.zmiany) == 2 and k.definicja["tp"].get("razy") == 1]
    assert [x["zarzadzanie"] for x in z_tp1] == [{"kroczacy": {"typ": "swing"}}]
    assert "zarzadzanie" in klucze(definicja(tp={"typ": "r", "razy": 1}))
    assert os_(definicja(tp={"typ": "r", "razy": 1}), "zarzadzanie") == [{"kroczacy": {"typ": "swing"}}]


def test_waznosc_zmienia_sie_tylko_tam_gdzie_cos_znaczy():
    """With no confirmation, hours or days an order is filled at once and never waits."""
    assert "waznosc.swiece" not in klucze(definicja())
    for d in (definicja(godziny=[["02:00", "05:00"]]), definicja(dni=["wt"]),
              definicja(potwierdzenie=[{"klocek": "objecie", "interwal": "M15"}])):  # fmt: skip
        assert os_(d, "waznosc.swiece") == [2, 3, 6, 8]


# --- bounds of SL and TP


def test_granice_tp_znikaja_tam_gdzie_nie_ma_tp():
    bez_tp = definicja(sygnal={"klocek": "donchian", "interwal": "H1"})
    assert "sl.granice" in klucze(bez_tp) and "tp.granice" not in klucze(bez_tp)
    assert "tp.granice" not in klucze(definicja(tp={"typ": "kontekst"}))
    wlasny = {**bez_tp, "tp": {"typ": "r", "razy": 2, "min": 25}}
    assert os_(wlasny, "tp") == [
        {"typ": "sygnal"}, *({"typ": "r", "razy": x, "min": 25} for x in (1, 1.5, 3)),
    ]  # fmt: skip


def test_mnoznik_i_granice_lacza_sie_w_jednej_konfiguracji():
    d = wczytaj(definicja(sl={"typ": "sygnal", "min": 20, "poza": "pomin"})).slownik()
    assert os_(d, "sl")[0] == {"typ": "atr", "razy": 1, "min": 20, "poza": "pomin"}
    assert os_(d, "sl.granice") == [{}, {"min": 10, "poza": "pomin"}, {"min": 15, "max": 60, "poza": "pomin"}]
    zmiany = {"sl.granice": {"min": 15, "max": 60}, "sl": {"typ": "atr", "razy": 2, "min": 20}}
    for z in (zmiany, dict(reversed(zmiany.items()))):
        assert zmien(d, z)["sl"] == {"typ": "atr", "razy": 2, "min": 15, "max": 60}
    assert zmien(d, {"sl.granice": {}})["sl"] == {"typ": "sygnal"}


@pytest.mark.parametrize("co", ["sl", "tp"])
@pytest.mark.parametrize("stare", [{}, {"min": 12, "max": 80}, {"min": 12, "poza": "pomin"}])
@pytest.mark.parametrize("razy", [None, 1.5])
def test_granice_sa_opisane_jak_w_wariancie(co, stare, razy):
    typ = {"typ": "atr" if co == "sl" else "r", "razy": razy} if razy else {"typ": "sygnal"}
    d = definicja(**{co: typ | stare})
    o = next(o for o in wszystkie(d, dostepne=WSZYSTKIE) if o.klucz == f"{co}.granice")
    opisy = rozwin(d, [{co: typ | x["zmiany"][o.klucz]} for x in o.wartosci]).opisy[1:]
    baza = wczytaj(d).slownik()
    assert tuple(x["opis"] for x in o.wartosci) == opisy
    assert tuple(siatka.opis(zmien(baza, x["zmiany"]), x["zmiany"], baza) for x in o.wartosci) == opisy
    assert any("bez transakcji, gdy bliżej niż" in x for x in opisy) == ("poza" in stare)
    assert any("bez granic" in x for x in opisy) == bool(stare)


@pytest.mark.parametrize("klocek", ["supertrend", "sar"])
def test_najmniejszy_sl_nie_laczy_sie_z_kroczacym(klocek):
    """A trailing SL starts where the signal puts it, so `wczytaj` refuses to move only the first one."""
    d = definicja(sygnal={"klocek": klocek, "interwal": "H1"})
    assert "sl.granice" not in klucze(d)
    pomin = os_({**d, "sl": {"typ": "sygnal", "max": 90, "poza": "pomin"}}, "sl.granice")
    assert pomin == [{}, {"min": 10, "poza": "pomin"}, {"min": 15, "max": 60, "poza": "pomin"}]
    d["tp"] = {"typ": "r", "razy": 2}
    o = osie(d, SZABLONY["wyjscia"], dostepne=WSZYSTKIE, wybor={"tp": [0, 1, 2, 3], "sl.granice": [0, 1]})
    p = siatka.uloz([d], [o], PARY, pary_osobno=False, limit=99, ziarno=0)
    assert len(p) == 1 + 4 + 2 + 3 * 2  # no bounds together with the exit of the signal
    assert all(k.definicja == wczytaj(k.definicja).slownik() for k in p)
    assert not any("min" in k.definicja["sl"] and k.definicja["tp"]["typ"] == "sygnal" for k in p)


def test_ustawienie_ktore_wlacza_kroczacy_sl_nie_laczy_sie_z_najmniejszym():
    d = definicja(sygnal={"klocek": "cofniecie", "interwal": "H1"})
    wybor = {"sygnal.ustawienia.kroczacy": [0, 1, 2], "sl.granice": [0, 1]}
    o = osie(d, SZABLONY["wyjscia"], dostepne=WSZYSTKIE, wybor=wybor)
    p = siatka.uloz([d], [o], PARY, pary_osobno=False, limit=99, ziarno=0)
    assert [len(k.zmiany) for k in p] == [0, 1, 1, 1, 1, 1]


# --- hours that are the idea itself


def test_godziny_sygnalu_z_zegara_zmienia_sie_tylko_na_zyczenie():
    d = gotowa("7.13")
    reczne = {
        "sygnal.ustawienia.wejscie_g",
        "sygnal.ustawienia.wyjscie_m",
        "sygnal.ustawienia.strefa",
        "godziny",
    }
    assert reczne <= {o.klucz for o in wszystkie(d, dostepne=WSZYSTKIE)}
    assert not reczne & klucze(d) and "sygnal.ustawienia.sl_atr" in klucze(d) and "dni" in klucze(d)
    assert not {"godziny", "dni"} & klucze(gotowa("7.17"))
    bez_godzin = {**gotowa("6.2"), "godziny": []}
    assert "sygnal.ustawienia.od" not in klucze(bez_godzin) and "godziny" in klucze(bez_godzin)
    w = osie(d, SZABLONY["wyjscia"], dostepne=WSZYSTKIE, wybor={"sygnal.ustawienia.wejscie_g": [1]})
    assert [(o.klucz, [x["zmiany"][o.klucz] for x in o.wartosci]) for o in w] == [("sygnal.ustawienia.wejscie_g", [7])]  # fmt: skip


@pytest.mark.parametrize(
    "wlasne", [{"godziny": [["09:30", "11:00"]]}, {"dni": ["wt", "cz"]}, {"godziny": [["20:00", "02:00"]], "dni": ["pt"]}]
)  # fmt: skip
def test_godziny_i_dni_wpisane_w_strategii_zostaja_bez_zyczenia_zmiany(wlasne):
    """The search tried other hours than the ones that the user had typed, without being asked to."""
    d = definicja(**wlasne)
    pelna = wczytaj(d).slownik()
    moje = [*plan([d], limit=400), *(k for k in plan([gotowa("6.1"), d], limit=400) if k.podstawa == 1)]
    assert len(moje) > 400
    for k in moje:
        assert all(k.definicja.get(x) == pelna.get(x) for x in wlasne), k.opis
    assert {"godziny", "dni"} - set(wlasne) == {"godziny", "dni"} & klucze(d), (
        "czego nie wpisano, tego można szukać"
    )
    s = SZABLONY["wszystko"]
    assert set(wlasne) <= {o.klucz for o in zakresy.reczne(d, s, dostepne=WSZYSTKIE)}, "da się włączyć"
    assert klucze(d, "pora") == {"godziny", "dni"}, "ten szablon wybiera się właśnie po to"
    assert not zakresy.reczne(d, SZABLONY["pora"], dostepne=WSZYSTKIE)


def test_ustawienia_samego_wyjscia_nie_zmieniaja_sie_w_potwierdzeniu():
    """SL and TP come from the signal, so there they would give the same strategy once more."""
    d = definicja(potwierdzenie=[{"klocek": "donchian", "interwal": "H1"}])
    zmieniane = {k for k in klucze(d) if k.startswith("potwierdzenie.0.ustawienia")}
    assert zmieniane == {"potwierdzenie.0.ustawienia.kanal"}


# --- blocks


def test_dodany_i_podmieniony_klocek():
    d = definicja()
    pelna = wczytaj(d).slownik()
    dodane = os_(d, "kontekst.dodaj")
    assert {x["klocek"] for x in dodane} == {k.id for k in REJESTR.values() if "kontekst" in k.role}
    assert {x["interwal"] for x in dodane} == {"H4"}
    assert {x["interwal"] for x in os_({**d, "sygnal": {"klocek": "pin_bar", "interwal": "H4"}}, "kontekst.dodaj")} == {"D"}  # fmt: skip
    assert {x["interwal"] for x in os_(d, "potwierdzenie.dodaj")} == {"H1"}
    assert "pin_bar" not in {x["klocek"] for x in os_(d, "potwierdzenie.dodaj")}  # the signal once more
    x = zmien(pelna, {"kontekst.0.klocek": "chmura"})
    assert [(w["klocek"], w["interwal"]) for w in x["kontekst"]] == [("chmura", "D")]
    assert x["kontekst"][0]["ustawienia"] == REJESTR["chmura"].ustawienia()
    assert "trend" not in os_(d, "kontekst.0.klocek") and "potwierdzenie.0.klocek" not in klucze(d)


def test_dodane_potwierdzenie_ma_czas_zeby_przyjsc():
    """A signal from H4 that is valid for an hour can never be confirmed on H4."""
    d = wczytaj(gotowa("10.2")).slownik()
    x = {"klocek": "objecie", "interwal": "H4", "ustawienia": {}}
    assert zmien(d, {"potwierdzenie.dodaj": x})["waznosc"] == {"swiece": 3, "interwal": "H4"}
    d["waznosc"] = {"swiece": 48, "interwal": "H1"}
    assert zmien(d, {"potwierdzenie.dodaj": x})["waznosc"] == d["waznosc"]


def test_klocek_bez_danych_jest_pominiety():
    bez = frozenset(k.id for k in REJESTR.values() if not k.makro and not k.obok)
    d = definicja()
    for klucz in ("kontekst.dodaj", "kontekst.0.klocek"):
        wszystkie_, bez_danych = os_(d, klucz), os_(d, klucz, bez)
        assert "cot" in str(wszystkie_) and "smt" in str(wszystkie_)
        # Numbers of the others stay as they were, because the user's choice is kept as numbers.
        assert wszystkie_[: len(bez_danych)] == bez_danych and len(bez_danych) < len(wszystkie_)


def test_ustawienie_podmienionego_klocka_nie_przechodzi_na_nowy():
    d = wczytaj(definicja(kontekst=[{"klocek": "supertrend_kierunek", "interwal": "D"}])).slownik()
    assert zmien(d, {"kontekst.0.klocek": "kama", "kontekst.0.ustawienia.okres": 20}) is None  # both have it
    assert zmien(d, {"kontekst.0.klocek": "chmura", "kontekst.0.interwal": "H4"})["kontekst"][0]["interwal"] == "H4"  # fmt: skip


# --- templates and the user's choice


def znajdz(d, klucz):
    return next(o for o in wszystkie(d, dostepne=WSZYSTKIE) if o.klucz == klucz)


def test_wlasne_liczby_na_osi():
    d = definicja(sl={"typ": "atr", "razy": 1.5, "min": 10}, tp={"typ": "r", "razy": 2})
    o = znajdz(d, "sl")
    assert o.pole == {"min": 0.1, "maks": 20, "krok": 0.05, "jednostka": "× ATR(14)"}
    w = zakresy.wlasne(d, o, [1.25, 4, 1.25])
    assert [x["zmiany"]["sl"] for x in w.wartosci] == [
        {"typ": "atr", "razy": 1.25, "min": 10}, {"typ": "atr", "razy": 4.0, "min": 10}]  # fmt: skip
    assert [x["opis"] for x in w.wartosci] == ["1,25 × ATR(14)", "4 × ATR(14)"]
    w = zakresy.wlasne(d, znajdz(d, "tp"), [7])
    assert w.wartosci[0]["zmiany"] == {"tp": {"typ": "r", "razy": 7.0}}
    assert [x.opis for x in siatka.uloz([d], [[w]], PARY, pary_osobno=False, limit=9, ziarno=0)] == [
        "bez zmian", "TP 7 R"]  # fmt: skip


SREDNIE = {"klocek": "przeciecie", "interwal": "H1", "ustawienia": {"szybka": 10, "wolna": 20}}


def test_wlasna_liczba_klocka_trzyma_sie_jego_granic():
    d = definicja(sygnal=SREDNIE)
    klucz = next(o.klucz for o in wszystkie(d, dostepne=WSZYSTKIE) if o.pole and ".ustawienia." in o.klucz)
    o = znajdz(d, klucz)
    dobra = o.pole["min"] + 3 * o.pole["krok"]
    w = zakresy.wlasne(d, o, [float(dobra)]).wartosci[0]
    assert w["zmiany"] == {klucz: dobra} and type(w["zmiany"][klucz]) is type(o.wartosci[0]["zmiany"][klucz])
    for zla in (
        o.pole["min"] - 1,
        o.pole["maks"] + 1,
        dobra + o.pole["krok"] / 3,
        float("nan"),
        "7",
        True,
        None,
    ):
        with pytest.raises(BladUzytkownika, match="wpisz liczby od") as e:
            zakresy.wlasne(d, o, [zla])
        assert e.value.pole == f"wlasne.{klucz}"


def test_os_bez_liczb_nie_przyjmuje_wlasnych():
    d = definicja()
    for klucz in ("dni", "godziny", "sygnal.interwal", "trzymanie", "sl.granice"):
        o = znajdz(d, klucz)
        assert o.pole is None
        with pytest.raises(BladUzytkownika, match="własnych liczb"):
            zakresy.wlasne(d, o, [1])


def test_wlasna_liczba_dobra_dopiero_z_inna_zmiana_zostaje_w_planie():
    """A fast average of 30 with the slow one at 20 is no strategy, with the slow one at 50 it is."""
    d = definicja(sygnal=SREDNIE)
    szybka = zakresy.wlasne(d, znajdz(d, "sygnal.ustawienia.szybka"), [30])
    wolna = zakresy.wlasne(d, znajdz(d, "sygnal.ustawienia.wolna"), [50])
    w = siatka.uloz([d], [[szybka, wolna]], PARY, pary_osobno=False, limit=9, ziarno=0)
    u = [x.definicja["sygnal"]["ustawienia"] for x in w]
    assert [(x["szybka"], x["wolna"]) for x in u] == [(10, 20), (10, 50), (30, 50)]


def test_szablony():
    d = definicja()
    grupy = {s: {o.grupa for o in osie(d, SZABLONY[s], dostepne=WSZYSTKIE)} for s in SZABLONY}
    assert grupy == {
        "wszystko": {"ustawienia", "interwaly", "wyjscia", "pora", "klocki"},
        "ustawienia": {"ustawienia", "interwaly"}, "wyjscia": {"wyjscia"}, "pora": {"pora"}, "klocki": {"klocki"},
    }  # fmt: skip
    assert all(k == s.id and s.nazwa and s.opis for k, s in SZABLONY.items())


def test_wybor_uzytkownika():
    d = definicja()
    w = osie(d, SZABLONY["wszystko"], dostepne=WSZYSTKIE, wybor={"tp": [3, 0, 3], "dni": [], "godziny": [1]})
    assert [(o.klucz, [x["opis"] for x in o.wartosci]) for o in w] == [("tp", ["TP 1 R", "TP 3 R"]), ("godziny", ["godziny 07:00–10:00"])]  # fmt: skip
    for zly in ({"tp": [4]}, {"tp": [-1]}, {"tp": ["0"]}, {"tp": 1}, {"kontekst.7.interwal": [0]}):
        with pytest.raises(BladUzytkownika, match="wybierz osie jeszcze raz"):
            osie(d, SZABLONY["wszystko"], dostepne=WSZYSTKIE, wybor=zly)


# --- the plan


@pytest.fixture(scope="module")
def kilka():
    return [gotowa(nr) for nr in ("6.1", "9.4", "5.1", "7.13")]


@pytest.fixture(scope="module")
def dlugi(kilka):
    return plan(kilka, limit=600)


def test_podstawy_sa_pierwsze_i_bez_swoich_wariantow(kilka, dlugi):
    assert [(k.nr, k.podstawa, k.zmiany, k.opis) for k in dlugi[:4]] == [
        (i, i, {}, "bez zmian") for i in range(4)
    ]
    assert [k.definicja for k in dlugi[:4]] == [wczytaj(d).slownik() for d in kilka]


def test_strategie_ida_na_przemian_bez_powtorek(dlugi):
    assert [k.podstawa for k in dlugi] == [i % 4 for i in range(600)] and [k.nr for k in dlugi] == [
        *range(600)
    ]
    assert len({skrot_definicji(k.definicja) for k in dlugi}) == 600
    assert {k.pary for k in dlugi} == {PARY}


def test_najpierw_po_jednej_osi_potem_losowe_polaczenia(kilka, dlugi):
    for nr, d in enumerate(kilka):
        o = osie(d, SZABLONY["wszystko"], dostepne=WSZYSTKIE)
        ile = [len(k.zmiany) for k in dlugi if k.podstawa == nr]
        pojedyncze = min(sum(len(x.wartosci) for x in o), 149)
        assert ile[: pojedyncze + 1] == [0] + [1] * pojedyncze
        assert all(2 <= x <= siatka.MAKS_ZMIAN for x in ile[pojedyncze + 1 :])
        # Even a short plan has a bit of every group.
        grupa = {x.klucz: x.grupa for x in o}
        assert {grupa[k] for x in [x for x in dlugi if x.podstawa == nr][1:6] for k in x.zmiany} == set(
            grupa.values()
        )


def test_konfiguracja_wynika_ze_zmian_takze_po_zapisaniu_w_json(kilka, dlugi):
    for k in dlugi:
        baza = wczytaj(kilka[k.podstawa]).slownik()
        kopia = copy.deepcopy(baza)
        assert zmien(baza, json.loads(json.dumps(k.zmiany))) == k.definicja == wczytaj(k.definicja).slownik()
        assert baza == kopia
        assert sum(x.rpartition(".")[2] in ("dodaj", "klocek") for x in k.zmiany) <= 1


def test_krotszy_plan_jest_poczatkiem_dluzszego(kilka, dlugi):
    assert plan(kilka, limit=300) == dlugi[:300]
    assert plan(kilka, limit=2) == dlugi[:2]


def test_ziarno_zmienia_kolejnosc_a_to_samo_daje_to_samo(kilka, dlugi):
    assert plan(kilka, limit=100) == dlugi[:100] != plan(kilka, limit=100, ziarno=1)


def odcisk(p):
    return hashlib.sha256(repr(p).encode()).hexdigest()


def test_plan_jest_taki_sam_w_innym_procesie(kilka, dlugi):
    """Another seed of `hash()` gives sets another order."""
    kod = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "from test_szukanie_siatka import *\n"
        "print(odcisk(plan([gotowa(nr) for nr in ('6.1', '9.4', '5.1', '7.13')], limit=600)))"
    )
    for ziarno in ("1", "2"):
        w = subprocess.run([sys.executable, "-c", kod, str(Path(__file__).parent)], capture_output=True, text=True,
                           env={**os.environ, "PYTHONHASHSEED": ziarno}, check=True)  # fmt: skip
        assert w.stdout.strip() == odcisk(dlugi)


def test_mala_siatka_wychodzi_cala():
    d = definicja()
    o = osie(d, SZABLONY["wyjscia"], dostepne=WSZYSTKIE)
    p = siatka.uloz([d], [o], PARY, pary_osobno=False, limit=5000, ziarno=0)
    mozliwe = [
        zmien(wczytaj(d).slownik(), {a: b for x in w if x for a, b in x["zmiany"].items()})
        for w in itertools.product(*((None, *x.wartosci) for x in o))
        if sum(x is not None for x in w) <= siatka.MAKS_ZMIAN
    ]
    poprawne = [x for x in mozliwe if x]
    assert len(p) == len(poprawne) == len({skrot_definicji(x) for x in poprawne})
    assert {skrot_definicji(k.definicja) for k in p} == {skrot_definicji(x) for x in poprawne}
    # What falls out: a threshold of 1 R together with TP 1 R, alone or with changes of the other axes. With
    # "at least 20 pips" TP may stand further than 1 R, so those stay.
    zle = {"tp": {"typ": "r", "razy": 1}}, [{"zarzadzanie": z} for z in ZARZADZANIE[:4]]
    inne = [len(x.wartosci) for x in o if x.klucz not in ("tp", "tp.granice", "zarzadzanie")]
    ile = 1 + sum(inne) + sum(a * b for a, b in itertools.combinations(inne, 2))
    assert all(zmien(wczytaj(d).slownik(), zle[0] | z) is None for z in zle[1])
    assert all(zmien(wczytaj(d).slownik(), zle[0] | z | {"tp.granice": {"min": 20}}) for z in zle[1])
    assert len(mozliwe) - len(p) == 4 * ile and len(mozliwe) == siatka.ile_mozliwych([o], pary=1)
    assert siatka.ile_mozliwych([o, o], pary=6) == 12 * len(mozliwe)


def test_jeden_klocek_naraz_w_liczbie_mozliwych():
    o = osie(definicja(), SZABLONY["klocki"], dostepne=WSZYSTKIE)
    assert siatka.ile_mozliwych([o], pary=1) == 1 + sum(len(x.wartosci) for x in o)
    assert len(plan([definicja()], "klocki", limit=5000)) == siatka.ile_mozliwych([o], pary=1)


def test_bez_osi_zostaje_sama_podstawa():
    assert [k.opis for k in siatka.uloz([definicja()], [()], PARY, pary_osobno=False, limit=9, ziarno=0)] == ["bez zmian"]  # fmt: skip


def test_kazda_para_osobno_i_razem(kilka):
    p = plan(kilka, limit=30, pary_osobno=True)
    razem = plan(kilka, limit=10)
    assert [k.pary for k in p] == [PARY, ("AUDUSD",), ("EURUSD",)] * 10
    assert [k.definicja for k in p[::3]] == [k.definicja for k in razem] and [k.nr for k in p] == [*range(30)]
    assert siatka.zestawy_par(PARY, True) == (PARY, ("AUDUSD",), ("EURUSD",))
    assert siatka.zestawy_par(["EURUSD"], True) == (("EURUSD",),) == siatka.zestawy_par(["EURUSD"], False)


def test_ta_sama_strategia_dwa_razy_nie_daje_powtorek():
    d = definicja()
    p = plan([d, {**d, "nazwa": "kopia"}], limit=400)
    assert len({skrot_definicji(k.definicja) for k in p}) == 400


# --- words


def opis(d, zmiany):
    pelna = wczytaj(d).slownik()
    return siatka.opis(zmien(pelna, zmiany), zmiany, pelna)


def test_opis_zwyklej_zmiany_jest_taki_jak_wariantu():
    for f in PLIKI:
        d = json.loads(f.read_text(encoding="utf-8"))
        warianty = rozwin(d)
        for zmiany, w, o in zip(d["warianty"], warianty.warianty[1:], warianty.opisy[1:], strict=True):
            assert zmien(warianty.warianty[0], zmiany) == w, f.stem
            assert siatka.opis(w, zmiany, warianty.warianty[0]) == o


def test_opis_nowych_klockow_granic_i_list():
    d = definicja()
    assert opis(d, {"kontekst.0.klocek": "chmura", "kontekst.0.interwal": "H4"}) == "Cena nad chmurą Ichimoku na H4 zamiast: Kierunek trendu ze średnich"  # fmt: skip
    assert opis(d, {"kontekst.dodaj": {"klocek": "chmura", "interwal": "H4"}}) == "dodany kontekst: Cena nad chmurą Ichimoku na H4"  # fmt: skip
    assert opis(d, {"tp": {"typ": "r", "razy": 1.5}, "kontekst.0.klocek": "chmura"}) == "TP 1,5 R; Cena nad chmurą Ichimoku na D zamiast: Kierunek trendu ze średnich"  # fmt: skip
    krotka = definicja(waznosc={"swiece": 1, "interwal": "M15"})
    assert opis(krotka, {"potwierdzenie.dodaj": {"klocek": "objecie", "interwal": "H1"}}) == "ważność 3 świece H1; dodane potwierdzenie: Objęcie na H1"  # fmt: skip
    assert opis(d, {"sl.granice": {"min": 10}}) == "SL według sygnału, nie bliżej niż 10 pipsów"
    assert opis(d, {"sl": {"typ": "atr", "razy": 2}, "sl.granice": {"min": 15, "max": 60}}) == "SL 2 × ATR(14), nie bliżej niż 15 i nie dalej niż 60 pipsów"  # fmt: skip
    assert opis(d, {"dni": ["wt", "sr", "cz"]}) == "tylko wtorki, środy i czwartki"
    h = gotowa("5.1")
    # Joined as they are, without looking up what the options are called.
    assert all(a == b for k in REJESTR.values() for p in k.parametry if isinstance(p.domyslna, list) for a, b in p.opcje)  # fmt: skip
    assert opis(h, {"sygnal.ustawienia.formacje": ["Bat"]}) == "Formacja harmoniczna H4: formacje Bat"


def test_opisy_i_nazwy_osi():
    w = {
        o.klucz: (o.nazwa, [x["opis"] for x in o.wartosci])
        for o in wszystkie(gotowa("6.1"), dostepne=WSZYSTKIE)
    }
    assert w["sygnal.ustawienia.kanal"] == ("Sygnał ▸ Wybicie z kanału Donchiana H1 ▸ Długość kanału", ["10 świec", "15 świec", "30 świec", "40 świec"])  # fmt: skip
    assert w["kontekst.0.interwal"] == ("Kontekst ▸ Kierunek trendu ze średnich D ▸ interwał", ["H4"])
    assert w["sl.granice"] == ("Stop loss ▸ granice", ["SL według sygnału, nie bliżej niż 10 pipsów", "SL według sygnału, nie bliżej niż 15 i nie dalej niż 60 pipsów"])  # fmt: skip
    assert w["kontekst.0.klocek"][0] == "Kontekst ▸ Kierunek trendu ze średnich D ▸ inny klocek"
    assert "Cena nad chmurą Ichimoku" in w["kontekst.0.klocek"][1]
    assert (
        w["potwierdzenie.dodaj"][0] == "Dodaj potwierdzenie"
        and "Pin bar na H1" in w["potwierdzenie.dodaj"][1]
    )
    assert w["trzymanie"][1][0] == "trzymanie najdłużej 1 dzień, najpóźniej do piątku"


def test_plan_ze_wszystkich_gotowych_strategii():
    d = [json.loads(f.read_text(encoding="utf-8")) for f in PLIKI]
    p = plan(d, limit=10 * len(d))
    assert [k.podstawa for k in p] == [*range(len(d))] * 10
    assert all(set(INTERWALY_KLOCKOW) >= {w["interwal"] for w in k.definicja["kontekst"]} for k in p)
