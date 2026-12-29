"""Later settings of `wymiatanie` and `luka`: ICT ranges and targets, the hour of a gap, entry at its inversion."""

import datetime as dt
import hashlib
import json
from dataclasses import replace

import numpy as np
import pytest
import test_plynnosc as wzorce
from pomoc import bladzenie, godzina
from test_harmoniczne import OD
from test_plynnosc import LUKA, POWROT, WYMIATA, ZUPA, a14, cena, dni, swiece, w_dniu
from test_price_action import zdarzenia
from warianty_ict_a import WARIANTY

from tester import czas, sciezki
from tester.badanie import rozwin
from tester.klocki import REJESTR, plynnosc
from tester.klocki.narzedzia import BUFOR, NIGDY, ZA_BLISKO, atr
from tester.sejf import skrot_definicji
from tester.silnik.stale import CENA, R
from tester.strategia import opisz, wczytaj
from tester.swiece import zloz

P = 1e-4
ZEBRANA, BLISKI = "druga strona zakresu już zebrana", "cel w zakresie za blisko"

# --- old strategies stay what they were ---

# Fingerprints of every version of a strategy, joined, from before these settings existed.
ODCISKI = {
    "5.1": "da64e2c621cb", "5.2": "fe30e1590861", "5.3": "f5279ba6207a", "5.4": "044dfe050124",
    "6.1": "89e71ec8daaf", "6.2": "622f15f1c58c", "6.3": "f5d638b3ec24", "6.4": "936371f8d712",
    "6.5": "9ad8c792bd60", "6.6": "82276e7a380a", "7.1": "88121b97045a", "7.2": "5f5cef78aedd",
    "7.3": "b3badff20a5c", "7.4": "3a4a7fea8dbf", "7.5": "3c661727c8dd", "7.6": "7aaf65297b17",
    "7.7": "e9504ad32cc4", "7.8": "7af8ece69617", "7.9": "8f1f9f84eb29", "7.10": "d9b394ea0669",
    "7.11": "5bb31a5bc0f0", "7.12": "cf056a50b21d", "7.13": "45a796d2fc27", "7.14": "c940bcf8fa95",
    "7.15": "6687e78ed406", "7.16": "cd7e6e8fb787", "7.17": "235d12fa0e25", "8.1": "e24bb3bab03a",
    "8.2": "f848ca77baec", "8.3": "cd7346797f6f", "8.4": "6f7c28a4547e", "8.5": "00287ecbb7e8",
    "8.6": "c7efa672df85", "8.7": "67c04f7a5542", "8.8": "d8e70191832b", "9.1": "ab39c4f86721",
    "9.2": "33cadc60577a", "9.3": "65e52a3a9f64", "9.4": "a168a9f5e9f9", "9.5": "e8062ccd2855",
    "9.6": "26558e6f80fc", "9.7": "6e8982c74125", "9.8": "6572c215050b", "10.1": "d1e41eaba6fb",
    "10.2": "5fe193794ab7", "10.3": "ee24da508c34", "10.4": "cea88ec8a483", "11.1": "d34151842ec0",
    "11.2": "fcb4f731e342", "11.3": "1f115648d7d7", "11.4": "770ffab7c082",
}  # fmt: skip


def test_dawne_strategie_maja_dawne_odciski():
    pliki = {p.name.split("-")[0]: p for p in sciezki.wbudowane().glob("[0-9]*.json")}
    jest = {}
    for nr in ODCISKI:
        b = rozwin(json.loads(pliki[nr].read_text(encoding="utf-8")))
        jest[nr] = hashlib.sha256("".join(map(skrot_definicji, b.warianty)).encode()).hexdigest()[:12]
    assert jest == ODCISKI


@pytest.mark.parametrize("klocek", ["wymiatanie", "luka"])
def test_nowe_ustawienie_zostaje_w_definicji_tylko_gdy_cos_zmienia(klocek):
    k = REJESTR[klocek]
    nowe = {p.klucz for p in k.parametry if p.dodany}
    assert nowe == {"cel", "min_rr"} | ({"odch"} if klocek == "wymiatanie" else {"powstanie"})
    assert not nowe & set(k.zapis(k.ustawienia({})))
    assert k.zapis(k.ustawienia({"min_rr": 3}))["min_rr"] == 3


# --- wymiatanie: two more sources of the level ---

# Hours count from 17:00 New York, so 02:00-05:00 is 9 to 12. The low at 8.5 comes too early to count.
LONDYN = [(8, 1.104), (8.5, 1.098), (8.9, 1.104), (9, 1.104), (10.5, 1.102), (11.9, 1.104), (13, 1.104)]
PO_LONDYNIE = [(13.5, 1.101), (14.2, 1.103), (16, 1.106), (24, 1.105)]


