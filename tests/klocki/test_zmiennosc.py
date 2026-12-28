"""Volatility, breaks from the open of the day, abnormal days and weekend gaps, on made-up prices."""

import json
from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen
from test_harmoniczne import OD
from test_price_action import zdarzenia

from tester import badanie, czas, sciezki
from tester.czas import DOBA, tekst_ny, z_ny
from tester.klocki import REJESTR
from tester.klocki.narzedzia import atr
from tester.przyszlosc import sprawdz
from tester.silnik import Koszty, Tasma, Zlecenia, symuluj
from tester.silnik.stale import CENA, DYSTANS
from tester.strategia import Rynek, opisz, wczytaj, zbuduj
from tester.swiece import zloz

STRATEGIE = ("7.6-wybicie-po-scisnieciu", "7.7-dzien-nietypowy", "7.8-luka-weekendowa")


def szlak(punkty, od=OD, kier=1, zostaw=None):
    """Straight lines between (hour of open market, price); `kier` -1 turns prices upside down."""
    g, c = (np.array(x, float) for x in zip(*punkty, strict=True))
    c = c if kier > 0 else 2.2 - c
    m = np.arange(round(g[0] * 60), round(g[-1] * 60) + 1)
    x = np.interp(m, g * 60, c)
    t = czas.dodaj_minuty_rynku(np.full(len(m) - 1, od), m[:-1] + 1) - 60
    ceny = np.stack([x[:-1], np.maximum(x[:-1], x[1:]), np.minimum(x[:-1], x[1:]), x[1:]], 1)
    maska = np.ones(len(t), bool) if zostaw is None else zostaw(m[:-1] / 60)
    return m1_z_cen(od, ceny[maska], minuty=(t[maska] - od) // 60)


def chwila(g, od=OD):
    return int(czas.dodaj_minuty_rynku(np.array([od]), round(g * 60) + 1)[0]) - 60


def stan(w, t, kier=1):
    i = np.searchsorted(w.znane, t, side="right") - 1
    return bool((w.long if kier > 0 else w.short)[i]) if i >= 0 else False


def doby(m):
    """Days as a plain dictionary: indices of minutes from 18:00 to 16:45 NY. Slow on purpose."""
    nr, minuta = czas.numer_doby_fx(m.t), (czas.minuta_doby(m.t) - 1020) % 1440
    w = {}
    for i in range(len(m)):
        if 60 <= minuta[i] < 1425:
            w.setdefault(int(nr[i]), []).append(i)
    ile = np.bincount(nr - nr[0])
    return {d: (np.array(i), ile[d - nr[0]] >= 1200) for d, i in w.items()}


@pytest.fixture(scope="module")
def losowe():
    return bladzenie(OD, 100, 7, krok=0.0002)


# --- od_otwarcia ---------------------------------------------------------------------------------

# Day 1 from 18:00 to 16:45 has a range of 40 pips; both wicks outside these hours are false.
DWA_DNI = [
    (0, 1.1000), (0.5, 1.12), (1, 1.1010), (5, 1.1000), (10, 1.1040), (23.75, 1.1020), (23.9, 1.09), (24, 1.1),
    (24.5, 1.095), (25, 1.1010), (27, 1.1010), (31, 1.1050), (33, 1.0950), (48, 1.0950),
]  # fmt: skip


@pytest.mark.parametrize("kier", [1, -1])
def test_wybicie_od_otwarcia_doby(kier):
    m = szlak(DWA_DNI, kier=kier)
    z = zdarzenia("od_otwarcia", m)
    o = 1.1010 if kier > 0 else 2.2 - 1.1010
    # Half of 40 pips from the open at 18:00, reached after two of the four hours of the move.
    assert [(int(t), int(k)) for t, k in zip(z.znane, z.kier, strict=True)] == [(chwila(29) + 60, kier)]
    assert z.strefa_od[0] == pytest.approx(o + kier * 0.0020) and z.sl_typ[0] == CENA
    assert z.sl[0] == pytest.approx(o) and np.isnan(z.tp1[0])
    assert z.pkt_t[0, 0] == chwila(25)


def test_wybicie_w_obie_strony_w_jednej_minucie_to_brak_sygnalu():
    m = szlak(DWA_DNI)
    i = int(np.searchsorted(m.t, chwila(26)))
    h, l = m.h.copy(), m.l.copy()
    h[i], l[i] = 1.12, 1.08
    assert len(zdarzenia("od_otwarcia", replace(m, h=h, l=l))) == 0
    h[i], l[i] = m.h[i], 1.08
    assert list(zdarzenia("od_otwarcia", replace(m, h=h, l=l)).kier) == [-1]


def test_wybicie_z_za_bliskim_sl_jest_pomijane_i_liczone():
    z = zdarzenia("od_otwarcia", szlak(DWA_DNI), k=0.2)
    assert len(z) == 0 and sum(z.pominiete.values()) == 1
    assert len(zdarzenia("od_otwarcia", szlak(DWA_DNI), k=0.2, min_sl=5)) == 1


def test_niepelna_doba_nie_jest_wczorajszym_zakresem():
    # An extra holiday between the two days: three hours of trading in a range of 4 pips.
    swieto = [(24, 1.1), (25, 1.1), (26, 1.1004), (28, 1.1), (48, 1.1)]
    pkt = [*DWA_DNI[:7], *swieto, *((g + 24, c) for g, c in DWA_DNI[8:])]
    m = szlak(pkt, zostaw=lambda g: (g < 24) | (g >= 48) | ((g >= 25) & (g < 28)))
    z = zdarzenia("od_otwarcia", m)
    assert z.strefa_od[-1] == pytest.approx(1.1030) and z.znane[-1] == chwila(53) + 60


@pytest.mark.parametrize(("miara", "k"), [("zakres", 0.5), ("stretch", 1.0), ("dual", 0.5)])
def test_wybicie_zgodne_z_definicja_na_losowych_cenach(losowe, miara, k):
    m, pelne, oczekiwane = losowe, [], []
    for _, (i, pelna) in sorted(doby(m).items()):
        o = m.o[i[0]]
        q = [(m.o[x[0]], m.h[x].max(), m.l[x].min(), m.c[x[-1]]) for x in pelne]
        z = None
        if miara == "zakres" and q:
            z = q[-1][1] - q[-1][2]
        if miara == "stretch" and len(q) >= 10:
            z = np.mean([min(a[1] - a[0], a[0] - a[2]) for a in q[-10:]])
        if miara == "dual" and len(q) >= 4:
            a = np.array(q[-4:])
            z = max(a[:, 1].max() - a[:, 3].min(), a[:, 3].max() - a[:, 2].min())
        if z is not None and k * z >= 0.0010:
            for j in i:
                if (czas.minuta_doby(m.t[j : j + 1])[0] - 1020) % 1440 >= 1380:
                    break
                gora, dol = m.h[j] > o + k * z, m.l[j] < o - k * z
                if gora or dol:
                    if gora != dol:
                        oczekiwane.append((int(m.t[j]) + 60, 1 if gora else -1, round(float(o), 8)))
                    break
        if pelna:
            pelne.append(i)
    w = zdarzenia("od_otwarcia", m, miara=miara, k=k)
    assert len(oczekiwane) > 20
    assert [
        (int(t), int(a), round(float(b), 8)) for t, a, b in zip(w.znane, w.kier, w.sl, strict=True)
    ] == oczekiwane


@pytest.mark.parametrize("klocek", ["od_otwarcia", "dzien_nietypowy"])
def test_wyjscie_o_16_i_wejscia_dopiero_od_18(klocek):
    # Two weeks around the change of the clock in New York.
    m = szlak([(0, 1.1), (240, 1.1)])
    for interwal in ("M15", "H1", "H4"):
        s = zloz(m, interwal)
        w = REJESTR[klocek].wyjscia(s, REJESTR[klocek].ustawienia())
        assert (np.diff(w.znane) > 0).all() and np.array_equal(w.long, w.short)
        for t in m.t[60::7].tolist():
            minuta = (int(czas.minuta_doby(np.array([t]))[0]) - 1020) % 1440
            assert stan(w, t) == (minuta >= 1380 or minuta < 60), (interwal, tekst_ny(t))


def test_godziny_wyjscia_sa_znane_takze_przed_zamknieciem_swiecy():
    """A cut inside a candle, or right after a weekend that opened late, must not change the clock."""
    m = szlak([(0, 1.1), (240, 1.1)], zostaw=lambda g: ~((g >= 96) & (g < 97.5)))
    for klocek, interwal in (("od_otwarcia", "H4"), ("od_otwarcia", "H1"), ("luka_weekendowa", "H4")):
        k = REJESTR[klocek]
        s = zloz(m, interwal)
        pelne = k.wyjscia(s, k.ustawienia())
        for g in (97.6, 97.9, 121.1, 142.5, 143.2):
            t = chwila(g)
            u = k.wyjscia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), k.ustawienia())
            a, b = pelne.znane <= t, u.znane <= t
            assert np.array_equal(pelne.znane[a], u.znane[b]) and np.array_equal(pelne.long[a], u.long[b])


