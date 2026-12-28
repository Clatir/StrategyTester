"""Random comparison: the same engine, only the moment of entry is random."""

from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie
from test_droga import strategia

from tester.czas import dzien_tygodnia, lokalny, minuta_doby, numer_tygodnia_fx, z_lokalnego, z_ny
from tester.przebieg import policz_pare
from tester.silnik import Koszty, Tasma, Wyjscia, Zlecenia, symuluj
from tester.silnik import losowe as modul
from tester.silnik.losowe import _wolno_wejsc, losowe
from tester.silnik.stale import DYSTANS

OD = z_ny("2020-01-05 17:00")


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 500, 8, krok=0.0002)


@pytest.fixture(scope="module")
def przebieg(dane):
    s = strategia("5.3-rsi-na-wsparciu")
    return s, policz_pare(s, dane, Koszty())


@pytest.fixture(scope="module")
def bez_stanu(dane):
    """A strategy closed only by SL and TP, so a random entry never has to wait for an exit to pass."""
    s = strategia("5.2-fibo-w-trendzie")
    s = type(s)(**{**s.__dict__, "kontekst": (), "potwierdzenie": ()})
    return s, policz_pare(s, dane, Koszty())


def policz(dane, s, w, koszty=None, **k):
    z, x = w.plan.zlecenia, w.transakcje
    k = {"od": OD, "do": OD + 500 * 86400, "ile": 200, **k}
    return losowe(
        Tasma.z(dane), x, z.udzial1[x.zlecenie], ~np.isnan(z.limit[x.zlecenie]), koszty or Koszty(),
        w.plan.wyjscia, s.okna, **k,
    )  # fmt: skip


def test_wejscie_w_tej_samej_minucie_daje_wynik_silnika(dane):
    """With the original minutes as the only candidates both ways of computing have to agree."""
    s = strategia("5.2-fibo-w-trendzie")
    s = type(s)(**{**s.__dict__, "kontekst": (), "potwierdzenie": (), "godziny": ()})
    w = policz_pare(s, dane, Koszty())
    x = w.transakcje
    maski = {k: np.isin(dane.t, x.wejscie_t[x.kier == k]) for k in (1, -1)}
    assert len(x) > 30
    r = policz(dane, s, w, maski=maski, ile=300)
    for i in range(len(x)):  # its own minute has to be among the draws
        assert np.isclose(r[i], x.r[i], atol=1e-9).any()


def minuty(dane, s, w, monkeypatch, **k):
    """Entry minutes of random trades, trades x repeats."""
    zebrane = {}
    monkeypatch.setattr(modul, "_policz", lambda m, *_: zebrane.update(m=m) or m * 0.0)
    policz(dane, s, w, **k)
    return zebrane["m"]


