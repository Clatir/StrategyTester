"""Random levels of support and resistance, of Fibonacci zones and of round numbers (T99)."""

import json
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, m1_z_cen, plasko, sciezka, ze_swiec
from test_harmoniczne import OD
from test_price_action import zdarzenia

from tester import czas
from tester.klocki import REJESTR
from tester.klocki.narzedzia import NA_MIEJSCU, atr, ruchy, swingi, ulamki, wczesniejsze
from tester.przyszlosc import sprawdz, wersje
from tester.silnik.stale import NIGDY
from tester.strategia import Rynek, wczytaj
from tester.swiece import zloz

P = 0.0001
STRATEGIE = Path(__file__).parent.parent.parent / "strategie"
WARIANTY = [
    ("poziom", "H1", {}), ("poziom", "H4", {"strefa": 0.5, "swing": 3}), ("fibo", "H1", {}),
    ("fibo", "H4", {"strefa_od": 38.2, "strefa_do": 50, "min_atr": 1}), ("okragle", "M15", {"siatka": 50}),
    ("okragle", "M15", {"siatka": 50, "cel": "poziom"}), ("okragle", "H1", {"siatka": 50, "tryb": "odbicie"}),
]  # fmt: skip


def losowe(klocek, m1, interwal="H1", los=0, **p):
    k = REJESTR[klocek]
    return k.losowy(zloz(m1, interwal), m1, k.ustawienia(p), los)


def srodek(z):
    return (z.strefa_od + z.strefa_do) / 2


def odleglosc(m1, z, interwal="H1"):
    """From the level to the close at which it became known, in ATR(14); above zero ahead of the level."""
    s = zloz(m1, interwal)
    i = np.searchsorted(s.znane, z.znane)
    return z.kier * (s.c[i] - srodek(z)) / atr(s.h, s.l, s.c, 14)[i]


def bez_pierwszych(z, ile=20):
    """The events that have at least `ile` earlier ones of their own side."""
    return z.wybierz(
        np.array([((z.znane < t) & (z.kier == k)).sum() >= ile for t, k in zip(z.znane, z.kier, strict=True)])
    )


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 500, 5, krok=0.0002)


@pytest.fixture(scope="module")
def dlugie():
    return bladzenie(OD, 1500, 6, krok=0.0002)


# --- an earlier event of the same side ---------------------------------------------------------------


def test_wczesniejsze_zdarzenie_tej_samej_strony():
    g = np.random.default_rng(1)
    znane = np.sort(g.integers(0, 400, 300)) * 3600  # many at the same moment
    kier = g.choice([1, -1], 300)
    w = wczesniejsze(4, znane, kier)
    for i, j in enumerate(w):
        wolno = np.flatnonzero((znane < znane[i]) & (kier == kier[i]))
        assert j in wolno if len(wolno) >= 20 else j == -1
    assert np.array_equal(w, wczesniejsze(4, znane, kier)) and not np.array_equal(
        w, wczesniejsze(5, znane, kier)
    )
    for i in (0, 1, 60, 211):  # what comes later changes nothing
        ile = np.searchsorted(znane, znane[i])
        assert np.array_equal(w[:ile], wczesniejsze(4, znane[:ile], kier[:ile]))


def test_kazde_wczesniejsze_zdarzenie_ma_te_sama_szanse():
    znane = 1_600_000_000 + 3600 * np.arange(26)
    w = np.array([wczesniejsze(los, znane, np.ones(26, int))[-1] for los in range(5000)])
    assert np.bincount(w, minlength=25) == pytest.approx(200, abs=60) and w.max() == 24


# --- every block -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("klocek", "interwal", "p"), WARIANTY)
def test_ten_sam_numer_daje_to_samo_a_inny_co_innego(dane, klocek, interwal, p):
    a, b, c = (losowe(klocek, dane, interwal, los, **p) for los in (7, 7, 8))
    zwykle = zdarzenia(klocek, dane, interwal, **p)
    assert min(len(a), len(c)) > 20 and a.rowne_do(b, NIGDY)
    for x, y in ((a, c), (a, zwykle), (c, zwykle)):
        assert len(np.intersect1d(srodek(x), srodek(y))) < 0.05 * len(x)


