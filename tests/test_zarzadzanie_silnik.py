"""Managing an open position: SL to the entry price, a part closed early, SL that follows the price.

Numbers in the examples were worked out by hand from docs/moduly/silnik.md. EURUSD, chart = bid, spread
1 pip, slippage 0.5 pip. Long: bid 1.1000 at the open, entry 1.10015, SL 1.09915, so 1R is 10 pips and
stands at bid 1.10115. Short: entry 1.09995, SL 1.10095, 1R at ask 1.09895.
"""

import hashlib
from dataclasses import replace
from itertools import pairwise

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen, plasko
from test_drugi_silnik import swiat

from tester.czas import z_ny
from tester.silnik import (
    BEZ_ZARZADZANIA,
    Koszty,
    Tasma,
    Trzymanie,
    Wyjscia,
    Zarzadzanie,
    Zlecenia,
    slad_sl,
    symuluj,
)
from tester.silnik.losowe import losowe
from tester.silnik.realizacja import _odleglosci

# Without management every bit has to stay as it was in 1.3.0. Taken from the code before the change; new
# values are right only after a deliberate change of the rules for every strategy.
SKROT_SYMULUJ = "322ce900d8dfd6bc"
SKROTY_LOSOWYCH = {
    "zwykly": "d0dc122b28b7590f",
    "zegar": "bb7c7fd407dd8606",
    "na_czas": "d4be4286bb5753db",
    "kontekst": "03499613e6c03b75",
}


WSZYSTKO = Zarzadzanie(na_zero_po=0.8, zapas=1, czesc_po=1, czesc=0.5, kroczacy=1.3)
# Every kind alone and all of them together; also for the comparison with random entries.
RODZAJE = {
    "na zero": (Zarzadzanie(na_zero_po=1), False),
    "na zero z zapasem": (Zarzadzanie(na_zero_po=1, zapas=1), False),
    "część": (Zarzadzanie(czesc_po=1, czesc=0.5), False),
    "kroczący": (Zarzadzanie(kroczacy=1), False),
    "za swingiem": (Zarzadzanie(), True),
    "wszystko": (WSZYSTKO, True),
}


def za_swingami(d, krok=240):
    """Levels a little behind the last minutes, on both sides, known after their last minute."""
    co = np.arange(krok, len(d), krok)
    dol, gora = (np.array([f(x[i - 60 : i]) for i in co]) for f, x in ((np.min, d.l), (np.max, d.h)))
    return Wyjscia.kroczacy(d.t[co], dol - 0.0002, gora + 0.0002)


def skrot(tablice):
    s = hashlib.sha256()
    for x in tablice:
        y = np.asarray(x)
        # One pattern of bits for a missing number and one width of integers on every system.
        y = np.where(np.isnan(y), np.nan, y) if y.dtype.kind == "f" else y.astype(np.int64)
        s.update(y.tobytes())
    return s.hexdigest()[:16]


def test_bez_zarzadzania_transakcje_sa_te_same_co_do_bitu():
    kolumny = []
    for ziarno in range(24):
        d, z, wyj, godziny, dni, trzymanie, k = swiat(ziarno)[:7]
        tasma = Tasma.z(d)
        # Also in parts, because of all orders at once only a few find no position open.
        for zl in (z, *(z.wybierz(np.arange(len(z)) % 10 == czesc) for czesc in range(10))):
            w = symuluj(tasma, zl, k, wyj, godziny, dni=dni, trzymanie=trzymanie)
            kolumny += [x for _, x in sorted(w.kolumny().items())]
    assert sum(map(len, kolumny)) > 50000
    assert skrot(kolumny) == SKROT_SYMULUJ


