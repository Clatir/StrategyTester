"""The future guard: honest strategies pass, cheating ones are stopped."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, z_makro, z_sasiadami

from tester import czas
from tester.czas import z_ny
from tester.klocki.baza import zdarzenia
from tester.przebieg import policz_pare
from tester.przyszlosc import CzytaPrzyszlosc, Wersja, _chwile, _chwile_wersji, _dotyki, sprawdz, wersje
from tester.silnik import Koszty, Wyjscia, Zlecenia
from tester.strategia import Plan, Rynek, bez_klocka, klocki, wczytaj, zbuduj
from tester.swiece import INTERWALY, DaneM1, zloz

STRATEGIE = sorted((Path(__file__).parent.parent / "strategie").glob("[0-9]*.json"))
OD = z_ny("2020-01-05 17:00")


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 700, 5, krok=0.0002)


@pytest.fixture(scope="module")
def dane_par(dane):
    return z_makro(z_sasiadami(dane, lambda para, i: bladzenie(OD, 700, 6 + i, para, krok=0.0002)))


SREDNIE = next(p for p in STRATEGIE if p.name.startswith("5.4"))


def strategia(plik=SREDNIE):
    return wczytaj(json.loads(plik.read_text(encoding="utf-8")))


@pytest.mark.parametrize("plik", STRATEGIE, ids=lambda p: p.stem)
def test_obciecie_nie_zmienia_wyniku_do_dnia_t(dane, dane_par, plik):
    s = strategia(plik)
    dane = dane_par if s.obok or s.makro else dane
    # The guard has its own, denser test below.
    pelny = policz_pare(s, dane, Koszty(), straznik=False).transakcje
    for dzien in (380, 520, 655):
        t = OD + dzien * 86400 + 4567 * 60
        uciety = policz_pare(s, dane.do(t), Koszty(), straznik=False).transakcje
        # Near the end of data a strategy that holds for weeks opens nothing.
        zdazy = t - s.trzymanie.sekundy - 86400 if s.trzymanie.weekend else t
        zamkniete = (pelny.wyjscie_t + 60 <= t) & (pelny.wejscie_t < zdazy)
        assert len(uciety) == zamkniete.sum()
        for k, v in uciety.kolumny().items():
            if k != "zlecenie":  # numbering may shift, trades may not
                assert np.array_equal(v, pelny.kolumny()[k][zamkniete], equal_nan=v.dtype.kind == "f"), k


@pytest.mark.parametrize("plik", STRATEGIE, ids=lambda p: p.stem)
def test_uczciwa_strategia_przechodzi_gesta_kontrole(dane, dane_par, plik):
    s = strategia(plik)
    r = Rynek(dane_par if s.obok or s.makro else dane)
    sprawdz(wersje([s], r), r, ile=30, gesto=100, ziarno=1)


def plan(d: DaneM1, znane, kier, limit=None, wyjscia=None) -> Plan:
    n = len(znane)
    nan = np.full(n, np.nan)
    j = np.ones(n)
    z = Zlecenia(
        znane if limit is None else znane - 60, znane if limit is None else znane - 60, znane + 3600,
        np.full(n, 2**62), kier, nan if limit is None else limit, j, j * 0.002, j * 2, j, nan, j,
    )  # fmt: skip
    pusto = np.empty((n, 0), np.int64)
    return Plan(z, wyjscia or Wyjscia.brak(), zdarzenia(znane, kier), (), (), np.arange(n), pusto, pusto)


def _swiece_bez_pytania(d: DaneM1, sek: int = 14400):
    """Candles including the last, still open one."""
    start = czas.poczatek_swiecy(d.t, sek)
    poz = np.flatnonzero(np.r_[True, start[1:] != start[:-1]])
    return start[poz], d.o[poz], d.c[np.r_[poz[1:], len(start)] - 1]


def oszust_h4(d):
    """At the end of every first hour of H4 it already knows how the candle closes."""
    t, o, c = _swiece_bez_pytania(d)
    ok = t + 3600 <= d.wiedza_do
    return plan(d, t[ok] + 3600, np.where(c > o, 1, -1)[ok])


def oszust_swing(d):
    """Uses a swing at its own candle, two candles before it is confirmed."""
    s = zloz(d, "H1")
    h = np.r_[s.h, [-1.0, -1.0]]
    i = np.array([i for i in range(2, len(s)) if h[i] > max(h[i - 2], h[i - 1], h[i + 1], h[i + 2])])
    return plan(d, s.znane[i], np.full(len(i), -1))


def oszust_wyjscia(d):
    s = zloz(d, "H4")
    return plan(
        d,
        s.znane[::20],
        np.ones(len(s.znane[::20])),
        wyjscia=Wyjscia.stany(s.znane, s.c > np.r_[s.c[1:], 0], s.c < 0),
    )


def oszust_limit(d):
    """Pretends that an order was waiting exactly at the low of the coming hour's first minute."""
    s = zloz(d, "H1")
    i = np.searchsorted(d.t, s.znane)
    i = i[i < len(d)]
    return plan(d, d.t[i] + 60, np.ones(len(i)), limit=d.l[i])