# --- sciesnienie ---------------------------------------------------------------------------------


def z_dni(dni, **k):
    """Every day opens and closes in the middle of its (low, high); hours next to 17:00 are wild."""
    pkt = []
    for d, (l, h) in enumerate(dni):
        s = (l + h) / 2
        ksztalt = ((0, s), (0.5, s + 0.02), (1, s), (6, h), (15, l), (23.75, s), (23.9, s - 0.02))
        pkt += [(24 * d + g, c) for g, c in ksztalt]
    return szlak([*pkt, (24 * len(dni), pkt[-1][1])], **k)


def aktywny(z, t):
    return sorted(int(k) for k in z.kier[(z.znane <= t) & (z.niewazne > t)])


def test_najwezszy_z_siedmiu_dni():
    # Ranges in pips. Day 7 is the narrowest of seven; day 9 has the same range, so it is not narrower.
    dni = [(1.1 - z / 20000, 1.1 + z / 20000) for z in (50, 60, 70, 55, 65, 75, 40, 45, 40, 80)]
    m = z_dni(dni)
    t = chwila(7 * 24)
    z = zdarzenia("sciesnienie", m, "D", uklad="nr7")
    assert z.znane.tolist() == [t, t] and sorted(z.kier.tolist()) == [-1, 1]
    # Known at 17:00 after that day and active for the whole next day, not a minute longer.
    assert [aktywny(z, x) for x in (t - 1, t, t + DOBA - 1, t + DOBA)] == [[], [-1, 1], [-1, 1], []]
    assert set(zdarzenia("sciesnienie", m, "D", uklad="nr4").znane.tolist()) == {t}