@pytest.mark.parametrize("tryb", ["zwykly", "zegar", "na_czas", "kontekst"])
def test_bez_zarzadzania_losowe_sa_te_same_co_do_bitu(tryb):
    # Rounded, because the last bits of a made-up walk depend on the processor.
    d = bladzenie(z_ny("2023-01-02 17:00"), 200, 5, krok=0.0002)
    d = replace(d, **{k: np.round(getattr(d, k), 5) for k in "ohlc"})
    g, n = np.random.default_rng(3), 300
    t = np.sort(g.choice(d.t[: 150 * 1440], n, replace=False))
    limit = np.where(g.random(n) < 0.3, np.round(d.c[np.searchsorted(d.t, t)], 5), np.nan)
    j, po = np.ones(n), g.random(n) < 0.5
    z = Zlecenia(
        t, t, t + 3600, np.full(n, 2**62), g.choice([-1, 1], n), limit, j, j * 0.0015, j * 2, j * 1.5,
        np.where(po, 3.0, np.nan), np.where(po, 0.5, 1.0), po.astype(int),
    )  # fmt: skip
    co = np.arange(0, len(d), 240)
    szum = g.random((2, len(co))) < 0.05
    wyj = Wyjscia(d.t[co], *szum, np.round(d.l[co] - 0.004, 5), np.round(d.h[co] + 0.004, 5))
    tasma, trzymanie = Tasma.z(d), Trzymanie(3, True)
    x = symuluj(tasma, z, Koszty(), wyj, trzymanie=trzymanie)
    r = losowe(
        tasma, x, z.udzial1[x.zlecenie], ~np.isnan(z.limit[x.zlecenie]), Koszty(), wyj, [],
        od=int(d.t[0]), do=d.wiedza_do, ile=100, ziarno=1, na_zero=z.na_zero[x.zlecenie], trzymanie=trzymanie,
        zegar=tryb == "zegar", na_czas=tryb == "na_czas",
        maski={k: d.c > d.o for k in (1, -1)} if tryb == "kontekst" else None,
    )  # fmt: skip
    assert len(x) > 100 and np.isfinite(r).mean() > 0.95
    assert skrot([r]) == SKROTY_LOSOWYCH[tryb]


WTOREK = z_ny("2024-03-12 09:00")
NA_ZERO, POLOWA = Zarzadzanie(na_zero_po=1), Zarzadzanie(czesc_po=1, czesc=0.5)
SHORT = dict(kier=-1, sl=1.10095, tp1=1.09795)
WEJSCIE = "SL na cenie wejścia"
DO_1R = (1.1, 1.1012, 1.1, 1.1010)


def bieg(
    swiece,
    zarzadzanie=BEZ_ZARZADZANIA,
    *,
    od=WTOREK,
    za_swingiem=None,
    wyjscia=None,
    konflikt="strata",
    **pola,
):
    """One order at the first open. `swiece`: from the third minute on, the first two are flat."""
    z = {"sygnal": od, "wazne_do": od + 4 * 3600, "kier": 1, "sl": 1.09915, "tp1": 1.10215, **pola}
    tasma = Tasma.z(m1_z_cen(od, [*plasko(1.1, 2), *swiece]))
    # Of the first eight seeds this is one that lets the target win a conflict.
    ziarno = next(i for i in range(8) if np.random.default_rng(i).random(1)[0] < 0.5)
    w = symuluj(
        tasma, Zlecenia.z_listy([z]), Koszty(), wyjscia, zarzadzanie=zarzadzanie, za_swingiem=za_swingiem,
        konflikt=konflikt, ziarno=ziarno,
    )  # fmt: skip
    if len(w) and konflikt == "strata":
        slad = slad_sl(
            tasma, wiersz(w, 0), Koszty(), wyjscia, zarzadzanie, za_swingiem, na_zero=bool(z.get("na_zero"))
        )
        zgodny_slad(slad, w, 0, tasma, Koszty())
    return w


def wiersz(w, i):
    """A trade as it stands in a saved result."""
    x = {k: v[i].item() for k, v in w.kolumny().items()}
    return {k: None if isinstance(v, float) and not np.isfinite(v) else v for k, v in x.items()}


