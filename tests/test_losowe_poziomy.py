"""Random levels in place of the levels a block has found: the same moments, another price."""

from dataclasses import replace
from itertools import pairwise

import numpy as np
import pytest
from pomoc import bladzenie

from tester import pracownik
from tester.badanie import Liczenie, Ustawienia, _gorsze, rozwin, zbadaj
from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.narzedzia import NA_MIEJSCU, ulamki
from tester.klocki.odwrocenie import okragle_wyjscia
from tester.licznik import Licznik
from tester.pracownik import ILE_POZIOMOW, Praca, Zadanie
from tester.przebieg import Zakres
from tester.silnik.tasma import Tasma
from tester.strategia import Rynek, Warunek, _moneta, wczytaj


def test_ulamki_sa_rowno_rozlozone_i_zawsze_te_same():
    t = 1_600_000_000 + 60 * np.arange(20_000)
    x = ulamki(3, t, np.tile([1, -1], 10_000))
    assert x.min() >= 0 and x.max() < 1 and np.histogram(x, 10, (0, 1))[0] == pytest.approx(2000, abs=200)
    assert np.array_equal(x, ulamki(3, t, np.tile([1, -1], 10_000)))
    assert np.array_equal(x[:50], ulamki(3, t[:50], np.tile([1, -1], 25))), (
        "późniejsze zdarzenia nic nie zmieniają"
    )


@pytest.mark.filterwarnings("error")
def test_losowanie_nie_ostrzega_o_przepelnieniu():
    """The numbers are meant to wrap around, and a warning for each draw would fill the log."""
    assert ulamki(0, np.zeros(1, np.int64)).shape == (1,) and ulamki(99, np.arange(3), -1).shape == (3,)


def test_kazde_losowanie_strona_i_chwila_daja_inna_liczbe():
    t = 1_600_000_000 + 3600 * np.arange(5000)
    a, b, c = ulamki(0, t, 1), ulamki(1, t, 1), ulamki(0, t, -1)
    for x, y in ((a, b), (a, c), (a[1:], a[:-1])):
        assert abs(np.corrcoef(x, y)[0, 1]) < 0.05


def test_moneta_zostaje_ta_sama():
    """Tossed for strategies that have already been counted."""
    assert _moneta(1_600_000_000 + 3600 * np.arange(16)).tolist() == [
        -1, -1, -1, 1, 1, -1, 1, -1, 1, -1, -1, 1, 1, 1, 1, 1,
    ]  # fmt: skip


# --- in the study

OD, DO = z_ny("2018-01-07 17:00"), z_ny("2020-01-05 17:00")
POLOWY = [z_ny(f"{d} 17:00") for d in ("2018-07-01", "2018-12-30", "2019-06-30")]
U = Ustawienia(
    Zakres(("AUDUSD", "EURUSD"), OD, DO), tuple(pairwise([*POLOWY, DO])), ile_losowych=50, straznik=False
)
D = {
    "nazwa": "Pin bar na poziomie", "uzasadnienie": "Test programu.",
    "kontekst": [{"klocek": "poziom", "interwal": "H4", "ustawienia": {"strefa": 1}}],
    "sygnal": {"klocek": "pin_bar", "interwal": "H1", "ustawienia": {}}, "potwierdzenie": [],
    "waznosc": {"swiece": 4, "interwal": "H1"},
}  # fmt: skip


def zrodlo(para):
    return bladzenie(OD, (DO - OD) / 86400, 1 + ord(para[0]), para, krok=0.0002, w_minucie=4)


def zbadana(d, zmiany=(), **k) -> dict:
    licz = Liczenie(replace(U, **k), zrodlo, licznik=None, dane="syntetyczne")
    return zbadaj([rozwin(d, list(zmiany))], replace(U, **k), licz)["strategie"][0]


def test_te_same_poziomy_daja_ten_sam_wynik(monkeypatch):
    """A draw that changes nothing goes through the same windows, variants, costs and management."""
    k = REJESTR["poziom"]
    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=lambda s, m1, p, los: k.zdarzenia(s, m1, p)))
    # An exit of its own, hours, days and management: each of them would change the trades if it were left out.
    monkeypatch.setitem(
        REJESTR,
        "pin_bar",
        replace(REJESTR["pin_bar"], wyjscia=lambda s, p: okragle_wyjscia(s, {"wyjscie": "16:00"})),
    )
    d = {
        **D, "zarzadzanie": {"na_zero": {"po": 1, "zapas": 1}}, "godziny": [["00:00", "15:00"]],
        "dni": ["pn", "wt", "cz", "pt"],
    }  # fmt: skip
    x = zbadana(d, [{"sygnal.ustawienia.knot": 60}, {"kontekst.0.ustawienia.strefa": 0.5}])
    p = x["poziomy"]
    assert len({o["wariant"] for o in x["okna"]}) > 1, "okna z różnych wariantów"
    assert x["n"] > 50 and p["n"] == x["n"] and p["klocki"] == ["poziom"] and p["ile"] == ILE_POZIOMOW
    assert p["srednia"] == pytest.approx(x["srednia"])
    assert p["lepsza_od"] == 50, "remis nie mówi ani że poziomy pomagają, ani że szkodzą"
    assert (p["od"], p["do"]) == pytest.approx((x["srednia"], x["srednia"]))