@pytest.mark.parametrize(("klocek", "interwal", "p"), WARIANTY)
def test_na_miejscu_zostaja_te_poziomy_ktore_graja_losowe_wersje(dane, klocek, interwal, p):
    zwykle = zdarzenia(klocek, dane, interwal, **p)
    if klocek == "poziom":  # the others do not draw from earlier events
        zwykle = bez_pierwszych(zwykle)
    z = losowe(klocek, dane, interwal, NA_MIEJSCU, **p)
    assert len(z) > 20 and z.rowne_do(zwykle, NIGDY)


@pytest.mark.parametrize(("klocek", "interwal", "p"), WARIANTY)
def test_nie_zna_przyszlosci(dane, klocek, interwal, p):
    g = np.random.default_rng(3)
    for los in (NA_MIEJSCU, 0, 3):
        pelne = losowe(klocek, dane, interwal, los, **p)
        konce = pelne.niewazne[pelne.niewazne < NIGDY]
        chwile = {int(t) + d for t in g.choice(np.r_[pelne.znane, konce], 6) for d in (-60, 0, 60)}
        chwile |= {int(dane.t[0]), int(dane.t[0]) + 60, *g.choice(dane.t[len(dane) // 4 :], 6).tolist()}
        for t in sorted(chwile):
            uciete = losowe(klocek, dane.do(t), interwal, los, **p)
            assert not (uciete.znane > t).any() and pelne.rowne_do(uciete, t), (los, t)


@pytest.mark.parametrize(
    ("nazwa", "zmiana"),
    [("5.2", {}), ("5.3", {}), ("7.11", {}), ("7.11", {"tryb": "odbicie", "sl_pipsy": 15, "cel": "poziom"})],
)
def test_strategia_na_losowych_poziomach_przechodzi_straznika(dane, dlugie, nazwa, zmiana):
    d = json.loads(next(STRATEGIE.glob(f"{nazwa}-*.json")).read_text(encoding="utf-8"))
    d["sygnal"]["ustawienia"] |= zmiana
    r, s = Rynek(dane if nazwa == "7.11" else dlugie), wczytaj(d)  # H4 needs more time for enough events
    assert len(s.z_poziomami) == 1
    (zwykla,), w = wersje([s], r), wersje([s.z_losowymi(3)], r)
    a, b = zwykla.plan.zlecenia, w[0].plan.zlecenia
    assert len(b) > 10 and not np.array_equal(a.gotowe, b.gotowe)
    sprawdz(w, r)


# --- support and resistance --------------------------------------------------------------------------


@pytest.mark.parametrize("p", [{}, {"strefa": 1, "odbicia": 3}])
def test_poziom_zmienia_tylko_cene(dane, p):
    wszystkie = zdarzenia("poziom", dane, **p)
    zwykle, z = bez_pierwszych(wszystkie), losowe("poziom", dane, **p)
    assert len(wszystkie) - len(zwykle) >= 40 and len(z) > 100
    assert np.array_equal(z.znane, zwykle.znane) and np.array_equal(z.kier, zwykle.kier)
    assert np.allclose(z.strefa_do - z.strefa_od, zwykle.strefa_do - zwykle.strefa_od, 0, 1e-12)
    assert (np.abs(srodek(z) - srodek(zwykle)) > 1e-7).mean() > 0.99
    # The distance of each comes from an earlier level of the same side.
    x, y = odleglosc(dane, z), odleglosc(dane, wszystkie)
    for i in range(len(z)):
        stare = y[(wszystkie.znane < z.znane[i]) & (wszystkie.kier == z.kier[i])]
        assert np.abs(stare - x[i]).min() < 1e-8


def test_losowy_poziom_ginie_tak_jak_zwykly(dane):
    s, z = zloz(dane, "H1"), losowe("poziom", dane)
    for i in range(len(z)):
        dalej = z.strefa_od[i] if z.kier[i] > 0 else z.strefa_do[i]
        za = s.znane[(s.znane > z.znane[i]) & (z.kier[i] * (s.c - dalej) < -1e-9)]
        odbicie = np.searchsorted(s.t, z.pkt_t[i, 1])
        zapomniany = s.znane[odbicie + 250] if odbicie + 250 < len(s) else NIGDY
        assert z.niewazne[i] == min(za[0] if len(za) else NIGDY, zapomniany)
    assert (z.niewazne > z.znane).all()


def test_losowe_poziomy_leza_tak_daleko_jak_zwykle(dlugie):
    zwykle, los = zdarzenia("poziom", dlugie), [losowe("poziom", dlugie, los=i) for i in range(40)]
    x = odleglosc(dlugie, zwykle)
    y = np.concatenate([odleglosc(dlugie, z) for z in los])
    strona = np.concatenate([z.kier for z in los])
    for k in (1, -1):
        a, b = x[zwykle.kier == k], y[strona == k]
        assert len(a) > 500 and b.mean() == pytest.approx(a.mean(), abs=0.07)
        q = [0.05, 0.25, 0.5, 0.75, 0.95]
        assert np.quantile(b, q) == pytest.approx(np.quantile(a, q), abs=0.15)
        # A price already a bit behind the level stays behind it.
        assert (b < 0).mean() == pytest.approx((a < 0).mean(), abs=0.01) and b.min() == pytest.approx(a.min())


def test_losowy_poziom_policzony_recznie():
    """Every candle is 10 pips tall, so ATR is 10 pips. Price swings between lows at 0 and tops at 35 pips.

    The candle that confirms low number j closes at 15 + 0.1j, so the level at 0 is 1.5 + 0.01j ATR away.
    The top after it is confirmed by a close at 20 - 0.1j, which is again 1.5 + 0.01j ATR.
    """
    x = []
    for j in range(24):
        for dol in (0, 5, 10, 15, 20, 25, 20, 15, 10, 5):
            zamkniecie = {10: 15 + 0.1 * j} if len(x) % 10 < 5 else {15: 20 - 0.1 * j}
            x.append((dol, zamkniecie.get(dol, dol + (7.5 if len(x) % 10 < 5 else 2.5))))
    c = [y for _, y in x]
    cala = [tuple(1.1 + v * P for v in (o, d + 10, d, z)) for o, (d, z) in zip([5, *c], x, strict=False)]
    m1 = ze_swiec(OD, cala, minuty=15)  # ends before the weekend, which would cut out some candles
    s, zwykle = zloz(m1, "M15"), zdarzenia("poziom", m1, "M15")
    assert atr(s.h, s.l, s.c, 14)[13:] == pytest.approx(10 * P)
    for kier, poziom in ((1, 0), (-1, 35)):
        strona = zwykle.wybierz(zwykle.kier == kier)
        assert srodek(strona) == pytest.approx(1.1 + poziom * P)
        for los in range(6):
            z = losowe("poziom", m1, "M15", los)
            z = z.wybierz(z.kier == kier)
            assert np.array_equal(z.znane, strona.znane[20:]) and len(z) >= 2
            # Event 20 draws from events 0-19: the close moves the level by 0.1 pip for each cycle between.
            j = int(ulamki(los, z.znane[:1], kier)[0] * 20)
            nowy = 1.1 + (poziom + kier * 0.1 * (20 - j)) * P
            assert z.strefa_od[0] == pytest.approx(nowy - 2.5 * P, abs=1e-9)
            assert z.strefa_do[0] == pytest.approx(nowy + 2.5 * P, abs=1e-9)


# --- Fibonacci ---------------------------------------------------------------------------------------


def _ruchy(m1, interwal="H1", min_atr=2.0):
    s = zloz(m1, interwal)
    a = atr(s.h, s.l, s.c, 14)
    r = ruchy(s.h, s.l, s.h_t, s.l_t, a, swingi(s.h, s.l, 5), 2, min_atr)
    return [(int(s.t[a]), int(s.t[b]), int(k), int(s.znane[z])) for a, b, z, k in r]


def test_fibo_losuje_miejsce_strefy_dla_kazdego_ruchu(dane):
    """Each move behaves like in the ordinary block set to the zone drawn for it."""
    szer = 78.6 - 61.8
    od = {}
    for los in (0, 1):
        z = losowe("fibo", dane, los=los)
        mam = {(*map(int, t[:2]), int(k)): i for i, (t, k) in enumerate(zip(z.pkt_t, z.kier, strict=True))}
        r = _ruchy(dane)
        assert len(mam) == len(z) > 100 and set(mam) <= {x[:3] for x in r}
        for a, b, k, znany in r[:: len(r) // 60]:
            u = float(ulamki(los, np.array([znany]), k)[0])
            od[los, a, b, k] = 10 + u * (89 - szer)
            wzor = zdarzenia("fibo", dane, strefa_od=od[los, a, b, k], strefa_do=od[los, a, b, k] + szer)
            wzor = wzor.wybierz((wzor.pkt_t[:, 0] == a) & (wzor.pkt_t[:, 1] == b) & (wzor.kier == k))
            assert len(wzor) == ((a, b, k) in mam)
            if len(wzor):
                jedno = z.wybierz(np.array([mam[a, b, k]]))
                for pole in ("znane", "niewazne", "sl", "tp1", "tp2", "start_c", "strefa_od", "strefa_do"):
                    assert getattr(jedno, pole) == pytest.approx(getattr(wzor, pole), rel=0, abs=1e-12), pole
    x = np.array(list(od.values()))
    assert x.min() < 20 and 72 < x.max() <= 99 - szer and x.mean() == pytest.approx(46, abs=5)


def test_strefa_fibo_zostaje_w_granicach_i_ma_te_sama_szerokosc(dlugie):
    for los in range(5):
        z = losowe("fibo", dlugie, los=los, strefa_od=50, strefa_do=60)
        start, koniec = z.pkt_c[:, 0], z.pkt_c[:, 1]
        blizej, dalej = (
            np.where(z.kier > 0, *x) for x in ((z.strefa_do, z.strefa_od), (z.strefa_od, z.strefa_do))
        )
        plytko, gleboko = (koniec - blizej) / (koniec - start), (koniec - dalej) / (koniec - start)
        assert gleboko - plytko == pytest.approx(0.1) and plytko.min() >= 0.1 - 1e-9
        assert gleboko.max() <= 0.99 + 1e-9 and np.ptp(plytko) > 0.7
    # Nowhere else to go: the widest zone stays where it is.
    pelna = {"strefa_od": 10, "strefa_do": 99}
    a, b = losowe("fibo", dlugie, **pelna), zdarzenia("fibo", dlugie, **pelna)
    assert np.array_equal(a.znane, b.znane) and np.allclose(srodek(a), srodek(b), 0, 1e-12)


def test_losowa_strefa_fibo_policzona_recznie():
    """Up from 1.1000 to 1.1200, back to 1.1060 (70%), up again. The lowest close before is at 68.85%."""
    m1 = sciezka(OD, [(0, 1.104), (8, 1.1), (24, 1.12), (36.2, 1.106), (48, 1.115)])
    s, ile = zloz(m1, "H1"), 0
    znany = s.znane[26:27]  # of the two candles that reach the top the later one counts: 24, known after 26
    assert (1.12 - s.c[35]) / 0.02 == pytest.approx(0.6885, abs=1e-4)
    for los in range(60):
        od = 0.10 + 0.722 * float(ulamki(los, znany, 1)[0])  # 99 - 10 - 16.8 = 72.2%
        z = losowe("fibo", m1, los=los)
        # Touched at 70% at the deepest, and no close beyond the other edge.
        assert len(z) == (0.5205 <= od <= 0.70)
        if len(z):
            ile += 1
            assert z.znane[0] == s.znane[36]
            assert z.strefa_do[0] == pytest.approx(1.12 - od * 0.02)
            assert z.strefa_od[0] == pytest.approx(1.12 - (od + 0.168) * 0.02)
            assert z.tp1[0] == pytest.approx(1.12) and 1.0995 < z.sl[0] < 1.1
    assert 5 < ile < 30


# --- round numbers -----------------------------------------------------------------------------------


def _przesuniecie(los, siatka=100):
    """In pips, a whole number of points, from one point to one point less than the step."""
    return (1 + int(ulamki(los, np.zeros(1, np.int64))[0] * (siatka * 10 - 1))) / 10


@pytest.mark.parametrize("para", ["EURUSD", "USDJPY"])
@pytest.mark.parametrize("p", [{}, {"cel": "poziom"}, {"tryb": "odbicie", "cel": "poziom"}])
def test_okragle_przesuwaja_cala_siatke(p, para):
    """The same as the ordinary block on prices moved the other way."""
    jen = para.endswith("JPY")
    pip, miejsca = (0.01, 3) if jen else (P, 5)
    d = bladzenie(OD, 400, 8, para, krok=0.0002, start=150 if jen else 1.2)
    ile = 0
    for los in range(3):
        o = _przesuniecie(los, 50) * pip
        a, b = (
            replace(d, **{k: (getattr(d, k).round(miejsca) - x).round(miejsca) for k in "ohlc"})
            for x in (0, o)
        )
        x, y = (
            losowe("okragle", a, "M15", los, siatka=50, **p),
            zdarzenia("okragle", b, "M15", siatka=50, **p),
        )
        assert np.array_equal(x.znane, y.znane) and np.array_equal(x.kier, y.kier)
        assert np.array_equal(x.niewazne, y.niewazne)
        for pole in ("strefa_od", "strefa_do", "sl", "limit", *(["tp1"] if p.get("cel") else [])):
            assert np.allclose(getattr(x, pole), getattr(y, pole) + o, 0, 1e-9, equal_nan=True), pole
        ile += len(x)
    assert ile > 100


def test_siatka_nigdy_nie_wraca_na_okragle_liczby(dane):
    x = np.array([_przesuniecie(los) for los in range(3000)])
    assert x.min() >= 0.1 and x.max() <= 99.9
    assert np.histogram(x, 10, (0, 100))[0] == pytest.approx(300, abs=70)
    for los in range(10):
        ceny = losowe("okragle", dane, "M15", los).pkt_c[:, 0] / P
        assert len(ceny) and (ceny - _przesuniecie(los) + 50) % 100 == pytest.approx(50, abs=1e-6)


def _kwadranse(ceny, przed):
    minuty = []
    for a, b in pairwise([przed] * 121 + ceny):
        minuty += [*plasko(a, 14), (a, max(a, b), min(a, b), b)]
    return m1_z_cen(OD, minuty)


@pytest.mark.parametrize("kier", [1, -1])
def test_losowy_okragly_poziom_policzony_recznie(kier):
    """Thirty quiet hours 20 pips before the moved level, then a close 7 pips behind it."""
    for los in range(5):
        poziom = 1.1 + _przesuniecie(los) * P
        cena, przed = (round(poziom + kier * x * P, 5) for x in (7, -20))
        z = losowe("okragle", _kwadranse([cena, cena], przed), "M15", los, cel="poziom")
        z = z.wybierz(np.isclose(z.pkt_c[:, 0], poziom, 0, 1e-9))
        assert list(z.kier) == [kier] and z.znane[0] == OD + 121 * 900
        assert z.sl[0] == pytest.approx(poziom - kier * 10 * P)
        assert z.tp1[0] == pytest.approx(poziom + kier * 98 * P)
        # The other way of playing: price comes from the other side to 2 pips before the level.
        dotyk, przed = (round(poziom + kier * x * P, 5) for x in (1, 20))
        m1 = _kwadranse([dotyk, dotyk], przed)
        z = losowe("okragle", m1, "M15", los, tryb="odbicie", cel="poziom")
        assert list(z.kier) == [kier] and z.limit[0] == pytest.approx(poziom + kier * 2 * P)
        assert z.znane[0] == OD + 121 * 900 and z.tp1[0] == pytest.approx(poziom + kier * 98 * P)


def test_godzina_zamkniecia_nie_zalezy_od_siatki(dane):
    k, s = REJESTR["okragle"], zloz(dane, "M15")
    for siatka in (10, 50, 1000):
        w, wzor = (k.wyjscia(s, k.ustawienia({"siatka": x})) for x in (siatka, 100))
        assert np.array_equal(w.znane, wzor.znane) and np.array_equal(w.long, wzor.long)
    assert set(czas.minuta_doby(w.znane[1:])) == {960, 1080}
