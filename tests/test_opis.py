"""The description under the editor must say what the engine will really do."""

import json

import numpy as np
import pytest
from pomoc import bladzenie, z_sasiadami

from tester import sciezki
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.narzedzia import ZA_BLISKO
from tester.silnik.stale import CENA
from tester.strategia import Rynek, ZlaStrategia, opisz, wczytaj, zbuduj

SYGNALY = [k for k in REJESTR.values() if "sygnal" in k.role]


@pytest.fixture(scope="module")
def rynek():
    od = z_ny("2020-01-05 17:00")
    return Rynek(z_sasiadami(bladzenie(od, 60, 4), lambda para, i: bladzenie(od, 60, 5 + i, para)))


def definicja(klocek, tp, **ustawienia):
    inny = "H4" if klocek.id != "trend" else "D"
    return {
        "format": 1, "nazwa": "x", "uzasadnienie": "x",
        "kontekst": [{"klocek": "trend", "interwal": inny, "ustawienia": {"szybka": 2, "wolna": 3}}],
        "sygnal": {"klocek": klocek.id, "interwal": "H1", "ustawienia": ustawienia},
        "potwierdzenie": [], "waznosc": {"swiece": 1, "interwal": "H1"}, "godziny": [], "sl": {"typ": "sygnal"}, "tp": tp,
    }  # fmt: skip


@pytest.mark.parametrize("klocek", SYGNALY, ids=lambda k: k.id)
def test_wlasny_tp_wylacza_wyjscia_klocka_takze_w_opisie(klocek, rynek):
    s = wczytaj(definicja(klocek, {"typ": "r", "razy": 2}))
    assert not len(zbuduj(s, rynek).wyjscia.znane)
    assert not any(x in opisz(s) for x in ("idzie za", "przesuwam", "wychodzę,", "wychodzę o"))


@pytest.mark.parametrize("klocek", [k for k in SYGNALY if k.wyjscia], ids=lambda k: k.id)
def test_klocek_mowi_ze_jego_sl_od_poczatku_idzie_za_cena(klocek, rynek):
    """Found from what the block really does, so that a new block cannot forget to say it."""
    for ust in ({}, {"kroczacy": 3}) if klocek.id == "cofniecie" else ({},):
        p, s = klocek.ustawienia(ust), rynek.swiece("H1")
        z, w = klocek.zdarzenia(s, rynek.m1, p), klocek.wyjscia(s, p)
        od_razu = False
        if len(z) and len(w.znane) and (z.sl_typ == CENA).all():
            j = np.searchsorted(w.znane, z.znane, side="right") - 1
            start = np.where(z.kier > 0, w.sl_long[j], w.sl_short[j])
            od_razu = np.mean(z.kier * (start - z.sl) > -1e-9) > 0.5
        assert od_razu == bool(klocek.kroczacy and klocek.kroczacy(p)), ust


@pytest.mark.parametrize("klocek", SYGNALY, ids=lambda k: k.id)
def test_opis_mowi_brak_wtedy_gdy_sygnal_nie_ma_tp(klocek, rynek):
    """Bounds of TP are refused by this word."""
    for p in (
        {},
        *({q.klucz: o} for q in klocek.parametry if isinstance(q.domyslna, str) for o, _ in q.opcje),
    ):
        try:
            s = wczytaj(definicja(klocek, {"typ": "sygnal"}, **p))
        except ZlaStrategia:  # settings that contradict each other
            continue
        z = zbuduj(s, rynek).zlecenia
        if len(z):
            brak = klocek.opis_poziomu("tp", s.sygnal.ustawienia).startswith("brak")
            assert brak == np.isnan(z.tp1).all(), p


@pytest.mark.parametrize("klocek", [k for k in SYGNALY if any(p.klucz == "min_sl" for p in k.parametry)], ids=lambda k: k.id)  # fmt: skip
def test_sygnaly_z_za_bliskim_sl_sa_policzone_i_opisane(klocek, rynek):
    najwiekszy = next(p.maks for p in klocek.parametry if p.klucz == "min_sl")
    bez, z = (wczytaj(definicja(klocek, {"typ": "r", "razy": 2}, min_sl=x)) for x in (0, najwiekszy))
    assert f"bliżej niż {najwiekszy:g} pipsów, nie ma transakcji" in opisz(
        z
    ) and "nie ma transakcji" not in opisz(bez)
    a, b = (zbuduj(s, rynek).lejek for s in (bez, z))
    assert ZA_BLISKO not in a or klocek.id == "pora"
    assert b.get(ZA_BLISKO, 0) >= a["sygnały"] - b["sygnały"] >= 0
    if a["sygnały"]:
        assert b[ZA_BLISKO] > 0


def test_kazda_gotowa_strategia_ma_opis_bez_nawiasow_z_kodu():
    for p in sciezki.wbudowane().glob("[0-9]*.json"):
        assert "{" not in opisz(wczytaj(json.loads(p.read_text(encoding="utf-8"))))