def test_losuja_wszystkie_klocki_z_poziomem_i_zadne_inne(monkeypatch):
    k = REJESTR["poziom"]
    losy = []

    def losowy(s, m1, p, los):
        losy.append(los)
        w = k.zdarzenia(s, m1, p)
        return replace(w, strefa_od=w.strefa_od + los * 1e-5, strefa_do=w.strefa_do + los * 1e-5)

    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=losowy))
    x = zbadana(D)
    assert losy == 2 * [NA_MIEJSCU, *range(ILE_POZIOMOW)], "raz na parę i losowanie, tylko wybrany wariant"
    p = x["poziomy"]
    assert p["od"] < p["srednia"] < p["do"] and 0 <= p["lepsza_od"] <= 100


def test_bez_klocka_z_poziomem_albo_bez_dodatkowych_liczen_nie_ma_porownania():
    trend = {**D, "kontekst": [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 10, "wolna": 30}}]}  # fmt: skip
    assert "poziomy" not in zbadana(trend)
    assert "poziomy" not in zbadana(D, wklad=False)


@pytest.mark.parametrize("z_poziomem", [1, 1.05])  # the first version or the other one
def test_porownanie_bierze_tylko_okna_wariantow_z_poziomem(monkeypatch, z_poziomem):
    """5.1 has such variants: its Fibo is measured from the bounce in one and from the pattern in another.

    Trades without a level are the same in every version, so they would only hide how few there are to compare.
    """
    k = REJESTR["poziom"]
    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=lambda s, m1, p, los: k.zdarzenia(s, m1, p)))
    monkeypatch.setattr(Warunek, "ma_poziom", property(lambda w: w.klocek.id == "poziom" and w.ustawienia["strefa"] == z_poziomem))  # fmt: skip
    x = zbadana(D, [{"kontekst.0.ustawienia.strefa": 1.05, "sygnal.ustawienia.knot": 60}])
    assert {o["wariant"] for o in x["okna"]} == {0, 1}
    p = x["poziomy"]
    z = [o for o in x["okna"] if o["wariant"] == (z_poziomem != 1)]
    assert p["klocki"] == ["poziom"] and 0 < p["n"] == p["n_prawdziwych"] == sum(o["n"] for o in z) < x["n"]
    suma = sum(o["n"] * o["srednia"] for o in z)
    assert p["srednia_prawdziwych"] == pytest.approx(suma / p["n"])


@pytest.mark.parametrize("ile", [1, 30, 400])
def test_za_malo_transakcji_w_losowych_wersjach_to_brak_wniosku(monkeypatch, ile):
    """Two lucky trades of a version say nothing, and versions without any must not vanish from the count."""
    k = REJESTR["poziom"]

    def losowy(s, m1, p, los):
        z = k.zdarzenia(s, m1, p)
        return z.wybierz((np.arange(len(z)) % 400 < ile) | (los == NA_MIEJSCU))

    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=losowy))
    x = zbadana(D)
    p = x["poziomy"]
    assert (p["lepsza_od"] is None) == (p["n"] < x["n"] / 2) == (ile < 400), (p, x["n"])


def test_strategia_liczy_sie_tylko_z_poziomow_ktore_moglyby_byc_losowe(monkeypatch):
    """The first levels have nothing to draw from. Without this, whole early years would stand on one side only."""
    k = REJESTR["poziom"]
    polowa = z_ny("2019-06-30 17:00")

    def losowy(s, m1, p, los):
        z = k.zdarzenia(s, m1, p)
        return z.wybierz(z.znane >= polowa)

    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=losowy))
    x = zbadana(D)
    p = x["poziomy"]
    assert 10 < p["n_prawdziwych"] == p["n"] < x["n"] / 2
    assert p["srednia_prawdziwych"] == pytest.approx(p["srednia"]) != pytest.approx(x["srednia"])
    assert p["lepsza_od"] == 50