@pytest.mark.parametrize("kier", [1, -1])
def test_wymiatanie_zakresu_londynu(kier):
    m1 = dni(18, kier, d16=[*LONDYN, *PO_LONDYNIE])
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15", zrodlo="londyn"), 16)
    assert list(z.kier) == [kier] and list(z.znane) == [godzina(OD, 24 * 16 + 14)]
    assert z.pkt_c[0, :2] == pytest.approx([1.1 + kier * 0.002, 1.1 + kier * 0.001])
    assert z.sl[0] == pytest.approx(1.1 + kier * 0.001 - kier * 0.1 * a14(zloz(m1, "M15"), z.znane[0]))
    assert (z.tp_typ[0], z.tp1[0]) == (R, 2.0)


def test_zakres_londynu_dziala_tylko_do_konca_doby():
    m1 = dni(
        19,
        d16=[*LONDYN, (16, 1.106), (24, 1.105)],
        d17=[(1.2, 1.105), (1.5, 1.101), (2.2, 1.105), (24, 1.105)],
    )
    assert not len(w_dniu(zdarzenia("wymiatanie", m1, "M15", zrodlo="londyn"), 17))


@pytest.mark.parametrize(("minut", "jest"), [(120, 1), (119, 0)])
def test_dziurawy_zakres_londynu_nie_daje_poziomu(minut, jest):
    m1 = dni(18, d16=[*LONDYN, *PO_LONDYNIE])
    od = godzina(OD, 24 * 16 + 9.5)
    zakres = (m1.t >= godzina(OD, 24 * 16 + 9)) & (m1.t < godzina(OD, 24 * 16 + 12))
    m1 = bez_minut(m1, zakres & ~((m1.t >= od) & (m1.t < od + minut * 60)))
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15", zrodlo="londyn"), 16)) == jest


def bez_minut(m1, zle):
    return replace(m1, **{n: getattr(m1, n)[~zle] for n in ("t", "o", "h", "l", "c", "zakaz")})


def bez_dni(m1, *ktore):
    """Days that did not trade at all: holidays."""
    zle = np.zeros(len(m1), bool)
    for d in ktore:
        zle |= (m1.t >= godzina(OD, 24 * d)) & (m1.t < godzina(OD, 24 * d + 23.99))
    return bez_minut(m1, zle)


# Day 0 is a Tuesday, so days 14 to 18 are one week, and day 19 is the Monday of the next one.
DOLEK = [(10, 1.098), (16, 1.11), (24, 1.105)]
POD_TYDZIEN = [(10, 1.099), (10.5, 1.097), (11.2, 1.099), (16, 1.106), (24, 1.105)]
TYDZIEN = {"zrodlo": "tydzien"}


@pytest.mark.parametrize("kier", [1, -1])
def test_wymiatanie_poprzedniego_tygodnia(kier):
    m1 = dni(24, kier, d16=DOLEK, d20=POD_TYDZIEN)
    z = zdarzenia("wymiatanie", m1, "M15", **TYDZIEN)
    z = z.wybierz(z.znane > godzina(OD, 24 * 19))
    assert list(z.kier) == [kier] and list(z.znane) == [godzina(OD, 24 * 20 + 11)]
    assert z.pkt_c[0, :2] == pytest.approx([1.1 - kier * 0.002, 1.1 - kier * 0.003])
    assert z.pkt_t[0, 0] in (godzina(OD, 24 * 16 + 10), godzina(OD, 24 * 16 + 10) - 60)


def test_poziom_tygodnia_zyje_do_piatku():
    # A week later the level is the low of days 19 to 23, not of days 14 to 18.
    m1 = dni(28, d16=DOLEK, d25=POD_TYDZIEN)
    z = zdarzenia("wymiatanie", m1, "M15", **TYDZIEN, swiec=20)
    z = z.wybierz(z.znane > godzina(OD, 24 * 19))
    assert z.pkt_c[:, 0] == pytest.approx([1.1]) and z.znane[0] > godzina(OD, 24 * 25)
    p = plynnosc._poziomy(m1, *plynnosc.zegar_m1(m1)[:2], REJESTR["wymiatanie"].ustawienia(TYDZIEN))
    # The last one is made of the four days of the current week and waits for its Sunday.
    niedziele = ["2024-03-31 17:00", "2024-04-07 17:00", "2024-04-14 17:00"]
    piatki = ["2024-04-05 17:00", "2024-04-12 17:00", "2024-04-19 17:00"]
    for x in p.values():
        assert [czas.tekst_ny(t) for t in x.od[-3:]] == niedziele
        assert [czas.tekst_ny(t) for t in x.do[-3:]] == piatki


def test_swieto_w_piatek_nie_przesuwa_chwili_w_ktorej_tydzien_jest_znany():
    # Swept on Sunday evening, two hours after the week has become known.
    m1 = dni(24, d16=DOLEK, d19=[(1.5, 1.099), (2, 1.097), (2.7, 1.099), (16, 1.106), (24, 1.105)])
    for swieta in ((), (18,), (14, 18)):
        d = bez_dni(m1, *swieta)
        z = zdarzenia("wymiatanie", d, "M15", **TYDZIEN)
        assert list(z.znane[z.znane > godzina(OD, 24 * 19)]) == [godzina(OD, 24 * 19 + 2.5)], swieta
        p = plynnosc._poziomy(d, *plynnosc.zegar_m1(d)[:2], REJESTR["wymiatanie"].ustawienia(TYDZIEN))
        # Known in advance on Thursday already, so its moment may not come from the last day there is.
        czwartek = d.do(godzina(OD, 24 * 18))
        q = plynnosc._poziomy(
            czwartek, *plynnosc.zegar_m1(czwartek)[:2], REJESTR["wymiatanie"].ustawienia(TYDZIEN)
        )
        assert godzina(OD, 24 * 19) == p[1].od[-2] == q[1].od[-1]