def test_swieca_wewnetrzna_i_id_nr4():
    # Day 2 is inside day 1. Day 5 is inside day 4 and the narrowest of four.
    # Day 6 shares its low with day 5, so it is not inside.
    dni = [
        (1.09, 1.11), (1.095, 1.105), (1.09, 1.10), (1.085, 1.115), (1.096, 1.104), (1.096, 1.103), (1.09, 1.11),
    ]  # fmt: skip
    m = z_dni(dni)
    assert set(zdarzenia("sciesnienie", m, "D", uklad="id").znane.tolist()) == {chwila(48), chwila(120)}
    assert set(zdarzenia("sciesnienie", m, "D", uklad="id_nr4").znane.tolist()) == {chwila(120)}
    assert set(zdarzenia("sciesnienie", m, "D").znane.tolist()) == {chwila(120)}


def test_uklad_z_piatku_jest_wazny_przez_caly_poniedzialek_a_swieto_sie_nie_liczy():
    od = z_ny("2024-03-06 17:00")  # the day that belongs to Thursday
    dni = [(1.09, 1.11), (1.095, 1.105), (1.09, 1.11)]
    z = zdarzenia("sciesnienie", z_dni(dni, od=od), "D", uklad="id")
    assert tekst_ny(int(z.znane[0])) == "2024-03-08 17:00"
    assert tekst_ny(int(z.niewazne[0])) == "2024-03-11 17:00"
    # The same day with nine hours of trading is a holiday, not a squeeze.
    krotki = z_dni(dni, od=od, zostaw=lambda g: (g < 24) | (g >= 39))
    assert len(zdarzenia("sciesnienie", krotki, "D", uklad="id")) == 0