def test_wersje_z_wieksza_liczba_transakcji_nie_wygladaja_na_skrajne():
    """Their means are less scattered, so an ordinary mean of fewer trades would often lie outside of them."""
    g = np.random.default_rng(2)
    ile = np.full(100, 400)
    miejsca = [_gorsze(g.normal(0, 1 / 20, 100), ile, float(g.normal(0, 1 / 10)), 100) for _ in range(2000)]
    assert np.mean(np.array(miejsca) >= 95) == pytest.approx(0.05, abs=0.02)
    assert np.mean(np.array(miejsca) < 5) == pytest.approx(0.05, abs=0.02)


@pytest.mark.parametrize("prawdziwe", [False, True])
def test_losowa_wersja_nie_jest_proba(monkeypatch, tmp_path, prawdziwe):
    """On real prices also the engine asks for the entry in the counter."""
    k = REJESTR["poziom"]
    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=lambda s, m1, p, los: k.zdarzenia(s, m1, p)))
    licznik = Licznik(tmp_path)
    b = [rozwin(D, [])]
    w = zbadaj(b, U, Liczenie(U, lambda p: replace(zrodlo(p), prawdziwe=prawdziwe), licznik=licznik, dane="syntetyczne"))  # fmt: skip
    assert w["proby"] == licznik.proby() == 2, "strategia i wersja bez poziomu"
    assert [x["rodzaj"] for x in licznik.wpisy() if x["typ"] == "start"].count("losowe") >= 2


def test_gdy_losowe_poziomy_nie_daja_transakcji(monkeypatch):
    k = REJESTR["poziom"]
    monkeypatch.setitem(REJESTR, "poziom", replace(k, losowy=lambda s, m1, p, los: k.zdarzenia(s, m1, p).wybierz(np.empty(0, int))))  # fmt: skip
    p = zbadana(D)["poziomy"]
    assert p == {
        "klocki": ["poziom"], "ile": ILE_POZIOMOW, "n": 0.0, "srednia": None, "od": None, "do": None,
        "n_prawdziwych": 0, "srednia_prawdziwych": None, "lepsza_od": None,
    }  # fmt: skip


# --- with the levels that the blocks really draw

Z_POZIOMAMI = ("poziom", "fibo", "okragle", "luka", "blok", "breaker", "ote")


def strategia_z(klocek):
    """The block as the signal, or as the context when it cannot be one."""
    k = {"klocek": klocek, "interwal": "M15", "ustawienia": {}}
    if "sygnal" in REJESTR[klocek].role:
        return {**D, "kontekst": [{"klocek": "trend", "interwal": "D", "ustawienia": {}}], "sygnal": k}
    return {**D, "kontekst": [{**k, "interwal": "H1"}], "sygnal": {**D["sygnal"], "interwal": "M15"}}


def test_porownanie_maja_wszystkie_klocki_z_poziomem():
    assert {k for k, x in REJESTR.items() if x.losowy} == set(Z_POZIOMAMI)
    od_harmonicznej = {**D, "sygnal": {"klocek": "harmoniczne", "interwal": "H4", "ustawienia": {}}}
    fibo = {"klocek": "fibo", "interwal": "H1", "ustawienia": {"pomiar": "xa"}}
    s = wczytaj({**od_harmonicznej, "kontekst": [], "potwierdzenie": [fibo]})
    assert not s.z_poziomami, "ten poziom należy do formacji harmonicznej"


@pytest.mark.parametrize("klocek", Z_POZIOMAMI)
def test_prawdziwe_klocki_z_losowym_poziomem(klocek, monkeypatch):
    """Other trades than in the strategy and in every version, the same with candles from the shared memory."""
    monkeypatch.setattr(pracownik, "ILE_POZIOMOW", 3)
    m1, d = zrodlo("EURUSD"), wczytaj(strategia_z(klocek)).slownik()
    p = Praca("poziomy", d, U.koszty, False)
    z = Zadanie("EURUSD", (p,), OD, DO, OD, 1)
    x = pracownik.policz(zrodlo, z)["wyniki"][0]
    surowe = pracownik._losowe_poziomy(wczytaj(d), p, z, Rynek(m1), Tasma.z(m1))
    for k, v in x.items():
        assert np.array_equal(v, surowe[k]), k
    zwykle = pracownik.policz(zrodlo, replace(z, prace=(replace(p, rodzaj="przebieg"),)))["wyniki"][0]
    na_miejscu, *losowe = np.split(x["r"], np.cumsum(x["ile"])[:-1])
    r = [zwykle["kolumny"]["r"], *losowe]
    assert min(map(len, r)) > 3, [len(y) for y in r]
    assert len({y.tobytes() for y in r}) == 4
    assert 3 < len(na_miejscu) <= len(r[0]) and np.isin(na_miejscu, r[0]).all()