def test_tydzien_z_dwoma_dobami_nie_daje_poziomu():
    m1 = dni(24, d16=DOLEK, d20=POD_TYDZIEN)
    for swieta, jest in (((14, 15), 1), ((14, 15, 18), 0)):
        z = zdarzenia("wymiatanie", bez_dni(m1, *swieta), "M15", **TYDZIEN)
        assert (z.znane > godzina(OD, 24 * 19)).sum() == jest, swieta


def test_szpilka_z_rozszerzonego_spreadu_nie_jest_dolkiem_tygodnia():
    szpilka = [(0.3, 1.105), (0.5, 1.095), (0.7, 1.105)]  # 17:30 New York
    m1 = dni(24, d15=[*szpilka, *wzorce.ZWYKLY], d16=DOLEK, d20=POD_TYDZIEN)
    z = zdarzenia("wymiatanie", m1, "M15", **TYDZIEN)
    assert z.pkt_c[z.znane > godzina(OD, 24 * 19), 0] == pytest.approx([1.098])


def test_powrot_na_cene_nad_dolek_tygodnia_najpozniej_dobe_po_przebiciu():
    # The other levels end with the day, so there "the same day" needs no other limit.
    for powrot, jest in ((10, 1), (12, 0)):
        d20, d21 = (
            [(11, 1.099), (12, 1.097), (24, 1.0972)],
            [(powrot - 1, 1.0972), (powrot, 1.099), (24, 1.105)],
        )
        z = zdarzenia("wymiatanie", dni(24, d16=DOLEK, d20=d20, d21=d21), "M15", **TYDZIEN, powrot="cena")
        assert (z.znane > godzina(OD, 24 * 19)).sum() == jest, powrot


def ny(t):
    return dt.datetime.fromtimestamp(int(t), czas.NY)


def _zakresy_wzorcowe(m1, zrodlo):
    """The same rows as `test_plynnosc._poziomy_wzorcowe`, minute by minute and with a calendar."""
    d = wzorce.Wolno(m1, "D")
    grupy = {}
    if zrodlo == "londyn":
        for i, t in enumerate(m1.t):
            if 2 <= ny(t).hour < 5:
                grupy.setdefault(ny(t).date(), []).append((m1.l[i], m1.h[i]))
        granice = {x: (dt.time(5), x, x) for x in grupy}
        najmniej = 120
    else:
        for i in d.jest:
            dzien = ny(d.s.znane[i]).date()  # a day ends on its own date
            grupy.setdefault(dzien - dt.timedelta(dzien.weekday()), []).append((d.l[i][0], d.h[i][0]))
        granice = {x: (dt.time(17), x + dt.timedelta(6), x + dt.timedelta(11)) for x in grupy}
        najmniej = 3
    w = []
    for x, skraje in grupy.items():
        g, a, b = granice[x]
        od = int(dt.datetime.combine(a, g, czas.NY).timestamp())
        do = int(dt.datetime.combine(b, dt.time(17), czas.NY).timestamp())
        i = np.searchsorted(d.s.znane, od, side="right") - 1
        if len(skraje) >= najmniej:
            strony = {1: min(v[0] for v in skraje), -1: max(v[1] for v in skraje)}
            w.append((od, do, do, d.a[i] if i >= 0 else np.nan, strony))
    return w


@pytest.fixture(scope="module")
def dlugie():
    return bladzenie(OD, 400, 8, krok=0.0002)


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 80, 8, krok=0.0002)


@pytest.mark.parametrize("zrodlo", ["londyn", "tydzien"])
def test_nowe_poziomy_zgadzaja_sie_z_wolnym_wzorcem(dlugie, losowe, zrodlo, monkeypatch):
    monkeypatch.setattr(wzorce, "_poziomy_wzorcowe", _zakresy_wzorcowe)
    wzorce.test_wymiatanie_zgadza_sie_z_wolnym_wzorcem(losowe if zrodlo == "londyn" else dlugie, zrodlo)


# --- wymiatanie: the target on the other side of the same range ---


def crt(*x, kier=1):
    """H4 candles after 14 quiet days and the candle of 17:00-21:00: the first one given is 21:00-01:00."""
    return swiece(
        *[(40, 50, 30, 40)] * 85, *x, (25, 30, 22, 25), (25, 30, 22, 25), przed=0, minuty=240, kier=kier
    )


