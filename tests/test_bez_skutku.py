"""Settings that the search takes for doing nothing must really change no order, on made-up prices."""

import dataclasses
import json

import numpy as np
import pytest
from pomoc import bladzenie, z_sasiadami

from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.strategia import Rynek, ZlaStrategia, wczytaj, zbuduj
from tester.szukanie import siatka
from tester.szukanie.bez_skutku import (
    CEL_KTORY_ODSIEWA,
    SL_JAK_WLASNY,
    TYLKO_PRZY,
    TYLKO_SL,
    TYLKO_TP,
    bezczynne,
    skutek,
)
from tester.szukanie.zakresy import SZABLONY, osie, wartosci

SYG, SL, TP = {"typ": "sygnal"}, {"typ": "atr", "razy": 2}, {"typ": "r", "razy": 2}
# Blocks that by default wait longer than the made-up prices last.
KROTKO = {"dzien_nietypowy": {"n": 5, "k": 0.5}, "luka_weekendowa": {"min_weekendow": 5, "kwantyl": 40}}
SYGNALY = sorted(k for k in REJESTR if "sygnal" in REJESTR[k].role)


@pytest.fixture(scope="module")
def rynek():
    od = z_ny("2020-01-05 17:00")
    return Rynek(z_sasiadami(bladzenie(od, 90, 4), lambda para, i: bladzenie(od, 90, 5 + i, para)))


def pelna(klocek, ustawienia, sl=SYG, tp=SYG):
    return wczytaj({
        "format": 1, "nazwa": "x", "kontekst": [], "potwierdzenie": [], "godziny": [], "sl": sl, "tp": tp,
        "sygnal": {"klocek": klocek, "interwal": "H1", "ustawienia": KROTKO.get(klocek, {}) | ustawienia},
        "waznosc": {"swiece": 1, "interwal": "H1"},
    }, ablacja=True).slownik()  # fmt: skip


def zlecenia(d, rynek):
    p = zbuduj(wczytaj(d, ablacja=True), rynek)
    return [np.nan_to_num(np.asarray(getattr(o, f.name), float), nan=-7) for o in (p.zlecenia, p.wyjscia) for f in dataclasses.fields(o)]  # fmt: skip


def takie_same(a, b):
    return all(x.shape == y.shape and (x == y).all() for x, y in zip(a, b, strict=True))


def przypadki(klocek):
    """Definitions with one setting changed that the search takes for the same as before."""
    k = REJESTR[klocek]
    opcje = [{p.klucz: o} for p in k.parametry if not isinstance(p.domyslna, list) for o, _ in p.opcje]
    bez_progu = [{"min_sl": 0}] if any(p.klucz == "min_sl" for p in k.parametry) else [{}]
    for sl, tp in ((SYG, SYG), (SL, SYG), (SYG, TP), (SL, TP)):
        for baza in ({**o, **b} for o in ({}, *opcje) for b in bez_progu):
            try:
                a = pelna(klocek, baza, sl, tp)
            except ZlaStrategia:
                continue
            for p in k.parametry:
                for v in wartosci(p, k.ustawienia(a["sygnal"]["ustawienia"])[p.klucz])[-2:]:
                    try:
                        b = pelna(klocek, {**baza, p.klucz: v}, sl, tp)
                    except ZlaStrategia:
                        continue
                    if skutek(a) == skutek(b):
                        yield p.klucz, a, b


@pytest.mark.parametrize("klocek", SYGNALY)
def test_pominiete_ustawienie_nie_zmienia_zadnego_zlecenia(klocek, rynek):
    znane, sprawdzone, niepuste = {}, set(), set()

    def licz(d):
        if (klucz := json.dumps(d)) not in znane:
            znane[klucz] = zlecenia(d, rynek)
        return znane[klucz]

    for co, a, b in przypadki(klocek):
        assert takie_same(licz(a), licz(b)), (co, a["sygnal"], b["sygnal"], a["sl"], a["tp"])
        sprawdzone.add(co)
        if len(licz(a)[0]):
            niepuste.add(co)
    assert sprawdzone == niepuste, "bez zleceń niczego nie sprawdzono"
    z_regul = {*TYLKO_SL.get(klocek, ()), *TYLKO_TP.get(klocek, ())}
    assert z_regul | {x for co, *_ in TYLKO_PRZY.get(klocek, ()) for x in co} <= sprawdzone