# --- zmiennosc -----------------------------------------------------------------------------------


@pytest.mark.parametrize("miara", ["m5", "rm"])
def test_stan_zmiennosci_zgodny_z_definicja(losowe, miara):
    m = losowe
    pelne = [i for _, (i, p) in sorted(doby(m).items()) if p]
    zamk = czas.poczatek_swiecy(m.t, DOBA) + DOBA
    p = np.full(len(pelne), np.nan)
    if miara == "m5":
        rv = []
        for i in pelne:
            piatki = m.t[i] // 300
            c = m.c[i][np.r_[piatki[1:] != piatki[:-1], True]]
            rv.append((np.diff(100 * np.log(c)) ** 2).sum())
        for d in range(21, len(rv)):
            p[d] = np.sqrt((rv[d] + np.mean(rv[d - 4 : d + 1]) + np.mean(rv[d - 21 : d + 1])) / 3)
    else:
        r = 100 * np.diff(np.log([m.c[i[-1]] for i in pelne]))
        v = r[0] ** 2
        for d in range(2, len(pelne)):
            v = 0.94 * v + 0.06 * r[d - 1] ** 2
            p[d] = v if d >= 22 else np.nan
    z = {
        k: zdarzenia("zmiennosc", m, "D", stan=k, miara=miara, okno=20)
        for k in ("wysoka", "niska", "nie_wysoka")
    }
    ile = 0
    for d in range(len(p)):
        t = int(zamk[pelne[d][-1]])
        if t > m.wiedza_do:
            break
        w = p[max(0, d - 19) : d + 1]
        ranga = (w <= p[d] + 1e-12).mean() if len(w) == 20 and not np.isnan(w).any() else np.nan
        oczekiwane = {"wysoka": ranga >= 0.7, "niska": ranga <= 0.3, "nie_wysoka": ranga < 0.7}
        for k, jest in oczekiwane.items():
            # The state cannot change before the next day closes, whatever happens during that day.
            for x in (t, int(czas.dodaj_minuty_rynku(np.array([t]), 1440)[0]) - 60):
                assert aktywny(z[k], x) == ([-1, 1] if jest else []), (k, tekst_ny(x))
        ile += not np.isnan(ranga)
    assert ile > 25


def test_burzliwy_dzien_zmienia_stan_dopiero_po_swoim_zamknieciu():
    g = np.random.default_rng(3)
    m = bladzenie(OD, 80, 3, krok=0.0001)
    # The last complete day is ten times wilder than all days before it.
    nr = czas.numer_doby_fx(m.t)
    ostatnia = nr == nr[-1] - 1
    x = m.c.copy()
    x[ostatnia] += np.cumsum(g.normal(0, 0.001, ostatnia.sum()))
    b = replace(m, o=x, h=x, l=x, c=x)
    z = zdarzenia("zmiennosc", b, "D", stan="wysoka", okno=20, prog=95)
    koniec = int(czas.poczatek_swiecy(b.t[ostatnia][:1], DOBA)[0]) + DOBA
    assert aktywny(z, koniec) == [-1, 1] and aktywny(z, koniec - 60) == []