ZAKRES, POD_ZAKRES = (40, 60, 20, 40), (40, 45, 14, 25)
CRT = {"zrodlo": "swieca", "poziom_z": "H4", "cel": "zakres"}


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize(("odch", "tp"), [(0, 60), (-0.5, 40), (1, 100), (2.5, 160)])
def test_cel_po_drugiej_stronie_swiecy(kier, odch, tp):
    m1 = crt(ZAKRES, POD_ZAKRES, kier=kier)
    s = zloz(m1, "H4")
    z = zdarzenia("wymiatanie", m1, "H4", **CRT, odch=odch)
    assert list(z.kier) == [kier] and ny(z.znane[0]).strftime("%H:%M") == "05:00"
    assert list(z.tp_typ) == [CENA] and z.tp1[0] == cena(tp, kier) and np.isnan(z.limit[0])
    assert z.sl[0] == pytest.approx(1.1 + kier * (14 * P - 0.1 * atr(s.h, s.l, s.c, 14)[86]))


def test_cel_w_zakresie_za_blisko_albo_juz_zebrany():
    # The stop is near 12, so 60 is about 2.7 times the risk away from 25.
    m1 = crt(ZAKRES, POD_ZAKRES)
    assert len(zdarzenia("wymiatanie", m1, "H4", **CRT, min_rr=2.5)) == 1
    z = zdarzenia("wymiatanie", m1, "H4", **CRT, min_rr=3)
    assert not len(z) and z.pominiete[BLISKI] == 1 and z.pominiete[ZEBRANA] == 0
    assert not len(zdarzenia("wymiatanie", crt(ZAKRES, (40, 61, 14, 25)), "H4", **CRT))
    # A stop that is too close is counted once, and as that.
    z = zdarzenia("wymiatanie", m1, "H4", **CRT, min_rr=3, min_sl=50)
    assert not len(z) and (z.pominiete[ZA_BLISKO], z.pominiete[BLISKI]) == (1, 0)


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize("powrot", ["zamkniecie", "cena"])
def test_druga_strona_dnia_musi_czekac_nietknieta(kier, powrot):
    # Yesterday's range is 1.1000 to 1.1100, and the sweep of its low ends about eleven hours into the day.
    ust = {"cel": "zakres", "powrot": powrot, "min_sl": 5}
    for szczyt, jest in ((1.1101, 0), (1.11, 1)):
        m1 = dni(18, kier, d16=[(5, szczyt), *WYMIATA])
        z = zdarzenia("wymiatanie", m1, "M15", **ust)
        assert len(w_dniu(z, 16)) == jest and z.pominiete[ZEBRANA] == 1 - jest
        assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15", powrot=powrot, min_sl=5), 16)) == 1
    # What happens after the event may not matter: price reaches the target.
    m1 = dni(18, kier, d16=[*WYMIATA[:3], (16, 1.112), (24, 1.105)])
    z = w_dniu(zdarzenia("wymiatanie", m1, "M15", **ust), 16)
    assert z.tp1 == pytest.approx([1.11 if kier > 0 else 1.09])


@pytest.mark.parametrize(("minuta", "jest"), [(-60, 0), (0, 1)])
def test_minuta_powrotu_jest_ostatnia_ktora_moze_zebrac_druga_strone(minuta, jest):
    ust = {"powrot": "cena", "min_sl": 5}
    m1 = dni(18, d16=WYMIATA)
    znane = int(w_dniu(zdarzenia("wymiatanie", m1, "M15", **ust), 16).znane[0])
    m1.h[np.searchsorted(m1.t, znane + minuta)] = 1.1101
    assert list(w_dniu(zdarzenia("wymiatanie", m1, "M15", **ust), 16).znane) == [znane]
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "M15", **ust, cel="zakres"), 16)) == jest


def test_szpilka_z_rozszerzonego_spreadu_nie_zbiera_drugiej_strony():
    szpilka = [(0.3, 1.105), (0.5, 1.112), (0.7, 1.105)]
    z = zdarzenia("wymiatanie", dni(18, d16=[*szpilka, *WYMIATA]), "M15", cel="zakres")
    assert w_dniu(z, 16).tp1 == pytest.approx([1.11])


def test_cel_w_zakresie_z_kilku_dni_i_tygodnia():
    # The high of those days can be younger than four sessions: only the level that is swept has to be old.
    m1 = dni(
        28, d22=[(10, 1.098), (16, 1.11), (24, 1.105)], d25=[(10, 1.1), (16, 1.112), (24, 1.105)], d26=ZUPA
    )
    z = zdarzenia("wymiatanie", m1, "H1", zrodlo="n_dni", powrot="cena", cel="zakres")
    assert w_dniu(z, 26).tp1 == pytest.approx([1.112])
    m1 = dni(24, d16=DOLEK, d17=[(10, 1.1), (16, 1.113), (24, 1.105)], d20=POD_TYDZIEN)
    z = zdarzenia("wymiatanie", m1, "M15", **TYDZIEN, cel="zakres", odch=-0.5)
    assert w_dniu(z, 20).tp1 == pytest.approx([(1.098 + 1.113) / 2])