def zgodny_slad(slad, w, i, tasma, koszty):
    """The trace starts with the first SL, or a closer one of the strategy, and ends with the one that closed the trade."""
    k, posl = w.kier[i], koszty.poslizg * tasma.dane.pip
    assert slad[0][0] == w.wejscie_t[i] and k * (slad[0][1] - w.sl[i]) >= 0
    assert all(a[0] < b[0] and a[1] != b[1] for a, b in pairwise(slad)) and slad[-1][0] <= w.wyjscie_t[i]
    m = np.searchsorted(tasma.dane.t, w.wyjscie_t[i])
    d_bid, d_ask = _odleglosci(tasma, koszty)
    otwarcie = tasma.dane.o[m] + (-d_bid[m] if k > 0 else d_ask[m])
    za_nim = m > np.searchsorted(tasma.dane.t, w.wejscie_t[i]) and k * (otwarcie - slad[-1][1]) <= 1e-9
    assert za_nim <= w.powod_tekst(i).startswith("SL")
    if w.powod_tekst(i).startswith("SL"):
        assert w.wyjscie[i] + k * posl == pytest.approx(otwarcie if za_nim else slad[-1][1], abs=1e-9)


def otwarta(w):
    return not len(w) and w.otwarta_od == WTOREK


def sprawdz(w, r, wyjscie, powod, minuta, *, od=WTOREK, **reszta):
    assert len(w) == 1, (w.odrzucone, w.otwarta_od)
    assert (w.powod_tekst(0), (w.wyjscie_t[0] - od) // 60) == (powod, minuta)
    assert (w.r[0], w.wyjscie[0]) == pytest.approx((r, wyjscie), abs=1e-9)
    if "czesc" in reszta:  # the minute in which the part was closed
        m = reszta.pop("czesc")
        assert w.czesc_t[0] == (0 if m is None else od + 60 * m) and np.isnan(w.czesc[0]) == (m is None)
    for nazwa, x in reszta.items():
        assert getattr(w, nazwa)[0] == pytest.approx(x, abs=1e-9), nazwa


def test_powrot_na_cene_wejscia_long():
    s = [DO_1R, (1.1010, 1.1010, 1.1000, 1.1005), *plasko(1.1005, 3)]
    # Filled at 1.10015 less the slippage. The low of that minute was 1.5 pips worse than that.
    sprawdz(bieg(s, NA_ZERO), -0.05, 1.1001, WEJSCIE, 3, sl_gorzej=0.15, czesc=None, sl=1.09915)
    assert otwarta(bieg(s))


def test_powrot_w_minucie_progu_nie_zamyka():
    s = [(1.1, 1.1012, 1.0995, 1.1011), *plasko(1.1011, 2), (1.1011, 1.1022, 1.1011, 1.102)]
    sprawdz(bieg(s, NA_ZERO), 2.0, 1.10215, "TP", 5)


def test_nastepna_minuta_otwiera_sie_za_nowym_sl():
    s = [(1.1, 1.1012, 1.0998, 1.0998), *plasko(1.0998, 3)]
    sprawdz(bieg(s, NA_ZERO), -0.40, 1.09975, WEJSCIE, 3, sl_gorzej=0)


def test_prog_i_stary_sl_w_jednej_minucie_to_strata():
    s = [(1.1, 1.1012, 1.0990, 1.1005), *plasko(1.1005, 3)]
    wszystko = Zarzadzanie(na_zero_po=1, czesc_po=1, czesc=0.5, kroczacy=1)
    sprawdz(bieg(s, wszystko), -1.05, 1.0991, "SL", 2, czesc=None)


def test_na_zero_short_z_zapasem():
    zarz = Zarzadzanie(na_zero_po=1, zapas=1)
    prog, wyzej = (1.1, 1.1, 1.09885, 1.0990), (1.0990, 1.09975, 1.0990, 1.0992)
    sprawdz(bieg([prog, wyzej, *plasko(1.0992, 3)], zarz, **SHORT), 0.05, 1.0999, WEJSCIE, 3)
    # A tenth of a pip less on the way back, then on the way to the threshold.
    assert otwarta(bieg([prog, (1.0990, 1.09974, 1.0990, 1.0992), *plasko(1.0992, 3)], zarz, **SHORT))
    assert otwarta(bieg([(1.1, 1.1, 1.09886, 1.0990), wyzej, *plasko(1.0992, 3)], zarz, **SHORT))


def test_czesc_i_tp():
    s = [DO_1R, *plasko(1.101, 1), (1.101, 1.1022, 1.101, 1.102)]
    w = bieg(s, POLOWA)
    sprawdz(w, 1.5, 1.10215, "TP", 4, czesc=2, koszt_spread=0.10, koszt_poslizg=0.05, koszt_swap=0)
    assert w.czesc[0] == pytest.approx(1.10115) and w.limitem[0] == 0


def test_czesc_i_sl():
    s = [DO_1R, (1.101, 1.101, 1.0990, 1.0995), *plasko(1.0995, 2)]
    # Slippage and the figure for the worst price only from the half that SL closed.
    sprawdz(
        bieg(s, POLOWA),
        -0.025,
        1.0991,
        "SL",
        3,
        czesc=2,
        koszt_spread=0.10,
        koszt_poslizg=0.075,
        sl_gorzej=0.075,
    )


def test_czesc_i_tp_w_jednej_minucie():
    s = [(1.1, 1.1022, 1.1, 1.101), *plasko(1.101, 3)]
    zarz = Zarzadzanie(na_zero_po=1, czesc_po=1, czesc=0.5)
    sprawdz(bieg(s, zarz), 1.5, 1.10215, "TP", 2, czesc=2, koszt_spread=0.10, koszt_poslizg=0.05)


def test_czesc_i_sygnal_z_dwoma_tp():
    # Half at 1R, a quarter at 1.5R and a quarter at 3R.
    s = [(1.1, 1.1012, 1.1, 1.1012), (1.1012, 1.1017, 1.1012, 1.1016), (1.1016, 1.1032, 1.1016, 1.103)]
    dwa = dict(tp1=1.10165, tp2=1.10315, udzial1=0.5)
    sprawdz(bieg(s, POLOWA, **dwa), 1.625, 1.10315, "TP", 4, czesc=2, koszt_spread=0.10, koszt_poslizg=0.05)
    # The same shares when TP1 comes first: half at 1.5R, a quarter at 2R, a quarter at 3R.
    po_tp1 = Zarzadzanie(czesc_po=2, czesc=0.5)
    sprawdz(bieg(s, po_tp1, **dwa), 0.75 + 0.5 + 0.75, 1.10315, "TP", 4, czesc=4, wyjscie1_t=WTOREK + 180)


def test_limit_nie_liczy_progow_w_minucie_wejscia():
    # Entry 1.0998 without slippage, 1R at 1.1008. The first high above it comes before or after the fill.
    limit = dict(limit=1.0998, sl=1.0988, tp1=1.1018)
    s = [(1.1, 1.1012, 1.0997, 1.1005), (1.1005, 1.1009, 1.1005, 1.1006), (1.1006, 1.1019, 1.1006, 1.1018)]
    w = bieg(s, POLOWA, **limit)
    sprawdz(w, 1.5, 1.1018, "TP", 4, czesc=3, koszt_spread=0.10, koszt_poslizg=0)
    assert w.limitem[0] == 1
    # SL would stand at the entry or at 1.1002 already in the next minute.
    s[1:] = [(1.1005, 1.1005, 1.0996, 1.0999), *plasko(1.0999, 2)]
    for zarz in (NA_ZERO, Zarzadzanie(kroczacy=1)):
        assert otwarta_pozniej(bieg(s, zarz, **limit))


def otwarta_pozniej(w):
    return not len(w) and w.otwarta_od == WTOREK + 120


def test_kroczacy_o_stala_odleglosc():
    s = [
        (1.1, 1.10115, 1.1, 1.101),
        (1.101, 1.1019, 1.1008, 1.1015),
        (1.1015, 1.1015, 1.1008, 1.101),
        *plasko(1.101, 3),
    ]
    zarz = Zarzadzanie(kroczacy=1)
    # 1.1019 less 10 pips works from the minute after it: the low 1.1008 of its own minute is no exit.
    sprawdz(bieg(s, zarz, tp1=1.11), 0.70, 1.10085, "SL kroczący", 4)
    # A tenth of a pip before the distance is reached nothing moves.
    s[0], s[1:] = (1.1, 1.10114, 1.1, 1.101), [(1.101, 1.101, 1.0995, 1.1), *plasko(1.1, 3)]
    assert otwarta(bieg(s, zarz, tp1=1.11))


def test_kroczacy_sie_nie_cofa():
    s = [
        (1.1, 1.1020, 1.1, 1.1018),
        (1.1018, 1.1018, 1.1012, 1.1013),
        (1.1013, 1.1013, 1.1009, 1.1012),
        *plasko(1.1012, 2),
    ]
    sprawdz(bieg(s, Zarzadzanie(kroczacy=1), tp1=1.11), 0.80, 1.10095, "SL kroczący", 4)


def test_luka_za_przesunietym_sl():
    s = [DO_1R, (1.0970, 1.1030, 1.0960, 1.1), *plasko(1.1, 2)]
    # Half at 1R, half at the open: 1.09695 is 32 pips below the entry. What came after the open is ignored.
    sprawdz(bieg(s, Zarzadzanie(na_zero_po=1, czesc_po=1, czesc=0.5)), -1.10, 1.09695, WEJSCIE, 3, czesc=2)


def swingi(*poziomy, short=False):
    chwile, ceny = zip(*poziomy, strict=True)
    ceny, brak = np.array(ceny), np.full(len(ceny), np.nan)
    return Wyjscia.kroczacy(WTOREK + 60 * np.array(chwile), *((brak, ceny) if short else (ceny, brak)))


def test_sl_za_swingiem():
    s = [*plasko(1.1, 1), (1.1, 1.1, 1.0995, 1.1), *plasko(1.1, 1), (1.1, 1.1, 1.0996, 1.1), *plasko(1.1, 2)]
    # The level known at the entry does not count. The next one counts from the open of its minute.
    sprawdz(bieg(s, za_swingiem=swingi((0, 1.0998), (5, 1.0996))), -0.60, 1.09955, "SL kroczący", 5)
    # One that is further than the current SL changes nothing, also when it comes later.
    sprawdz(bieg(s, za_swingiem=swingi((1, 1.0996), (2, 1.0992))), -0.60, 1.09955, "SL kroczący", 3)
    assert otwarta(bieg(s, za_swingiem=swingi((3, 1.0990), (5, 1.09955), (6, 1.0996))))


def test_sl_za_swingiem_short_i_wyjscie_na_otwarciu():
    s = [*plasko(1.1, 3), (1.1002, 1.1002, 1.1, 1.1), *plasko(1.1, 2)]
    # Ask at the open is 1.1003, already above the level that becomes known then.
    w = bieg(s, za_swingiem=swingi((5, 1.10025), short=True), **SHORT)
    sprawdz(w, -0.40, 1.10035, "SL kroczący", 5, sl_gorzej=0)


def test_potrojny_spread_dotyka_sl_na_cenie_wejscia():
    od = z_ny("2024-03-12 16:30")
    s = [*plasko(1.1, 8), (1.1, 1.1, 1.09885, 1.0997), *plasko(1.0997, 10)]
    sprawdz(bieg(s, NA_ZERO, od=od, **SHORT), -0.10, 1.10005, WEJSCIE, 15, od=od)


def test_swap_tylko_od_reszty():
    od = z_ny("2024-03-12 16:00")
    s = [*plasko(1.1, 3), DO_1R, *plasko(1.101, 130), (1.101, 1.1022, 1.101, 1.102)]
    w = bieg(s, POLOWA, od=od)
    sprawdz(
        w, 1.475, 1.10215, "TP", 136, od=od, czesc=5, koszt_swap=0.025, koszt_spread=0.10, koszt_poslizg=0.05
    )


def test_zapas_wiekszy_niz_prog_zamyka_na_nastepnym_otwarciu():
    s = [DO_1R, *plasko(1.101, 3)]
    sprawdz(bieg(s, Zarzadzanie(na_zero_po=1, zapas=15), tp1=1.11), 0.80, 1.10095, WEJSCIE, 3)


def test_czesc_dalej_niz_ostatni_tp_sie_nie_zdarza():
    s = [(1.1, 1.1035, 1.1, 1.103)]
    # The minute passes both levels, and TP at 2R closes everything.
    sprawdz(bieg(s, Zarzadzanie(czesc_po=2.5, czesc=0.5)), 2.0, 1.10215, "TP", 2, czesc=None)
    # Exactly at TP the part goes first; the result is the same, only the minute of the part is written down.
    sprawdz(bieg(s, Zarzadzanie(czesc_po=2, czesc=0.5)), 2.0, 1.10215, "TP", 2, czesc=2)


def test_z_dwoch_poziomow_w_jednej_minucie_pierwszy_jest_blizszy():
    """The price has to pass TP1 at 2R before the part at 2.5R. The other order would give 2.5R."""
    s = [(1.1, 1.106, 1.1, 1.105)]
    dwa = dict(tp2=1.10315, udzial1=0.5)
    w = bieg(s, Zarzadzanie(czesc_po=2.5, czesc=0.5), **dwa)
    sprawdz(w, 0.5 * 2 + 0.25 * 2.5 + 0.25 * 3, 1.10315, "TP", 2, czesc=2)


def test_na_zero_z_sygnalu_dziala_dalej_ze_swoim_powodem():
    # The order moves SL to the entry after its own TP1 at 1.5R, the management closed half at 1R.
    s = [DO_1R, (1.101, 1.1017, 1.101, 1.1015), (1.1015, 1.1015, 1.1001, 1.1005), *plasko(1.1005, 2)]
    dwa = dict(tp1=1.10165, tp2=1.11, udzial1=0.5, na_zero=1)
    sprawdz(bieg(s, POLOWA, **dwa), 0.5 + 0.375 - 0.0125, 1.1001, "SL", 4, czesc=2, koszt_poslizg=0.0625)


def test_wygrywa_najblizszy_z_kilku_sl():
    s = [DO_1R, *plasko(1.101, 1), (1.101, 1.101, 1.0996, 1.0998), *plasko(1.0998, 3)]
    # The trailing level of the strategy goes above the entry price and comes back below it.
    blizej, dalej = swingi((3, 1.1004), (4, 1.0995)), swingi((2, 1.0995))
    sprawdz(bieg(s, NA_ZERO, wyjscia=blizej), -0.05, 1.1001, WEJSCIE, 4)
    sprawdz(bieg(s, NA_ZERO, wyjscia=dalej), -0.05, 1.1001, WEJSCIE, 4)
    sprawdz(bieg(s, NA_ZERO, wyjscia=swingi((2, 1.0995), (3, 1.1004))), 0.20, 1.10035, "SL kroczący", 4)


def test_weekend_zamyka_cala_reszte():
    od = z_ny("2024-03-15 15:50")
    s = [DO_1R, *plasko(1.101, 10)]
    sprawdz(
        bieg(s, POLOWA, od=od), 0.5 + 0.5 * 0.8, 1.10095, "weekend", 10, od=od, czesc=2, koszt_poslizg=0.075
    )


def test_konflikt_losowo_dotyczy_tez_czesci():
    """Only for the control test: heads close the part and leave the rest to SL, otherwise it would be biased."""
    s = [(1.1, 1.1012, 1.0990, 1.1005), *plasko(1.1005, 3)]
    sprawdz(bieg(s, POLOWA, konflikt="losowo"), 0.5 - 0.525, 1.0991, "SL", 2, czesc=2)


@pytest.mark.parametrize(
    "zle", [dict(czesc_po=1), dict(czesc_po=1, czesc=1.0), dict(na_zero_po=0), dict(kroczacy=-1), dict(na_zero_po=1, zapas=-1)]
)  # fmt: skip
def test_zle_ustawienia_sa_odrzucane(zle):
    with pytest.raises(ValueError, match="Zarządzanie pozycją"):
        Zarzadzanie(**zle)


def test_poziomy_za_swingiem_musza_byc_po_kolei():
    with pytest.raises(ValueError, match="według czasu"):
        bieg([DO_1R], za_swingiem=swingi((5, 1.0996), (3, 1.0997)))


@pytest.mark.parametrize("ziarno", range(12))
def test_slad_sl_konczy_sie_tam_gdzie_transakcja(ziarno):
    d, z, wyj, godziny, dni, trzymanie, k = swiat(ziarno)[:7]
    tasma, sw = Tasma.z(d), za_swingami(d)
    w = symuluj(tasma, z, k, wyj, godziny, dni=dni, trzymanie=trzymanie, zarzadzanie=WSZYSTKO, za_swingiem=sw)
    assert len(w) > 5
    for i in range(len(w)):
        # A chart loads only the candles of the trade.
        m = (d.t >= w.wejscie_t[i]) & (d.t <= w.wyjscie_t[i])
        okno = replace(d, zakaz=d.zakaz[m], **{n: getattr(d, n)[m] for n in "tohlc"})
        na_zero = bool(z.na_zero[w.zlecenie[i]])
        slad = slad_sl(Tasma.z(okno), wiersz(w, i), k, wyj, WSZYSTKO, sw, na_zero=na_zero)
        zgodny_slad(slad, w, i, tasma, k)
        assert slad == slad_sl(tasma, wiersz(w, i), k, wyj, WSZYSTKO, sw, na_zero=na_zero)


def test_slad_sl_pokazuje_kazda_zmiane_od_minuty_w_ktorej_dziala():
    s = [
        (1.1, 1.10115, 1.1, 1.101),
        (1.101, 1.1019, 1.1008, 1.1015),
        (1.1015, 1.1015, 1.1012, 1.1012),
        (1.1012, 1.1012, 1.1, 1.1),
    ]
    tasma, zarz = Tasma.z(m1_z_cen(WTOREK, [*plasko(1.1, 2), *s])), Zarzadzanie(kroczacy=1)
    z = Zlecenia.z_listy([{"sygnal": WTOREK, "wazne_do": WTOREK, "kier": 1, "sl": 1.09915}])
    x = wiersz(symuluj(tasma, z, Koszty(), zarzadzanie=zarz), 0)
    slad = slad_sl(tasma, x, Koszty(), zarzadzanie=zarz)
    assert [(t - WTOREK) // 60 for t, _ in slad] == [0, 3, 4]
    assert [y for _, y in slad] == pytest.approx([1.09915, 1.10015, 1.1009])
    with pytest.raises(ValueError, match="całej transakcji"):
        slad_sl(tasma, {**x, "wyjscie_t": x["wyjscie_t"] + 3600}, Koszty())


@pytest.mark.parametrize("ziarno", range(4))
def test_transakcje_nie_zaleza_od_tego_co_bylo_pozniej(ziarno):
    """Trades closed before a cut are the same when neither later candles nor later levels exist."""
    d, z, wyj, godziny, dni, _, k = swiat(ziarno)[:7]
    sw, g = za_swingami(d), np.random.default_rng(ziarno)
    calosc = symuluj(Tasma.z(d), z, k, wyj, godziny, dni=dni, zarzadzanie=WSZYSTKO, za_swingiem=sw)
    for n in g.integers(len(d) // 4, len(d), 12):
        chwila = int(d.t[n]) + 60
        (w1, w2), krotkie = (
            [Wyjscia(*(getattr(y, p)[y.znane < chwila] for p in ("znane", "long", "short", "sl_long", "sl_short"))) for y in (wyj, sw)],
            d.do(chwila),
        )  # fmt: skip
        w = symuluj(Tasma.z(krotkie), z, k, w1, godziny, dni=dni, zarzadzanie=WSZYSTKO, za_swingiem=w2)
        m = calosc.wyjscie_t < chwila
        assert m.sum() == len(w)
        for nazwa, x in calosc.kolumny().items():
            assert np.array_equal(x[m], w.kolumny()[nazwa], equal_nan=x.dtype.kind == "f"), nazwa