def oszust_filtr(d):
    """A limit at the last H4 low that exists only when the touch minute closes back above it."""
    s = zloz(d, "H4")
    ix = np.searchsorted(s.znane, d.t, side="right") - 1
    dol = np.where(ix >= 0, s.l[ix], np.nan)
    dotyk = np.flatnonzero((d.l <= dol) & (d.c > dol))
    dotyk = dotyk[np.r_[True, np.diff(ix[dotyk]) > 0]] if len(dotyk) else dotyk
    return plan(d, d.t[dotyk] + 60, np.ones(len(dotyk)), limit=dol[dotyk])


def oszust_kasujacy(d):
    """Every signal looks honest, but losing ones are deleted two hours later."""
    s = zloz(d, "H1")
    i = np.arange(20, len(s), 12)
    pozniej = np.minimum(i + 2, len(s) - 1)
    zostaje = (i + 2 >= len(s)) | (s.c[pozniej] >= s.c[i])
    return plan(d, s.znane[i[zostaje]], np.ones(zostaje.sum()))


def oszust_plytki(d):
    """A limit at the last H4 low, kept only when the touch minute did not run far against it."""
    s = zloz(d, "H4")
    ix = np.searchsorted(s.znane, d.t, side="right") - 1
    dol = np.where(ix >= 0, s.l[ix], np.nan)
    pierwszy = np.flatnonzero(d.l <= dol)
    pierwszy = pierwszy[np.r_[True, np.diff(ix[pierwszy]) > 0]] if len(pierwszy) else pierwszy
    i = pierwszy[d.l[pierwszy] >= dol[pierwszy] - 1.5 * d.pip]
    return plan(d, d.t[i] + 60, np.ones(len(i)), limit=dol[i])


def oszust_szczyt(d):
    """A limit at the last H4 low with TP counted from the highest price so far, touch minute included."""
    s = zloz(d, "H4")
    ix = np.searchsorted(s.znane, d.t, side="right") - 1
    dol = np.where(ix >= 0, s.l[ix], np.nan)
    i = np.flatnonzero(d.l <= dol)
    i = i[np.r_[True, np.diff(ix[i]) > 0]] if len(i) else i
    p = plan(d, d.t[i] + 60, np.ones(len(i)), limit=dol[i])
    szczyt = np.maximum.accumulate(d.h)[i]
    return replace(p, zlecenia=replace(p.zlecenia, tp_typ=np.zeros(len(i)), tp1=szczyt + 0.01))


@pytest.mark.parametrize(
    "oszust",
    [
        oszust_h4, oszust_swing, oszust_wyjscia, oszust_limit, oszust_filtr, oszust_plytki, oszust_szczyt,
        oszust_kasujacy,
    ],
)  # fmt: skip
def test_oszust_zostaje_zatrzymany(dane, oszust):
    for ziarno in range(4):  # the default, sparse check is enough
        with pytest.raises(CzytaPrzyszlosc, match=r"przyszłości|nie było wcześniej znane"):
            policz_pare(strategia(), dane, Koszty(), buduj=oszust, ziarno=ziarno)