def test_losowe_minuty_maja_te_sama_godzine_z_calego_okresu(dane, bez_stanu, monkeypatch):
    s, w = bez_stanu
    x, m = w.transakcje, minuty(dane, s, w, monkeypatch)
    t = dane.t[m]
    assert (minuta_doby(t) // 60 == minuta_doby(x.wejscie_t)[:, None] // 60).all()
    assert (dzien_tygodnia(t) == dzien_tygodnia(x.wejscie_t)[:, None]).mean() > 0.95
    assert Tasma.z(dane).dozwolone(s.okna)[m].all()
    # Entries only from the weeks before a signal would earn on the move that made the signal.
    tyg = numer_tygodnia_fx(t) - numer_tygodnia_fx(np.array([OD]))[0]
    ile = np.bincount(tyg.ravel(), minlength=70)[:70]
    assert (ile > 0).all() and ile.max() < 3 * ile.mean()


def test_transakcje_z_jednego_tygodnia_ida_razem_na_wszystkich_parach(dane, bez_stanu, monkeypatch):
    """The same idea opened on two pairs is one bet, also for a random strategy."""
    s, w = bez_stanu
    a = minuty(dane, s, w, monkeypatch)
    inna = replace(dane, para="USDCHF", o=1 / dane.o, h=1 / dane.l, l=1 / dane.h, c=1 / dane.c)
    b = minuty(inna, s, w, monkeypatch)
    assert (dane.t[a] == inna.t[b]).all()
    # Two trades from one week keep their distance in time.
    tyg = numer_tygodnia_fx(w.transakcje.wejscie_t)
    i = int(np.flatnonzero(tyg[1:] == tyg[:-1])[0])
    d = lokalny(dane.t[a[i + 1]]) - lokalny(dane.t[a[i]])
    oryginal = lokalny(w.transakcje.wejscie_t)
    assert np.mean(np.abs(d - (oryginal[i + 1] - oryginal[i])) < 600) > 0.9


def test_tydzien_losowych_zaczyna_sie_w_niedziele_a_nie_w_dniu_startu_badania():
    """The study starts on a Tuesday. Counted from it, Monday and Tuesday moved to different weeks."""
    od, do = z_ny("2013-01-01 00:00"), z_ny("2021-01-08 00:00")
    t = np.array([z_ny("2013-01-14 23:00"), z_ny("2013-01-15 01:00")])
    m = modul._inne_tygodnie(t, od, do, 500, 1)
    assert (m[1] - m[0] == 7200).all()
    assert (m >= lokalny(np.array([od]))).all() and (m < lokalny(np.array([do]))).all()
    assert len(np.unique(m[0])) > 250


def test_wyjscie_na_sygnal_jest_takie_jak_w_strategii(dane, monkeypatch):
    """Cut to the time of the original, random trades would end earlier and spread too little."""
    s = strategia("5.4-przeciecie-srednich")
    s = type(s)(**{**s.__dict__, "kontekst": ()})
    w = policz_pare(s, dane, Koszty())
    x = w.transakcje
    maski = {k: np.isin(dane.t, x.wejscie_t[x.kier == k]) for k in (1, -1)}
    r = policz(dane, s, w, maski=maski, ile=400)
    assert len(x) > 10
    for i in np.flatnonzero(x.wejscie_t < OD + 490 * 86400):  # the last days are not drawn
        assert np.isclose(r[i], x.r[i], atol=1e-9).any()
    m = minuty(dane, s, w, monkeypatch)
    wy = w.plan.wyjscia
    j = np.searchsorted(wy.znane, dane.t[m], side="right") - 1
    stan = np.where(x.kier[:, None] > 0, wy.long[j], wy.short[j])
    assert not stan[j >= 0].any()


def test_na_szumie_losowe_wejscia_traca_dokladnie_koszty(dane, przebieg):
    s = type(przebieg[0])(**{**przebieg[0].__dict__, "kontekst": ()})
    w = policz_pare(s, dane, Koszty())
    x, n = w.transakcje, len(w.transakcje)
    r = policz(dane, s, w, ile=1000)
    assert n > 100 and r.shape == (n, 1000) and not np.isnan(r).any()
    # The same draws without costs: no edge, and the whole difference is the cost.
    bez = policz(dane, s, w, Koszty.zero(), ile=1000)
    assert abs(bez.mean()) < 3 / np.sqrt(n)
    assert (bez - r).mean() == pytest.approx(x.koszt.mean(), rel=0.15)
    assert (r == policz(dane, s, w, ile=1000)).all() and not (
        r == policz(dane, s, w, ile=1000, ziarno=1)
    ).all()


def test_losowe_wejscie_nie_wypada_za_kroczacym_sl(dane):
    """Closing at a trailing stop that price has already passed would be a gift."""
    s = strategia("6.1-donchian-w-trendzie")
    s = type(s)(**{**s.__dict__, "kontekst": ()})
    w = policz_pare(s, dane, Koszty())
    wy, x = w.plan.wyjscia, w.transakcje
    r = policz(dane, s, w, Koszty.zero())
    # Without costs a stop that is behind the price can never close the first minute with a profit.
    for kier, stop in ((1, wy.sl_long), (-1, wy.sl_short)):
        m = _wolno_wejsc(dane, wy, np.zeros(len(dane)), np.zeros(len(dane)), kier)
        j = np.searchsorted(wy.znane, dane.t, side="right") - 1
        ma = (j >= 0) & ~np.isnan(stop[j])
        assert 0.01 < (~m).mean() < 0.4 and (kier * (dane.o - stop[j]) > 0)[ma & m].all()
    assert len(x) > 100 and abs(np.nanmean(r)) < 0.05


def test_kontekst_ogranicza_losowe_wejscia(dane, przebieg, monkeypatch):
    s, w = przebieg
    maski = {k: np.arange(len(dane)) % 7 == (3 if k > 0 else 4) for k in (1, -1)}
    m = minuty(dane, s, w, monkeypatch, maski=maski)
    for i, k in enumerate(w.transakcje.kier):
        assert maski[int(k)][m[i]].all() and len(np.unique(m[i])) > 100


def zegarowy_swiat():
    """Falls every day from 2:00 to 8:10 in New York; entries every working day at 2:00."""
    d = bladzenie(OD, 700, 5, krok=0.00005)
    lok = lokalny(d.t)
    m = (lok % 86400) // 60
    dryf = np.cumsum(np.where((m >= 120) & (m < 490), -2e-6, 0.0))
    d = type(d)(**{**d.__dict__, **{k: getattr(d, k) + dryf for k in "ohlc"}})
    robocze = np.unique(lok // 86400)
    robocze = robocze[(robocze + 3) % 7 < 5]
    we = z_lokalnego(robocze * 86400 + 120 * 60)
    return d, we[np.isin(we, d.t)]


def test_strategia_zegarowa_jest_porownywana_z_innymi_godzinami():
    """At the same hour of another week it would be compared with itself and land in the middle."""
    d, we = zegarowy_swiat()
    wy = Wyjscia.stany(
        np.sort(np.r_[we, we + 370 * 60]), np.tile([False, True], len(we)), np.tile([False, True], len(we))
    )
    zl = Zlecenia.z_listy([
        {"sygnal": int(t), "wazne_do": int(t) + 300, "kier": -1, "sl_typ": DYSTANS, "sl": 0.02} for t in we
    ])  # fmt: skip
    k = Koszty()
    tasma = Tasma.z(d)
    x = symuluj(tasma, zl, k, wy, [])
    assert len(x) > 400
    dane = dict(od=OD, do=OD + 700 * 86400, ile=300, ziarno=3)
    zwykle, inne = (
        np.nanmean(
            losowe(tasma, x, np.ones(len(x)), np.zeros(len(x), bool), k, wy, [], zegar=z, **dane), axis=0
        )
        for z in (False, True)
    )
    ja = x.r.mean()
    assert 0.2 < (zwykle < ja).mean() < 0.8
    assert (inne < ja).mean() > 0.95


def test_strategia_zegarowa_bez_godziny_wyjscia_tez():
    d, we = zegarowy_swiat()
    zl = Zlecenia.z_listy([
        {"sygnal": int(t), "wazne_do": int(t) + 300, "kier": -1, "sl_typ": DYSTANS, "sl": 0.0015, "tp_typ": DYSTANS, "tp1": 0.0015}
        for t in we
    ])  # fmt: skip
    k = Koszty()
    tasma = Tasma.z(d)
    x = symuluj(tasma, zl, k, Wyjscia.brak(), [])
    dane = dict(od=OD, do=OD + 700 * 86400, ile=300, ziarno=3, zegar=True)
    n = len(x)
    los = losowe(tasma, x, np.ones(n), np.zeros(n, bool), k, Wyjscia.brak(), [], **dane)
    assert n > 200 and (np.nanmean(los, axis=0) < x.r.mean()).mean() > 0.95
    # Inside a context that always holds there are other minutes too, so its own trades must not stand in.
    maski = {i: np.ones(len(d), bool) for i in (1, -1)}
    los = losowe(tasma, x, np.ones(n), np.zeros(n, bool), k, Wyjscia.brak(), [], maski=maski, **dane)
    assert not np.isclose(los, x.r[:, None]).all()


def test_wspolna_godzina_nie_zalezy_od_pary():
    """The clock change makes some days shorter, and a pair may have no trade on the longest of them."""
    godz = 3600
    wy = Wyjscia.stany(
        np.array([0, 10, 48, 59]) * godz, np.array([False, True] * 2), np.array([False, True] * 2)
    )
    assert modul._ostatnia_minuta(wy) == modul.DOBA_DO - 11 * 60
    assert modul._ostatnia_minuta(Wyjscia.brak()) == modul.DOBA_DO


@pytest.mark.parametrize("trzyma", [2, 6, 12, 16, 18, 21, 23])
def test_losowe_wejscie_nie_trzyma_prawie_tych_samych_godzin(trzyma):
    """Holding most of the day leaves few hours to draw from: the random ones would copy the strategy."""
    t = np.array([0, trzyma]) * 3600
    wy = Wyjscia.stany(t, np.array([False, True]), np.array([False, True]))
    minut = trzyma * 60
    wejscia = np.arange(modul.DOBA_OD, modul._ostatnia_minuta(wy))
    wspolne = np.maximum(0, minut - np.abs(wejscia - np.median(wejscia))) / minut
    assert wspolne.mean() < 0.9


@pytest.mark.parametrize("godzin", [24, 1])
def test_pierwsza_dozwolona_minuta(dane, godzin):
    """Against the definition itself: the first one after, and when there is none, the first of all."""
    g = np.random.default_rng(3)
    lok = lokalny(dane.t)
    godz = lok // 3600 % godzin
    wolno = (g.random(len(lok)) < 0.02) & (godz != 5) & (lok < lok[-1] - 30 * 86400)
    cel = g.integers(lok[0] // 60 - 3000, lok[-1] // 60 + 3000, (40, 50)) * 60
    if godzin == 1:
        cel = np.maximum(cel, lok[0])
    w = modul._pierwsza_od(cel, lok, godz, wolno, godzin)
    for a, b in np.ndindex(cel.shape):
        c = np.flatnonzero(wolno & (godz == cel[a, b] // 3600 % godzin))
        po = c[lok[c] >= cel[a, b]]
        assert w[a, b] == (po[0] if len(po) else c[0] if len(c) else len(lok))