@pytest.mark.parametrize(("szczyt", "jest"), [(1.11, 1), (1.1101, 0)])
def test_druga_strona_czeka_takze_w_dniu_przebicia(szczyt, jest):
    # The level breaks on day 26 and price returns on day 27. Both days could have been to the other side.
    d26, d27 = [(4, szczyt), (10, 1.099), (12, 1.096), (24, 1.097)], [(5, 1.095), (8, 1.099), (24, 1.105)]
    m1 = dni(29, d22=[(10, 1.098), (16, 1.11), (24, 1.105)], d26=d26, d27=d27)
    ust = {"zrodlo": "n_dni", "powrot": "nastepny_dzien"}
    assert len(w_dniu(zdarzenia("wymiatanie", m1, "H1", **ust), 27)) == 1
    z = w_dniu(zdarzenia("wymiatanie", m1, "H1", **ust, cel="zakres"), 27)
    assert z.tp1 == pytest.approx([1.11] * jest)


def test_swing_nie_ma_drugiej_strony():
    k = REJESTR["wymiatanie"]
    with pytest.raises(ValueError, match="swing"):
        k.ustawienia({"zrodlo": "swing", "cel": "zakres"})
    assert k.ustawienia({"zrodlo": "swing", "odch": 1, "min_rr": 3})["cel"] == "ryzyko"


@pytest.mark.parametrize("powrot", ["zamkniecie", "cena"])
@pytest.mark.parametrize("zrodlo", ["dzien", "asia", "londyn", "swieca", "tydzien"])
def test_cel_w_zakresie_zgadza_sie_z_wolnym_wzorcem(losowe, zrodlo, powrot):
    """From the same events with TP at 2R: which of them stay, and where their target is."""
    m1, m = losowe, czas.minuta_doby(losowe.t)
    spokojna = (m < 16 * 60 + 45) | (m >= 18 * 60)
    zakresy = (_zakresy_wzorcowe if zrodlo in ("londyn", "tydzien") else wzorce._poziomy_wzorcowe)(m1, zrodlo)
    ust = {"zrodlo": zrodlo, "powrot": powrot, "min_sl": 0, "maks_gl": 2}
    podstawa = zdarzenia("wymiatanie", m1, "M15", **ust)
    for odch, min_rr in ((-0.5, 0.5), (0, 1), (1, 4)):
        oczekiwane, zebrane, bliskie = [], 0, 0
        for a in range(len(podstawa)):
            t, k, sl = int(podstawa.znane[a]), int(podstawa.kier[a]), podstawa.sl[a]
            poziom, _, wejscie = podstawa.pkt_c[a]
            # Levels of one source follow each other, so the last one known at the extreme is the swept one.
            od, *_, strony = [x for x in zakresy if x[0] <= podstawa.pkt_t[a, 1]][-1]
            assert strony[k] == poziom
            druga = strony[-k]
            minuty = (m1.t >= od) & (m1.t < t) & spokojna
            if (k * ((m1.h if k > 0 else m1.l)[minuty] - druga) > 1e-9).any():
                zebrane += 1
                continue
            tp = druga + k * odch * abs(druga - poziom)
            if k * (tp - wejscie) < min_rr * abs(wejscie - sl) - 1e-9:
                bliskie += 1
                continue
            oczekiwane.append((t, k, round(sl, 9), round(tp, 9)))
        z = zdarzenia("wymiatanie", m1, "M15", **ust, cel="zakres", odch=odch, min_rr=min_rr)
        assert [(int(t), int(k), round(x, 9), round(y, 9)) for t, k, x, y in zip(z.znane, z.kier, z.sl, z.tp1, strict=True)] == oczekiwane  # fmt: skip
        assert (z.pominiete[ZEBRANA], z.pominiete[BLISKI]) == (zebrane, bliskie)
        assert len(oczekiwane) >= (3 if zrodlo == "tydzien" else 10)


# --- luka: the hour in which it was made ---


def o_godzinie(tekst):
    """How many quiet M5 candles come before that hour of the first day."""
    g, m = map(int, tekst.split(":"))
    return ((g - 17) % 24 * 60 + m) // 5


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize(
    ("pierwsza", "jest"),
    [
        ("09:55", 1), ("09:50", 0), ("10:45", 1), ("10:50", 0),  # the candle before the hour may be the first
        ("02:55", 1), ("03:45", 1), ("03:50", 0), ("13:55", 1), ("14:45", 1), ("14:50", 0), ("08:55", 0), ("01:55", 0),
    ],
)  # fmt: skip
def test_luka_z_godziny_silver_bullet(pierwsza, jest, kier):
    m1 = swiece(*LUKA, *POWROT, przed=o_godzinie(pierwsza), minuty=5, kier=kier)
    assert ny(zloz(m1, "M5").t[o_godzinie(pierwsza)]).strftime("%H:%M") == pierwsza
    zawsze = zdarzenia("luka", m1, "M5", min_sl=0)
    assert list(zawsze.kier) == [kier]
    for powstanie in ("sb", "sb_pierwsza"):
        z = zdarzenia("luka", m1, "M5", min_sl=0, powstanie=powstanie)
        assert list(z.znane) == list(zawsze.znane)[:jest] and list(z.limit) == list(zawsze.limit)[:jest]