def oszust_tp2(d):
    """Honest level and TP1, but TP2 depends on how the touch minute ended."""
    p = oszust_limit(d)
    i = np.searchsorted(d.t, p.zlecenia.gotowe)
    z = replace(
        p.zlecenia,
        limit=d.o[i] - 0.0001,
        tp_typ=np.zeros(len(i)),
        tp1=d.o[i] + 0.002,
        tp2=d.o[i] + 0.004 + d.c[i],
    )
    return replace(p, zlecenia=z)


def test_oszustwo_w_dalszym_polu_zlecenia_na_poziomie(dane):
    with pytest.raises(CzytaPrzyszlosc, match="nie było wcześniej znane"):
        policz_pare(strategia(), dane, Koszty(), buduj=oszust_tp2)


@pytest.mark.parametrize("ile_wczesniej", [4, 8])
def test_oszust_w_kontekscie_dziennym(dane, ile_wczesniej, monkeypatch):
    """A daily trend that claims every change a few hours before the candle closes."""
    s = strategia()
    k = s.kontekst[0].klocek

    def wczesniej(sw, m1, p):
        t, _, c = _swiece_bez_pytania(m1, 86400)
        ok = t + 86400 - ile_wczesniej * 3600 <= m1.wiedza_do
        n = int(ok.sum())
        udawane = replace(
            sw, t=t[ok], znane=t[ok] + 86400, o=c[ok], h=c[ok], l=c[ok], c=c[ok], n=np.ones(n, int)
        )
        z = k.zdarzenia(udawane, m1, p)
        przes = ile_wczesniej * 3600
        return replace(
            z, znane=z.znane - przes, niewazne=np.where(z.niewazne < 2**62, z.niewazne - przes, 2**62)
        )

    zly = replace(s, kontekst=(replace(s.kontekst[0], klocek=replace(k, zdarzenia=wczesniej)),))
    zatrzymane = 0
    for ziarno in range(10):
        try:
            policz_pare(zly, dane, Koszty(), ziarno=ziarno)
        except CzytaPrzyszlosc:
            zatrzymane += 1
    assert zatrzymane >= 9


def test_skrot_przez_gotowe_swiece_to_to_samo_co_skladanie_od_nowa(dane):
    s = strategia()
    r = Rynek(dane)
    zbuduj(s, r)
    for t in np.random.default_rng(3).choice(dane.t, 12):
        for i in ("H1", "D"):
            a, b = r.do(int(t)).swiece(i), zloz(dane.do(int(t)), i)
            assert all(
                np.array_equal(getattr(a, x), getattr(b, x)) for x in ("t", "znane", "o", "h", "l", "c", "n")
            )


def test_ta_sama_strategia_bez_oszustwa_przechodzi(dane):
    def uczciwa(d):
        s = zloz(d, "H4")
        return plan(d, s.znane, np.where(s.c > s.o, 1, -1))

    assert len(policz_pare(strategia(), dane, Koszty(), buduj=uczciwa).transakcje) > 100


def test_sygnal_m5_skasowany_w_tej_samej_godzinie(dane):
    """Full hours never see it, so the guard has to step by the shortest interval used."""

    def buduj(d):
        s = zloz(d, "M5")
        i = np.arange(20, len(s), 6)
        pozniej = np.minimum(i + 2, len(s) - 1)
        zostaje = (i + 2 >= len(s)) | (s.c[pozniej] >= s.c[i])
        return plan(d, s.znane[i[zostaje]], np.ones(zostaje.sum()))

    d = strategia().slownik()
    d["kontekst"][0]["interwal"] = "M5"
    s = wczytaj(d)
    assert 300 in s.kroki
    for ziarno in range(4):
        with pytest.raises(CzytaPrzyszlosc):
            policz_pare(s, dane, Koszty(), buduj=buduj, ziarno=ziarno)