def test_minuty_przelomu_nie_zmieniaja_miar_dnia(losowe):
    """A wider spread around 17:00 pushes bid down. None of the daily measures may see it."""
    m = losowe
    minuta = czas.minuta_doby(m.t)
    ile = np.where((minuta >= 1005) & (minuta < 1080), 0.03, 0.0)
    b = replace(m, o=m.o - ile, h=m.h - ile, l=m.l - 2 * ile, c=m.c - ile)
    for klocek, interwal, p in (
        ("zmiennosc", "D", {"okno": 20}), ("sciesnienie", "D", {}), ("od_otwarcia", "H1", {}),
        ("od_otwarcia", "H1", {"miara": "dual"}), ("dzien_nietypowy", "H1", {"n": 10, "k": 1}),
    ):  # fmt: skip
        a, c = zdarzenia(klocek, m, interwal, **p), zdarzenia(klocek, b, interwal, **p)
        assert len(a) > 3 and a.rowne_do(c, m.wiedza_do), klocek


# --- dzien_nietypowy -----------------------------------------------------------------------------

# Five quiet days: +0.1%, -0.1%... from 18:00 to 16:45, every day opening at 1.1000.
SPOKOJNE = [p for d in range(5) for p in ((24 * d + 1, 1.1), (24 * d + 23.75, 1.1 * (1 + 0.001 * (-1) ** d)))]


@pytest.mark.parametrize("kier", [1, -1])
def test_w_trakcie_nietypowego_dnia(kier):
    # Threshold by hand: mean 0.02%, deviation 0.10954%, so 1.1 * (1 + 0.23909%) = 1.10263.
    x = np.array([0.1, -0.1, 0.1, -0.1, 0.1])
    prog = 1.1 * (1 + (x.mean() + 2 * x.std(ddof=1)) / 100)
    assert prog == pytest.approx(1.10263, abs=1e-5)
    pkt = [
        (0, 1.1), *SPOKOJNE, (121, 1.1), (125.4, 1.1), (125.5, 1.1040), (125.6, 1.1), (130, 1.1), (132, 1.1080),
        (143, 1.1080), (144, 1.1080),
    ]  # fmt: skip
    m = szlak(pkt)
    if kier < 0:  # a mirrored price has other percents, so take the reciprocal and count them again
        m = replace(m, o=1.21 / m.o, h=1.21 / m.l, l=1.21 / m.h, c=1.21 / m.c)
        y = 100 * (1 / (1 + x / 100) - 1)
        prog = 1.1 * (1 + (y.mean() - 2 * y.std(ddof=1)) / 100)
    z = zdarzenia("dzien_nietypowy", m, n=5)
    # The wick at 22:30 closes back below. Price is beyond from hour 130.7, so the candle closed at 131 counts.
    assert [(int(t), int(k)) for t, k in zip(z.znane, z.kier, strict=True)] == [(chwila(131), kier)]
    assert z.strefa_od[0] == pytest.approx(prog) and z.sl_typ[0] == CENA
    assert z.sl[0] == pytest.approx((1.1 + prog) / 2)
    assert zdarzenia("dzien_nietypowy", m, n=5, sl_czesc=0).sl[0] == pytest.approx(1.1)