def test_powrot_do_luki_moze_przyjsc_po_godzinie_silver_bullet():
    m1 = swiece(*LUKA, *[(35, 38, 30, 35)] * 10, *POWROT, przed=o_godzinie("10:40"), minuty=5)
    z = zdarzenia("luka", m1, "M5", min_sl=0, powstanie="sb")
    assert [ny(t).strftime("%H:%M") for t in z.znane] == ["11:52"]


# Two gaps up, 5 to 20 and 38 to 50, then one down, 70 to 60. Price touches 50, 20 and at the end 60.
TRZY_LUKI = [
    *LUKA, (35, 38, 30, 36), (36, 70, 35, 68), (68, 80, 50, 75), (75, 77, 70, 74), (74, 75, 45, 46), (46, 60, 15, 18),
    (18, 65, 17, 62),
]  # fmt: skip


@pytest.mark.parametrize("kier", [1, -1])
def test_tylko_pierwsza_luka_w_godzinie_osobno_na_strone(kier):
    m1 = swiece(*TRZY_LUKI, przed=o_godzinie("10:00"), minuty=5, kier=kier)

    def limity(m1, **p):
        z = zdarzenia("luka", m1, "M5", min_sl=0, **p)
        return [(int(k) * kier, round(kier * (x - 1.1) / P, 6)) for k, x in zip(z.kier, z.limit, strict=True)]

    assert limity(m1) == limity(m1, powstanie="sb") == [(1, 50), (1, 20), (-1, 60)]
    assert limity(m1, powstanie="sb_pierwsza") == [(1, 20), (-1, 60)]
    # A gap of 2 pips is below the threshold, so it is not the first one either.
    za_mala = [*TRZY_LUKI[:2], (28, 40, 7, 35), *TRZY_LUKI[3:]]
    m1 = swiece(*za_mala, przed=o_godzinie("10:00"), minuty=5, kier=kier)
    assert limity(m1, powstanie="sb_pierwsza") == [(1, 50), (-1, 60)]
    # The first gap closes before the hour, so the first one inside it is the second.
    m1 = swiece(*TRZY_LUKI, przed=o_godzinie("09:45"), minuty=5, kier=kier)
    assert limity(m1, powstanie="sb_pierwsza") == [(1, 50), (-1, 60)]