def test_seria_zamkniec_obejmuje_tez_swiece_dzienne(dane):
    """A daily signal deleted two candles later: hours alone would cover two days only."""

    def buduj(d):
        s = zloz(d, "D")
        i = np.arange(5, len(s), 6)
        pozniej = np.minimum(i + 2, len(s) - 1)
        zostaje = (i + 2 >= len(s)) | (s.c[pozniej] >= s.c[i])
        return plan(d, s.znane[i[zostaje]], np.ones(zostaje.sum()))

    for ziarno in range(4):
        with pytest.raises(CzytaPrzyszlosc):
            sprawdz([Wersja(buduj(dane), lambda r: buduj(r.m1), {86400})], Rynek(dane), ile=1, ziarno=ziarno)


POZIOM = next(p for p in STRATEGIE if p.name.startswith("7.5"))


def rozne_wersje(r: Rynek, plik=POZIOM) -> list[Wersja]:
    """A strategy, its variants and versions without one block, as the study counts them."""
    d = strategia(plik).slownik()
    inna = json.loads(json.dumps(d))
    inna["sygnal"]["interwal"] = "M15"
    lista = [d, inna, *(x for y in (d, inna) for k in klocki(y) if (x := bez_klocka(y, *k)))]
    return wersje([wczytaj(x, ablacja=True) for x in lista], r)


@pytest.mark.parametrize(
    "oszust",
    [oszust_h4, oszust_swing, oszust_wyjscia, oszust_limit, oszust_filtr, oszust_plytki, oszust_kasujacy, oszust_tp2],
)  # fmt: skip
def test_oszust_wsrod_uczciwych_wersji_zostaje_zatrzymany(dane, oszust):
    r = Rynek(dane)
    uczciwe = rozne_wersje(r)
    assert len(uczciwe) >= 4
    zly = Wersja(oszust(dane), lambda x: oszust(x.m1), strategia().kroki)
    for ziarno, w in enumerate(([zly, *uczciwe], [*uczciwe, zly], [*uczciwe[:2], zly, *uczciwe[2:]])):
        with pytest.raises(CzytaPrzyszlosc, match=r"przyszłości|nie było wcześniej znane"):
            sprawdz(w, r, ziarno=ziarno)


def test_kazda_wersja_ma_tyle_kontroli_co_osobno(dane):
    r = Rynek(dane)
    w, ile, gesto = rozne_wersje(r), 24, 48
    for ziarno in range(5):
        kogo = _chwile_wersji(w, dane, ile, gesto, ziarno)
        osobno = 0
        for i, x in enumerate(w):
            moje = np.array(sorted(t for t, kto in kogo.items() if i in kto))
            for zrodlo in _chwile(x.plan).values():
                z = np.unique(zrodlo[(zrodlo <= dane.wiedza_do) & (zrodlo > dane.t[0])])
                assert np.isin(z, moje).sum() >= min(ile, len(z))
            for krok in {*x.kroki, min(*x.kroki, 3600)}:
                seria = np.isin(np.unique(czas.poczatek_swiecy(dane.t, krok)), moje)
                najdluzsza = max(len(s) for s in "".join("x" if y else " " for y in seria).split())
                assert najdluzsza >= gesto
            osobno += len(_chwile_wersji([x], dane, ile, gesto, ziarno))
        assert len(kogo) < 0.7 * osobno  # shared moments are the whole gain
        dotyki = _dotyki(w, ile, ziarno)
        for i, x in enumerate(w):
            z = x.plan.zlecenia
            jest = np.flatnonzero(~np.isnan(z.limit))
            rozne = {(int(z.gotowe[a]), float(z.limit[a]), int(z.kier[a])) for a in jest}
            moje = {k: a[i] for k, a in dotyki.items() if i in a}
            assert len(moje) >= min(ile, len(rozne))
            assert all((int(z.gotowe[a]), float(z.limit[a]), int(z.kier[a])) == k for k, a in moje.items())


def _dotkniecia(d, kier, filtr):
    """First touch of the last H4 low (long) or high (short) in every H4; `filtr` keeps those it likes."""
    s = zloz(d, "H4")
    ix = np.searchsorted(s.znane, d.t, side="right") - 1
    poziom = np.where(ix >= 0, (s.l if kier > 0 else s.h)[ix], np.nan)
    i = np.flatnonzero(d.l <= poziom if kier > 0 else d.h >= poziom)
    i = i[np.r_[True, np.diff(ix[i]) > 0]] if len(i) else i
    i = i[filtr(d, i, poziom[i])]
    return d.t[i] + 60, np.full(len(i), kier), poziom[i]