@pytest.mark.parametrize("tryb", ["w_trakcie", "po_dniu", "po_dniu_za"])
def test_dzien_nietypowy_zgodny_z_definicja_na_losowych_cenach(losowe, tryb):
    m, s, n, k = losowe, zloz(losowe, "H1"), 10, 1.0
    d1 = zloz(m, "D")
    a = atr(d1.h, d1.l, d1.c, 14)
    doba, koniec = czas.numer_doby_fx(s.t), (czas.minuta_doby(s.t) - 1020) % 1440 + 60
    oczekiwane, wczesniejsze, wczoraj_pelna = set(), [], False
    for d, (i, pelna) in sorted(doby(m).items()):
        o, c = float(m.o[i[0]]), float(m.c[i[-1]])
        swiece = [j for j in np.flatnonzero(doba == d) if koniec[j] < 1380]
        if tryb == "w_trakcie" and len(wczesniejsze) >= n:
            x = np.array([100 * (q[1] / q[0] - 1) for q in wczesniejsze[-n:]])
            for kier in (1, -1):
                prog = o * (1 + (x.mean() + kier * k * x.std(ddof=1)) / 100)
                for j in swiece:
                    if koniec[j] > 60 and kier * (s.c[j] - prog) > 0:
                        sl = (o + prog) / 2
                        if kier * (prog - o) > 0 and kier * (s.c[j] - sl) >= 0.0010:
                            oczekiwane.add((int(s.znane[j]), kier, round(float(sl), 7)))
                        break
        if tryb != "w_trakcie" and wczoraj_pelna and len(wczesniejsze) > n + 1:
            zamk = np.array([q[1] for q in wczesniejsze])
            r = 100 * (zamk[1:] / zamk[:-1] - 1)
            # The abnormal day itself stays out of its own mean and deviation.
            ost, okno = r[-1], r[-1 - n : -1]
            for strona in (1, -1):
                if strona * (ost - okno.mean()) <= k * okno.std(ddof=1):
                    continue
                kier = -strona if tryb == "po_dniu" else strona
                for j in swiece:
                    if koniec[j] >= 120 and kier * (s.c[j] - s.o[j]) > 1e-9:
                        q = np.searchsorted(d1.znane, s.znane[j], side="right") - 1
                        if not np.isnan(a[q]):
                            oczekiwane.add((int(s.znane[j]), kier, round(float(a[q]), 7)))
                        break
        if pelna:
            wczesniejsze.append((o, c))
        wczoraj_pelna = bool(pelna)
    z = zdarzenia("dzien_nietypowy", m, tryb=tryb, n=n, k=k)
    assert len(oczekiwane) > 8
    assert {
        (int(t), int(q), round(float(x), 7)) for t, q, x in zip(z.znane, z.kier, z.sl, strict=True)
    } == oczekiwane
    assert (z.sl_typ == (CENA if tryb == "w_trakcie" else DYSTANS)).all()


@pytest.mark.parametrize("piatek", ["2024-03-08", "2024-03-15", "2024-11-01"])
def test_po_nietypowym_piatku_sygnal_jest_w_niedziele_wieczorem(piatek):
    """Also over the weekends in which the clock changes in New York."""
    koniec = czas.lokalny(np.array([z_ny(f"{piatek} 17:00")]))
    od = int(czas.z_lokalnego(koniec - 19 * DOBA)[0])  # Sunday, 15 days of market before
    zamkniecia = [1.1 + 0.001 * (d % 2) for d in range(14)] + [1.112]
    pkt = [(0, 1.1), *((24 * d + g, c) for d, c in enumerate(zamkniecia) for g in (20, 24))]
    m = szlak([*pkt, (361, 1.112), (364, 1.111), (383, 1.111)], od=od)
    z = zdarzenia("dzien_nietypowy", m, tryb="po_dniu", n=5)
    niedziela_19 = int(czas.z_lokalnego(koniec + 2 * DOBA + 2 * czas.GODZINA)[0])
    assert z.znane.tolist() == [niedziela_19] and z.kier.tolist() == [-1]


# --- luka_weekendowa -----------------------------------------------------------------------------

PIATEK = z_ny("2024-01-05 09:00")


def po_tygodniach(t, w):
    return int(czas.z_lokalnego(czas.lokalny(np.array([t])) + w * czas.TYDZIEN)[0])


def niedziela(w, godzina="18:15"):
    return po_tygodniach(z_ny(f"2024-01-07 {godzina}"), w)