@pytest.mark.parametrize("interwal", ["M5", "M15", "M30", "H1"])
def test_godziny_powstania_zgadzaja_sie_z_wolnym_wzorcem(losowe, interwal):
    w = wzorce.Wolno(losowe, interwal)
    s = w.s
    sb, pierwsze = [], []
    for k in (1, -1):
        byly = set()
        for i, blisko, daleko in wzorce._luki_wzorcowe(w, k):
            a, b = ny(s.t[i - 1]), ny(s.znane[i] - 1)
            if a.hour not in (3, 10, 14) or (a.date(), a.hour) != (b.date(), b.hour):
                continue
            do = int(czas.dodaj_minuty_rynku(s.znane[i : i + 1], 24 * int(s.znane[0] - s.t[0]) // 60)[0])
            t = wzorce._powrot_wzorcowy(w, losowe, k, int(s.znane[i]), do, blisko, daleko, i)
            sl = k * min(k * w.zle(k)[i - 2][0], k * w.zle(k)[i - 1][0]) - k * BUFOR * w.a[i]
            wiersz = (t, k, round(blisko, 9), round(sl, 9))
            if t:
                sb.append(wiersz)
            if (a.date(), a.hour) not in byly and t:
                pierwsze.append(wiersz)
            byly.add((a.date(), a.hour))
    for powstanie, wzor in (("sb", sb), ("sb_pierwsza", pierwsze)):
        z = zdarzenia("luka", losowe, interwal, min_sl=0, powstanie=powstanie)
        assert sorted((int(t), int(k), round(x, 9), round(y, 9)) for t, k, x, y in zip(z.znane, z.kier, z.limit, z.sl, strict=True)) == sorted(wzor)  # fmt: skip
    if interwal == "H1":
        assert not sb  # two candles do not fit in an hour
    else:
        assert len(sb) >= 5
    if interwal == "M5":
        assert len(sb) > len(pierwsze)


# --- luka: entry at the close that inverts it ---

PRZEBICIE = {"rodzaj": "odwrocona", "wejscie": "przebicie"}


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize(("korpus", "jest"), [(0.9, 0), (1.0, 1)])
def test_wejscie_na_zamknieciu_ktore_odwrocilo_luke(kier, korpus, jest):
    s = zloz(swiece(*LUKA), "H1")
    a = atr(s.h, s.l, s.c, 14)[32] / P  # the last ATR known before the candle
    o = 3 + korpus * a
    m1 = swiece(*LUKA, (o, o + 1, 2, 3), (3, 6, -40, -38), kier=kier)
    s = zloz(m1, "H1")
    z = zdarzenia("luka", m1, **PRZEBICIE, min_sl=0)
    # The stronger candle after it is no longer the one that inverts the gap.
    assert list(z.znane) == [s.znane[33]] * jest
    if jest:
        assert list(z.kier) == [-kier] and np.isnan(z.limit[0]) and z.tp_typ[0] == R
        assert sorted([z.strefa_od[0], z.strefa_do[0]]) == sorted([cena(5, kier), cena(20, kier)], key=lambda x: x.expected)  # fmt: skip
        b = atr(s.h, s.l, s.c, 14)[33]
        assert z.sl[0] == pytest.approx(1.1 + kier * (40 * P + 0.1 * b))
        assert z.punkty[-1] == "przebicie luki" and z.pkt_c[0, -1] == cena(3, kier)
        z = zdarzenia("luka", m1, **PRZEBICIE, min_sl=0, sl="strefa")
        assert z.sl[0] == pytest.approx(1.1 + kier * (20 * P + 0.1 * b))
        # The distance to the stop is measured from that close: from 3 to a bit over 20.
        assert len(zdarzenia("luka", m1, **PRZEBICIE, min_sl=17, sl="strefa")) == 1
        assert not len(zdarzenia("luka", m1, **PRZEBICIE, min_sl=20, sl="strefa"))


def test_przebicie_ginie_po_zamknieciu_z_powrotem_nad_luka():
    # The inversion leaves a gap of its own, from 20 to 10, which the last candle inverts back.
    m1 = swiece(*LUKA, (35, 36, -3, -2), (-2, 10, -4, 8), (8, 24, 6, 22))
    s, z = zloz(m1, "H1"), zdarzenia("luka", m1, **PRZEBICIE)
    assert list(z.kier) == [-1, 1] and list(z.znane) == [s.znane[33], s.znane[35]]
    assert z.niewazne[0] == s.znane[35]


@pytest.mark.parametrize(("przed", "godzina", "jest"), [(44, 16, 1), (45, 17, 0)])
def test_godzina_szerokiego_spreadu_nie_odwraca_luki(przed, godzina, jest):
    m1 = swiece(*LUKA, (35, 36, 2, 3), (3, 4, -40, -38), przed=przed)
    s, z = zloz(m1, "H1"), zdarzenia("luka", m1, **PRZEBICIE, min_sl=0)
    assert czas.tekst_ny(s.t[przed + 3])[-5:] == f"{godzina}:00"
    assert list(z.znane) == [s.znane[przed + 3]] * jest


def test_swieca_ktora_otwarla_sie_za_luka_i_wraca_nie_jest_jej_odwroceniem():
    # The body points the other way, however strong it is.
    m1 = swiece(*LUKA, (-30, 4, -31, 3), (3, 4, -20, -18))
    assert not len(zdarzenia("luka", m1, **PRZEBICIE, min_sl=0))


def test_sprzeczne_ustawienia_luki_maja_komunikat():
    k = REJESTR["luka"]
    with pytest.raises(ValueError, match="odwrócon"):
        k.ustawienia({"wejscie": "przebicie"})
    for x in ("sb", "sb_pierwsza"):
        with pytest.raises(ValueError, match="zwykłą"):
            k.ustawienia({"rodzaj": "odwrocona", "powstanie": x})


# --- luka: target on liquidity ---


@pytest.mark.parametrize("ust", [{}, {"wejscie": "zamkniecie"}, {"rodzaj": "odwrocona"}, PRZEBICIE], ids=str)
def test_cel_luki_na_plynnosci(losowe, ust):
    ust = {**ust, "korpus": 0.5, "min_sl": 0}
    bez = zdarzenia("luka", losowe, "M15", **ust)
    z = zdarzenia("luka", losowe, "M15", **ust, cel="plynnosc", min_rr=1.5)
    # The target itself is checked against another version in test_runda1.py; here only what it is given.
    wzor = plynnosc.z_celem(bez, bez.pkt_c[:, -1], losowe, plynnosc.spokojne(losowe), 1.5)
    assert 10 < len(z) < len(bez) and z.rowne_do(wzor, NIGDY) and z.pominiete == wzor.pominiete
    wejscie = z.pkt_c[:, -1]
    assert (z.tp_typ == CENA).all() and (
        z.kier * (z.tp1 - wejscie) >= 1.5 * z.kier * (wejscie - z.sl) - 1e-9
    ).all()


# --- nothing is known too early, also on candles short enough for the hours of Silver Bullet ---

TYDZIEN_Z_CELEM = {**TYDZIEN, "cel": "zakres", "min_sl": 0, "maks_gl": 5, "swiec": 50}


@pytest.mark.parametrize(
    ("dane", "klocek", "interwal", "p"),
    [
        ("losowe", "wymiatanie", "M5", {"zrodlo": "londyn", "cel": "zakres", "min_sl": 0}),
        ("losowe", "wymiatanie", "H4", {"zrodlo": "swieca", "cel": "zakres", "min_sl": 0, "swiec": 1}),
        ("dlugie", "wymiatanie", "H1", {**TYDZIEN_Z_CELEM, "odch": -0.5, "min_rr": 0.5}),
        ("dlugie", "wymiatanie", "H4", TYDZIEN_Z_CELEM),
        ("dlugie", "wymiatanie", "H1", {"powrot": "nastepny_dzien", "cel": "zakres", "min_gl": 0, "min_sl": 0, "maks_gl": 5}),
        ("dlugie", "wymiatanie", "H1", {"zrodlo": "n_dni", "dni": 5, "powrot": "cena", "maks_gl": 5, "cel": "zakres", "min_sl": 0}),
        ("losowe", "luka", "M5", {"powstanie": "sb", "min_sl": 0}),
        ("losowe", "luka", "M5", {"powstanie": "sb_pierwsza", "min_sl": 0, "cel": "plynnosc"}),
        ("losowe", "luka", "M15", {"powstanie": "sb_pierwsza", "min_sl": 0, "wejscie": "zamkniecie", "korpus": 0.5}),
        ("losowe", "luka", "M5", {**PRZEBICIE, "min_sl": 5}),
        ("losowe", "luka", "H4", {**PRZEBICIE, "cel": "plynnosc", "korpus": 0, "min_rr": 0.5}),
    ],
    ids=lambda x: x if isinstance(x, str) else "-".join(map(str, x.values())),
)  # fmt: skip
def test_nic_nie_przychodzi_przed_czasem(request, dane, klocek, interwal, p):
    dane = request.getfixturevalue(dane)
    assert len(zdarzenia(klocek, dane, interwal, **p)) >= 5
    wzorce.test_na_innych_interwalach_nic_nie_przychodzi_przed_czasem(dane, klocek, interwal, p)


def test_krotkie_dane_nie_przewracaja_nowych_ustawien(losowe):
    # Also from the middle of a week, so that the first one is short.
    sroda = bez_minut(losowe, losowe.t < godzina(OD, 24 * 6 + 5.5))
    for calosc in (losowe, sroda):
        for minut in (0, 1, 15, 45, 60, 180, 6000, 12000):
            m1 = calosc.do(int(calosc.t[0]) + minut * 60)
            assert len(m1) == min(minut, len(m1))
            for klocek, p in WARIANTY:
                for interwal in ("M15", "H1", "D"):
                    z = zdarzenia(klocek, m1, interwal, **p)
                    assert (z.znane <= m1.wiedza_do).all()


# --- description ---


def opis(klocek, **p):
    return opisz(wczytaj({
        "format": 1, "nazwa": "x", "uzasadnienie": "x", "kontekst": [{"klocek": "trend", "interwal": "D"}],
        "sygnal": {"klocek": klocek, "interwal": "M15", "ustawienia": p}, "waznosc": {"swiece": 1, "interwal": "M15"},
    }))  # fmt: skip


@pytest.mark.parametrize(
    ("klocek", "przed", "nowe", "zdanie"),
    [
        ("wymiatanie", {}, {"zrodlo": "londyn"}, "pod dołek zakresu z godzin 02:00–05:00 NY o co najmniej"),
        ("wymiatanie", {}, {"zrodlo": "tydzien"}, "pod dołek poprzedniego tygodnia o co najmniej"),
        ("wymiatanie", {}, {"cel": "zakres"}, "TP: drugi koniec tego samego zakresu, o ile cena jeszcze za niego nie wyszła i jest to co najmniej 1 × ryzyko."),
        ("wymiatanie", {"cel": "zakres"}, {"odch": -0.5}, "TP: połowa tego samego zakresu, o ile cena jeszcze nie wyszła za jego drugi koniec"),
        ("wymiatanie", {"cel": "zakres"}, {"odch": 2.5}, "TP: 2,5 × wysokość zakresu za jego drugim końcem, o ile cena"),
        ("wymiatanie", {"cel": "zakres"}, {"min_rr": 1.5}, "co najmniej 1,5 × ryzyko."),
        ("luka", {}, {"powstanie": "sb"}, "druga i trzecia świeca w tej samej godzinie: 3–4, 10–11 albo 14–15 NY)"),
        ("luka", {"powstanie": "sb"}, {"powstanie": "sb_pierwsza"}, "tylko pierwsza taka luka w tę stronę w każdej z tych godzin)"),
        ("luka", {"rodzaj": "odwrocona"}, PRZEBICIE, "świeca z korpusem co najmniej 1 × ATR(14) zamyka się w stronę transakcji za luką"),
        ("luka", {}, {"cel": "plynnosc"}, "TP: najbliższy nietknięty szczyt dnia albo swingu H4"),
        ("luka", {"cel": "plynnosc"}, {"min_rr": 3}, "co najmniej 3 × ryzyko od wejścia"),
    ],
)  # fmt: skip
def test_opis_mowi_o_nowym_ustawieniu(klocek, przed, nowe, zdanie):
    a, b = opis(klocek, **przed), opis(klocek, **{**przed, **nowe})
    assert zdanie in b and zdanie not in a


def test_kazde_nowe_ustawienie_ma_podpowiedz():
    for k in ("wymiatanie", "luka"):
        assert all(p.podpowiedz for p in REJESTR[k].parametry)