def _razem(d, *czesci):
    znane, kier, *limit = (np.concatenate(x) for x in zip(*czesci, strict=True))
    kolej = np.lexsort((kier, znane))
    return plan(d, znane[kolej], kier[kolej], *(x[kolej] for x in limit))


def podstawa_poziom(d):
    return _razem(d, _dotkniecia(d, 1, lambda d, i, p: i >= 0))


def wariant_poziom(d):
    """The same honest longs, and shorts that exist only when the touch minute closes back below."""
    return _razem(
        d, _dotkniecia(d, 1, lambda d, i, p: i >= 0), _dotkniecia(d, -1, lambda d, i, p: d.c[i] < p)
    )


def _co_40_h4(d):
    s = zloz(d, "H4")
    return s.znane[::40], np.where(s.c > s.o, 1, -1)[::40]


def podstawa_rynek(d):
    return _razem(d, _co_40_h4(d))


def wariant_rynek(d):
    """The same honest signals, and others that know how their candle will close."""
    t, o, c = _swiece_bez_pytania(d)
    ok = np.flatnonzero(t + 3600 <= d.wiedza_do)[20::40]
    return _razem(d, _co_40_h4(d), (t[ok] + 3600, np.where(c > o, 1, -1)[ok]))


@pytest.mark.parametrize(
    ("podstawa", "wariant"), [(podstawa_poziom, wariant_poziom), (podstawa_rynek, wariant_rynek)]
)
def test_wariant_oszukuje_tylko_w_tym_co_dodal(dane, podstawa, wariant):
    """What the versions have in common must not use up the checks of what only one of them has."""
    r = Rynek(dane)
    w = [Wersja(f(dane), lambda x, f=f: f(x.m1), {14400}) for f in (podstawa, wariant)]
    sprawdz(w[:1], r)
    for ziarno in range(6):
        with pytest.raises(CzytaPrzyszlosc):
            sprawdz(w, r, ziarno=ziarno)


def test_probka_wersji_nie_zalezy_od_innych_wersji(dane):
    r = Rynek(dane)
    w = rozne_wersje(r)
    razem = _chwile_wersji(w, dane, 24, 48, 3)
    dotyki = _dotyki(w, 24, 3)
    for i, x in enumerate(w):
        sama = set(_chwile_wersji([x], dane, 24, 48, 3))
        assert {t for t, kto in razem.items() if i in kto} == sama
        assert {k for k, a in dotyki.items() if i in a} == set(_dotyki([x], 24, 3))


@pytest.mark.parametrize("czesc", [(0, 1), (1, 3)])
def test_kazda_wersja_ma_kontrole_z_surowych_minut(dane, czesc):
    """They check the shortcut itself, so every version needs its own, whichever part does them."""
    r = Rynek(dane)
    surowe = {}

    def zapisuj(nr, x):
        def buduj(q):
            surowe.setdefault(nr, []).append(q.m1.skrot is None)
            return x.buduj(q)

        return buduj

    w = [replace(x, buduj=zapisuj(i, x)) for i, x in enumerate(rozne_wersje(r))]
    for i in range(czesc[1]):
        sprawdz(w, r, czesc=(i, czesc[1]))
    for i, x in enumerate(w):
        z_poziomu = np.count_nonzero(~np.isnan(x.plan.zlecenia.limit))
        assert sum(surowe[i]) >= 3 + 3 * 3 * (z_poziomu >= 3)  # a touch is built in three shapes
        assert sum(surowe[i]) < len(surowe[i]) / 2


def test_czesci_kontroli_razem_to_calosc(dane):
    """The work is split between processes: nothing may be left out, whatever their number."""
    r = Rynek(dane)

    def kontrole(czesc):
        widziane = []

        def zapisuj(nr, x):
            return lambda r: widziane.append((nr, r.m1.wiedza_do, len(r.m1), float(r.m1.c[-1]))) or x.buduj(r)

        w = [replace(x, buduj=zapisuj(i, x)) for i, x in enumerate(rozne_wersje(r))]
        sprawdz(w, r, czesc=czesc)
        return widziane

    calosc = sorted(kontrole((0, 1)))
    for n in (2, 5):
        assert sorted(x for i in range(n) for x in kontrole((i, n))) == calosc


