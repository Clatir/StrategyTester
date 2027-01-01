"""Positions held for weeks: in the engine, in random entries, in statistics and in the choice of variants."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen, plasko
from test_losowe import policz
from test_silnik_reczne import bieg, jedna, zlec

from tester import badanie, cli, protokol
from tester import statystyka as st
from tester.badanie import Ustawienia, przerwa, rozwin
from tester.czas import lokalny, numer_tygodnia_fx, z_ny
from tester.klocki import REJESTR
from tester.pracownik import tygodni_razem
from tester.przebieg import Zakres, policz_pare
from tester.sejf import skrot_definicji
from tester.silnik import Koszty, Tasma, Trzymanie, Zlecenia
from tester.silnik import losowe as modul
from tester.silnik.stale import NIGDY
from tester.strategia import Rynek, ZlaStrategia, opisz, wczytaj, zbuduj
from tester.swiece import zloz

REPO = Path(__file__).parent.parent
OD = z_ny("2020-01-05 17:00")
MIESIAC = Trzymanie(20, True)


def definicja(nr):
    return json.loads(next((REPO / "strategie").glob(f"{nr}-*.json")).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 500, 8, krok=0.0002)


# --- engine


def test_pozycja_przez_weekend_placi_swap_i_konczy_sie_po_dniach():
    # Friday 15:00 to the next Friday, market closed from 17:00 on Friday to 17:00 on Sunday.
    od = z_ny("2024-03-15 15:00")
    minuty = [*range(120), *range(3000, 3000 + 5 * 1440)]
    d = m1_z_cen(od, plasko(1.1, len(minuty)), minuty=minuty)
    z = zlec(od=od, sl=1.0900, tp1=1.2)
    assert jedna(bieg(d, z)).powod_tekst(0) == "weekend"
    w = jedna(bieg(d, z, trzymanie=Trzymanie(3, True)))
    assert w.powod_tekst(0) == "czas" and w.wyjscie_t[0] == od + 3 * 86400
    # Friday 17:00 and nothing for the weekend: one night of half a pip on a risk of 101.5 pips.
    assert w.koszt_swap[0] == pytest.approx(0.5 / 101.5)
    # The longest trade has to end, with a day to spare, before the data do.
    assert not len(bieg(d, z, trzymanie=Trzymanie(7, True)))


def test_po_tp1_sl_reszty_na_cenie_wejscia():
    # Entry 1.10015; TP1 at 1.1020 takes half, then the price comes back below the entry.
    d = m1_z_cen(z_ny("2024-03-12 09:00"), [*plasko(1.1, 2), (1.1, 1.1021, 1.1, 1.102), (1.102, 1.102, 1.0995, 1.0995), *plasko(1.0995, 5)])  # fmt: skip
    z = zlec(sl=1.0990, tp1=1.1020, tp2=1.1040, udzial1=0.5)
    w = jedna(bieg(d, {**z, "na_zero": 1}))
    assert w.wyjscie[0] == pytest.approx(1.10015 - 0.00005) and w.r[0] == pytest.approx(
        (18.5 - 0.5) / 2 / 11.5
    )
    assert not len(bieg(d, z)), "bez tego pozycja trwa do końca danych"
    # In the minute of TP1 itself the old stop still holds: what came first is unknown.
    d = m1_z_cen(z_ny("2024-03-12 09:00"), [*plasko(1.1, 2), (1.1, 1.1021, 1.1, 1.102), *plasko(1.102, 2)])
    assert not len(bieg(d, {**z, "na_zero": 1}))


# --- strategy


def test_dawne_strategie_maja_dawne_odciski():
    """The first study is written down under this fingerprint; new settings may not change it."""
    skrot = protokol.wczytaj(REPO / "strategie").skrot
    assert skrot in (REPO / "docs/protokol.md").read_text(encoding="utf-8")
    d = wczytaj(definicja("6.1")).slownik()
    assert "trzymanie" not in d and "kanal_wyjscia" not in d["sygnal"]["ustawienia"]
    inne = {**d, "sygnal": {**d["sygnal"], "ustawienia": {**d["sygnal"]["ustawienia"], "kanal_wyjscia": 11}}}
    assert skrot_definicji(wczytaj(inne).slownik()) != skrot_definicji(d)
    inne = {**d, "trzymanie": {"dni": 5, "weekend": True}}
    assert skrot_definicji(wczytaj(inne).slownik()) != skrot_definicji(d)


@pytest.mark.parametrize("zle", [5, {"dni": 5}, {"dni": 6, "weekend": False}, {"dni": 61, "weekend": True}, {"dni": 1.5, "weekend": True}, {"dni": 0, "weekend": True}, {"dni": 5, "weekend": 1}])  # fmt: skip
def test_zle_trzymanie_ma_komunikat(zle):
    with pytest.raises(ZlaStrategia, match="Trzymanie"):
        wczytaj({**definicja("6.1"), "trzymanie": zle})


@pytest.mark.parametrize(("n", "slowo"), [(1, "dniu"), (2, "dniach"), (4, "dniach")])
def test_opis_odmienia_dni_trzymania(n, slowo):
    d = {**definicja("9.4"), "trzymanie": {"dni": n, "weekend": False}}
    assert f"Zamykam ją też po {n} {slowo}." in opisz(wczytaj(d))
    d["trzymanie"]["weekend"] = True
    assert f"najdłużej {n} {'dzień' if n == 1 else 'dni'}." in opisz(wczytaj(d))


def test_opis_mowi_jak_dlugo_trwa_pozycja():
    assert "także przez weekend, najdłużej 60 dni" in opisz(wczytaj(definicja("9.1")))
    assert "W piątek o 16:00" in opisz(wczytaj(definicja("9.4")))
    assert "gdy kontekst przestaje być spełniony" in opisz(wczytaj(definicja("9.1")))
    with pytest.raises(ZlaStrategia, match="musi mieć kontekst"):
        wczytaj(
            {
                **definicja("9.6"),
                "kontekst": [],
                "potwierdzenie": [{"klocek": "objecie", "interwal": "M5"}],
                "tp": {"typ": "kontekst"},
            }
        )


def test_wyjscie_z_koncem_kontekstu(dane):
    d = definicja("9.1")
    d["kontekst"][0]["ustawienia"] = {"krotki": 5, "sredni": 10, "dlugi": 20}
    s = wczytaj(d)
    w = policz_pare(s, dane, Koszty())
    x = w.transakcje
    na_sygnal = [i for i in range(len(x)) if x.powod_tekst(i) == "sygnał wyjścia"]
    assert len(na_sygnal) > 10
    z = zbuduj(s, Rynek(dane)).konteksty[0]
    for i in na_sygnal:
        trwa = (z.kier == x.kier[i]) & (z.znane <= x.wejscie_t[i]) & (z.niewazne > x.wejscie_t[i])
        assert trwa.sum() == 1
        koniec = z.niewazne[trwa][0]
        assert x.wyjscie_t[i] == dane.t[np.searchsorted(dane.t, koniec)]
    assert not np.isfinite(x.tp1).any()


def test_dwa_konteksty_koncza_pozycje_gdy_konczy_sie_pierwszy(dane):
    from tester.klocki.baza import zdarzenia
    from tester.strategia import _koniec_kontekstu

    t = OD + 3600 * np.arange(10)
    a = zdarzenia(t[[1, 5]], np.array([1, 1]), niewazne=np.array([t[4], NIGDY]))
    b = zdarzenia(t[[2, 2]], np.array([1, -1]), niewazne=np.array([t[7], t[3]]))
    w = _koniec_kontekstu((a, b), dane)

    def trwa(kolumna):
        j = np.searchsorted(w.znane, t, side="right") - 1
        return (~kolumna[j]).tolist()

    assert trwa(w.long) == [False, False, True, True, False, True, True, False, False, False]
    assert not any(trwa(w.short)), "short ma tylko jeden z dwóch kontekstów"


def test_kanal_wyjscia_donchiana(dane):
    k, s = REJESTR["donchian"], zloz(dane, "H4")
    w = k.wyjscia(s, k.ustawienia({"kanal_wyjscia": 30}))
    assert np.array_equal(w.sl_long[29:], [s.l[i - 29 : i + 1].min() for i in range(29, len(s))])
    assert np.isnan(w.sl_long[:29]).all()
    domyslne = k.wyjscia(s, k.ustawienia({}))
    assert np.array_equal(domyslne.sl_short[9:], [s.h[i - 9 : i + 1].max() for i in range(9, len(s))])


# --- random entries


@pytest.fixture(scope="module")
def dlugie(dane):
    d = definicja("9.2")
    s = replace(wczytaj(d), kontekst=(), trzymanie=MIESIAC)
    return s, policz_pare(s, dane, Koszty())


def test_losowe_z_tej_samej_minuty_daje_wynik_silnika(dane):
    """Over weekends, with the stop moved to the entry, both ways of computing have to agree."""
    s = replace(wczytaj(definicja("9.6")), kontekst=(), godziny=(), trzymanie=Trzymanie(10, True))
    s.sygnal.ustawienia.update(poziomy="nie", polowa=33.3, wejscie="zamkniecie")
    w = policz_pare(s, dane, Koszty())
    x, z = w.transakcje, w.plan.zlecenia
    assert len(x) > 40 and (x.wyjscie1_t > 0).sum() > 10 and z.na_zero.all()
    assert (numer_tygodnia_fx(x.wyjscie_t) > numer_tygodnia_fx(x.wejscie_t)).any()
    maski = {k: np.isin(dane.t, x.wejscie_t[x.kier == k]) for k in (1, -1)}
    r = policz(dane, s, w, maski=maski, ile=400, na_zero=z.na_zero[x.zlecenie], trzymanie=s.trzymanie)
    for i in range(len(x)):
        assert np.isclose(r[i], x.r[i], atol=1e-9).any()


def test_losowe_z_kontekstem_trzymaja_tyle_ile_trzymalaby_prawdziwa(dane, monkeypatch):
    d = definicja("9.1")
    d["kontekst"][0]["ustawienia"] = {"krotki": 5, "sredni": 10, "dlugi": 20}
    s = wczytaj(d)
    w = policz_pare(s, dane, Koszty())
    x = w.transakcje
    zebrane = {}

    def podejrzyj(m, *a):
        zebrane.update(m=m, maks=a[7])
        return m * 0.0

    monkeypatch.setattr(modul, "_policz", podejrzyj)
    policz(dane, s, w, na_czas=True, trzymanie=s.trzymanie, blok=tygodni_razem(s.trzymanie))
    i = [j for j in range(len(x)) if x.powod_tekst(j) == "sygnał wyjścia"]
    # A context that ends when the market closes for the weekend is acted on two days later.
    spoznienie = (x.wyjscie_t - x.wejscie_t)[i] - zebrane["maks"][i]
    assert set(np.unique(spoznienie)) <= {0, 48 * 3600}
    # Their direction does not depend on the context: about half of the entries are against it.
    wy, t = w.plan.wyjscia, dane.t[zebrane["m"]]
    j = np.searchsorted(wy.znane, t, side="right") - 1
    przeciw = np.where(x.kier[:, None] > 0, wy.long[j], wy.short[j])
    assert 0.3 < przeciw.mean() < 0.8


def test_tygodnie_z_jednego_bloku_ida_razem():
    od, do = OD, OD + 400 * 7 * 86400
    t = OD + 7 * 86400 * np.arange(0, 400, 1) + 3 * 86400
    m = modul._inne_tygodnie(t, od, do, 200, 1, blok=6)
    krok = np.rint(np.diff(m, axis=0) / (7 * 86400))
    assert (krok == 1).all(axis=1).sum() >= 399 - 67
    assert (m >= lokalny(np.array([od]))).all() and (m < lokalny(np.array([do]))).all()
    assert np.array_equal(
        modul._inne_tygodnie(t, od, do, 50, 1), modul._inne_tygodnie(t, od, do, 50, 1, blok=1)
    )


# --- statistics and the study


def test_seria_poszerza_przedzial_tylko_gdy_tygodnie_sa_zalezne():
    g = np.random.default_rng(0)
    t = np.arange(420)
    niezalezne, zalezne = g.standard_normal(420), np.convolve(g.standard_normal(428), np.ones(9) / 3, "valid")

    def szer(x, seria):
        n = st.bootstrap(x, t, 0, 419, probki=20_000, seria=seria)
        return n.do - n.od

    assert szer(niezalezne, 18) == pytest.approx(szer(niezalezne, 1), rel=0.2)
    assert szer(zalezne, 18) > 1.8 * szer(zalezne, 1)
    a = st.roznica((zalezne, t), (zalezne - 0.1, t), 0, 419, probki=20_000, seria=18)
    assert a.srednia == pytest.approx(0.1) and a.do - a.od < 0.01


def test_z_dlugiej_i_krotkiej_serii_liczy_sie_ostrozniejsza():
    """18-week runs leave some 23 independent pieces, so alone they give a too small p too often."""
    g, t = np.random.default_rng(3), np.arange(419)
    for _ in range(6):
        x = np.convolve(g.standard_normal(424), np.ones(6) / 2.4, "valid") + 0.35
        suma, ile = st._sumy(x, t, 0, 418)
        osobno = [
            st._przedzial(st._srednie(st._losuj_seriami(419, 20_000, 0, s), suma, ile)) for s in (18, 4.0)
        ]
        n = st.bootstrap(x, t, 0, 418, probki=20_000, seria=18)
        assert (n.od, n.do, n.p) == tuple(
            f(z) for f, z in zip((min, max, max), zip(*osobno, strict=True), strict=True)
        )
    # A strategy closed on Friday is judged exactly as in the first study.
    n = st.bootstrap(x, t, 0, 418, probki=20_000)
    assert (n.od, n.do, n.p) == st._przedzial(st._srednie(st._losuj_tygodnie(419, 20_000, 0), suma, ile))


@pytest.fixture
def u():
    return Ustawienia(Zakres(("EURUSD",), OD, OD + 86400), ((OD, OD + 86400),))


def test_przerwa_przed_oknem_jest_dluzsza_niz_najdluzsza_transakcja(u):
    dni = {nr: przerwa(rozwin(definicja(nr)), u) / 86400 for nr in ("5.4", "9.5", "9.1")}
    assert dni == {"5.4": 7, "9.5": 22, "9.1": 62}
    assert [tygodni_razem(wczytaj(definicja(nr)).trzymanie) for nr in ("5.4", "9.5", "9.1")] == [1, 6, 18]


def test_runda_liczy_wczesniejsze_strategie_i_ma_wlasny_skrot():
    p = protokol.wczytaj(REPO / "strategie", "runda-1.json")
    pierwsze = protokol.wczytaj(REPO / "strategie")
    assert p.ustawienia.wczesniej == len(pierwsze.badane) == 27 and p.skrot != pierwsze.skrot
    assert p.ustawienia.zakres == pierwsze.ustawienia.zakres and p.ustawienia.okna == pierwsze.ustawienia.okna
    assert len(p.badane) <= 10 and sum(len(b.warianty) for b in p.badane) == 34


def test_wczesniejsze_strategie_podnosza_prog(tmp_path):
    from test_badanie import DO, zrodlo
    from test_badanie import OD as START
    from test_badanie import definicja as prosta

    from tester.licznik import Licznik

    u = Ustawienia(Zakres(("AUDUSD", "EURUSD"), START, DO), badanie.okna_lat(START, DO, 2019), ile_losowych=50, straznik=False, wklad=False)  # fmt: skip
    b, l = [rozwin(prosta(), [])], Licznik(tmp_path)
    w = [
        badanie.zbadaj(
            b, x, badanie.Liczenie(x, zrodlo, licznik=l, dane="syntetyczne", folder=tmp_path / "c")
        )
        for x in (u, replace(u, wczesniej=27))
    ]
    assert [x["rodzina"] for x in w] == [1, 28]
    p = w[0]["strategie"][0]["przedzial"]["p"]
    assert w[1]["strategie"][0]["p_holm"] == pytest.approx(min(1.0, 28 * p))


def test_sejf_nie_dla_strategii_z_rundy(capsys):
    for co in ("--sejf", "--zamroz"):
        assert cli.main(["badanie", "--repo", str(REPO), "--runda", "1", co]) == 2
        assert "tylko dla strategii z pierwszego badania" in capsys.readouterr().err


def test_puste_zlecenia_maja_pole_na_zero():
    assert len(Zlecenia.z_listy([]).na_zero) == 0
    d = m1_z_cen(OD + 86400, plasko(1.1, 5))
    assert not len(bieg(d)) and len(Tasma.z(d).dane) == 5