def test_ustawienie_samego_sl_jest_na_liscie():
    """A new block whose setting moves only SL would otherwise bring the repeated trials back."""
    zostaje = {"korekta": {"sl"}}  # the block also drops signals by their risk
    for id_ in SYGNALY:
        k = REJESTR[id_]
        dom = k.ustawienia()
        for p in k.parametry:
            inne = [{**dom, p.klucz: v} for v in wartosci(p, dom[p.klucz])]
            sam_sl = all(
                k.opis(x) == k.opis(dom) and k.opis_poziomu("tp", x) == k.opis_poziomu("tp", dom)
                for x in inne
            )
            if sam_sl and any(k.opis_poziomu("sl", x) != k.opis_poziomu("sl", dom) for x in inne):
                assert p.klucz in {*TYLKO_SL.get(id_, ()), *zostaje.get(id_, ())}, (id_, p.klucz)


@pytest.mark.parametrize("klocek", sorted(SL_JAK_WLASNY))
@pytest.mark.parametrize("granice", [{}, {"min": 10}, {"min": 15, "max": 60}])
def test_ta_sama_odleglosc_sl_innymi_slowami_to_jedna_konfiguracja(klocek, granice, rynek):
    a, b = (
        pelna(klocek, {"sl_atr": 3.0}, SYG | granice),
        pelna(klocek, {}, {"typ": "atr", "razy": 3} | granice),
    )
    assert skutek(a) == skutek(b) and takie_same(x := zlecenia(a, rynek), zlecenia(b, rynek)) and len(x[0])
    assert skutek(a) != skutek(pelna(klocek, {}, {"typ": "atr", "razy": 2} | granice))


def test_ten_sam_tp_innymi_slowami_to_jedna_konfiguracja(rynek):
    ile = 0
    for klocek in SYGNALY:
        a, b = pelna(klocek, {}), pelna(klocek, {}, tp=TP)
        if skutek(a) == skutek(b):
            ile += bool(len(zlecenia(a, rynek)[0]))
            assert takie_same(zlecenia(a, rynek), zlecenia(b, rynek)), klocek
    assert ile > 5


# --- what the search does with it


def strategia(**zmiany):
    return {
        "nazwa": "x", "kontekst": [{"klocek": "trend", "interwal": "D"}],
        "sygnal": {"klocek": "rsi2", "interwal": "H1"}, "potwierdzenie": [],
        "waznosc": {"swiece": 4, "interwal": "H1"}, "godziny": [], **zmiany,
    }  # fmt: skip


@pytest.mark.parametrize("wlasny", [{"sl": SL}, {"tp": TP}, {"sl": SL, "tp": TP}, {}])
def test_plan_nie_liczy_dwa_razy_tego_samego(wlasny):
    """Changes of a setting that did nothing used up the limit and raised the trial counter for good."""
    d = strategia(**wlasny)
    o = osie(d, SZABLONY["wszystko"], dostepne=frozenset(REJESTR))
    plan = siatka.uloz([d], [o], ("EURUSD",), pary_osobno=False, limit=600, ziarno=0)
    assert len(plan) == 600
    assert len({skutek(k.definicja) for k in plan}) == 600
    if "sl" in wlasny:
        z_sl = [k for k in plan if "sygnal.ustawienia.sl_atr" in k.zmiany]
        assert all(k.definicja["sl"]["typ"] == "sygnal" for k in z_sl), "tylko tam to ustawienie działa"


def test_zmiana_bez_skutku_nie_wchodzi_do_planu_sama():
    d = strategia(sl=SL)
    wybor = {"sygnal.ustawienia.sl_atr": [0, 1, 2]}
    o = osie(d, SZABLONY["ustawienia"], dostepne=frozenset(REJESTR), wybor=wybor)
    plan = siatka.uloz([d], [o], ("EURUSD",), pary_osobno=False, limit=99, ziarno=0)
    assert [k.opis for k in plan] == ["bez zmian"]


def test_bezczynne_wymienia_drogi_ustawien():
    d = wczytaj(strategia(sl=SL, potwierdzenie=[{"klocek": "struktura", "interwal": "H1", "ustawienia": {"rodzaj": "bos"}}])).slownik()  # fmt: skip
    assert bezczynne(d) == {"sygnal.ustawienia.sl_atr", "potwierdzenie.0.ustawienia.okno", "potwierdzenie.0.ustawienia.min_rr"}  # fmt: skip
    assert set(CEL_KTORY_ODSIEWA) == {
        k for k in REJESTR if {"cel", "min_rr"} <= REJESTR[k].ustawienia().keys()
    }