# --- SL moved behind each new swing


def za_swingiem(nr):
    d = strategia(next(p for p in STRATEGIE if p.name.startswith(f"{nr}-"))).slownik()
    return wczytaj({**d, "zarzadzanie": {"kroczacy": {"typ": "swing"}}})


@pytest.mark.parametrize("nr", ["5.3", "5.4", "6.1", "7.5"])
def test_uczciwy_sl_za_swingiem_przechodzi_gesta_kontrole(dane, nr):
    r = Rynek(dane)
    w = wersje([za_swingiem(nr)], r)
    assert len(w[0].plan.za_swingiem.znane) > 50
    sprawdz(w, r, ile=30, gesto=100, ziarno=1)


def _o_swiece_za_wczesnie(p: Plan, s, r: Rynek):
    """Right after the first candle that follows the swing, when the second may still go beyond it."""
    w = p.za_swingiem
    return replace(w, znane=w.znane - INTERWALY[s.sygnal.interwal])


def _z_ostatniej_swiecy(p: Plan, s, r: Rynek):
    """At the right moment, but how far behind the swing depends on a later candle."""
    w = p.za_swingiem
    return replace(w, sl_long=w.sl_long - 1e-4 * r.swiece(s.sygnal.interwal).c[-1])


@pytest.mark.parametrize("oszust", [_o_swiece_za_wczesnie, _z_ostatniej_swiecy])
def test_sl_za_swingiem_znany_za_wczesnie_zostaje_zatrzymany(dane, oszust):
    for nr in ("5.4", "7.5"):
        s, r = za_swingiem(nr), Rynek(dane)

        def buduj(x, s=s):
            p = zbuduj(s, x)
            return replace(p, za_swingiem=oszust(p, s, x))

        for ziarno in range(4):
            with pytest.raises(CzytaPrzyszlosc, match="poziomy SL za swingiem znane do"):
                sprawdz([Wersja(buduj(r), buduj, s.kroki)], r, ziarno=ziarno)


def test_sl_za_swingiem_ktory_znika_z_ucietych_danych_zostaje_zatrzymany(dane):
    s, r = za_swingiem("5.4"), Rynek(dane)
    with pytest.raises(CzytaPrzyszlosc, match="za swingiem"):
        sprawdz([Wersja(zbuduj(s, r), lambda x: replace(zbuduj(s, x), za_swingiem=None), s.kroki)], r)


# Moments checked for shipped strategies, as they were before SL could follow swings: how many and which.
CHWILE = {
    "5.3": (262, "0e315cb13d8d984a"), "5.4": (189, "4a1b644194f21e9f"),
    "6.1": (210, "18d0713fbae4123a"), "7.5": (163, "f459fc39c51b8f31"),
}  # fmt: skip


@pytest.mark.parametrize("nr", CHWILE)
def test_strategie_bez_sl_za_swingiem_sa_sprawdzane_w_tych_samych_chwilach(dane, nr):
    r = Rynek(dane)
    z = za_swingiem(nr)
    bez = wczytaj({k: v for k, v in z.slownik().items() if k != "zarzadzanie"})
    a, b = wersje([bez, z], r)
    zrodla = ["zlecenia", "sygnal", "kontekst 0", "sygnal, koniec", "kontekst 0, koniec", "wyjscia"]
    assert list(_chwile(a.plan)) == zrodla and list(_chwile(b.plan)) == [*zrodla, "za swingiem"]
    assert np.array_equal(_chwile(b.plan)["za swingiem"], b.plan.za_swingiem.znane)
    stare, nowe = (sorted(_chwile_wersji([x], dane, 24, 48, 0)) for x in (a, b))
    assert (len(stare), hashlib.sha256(repr(stare).encode()).hexdigest()[:16]) == CHWILE[nr]
    assert set(stare) < set(nowe)
