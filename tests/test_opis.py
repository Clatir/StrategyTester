"""The description under the editor must say what the engine will really do."""

import json

import numpy as np
import pytest
from pomoc import bladzenie, z_sasiadami

from tester import sciezki
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.narzedzia import ZA_BLISKO
from tester.silnik.stale import CENA, R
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


@pytest.mark.parametrize("klocek", SYGNALY, ids=lambda k: k.id)
def test_zarzadzanie_poza_zasiegiem_stalego_tp_jest_bledem(klocek, rynek):
    """Only when the block really puts every TP at the same multiple of the risk."""
    daleko = {"zarzadzanie": {"czesc": {"po": 20, "procent": 50}}}
    for p in (
        {},
        *({q.klucz: o} for q in klocek.parametry if isinstance(q.domyslna, str) for o, _ in q.opcje),
        *({q.klucz: 1.5} for q in klocek.parametry if q.klucz == "tp_r"),
    ):
        d = definicja(klocek, {"typ": "sygnal"}, **p)
        try:
            z = zbuduj(wczytaj(d), rynek).zlecenia
        except ZlaStrategia:  # settings that contradict each other
            continue
        if not len(z):
            continue
        staly = bool((z.tp_typ == R).all() and len(set(z.tp1.tolist())) == 1 and np.isnan(z.tp2).all())
        if not staly:
            wczytaj(d | daleko)
            continue
        with pytest.raises(ZlaStrategia, match=f"a TP jest na {z.tp1[0]:g} × ryzyko".replace(".", ",")):
            wczytaj(d | daleko)
        wczytaj(d | daleko | {"tp": {"typ": "sygnal", "min": 50}})  # TP may go further than that
        wczytaj(d | daleko, ablacja=True)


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


# --- management of the position


def opis(tp=None, klocek="rsi", **x):
    return opisz(wczytaj(definicja(REJESTR[klocek], tp or {"typ": "r", "razy": 4}) | x))


OD_NASTEPNEJ = "Przesunięty SL działa od następnej minuty."
NAJBLIZSZY = "Liczy się ten, który jest najbliżej ceny."


@pytest.mark.parametrize(("zarzadzanie", "zdania", "ile_sl"), [
    ({"czesc": {"po": 1, "procent": 50}}, ["Po zysku 1 × ryzyko zamykam 50% otwartej pozycji, a reszta gra dalej."], 0),
    ({"na_zero": {"po": 1.5, "zapas": 1}}, ["Po zysku 1,5 × ryzyko przesuwam SL na cenę wejścia z zapasem 1 pipsa."], 1),
    ({"na_zero": {"po": 1, "zapas": 2}}, ["przesuwam SL na cenę wejścia z zapasem 2 pipsów."], 1),
    ({"na_zero": {"po": 1, "zapas": 1.5}}, ["przesuwam SL na cenę wejścia z zapasem 1,5 pipsa."], 1),
    ({"na_zero": {"po": 1}}, ["Po zysku 1 × ryzyko przesuwam SL dokładnie na cenę wejścia."], 1),
    ({"kroczacy": {"typ": "r", "razy": 0.5}}, ["Gdy zysk dojdzie do 0,5 × ryzyko, SL podąża za ceną w tej odległości i się nie cofa."], 1),
    ({"kroczacy": {"typ": "swing"}}, ["SL przesuwam za każdy nowy swing z 5 świec H1, jeśli jest bliżej ceny."], 1),
    ({"czesc": {"po": 2, "procent": 30}, "na_zero": {"po": 1, "zapas": 1}, "kroczacy": {"typ": "swing"}},
     ["Po zysku 2 × ryzyko zamykam 30% otwartej pozycji", "na cenę wejścia z zapasem 1 pipsa.", "za każdy nowy swing"], 2),
])  # fmt: skip
def test_opis_zarzadzania(zarzadzanie, zdania, ile_sl):
    t = opis(zarzadzanie=zarzadzanie, sl={"typ": "sygnal", "max": 90})
    gdzie = [t.index(x) for x in ("90 pipsów od wejścia", *zdania, "W piątek o 16:00")]
    assert gdzie == sorted(gdzie)
    assert t.count(OD_NASTEPNEJ) == (ile_sl > 0) and t.count(NAJBLIZSZY) == (ile_sl > 1)


def test_opis_bez_zarzadzania_o_nim_nie_mowi():
    for x in ({}, {"zarzadzanie": None}, {"zarzadzanie": {}}):
        assert not any(y in opis(**x) for y in ("Po zysku", "podąża", "swing z 5", OD_NASTEPNEJ, NAJBLIZSZY))


def test_opis_liczy_tez_sl_ktory_przesuwa_sam_klocek():
    z = {"zarzadzanie": {"na_zero": {"po": 1, "zapas": 1}}}
    assert NAJBLIZSZY in opis({"typ": "sygnal"}, "supertrend", **z)
    assert NAJBLIZSZY not in opis({"typ": "r", "razy": 4}, "supertrend", **z)


# --- equal bounds


def test_rowne_granice_to_dokladna_odleglosc():
    r2, sygnal = {"typ": "r", "razy": 2}, {"typ": "sygnal"}
    rowne = {"min": 50, "max": 50}
    for nazwa, typ in (("SL", sygnal), ("TP", r2)):
        co = nazwa.lower()
        t = opis(**{co: {**typ, **rowne}})
        assert f"{nazwa} jest zawsze dokładnie 50 pipsów od wejścia." in t and "wypada" not in t
        t = opis(**{co: {**typ, **rowne, "poza": "pomin"}})
        assert f"Gdy {nazwa} wypada w innej odległości niż 50 pipsów od wejścia, nie ma transakcji." in t
        for ile, slowo in ((1, "1 pips"), (3, "3 pipsy"), (62.5, "62,5 pipsa")):
            t = opis(**{co: {**typ, "min": ile, "max": ile}})
            assert f"{nazwa} jest zawsze dokładnie {slowo} od wejścia." in t