def weekendy(luki, kier=1, *, otwarcie=0, falszywe=0.02):
    """Fridays from 9:00 to 17:00 and Sundays from 17:00 to 20:00, joined by the given gaps in percent.

    Minutes from 16:45 to 18:00 quote a price that is far too low, as bid does when the spread widens.
    """
    t, c, cena = [], [], 1.1
    for w, luka in enumerate(luki):
        # A wave of 10 pips, so that ATR is not zero.
        x = cena + 0.001 * np.sin(np.arange(480) / 40)
        x[464], x[465:] = cena, cena - falszywe
        t.append(po_tygodniach(PIATEK, w) + 60 * np.arange(480))
        c.append(x)
        cena *= np.exp(kier * luka / 100)
        x = np.full(180, cena)
        x[:60], x[90:] = cena - falszywe, cena + 0.0005
        t.append((niedziela(w, "17:00") + 60 * np.arange(180))[otwarcie:])
        c.append(x[otwarcie:])
    t, x = np.concatenate(t), np.concatenate(c)
    return m1_z_cen(int(t[0]), np.stack([x] * 4, 1), minuty=(t - t[0]) // 60)


LUKI = [0.05, -0.04, 0.02, 0.01, -0.03, 0.03, -0.02, 0.04, 0.30, -0.01, 0.20]


@pytest.mark.parametrize("kier", [1, -1])
def test_luka_poza_kwantylem_wczesniejszych_weekendow(kier):
    m = weekendy(LUKI, kier)
    z = zdarzenia("luka_weekendowa", m, "M15", kwantyl=10, min_weekendow=8)
    # Weekend 9 is beyond everything before it. Weekend 11 is beyond 0.075, the 90% quantile of the ten
    # before it; the quantile of all eleven would be 0.20 and the gap would not exceed it.
    assert np.quantile(LUKI[:10], 0.9) == pytest.approx(0.075) and np.quantile(LUKI, 0.9) == 0.2
    assert z.znane.tolist() == [niedziela(8), niedziela(10)] and z.kier.tolist() == [-kier, -kier]
    d = zloz(m, "D")
    q = np.searchsorted(d.znane, z.znane, side="right") - 1
    assert (z.sl_typ == DYSTANS).all() and np.allclose(z.sl, 1.5 * atr(d.h, d.l, d.c, 14)[q])
    assert np.isnan(z.tp1).all()


def test_kwantyl_nie_zna_nastepnych_weekendow():
    luki = [0.05, -0.05, 0.03, -0.03, 0.02, -0.02, 0.01, 0.06, 0.4, -0.4, 0.5, -0.5, 0.6, -0.6]
    z = zdarzenia("luka_weekendowa", weekendy(luki), "M15", kwantyl=10, min_weekendow=7)
    # 0.06 was the largest so far. The first seven weekends have nothing to be compared with.
    assert z.znane[0] == niedziela(7) and z.kier[0] == -1


def test_luka_wieksza_niz_czesc_atr_z_tp_na_cenie_z_piatku():
    m = weekendy([0.01] * 9 + [0.5], falszywe=0)
    z = zdarzenia("luka_weekendowa", m, "M15", prog="atr", prog_atr=1, cel="piatek")
    assert z.znane.tolist() == [niedziela(9)] and z.kier.tolist() == [-1]
    assert z.tp_typ[0] == CENA and z.tp1[0] == pytest.approx(1.1 * np.exp(0.0009))


@pytest.mark.parametrize(
    ("otwarcie", "godzina", "wejscie"),
    [(0, "18:15", "18:15"), (45, "18:15", "18:45"), (80, "18:30", "19:20")],
)
def test_wejscie_po_luce_najwczesniej_gdy_pozwala_silnik(otwarcie, godzina, wejscie):
    m = weekendy([*LUKI[:9], 0.0], otwarcie=otwarcie)
    p = {"kwantyl": 10, "min_weekendow": 8}
    z = zdarzenia("luka_weekendowa", m, "M15", **p)
    z = z.wybierz(z.znane < niedziela(9, "17:00"))
    assert z.znane.tolist() == [niedziela(8, godzina)]
    zl = Zlecenia(
        z.znane, z.znane, z.znane + 7200, z.niewazne, z.kier, z.limit, z.sl_typ, z.sl, z.tp_typ, z.tp1, z.tp2, z.udzial1,
    )  # fmt: skip
    k = REJESTR["luka_weekendowa"]
    x = symuluj(Tasma.z(m), zl, Koszty(), k.wyjscia(zloz(m, "M15"), k.ustawienia(p)))
    assert x.wejscie_t.tolist() == [niedziela(8, wejscie)]


@pytest.mark.parametrize(("kiedy", "dzien"), [("piatek", 4), ("sroda", 2), ("poniedzialek", 0)])
def test_wyjscie_z_luki_w_wybranym_dniu(kiedy, dzien):
    m = szlak([(0, 1.1), (240, 1.1)])
    k = REJESTR["luka_weekendowa"]
    w = k.wyjscia(zloz(m, "M15"), k.ustawienia({"wyjscie": kiedy}))
    start = z_ny("2024-03-10 18:00")
    for t in m.t[m.t >= start][::11].tolist():
        g = (t - start) / 3600
        assert stan(w, t) == (g % 168 >= 24 * dzien + 22), tekst_ny(t)


# --- strategie -----------------------------------------------------------------------------------


def _plik(nazwa):
    return json.loads((sciezki.wbudowane() / f"{nazwa}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dlugie():
    return Rynek(bladzenie(OD, 1500, 5, krok=0.0003, w_minucie=2))


@pytest.mark.parametrize("nazwa", STRATEGIE)
def test_strategie_maja_zlecenia_w_kazdym_wariancie(dlugie, nazwa):
    b = badanie.rozwin(_plik(nazwa))
    assert 1 < len(b.warianty) <= 7
    for w, opis in zip(b.warianty, b.opisy, strict=True):
        s = wczytaj(w)
        assert "{" not in opisz(s) and opis
        assert len(zbuduj(s, dlugie).zlecenia) >= 5, opis


@pytest.mark.parametrize("nazwa", STRATEGIE)
def test_straznik_przyszlosci_przepuszcza_strategie(nazwa):
    d = _plik(nazwa)
    # Shorter memory than in the study, so that 200 days are enough for signals.
    krotko = {"okno": 20, "n": 10, "min_weekendow": 5, "kwantyl": 25}
    for w in (*d["kontekst"], d["sygnal"]):
        znane = {p.klucz for p in REJESTR[w["klocek"]].parametry}
        w["ustawienia"] = {**w["ustawienia"], **{k: v for k, v in krotko.items() if k in znane}}
    m = bladzenie(OD, 200, 9, krok=0.0002, w_minucie=4)
    s, r = wczytaj(d), Rynek(m)
    plan = zbuduj(s, r)
    assert len(plan.zlecenia) > 3
    sprawdz(lambda x: zbuduj(s, Rynek(x)), m, plan, szybko=lambda t: zbuduj(s, r.do(t)), kroki=s.kroki)


@pytest.mark.parametrize("nazwa", STRATEGIE[:2])
def test_transakcje_dnia_koncza_sie_przed_przelomem(dlugie, nazwa):
    s = wczytaj(_plik(nazwa))
    p = zbuduj(s, dlugie)
    x = symuluj(Tasma.z(dlugie.m1), p.zlecenia, Koszty(), p.wyjscia, s.okna)
    assert len(x) > 10
    minuta = (czas.minuta_doby(x.wyjscie_t) - 1020) % 1440
    assert np.array_equal(czas.numer_doby_fx(x.wejscie_t), czas.numer_doby_fx(x.wyjscie_t))
    assert (minuta <= 1380).all()
