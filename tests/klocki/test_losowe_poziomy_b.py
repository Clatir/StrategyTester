"""Gaps, blocks, breakers and OTE at random prices: the same moments and sides, levels without a reason."""

import json
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie, ze_swiec
from test_harmoniczne import OD
from test_ict_strefy import UKLAD, cena, m15, strefa
from test_price_action import zdarzenia

from tester import czas
from tester.klocki import REJESTR, plynnosc
from tester.klocki.narzedzia import BUFOR, NA_MIEJSCU, atr, ulamki, wczesniejsze
from tester.przyszlosc import DOTYKI, _z_dotykiem, sprawdz, wersje
from tester.strategia import Rynek, wczytaj
from tester.swiece import Gotowe, zloz

STRATEGIE = Path(__file__).parents[2] / "strategie"
CZESTO = {"korpus": 0.5, "min_sl": 0}  # weaker candles, so that a random walk makes more zones
# Zones at a distance from the close: chart points that name the same zone wherever it lies.
STREFY = [
    ("luka", {}, ("luka",)),
    ("luka", {"sl": "strefa", "wejscie": "srodek"}, ("luka",)),
    ("luka", {"rodzaj": "odwrocona", "sl": "strefa"}, ("luka", "przebicie luki")),
    ("blok", {}, ("blok", "przełamanie")),
    ("blok", {"luka": "tak", "wejscie": "srodek"}, ("blok", "przełamanie")),
    ("blok", {"rodzaj": "przelamany"}, ("blok", "przebicie bloku")),
    ("breaker", {"luka": "nie"}, ("breaker", "przełamanie")),
    ("breaker", {"korpus": 0, "swing": 3, "okno": 60}, ("breaker", "przełamanie")),
]
INNE = [
    ("luka", {"rodzaj": "odwrocona"}),
    ("luka", {"wejscie": "zamkniecie"}),
    ("luka", {"cel": "plynnosc", "min_rr": 1}),
    ("luka", {"rodzaj": "odwrocona", "wejscie": "przebicie"}),
    ("luka", {"rodzaj": "odwrocona", "wejscie": "przebicie", "sl": "strefa"}),
    ("luka", {"powstanie": "sb_pierwsza", "korpus": 0, "wysokosc": 0}),
    ("breaker", {"luka": "nie", "sl": "blok", "cel": "plynnosc", "min_rr": 1}),
    ("ote", {"odch": 0.27}),
    ("ote", {"poziom": 90, "swing": 3, "cel": "plynnosc", "min_rr": 1}),
]
POLA = ("znane", "kier", "strefa_od", "strefa_do", "niewazne", "sl", "tp1", "limit")
WSZYSTKIE = [*((k, p) for k, p, _ in STREFY), *INNE]


def nazwa(x):
    return x if isinstance(x, str) else ",".join(map(str, x.values())) if isinstance(x, dict) else ""


def losowe(klocek, m1, los, interwal="M15", **p):
    k = REJESTR[klocek]
    return k.losowy(zloz(m1, interwal), m1, k.ustawienia({**CZESTO, **p}), los)


def zwykle(klocek, m1, interwal="M15", **p):
    return zdarzenia(klocek, m1, interwal, **{**CZESTO, **p})


@pytest.fixture(scope="module")
def dane():
    return bladzenie(OD, 150, 8, krok=0.0002)


@pytest.fixture
def szukane(monkeypatch):
    """Zones handed to the search for a touch, also those that price never reaches: moment, level, side."""
    w = []
    prawdziwy = plynnosc._dotyk

    def podgladaj(*a):
        w.append((a[5], a[7], a[8]))
        return prawdziwy(*a)

    monkeypatch.setattr(plynnosc, "_dotyk", podgladaj)
    return w


def odleglosci(s, znane, poziom, kier):
    i = np.searchsorted(s.znane, znane)
    return kier * (s.c[i] - poziom) / atr(s.h, s.l, s.c, 14)[i]


# --- the levels that the random versions can play ---


@pytest.mark.parametrize(("klocek", "p"), WSZYSTKIE, ids=nazwa)
def test_na_miejscu_zostaja_strefy_po_dwudziestu_wczesniejszych(dane, klocek, p):
    """The same events to the last bit, only without those from before any version could draw."""

    def wiersze(z):
        return set(zip(*(np.nan_to_num(getattr(z, x)).tolist() for x in POLA), strict=True))

    a, b = wiersze(zwykle(klocek, dane, **p)), wiersze(losowe(klocek, dane, NA_MIEJSCU, **p))
    assert len(b) > 3 and b <= a and (a == b if klocek == "ote" else len(a) > len(b))
    # A zone waits for its touch, so the last one left out may be touched after the first one that stays.
    for kier in (1, -1):
        pierwszy = min(x for x, k, *_ in b if k == kier)
        assert sum(k == kier and x > pierwszy for x, k, *_ in a - b) < 20


# --- the draw of an earlier event ---


def test_wczesniejsze_z_tej_samej_strony_i_nie_z_tej_samej_chwili():
    g = np.random.default_rng(1)
    znane, kier = 1_600_000_000 + 900 * g.integers(0, 400, 600), g.choice([1, -1], 600)
    w = wczesniejsze(3, znane, kier)
    for i, j in enumerate(w):
        ile = np.sum((kier == kier[i]) & (znane < znane[i]))
        assert (j == -1) == (ile < 20)
        assert j == -1 or (kier[j] == kier[i] and znane[j] < znane[i])
    assert (
        np.array_equal(w, wczesniejsze(3, znane, kier)) and (w != wczesniejsze(4, znane, kier)).mean() > 0.8
    )


def test_wczesniejsze_nie_zalezy_od_pozniejszych_i_losuje_rowno():
    znane = 1_600_000_000 + 900 * np.arange(300)
    kier = np.where(np.arange(300) % 3 > 0, 1, -1)
    pelne = wczesniejsze(7, znane, kier)
    for n in (0, 1, 30, 199):
        assert np.array_equal(wczesniejsze(7, znane[:n], kier[:n]), pelne[:n])
    ostatni = np.array([wczesniejsze(los, znane, kier)[-1] for los in range(4000)])
    czesto = np.histogram(ostatni, 10, (0, 299))[0]
    assert czesto == pytest.approx(400, abs=80)


# --- the same zones elsewhere ---


@pytest.mark.parametrize(("klocek", "p", "punkty"), STREFY, ids=nazwa)
def test_te_same_chwile_i_strony_a_odleglosc_z_wczesniejszego_zdarzenia(dane, szukane, klocek, p, punkty):
    zwykle(klocek, dane, **p)
    losowe(klocek, dane, 3, **p)
    s = zloz(dane, "M15")
    (t, poziom, k), (t2, poziom2, k2) = szukane
    dosc = np.array([np.sum((k == k[i]) & (t < t[i])) >= 20 for i in range(len(t))])
    assert dosc.sum() >= 20
    assert np.array_equal(t2, t[dosc]) and np.array_equal(k2, k[dosc])
    assert (np.abs(poziom2 - poziom[dosc]) > 1e-7).mean() > 0.9
    # An order in the middle lies half a zone further, so only orders at the edge show the drawn distance.
    if p.get("wejscie") != "srodek":
        d, d2 = odleglosci(s, t, poziom, k), odleglosci(s, t2, poziom2, k2)
        for x, chwila, strona in zip(d2, t2, k2, strict=True):
            assert np.abs(d[(k == strona) & (t < chwila)] - x).min() < 1e-9


@pytest.mark.parametrize(("klocek", "p", "punkty"), STREFY, ids=nazwa)
def test_ta_sama_szerokosc_i_to_samo_ryzyko(dane, klocek, p, punkty):
    a, b = zwykle(klocek, dane, waznosc=500, **p), losowe(klocek, dane, 3, waznosc=500, **p)

    def klucze(z):
        nr = [z.punkty.index(n) for n in punkty]
        return [(int(k), *map(int, t)) for k, t in zip(z.kier, z.pkt_t[:, nr], strict=True)]

    gdzie = {x: i for i, x in enumerate(klucze(a))}
    pary = np.array([(gdzie[x], i) for i, x in enumerate(klucze(b)) if x in gdzie])
    assert len(pary) >= 20
    i, j = pary.T
    assert b.strefa_do[j] - b.strefa_od[j] == pytest.approx((a.strefa_do - a.strefa_od)[i], abs=1e-9)
    o_ile = b.strefa_od[j] - a.strefa_od[i]
    assert (np.abs(o_ile) > 1e-7).mean() > 0.9
    # The edges, the order, the stop and the point drawn on the zone go together. The other points stay.
    assert b.limit[j] - a.limit[i] == pytest.approx(o_ile, abs=1e-9)
    assert b.sl[j] - a.sl[i] == pytest.approx(o_ile, abs=1e-9)
    for nr, punkt in enumerate(a.punkty[:-1]):
        z_strefa = punkt == punkty[0] or (klocek == "breaker" and punkt == "luka")
        assert b.pkt_c[j, nr] - a.pkt_c[i, nr] == pytest.approx(o_ile * z_strefa, abs=1e-9)
    assert np.array_equal(b.tp_typ[j], a.tp_typ[i]) and np.array_equal(b.tp1[j], a.tp1[i])


@pytest.mark.parametrize(("klocek", "p"), WSZYSTKIE, ids=nazwa)
def test_ten_sam_numer_to_samo_inny_numer_co_innego(dane, klocek, p):
    a, b, c = (losowe(klocek, dane, los, **p) for los in (3, 3, 4))
    zawsze = 2**61
    assert len(a) and a.rowne_do(b, zawsze) and not a.rowne_do(c, zawsze)
    assert not a.rowne_do(zwykle(klocek, dane, **p), zawsze)


@pytest.mark.parametrize(
    ("klocek", "p"), [("luka", {}), ("blok", {}), ("breaker", {"luka": "nie", "swing": 3})], ids=nazwa
)
def test_rozklad_odleglosci_jak_u_zwyklych_stref(dane, szukane, klocek, p):
    zwykle(klocek, dane, "M5", **p)
    for los in range(40):
        losowe(klocek, dane, los, "M5", **p)
    s = zloz(dane, "M5")
    wzor, *inne = (odleglosci(s, *x) for x in szukane)
    assert len(wzor) > 300
    x = np.concatenate(inne)
    assert x.mean() == pytest.approx(wzor.mean(), rel=0.07)
    for q in (0.1, 0.25, 0.5, 0.75, 0.9):
        assert np.quantile(x, q) == pytest.approx(np.quantile(wzor, q), rel=0.12, abs=0.02), q


@pytest.mark.parametrize("sl", ["swiece", "strefa"])
def test_przebicie_losowo_polozonej_luki(dane, sl):
    """Here nothing comes back to the zone, so another place means another moment of the break."""
    p = {"rodzaj": "odwrocona", "wejscie": "przebicie", "sl": sl}
    a, b = zwykle("luka", dane, **p), losowe("luka", dane, 3, **p)
    s = zloz(dane, "M15")
    luki = {(-int(k), int(t)): i for i, (k, t) in enumerate(zip(a.kier, a.pkt_t[:, 0], strict=True))}
    pary = [(luki[x], j) for j, x in enumerate(zip((-b.kier).tolist(), b.pkt_t[:, 0].tolist(), strict=True)) if x in luki]  # fmt: skip
    i, j = np.array(pary).T
    assert len(i) > 50 and (a.znane[i] != b.znane[j]).mean() > 0.3
    assert b.strefa_do[j] - b.strefa_od[j] == pytest.approx((a.strefa_do - a.strefa_od)[i], abs=1e-9)
    q = np.searchsorted(s.znane, b.znane)
    blisko = np.where(b.kier > 0, b.strefa_do, b.strefa_od)
    assert (b.kier * (s.c[q] - blisko) > 0).all() and (b.kier * (s.c[q - 1] - blisko) <= 1e-9).all()
    a14 = atr(s.h, s.l, s.c, 14)[q]
    if sl == "strefa":
        assert b.sl == pytest.approx(np.where(b.kier > 0, b.strefa_od, b.strefa_do) - b.kier * BUFOR * a14)


@pytest.mark.parametrize("poziom", [50, 62, 70.5, 90])
def test_ote_w_innym_miejscu_tego_samego_ruchu(dane, poziom):
    p = CZESTO | {"poziom": poziom}
    a, b = zwykle("ote", dane, **p), losowe("ote", dane, 3, **p)
    s = zloz(dane, "M15")
    x = plynnosc.bez_spreadu(s, dane)
    przel, _, _, k = plynnosc.przelamania_rynku(s, x, REJESTR["ote"].ustawienia(p), 24)
    ruchy = set(zip(s.znane[przel].tolist(), k.tolist(), strict=True))
    znany = b.pkt_t[:, 2] + 900
    assert set(zip(znany.tolist(), b.kier.tolist(), strict=True)) <= ruchy and len(b) >= 20
    start, koniec = b.pkt_c[:, 1], b.pkt_c[:, 3]
    ruch = np.abs(koniec - start)
    od, do = min(62, poziom), max(79, poziom)
    gdzie = 10 + (89 - (do - od)) * ulamki(3, znany, b.kier)
    blisko, daleko = (np.where(b.kier * z > 0, b.strefa_do, b.strefa_od) for z in (1, -1))
    assert 100 * b.kier * (koniec - blisko) / ruch == pytest.approx(gdzie, abs=1e-6)
    assert 100 * b.kier * (koniec - daleko) / ruch == pytest.approx(gdzie + do - od, abs=1e-6)
    assert 100 * b.kier * (koniec - b.limit) / ruch == pytest.approx(gdzie + poziom - od, abs=1e-6)
    assert gdzie.min() < 20 and gdzie.max() > 89 - (do - od) - 10
    # The stop stays behind the start of the move and the target at its end, as in the ordinary block.
    assert (b.kier * (start - b.sl) > 0).all() and np.array_equal(b.tp1, koniec)
    start_a = {(int(t), int(k)): (c, sl) for t, k, c, sl in zip(a.pkt_t[:, 2], a.kier, a.pkt_c[:, 1], a.sl, strict=True)}  # fmt: skip
    wspolne = [(start_a[x], (c, sl)) for x, c, sl in zip(zip(b.pkt_t[:, 2].tolist(), b.kier.tolist(), strict=True), start, b.sl, strict=True) if x in start_a]  # fmt: skip
    assert len(wspolne) >= 10 and all(u == v for u, v in wspolne)


def test_losowe_ote_nie_gra_ruchow_za_malych_dla_zwyklego(dane):
    """A shallow zone lies far from the stop, so moves too small for the strategy would come in."""
    p = {"min_sl": 20}
    a, b = zwykle("ote", dane, **p), np.concatenate([_do_zwyklego_poziomu(losowe("ote", dane, los, **p)) for los in range(5)])  # fmt: skip
    assert len(a) >= 10 and len(b) >= 50
    assert b.min() >= 20 - 1e-6 and _do_zwyklego_poziomu(losowe("ote", dane, 3)).min() < 20


def _do_zwyklego_poziomu(z):
    start, koniec = z.pkt_c[:, 1], z.pkt_c[:, 3]
    return z.kier * (koniec - REJESTR["ote"].ustawienia({})["poziom"] / 100 * (koniec - start) - z.sl) * 1e4


# --- nothing from the future ---


@pytest.mark.parametrize(("interwal", "los"), [("M15", 3), ("H1", 3), ("M15", NA_MIEJSCU)])
@pytest.mark.parametrize(("klocek", "p"), WSZYSTKIE, ids=nazwa)
def test_nie_zna_przyszlosci(dane, klocek, p, interwal, los):
    pelne, gotowe = losowe(klocek, dane, los, interwal, **p), Gotowe(dane)
    g = np.random.default_rng(3)
    chwile = set(g.choice(dane.t[len(dane) // 3 :], 12).tolist())
    if len(pelne):
        chwile |= {int(x) + d for x in g.choice(pelne.znane, 6) for d in (-60, 0, 60)}
    for t in sorted(chwile):
        for m1 in (dane.do(t), gotowe.do(t)):
            obciete = losowe(klocek, m1, los, interwal, **p)
            assert not (obciete.znane > t).any() and pelne.rowne_do(obciete, t), t


@pytest.mark.parametrize(
    ("klocek", "p"), [(k, p) for k, p in WSZYSTKIE if p.get("wejscie") not in ("zamkniecie", "przebicie")], ids=nazwa
)  # fmt: skip
def test_zlecenie_stoi_przed_dotknieciem(dane, klocek, p):
    """The touch replaced by made-up minutes gives the same order to the last bit."""
    z, gotowe = losowe(klocek, dane, 3, **p), Gotowe(dane)
    for e in np.random.default_rng(1).choice(len(z), min(len(z), 12), replace=False):
        t, limit, kier = int(z.znane[e]) - 60, float(z.limit[e]), int(z.kier[e])
        for dotyk in DOTYKI:
            y = losowe(klocek, _z_dotykiem(gotowe.do(t), t, limit, kier, *dotyk), 3, **p)
            m = np.flatnonzero((y.znane == t + 60) & (y.kier == kier) & (y.limit == limit))
            assert len(m) >= 1
            for pole in ("sl", "tp_typ", "tp1", "strefa_od", "strefa_do"):
                assert getattr(z, pole)[e] in getattr(y, pole)[m], pole


@pytest.fixture(scope="module")
def rynek():
    return Rynek(bladzenie(czas.z_ny("2020-01-05 17:00"), 500, 5, krok=0.0002))


@pytest.mark.parametrize("nr", ["7.2", "7.4", "12.1", "12.4", "12.5", "12.6"])
def test_straznik_przepuszcza_strategie_z_losowymi_poziomami(rynek, nr):
    (plik,) = STRATEGIE.glob(f"{nr}-*.json")
    d = json.loads(plik.read_text(encoding="utf-8"))
    s = wczytaj({k: v for k, v in d.items() if k != "warianty"}).z_losowymi(3)
    assert [w.klocek.id for w in s.z_poziomami] == [s.sygnal.klocek.id] and s.sygnal.los == 3
    w = wersje([s], rynek)
    assert len(w[0].plan.sygnaly) and len(w[0].plan.zlecenia)
    sprawdz(w, rynek)


# --- examples counted by hand ---

# Every candle has 20 pips from low to high and touches the previous close, so ATR(14) is 20 pips.
CISZA = [(0, 10, -10, 0)] * 14
MIEJSC = 20  # that many earlier zones, all of which can be drawn


def z_cykli(cykle, dalej):
    """M5 from 18:00 New York: the quiet start, the cycles and what comes after the last of them."""
    swiece = [*CISZA, *(x for c in cykle for x in c), *dalej]
    ceny = [tuple(1.1 + v * 1e-4 for v in x) for x in swiece]
    return ze_swiec(czas.z_ny("2024-01-16 18:00"), ceny, 5)


def pipsy(x):
    return ((np.asarray(x) - 1.1) * 1e4).round(6).tolist()


def ostatni(z, chwila):
    """The only long event of the last zone, known at the close at `chwila`."""
    z = z.wybierz((z.kier > 0) & (z.znane > chwila))
    assert len(z) <= 1
    return z


def z_luka(d, gora=20):
    """A gap from 10 to `gora`; the third candle closes `d` above its low."""
    c = gora + d
    return [
        (0, 10, -10, 10),
        (10, 30, 10, 30),
        (30, gora + 20, gora, c),
        (c, c + 2, c - 18, 12),
        (12, 15, -5, 0),
    ]


def test_luka_przyklad():
    cykle = [z_luka(n % 10) for n in range(MIEJSC)]
    # Zone 21: close at 32, so 12 pips over the near edge. Then price falls 10 pips a candle.
    m1 = z_cykli(
        [*cykle, z_luka(12)[:3]], [(32 - 10 * n, 36 - 10 * n, 16 - 10 * n, 22 - 10 * n) for n in range(4)]
    )
    znana = zloz(m1, "M5").znane[len(CISZA) + 5 * MIEJSC + 2]
    (z,) = [ostatni(zdarzenia("luka", m1, "M5", min_sl=0), znana)]
    assert (pipsy(z.limit), pipsy(z.sl), z.niewazne[0]) == ([20], [-12], znana + 900)
    bylo = set()
    for los in range(8):
        d = int(MIEJSC * ulamki(los, znana, 1)) % 10
        z = ostatni(losowe("luka", m1, los, "M5", korpus=1), znana)
        # As far below 32 as the drawn gap was below its own close. The stop stays 32 pips behind.
        assert pipsy(z.limit) == [32 - d] and pipsy(z.sl) == [32 - d - 32]
        assert (pipsy(z.strefa_od), pipsy(z.strefa_do)) == ([22 - d], [32 - d])
        assert (z.tp_typ[0], z.tp1[0]) == (2, 2) and pipsy(z.pkt_c[0]) == [22 - d, 32 - d]
        # The next candle opens at 32 and falls to 16 in its second minute.
        assert z.znane[0] == znana + (120 if d else 60)
        # The closes are 22, 12 and 2. The second one is already below every random gap.
        assert z.niewazne[0] == znana + 600
        bylo.add(d)
    assert len(bylo) >= 4


def test_za_malo_wczesniejszych_luk():
    for ile in (MIEJSC - 1, MIEJSC):
        z = losowe("luka", z_cykli([z_luka(n % 10) for n in range(ile + 1)], []), 0, "M5", korpus=1)
        assert (z.kier > 0).sum() == (ile == MIEJSC)


def test_strefy_z_za_bliskim_sl_nie_oddaja_swojej_odleglosci():
    """With the stop 2 pips behind the gap, one of 6 pips gives no event at `min_sl` 10 and one of 10 does."""
    cykle = [z for n in range(MIEJSC) for z in (z_luka(9, 16), z_luka(n % 5))]
    m1 = z_cykli([*cykle, z_luka(7)[:3]], [(27, 31, 11, 17)])
    znana = zloz(m1, "M5").znane[len(CISZA) + 10 * MIEJSC + 2]
    p = {"korpus": 1, "sl": "strefa"}
    for los in range(8):
        z = ostatni(losowe("luka", m1, los, "M5", **p, min_sl=10), znana)
        assert pipsy(z.limit) == [27 - int(MIEJSC * ulamki(los, znana, 1)) % 5]
    wszystkie = {pipsy(ostatni(losowe("luka", m1, los, "M5", **p), znana).limit)[0] for los in range(20)}
    assert 27 - 9 in wszystkie


def test_blok_przyklad():
    def cykl(n):
        """High at 25, the falling candle [n - 15, n + 5] is the block, the second strong one closes at 30."""
        return [
            (0, 15, -5, 10), (10, 25, 5, 20), (20, 22, 2, 5), (5, 5 + n, n - 15, -10), (-10, 10, -10, 10),
            (10, 30, 10, 30), (30, 35, 15, 20), (20, 25, 5, 10), (10, 15, -5, 0),
        ]  # fmt: skip

    cykle = [cykl(n % 5) for n in range(MIEJSC)]
    m1 = z_cykli(
        [*cykle, cykl(2)[:6]], [(30 - 10 * n, 34 - 10 * n, 14 - 10 * n, 20 - 10 * n) for n in range(4)]
    )
    znana = zloz(m1, "M5").znane[len(CISZA) + 9 * MIEJSC + 5]
    z = ostatni(zdarzenia("blok", m1, "M5", min_sl=0), znana)
    assert (pipsy(z.limit), pipsy(z.sl)) == ([7], [-15])
    bylo = set()
    for los in range(8):
        n = int(MIEJSC * ulamki(los, znana, 1)) % 5
        z = ostatni(losowe("blok", m1, los, "M5", korpus=1), znana)
        # The drawn block had its edge at n + 5, the same 30 pips of close away.
        assert pipsy(z.limit) == [n + 5] and pipsy(z.sl) == [n + 5 - 22]
        assert (pipsy(z.strefa_od), pipsy(z.strefa_do)) == ([n - 15], [n + 5])
        # Lows of the next candles: 14 and 4, the second one below every possible edge.
        assert z.znane[0] == znana + 300 + 120
        # The close at 30 stays where it was, the block is drawn where the order waits.
        assert pipsy(z.pkt_c[0]) == [n - 15, 30, n + 5]
        bylo.add(n)
    assert len(bylo) >= 3


def test_breaker_przyklad():
    def cykl(n):
        """Low at -25, the rising candle [n, n + 20] with the high, low at -32, the third strong one closes at 30."""
        return [
            (0, 5, -15, -10), (-10, -5, -25, -15), (-15, 4, -16, n), (n, n + 20, n, n + 15), (n + 15, n + 17, n - 3, 0),
            (0, 2, -18, -15), (-15, -12, -32, -30), (-30, -10, -30, -10), (-10, 10, -10, 10), (10, 30, 10, 30),
            (30, 33, 13, 15), (15, 17, -3, 0),
        ]  # fmt: skip

    cykle = [cykl(n % 4) for n in range(MIEJSC)]
    m1 = z_cykli([*cykle, cykl(1)[:10]], [(30, 38, 18, 30), (30, 33, 13, 15)])
    znana = zloz(m1, "M5").znane[len(CISZA) + 12 * MIEJSC + 9]
    z = ostatni(zdarzenia("breaker", m1, "M5", min_sl=0, luka="nie"), znana)
    assert (pipsy(z.limit), pipsy(z.sl)) == ([21], [-34])
    bylo = set()
    for los in range(8):
        n = int(MIEJSC * ulamki(los, znana, 1)) % 4
        z = ostatni(losowe("breaker", m1, los, "M5", korpus=1, luka="nie"), znana)
        assert pipsy(z.limit) == [n + 20] and pipsy(z.sl) == [n + 20 - 55]
        assert (pipsy(z.strefa_od), pipsy(z.strefa_do)) == ([n], [n + 20])
        assert z.znane[0] == znana + 120
        # Only the breaker itself moves: the swept low, the high, the new low and the break stay.
        assert pipsy(z.pkt_c[0]) == [-25, 21, -32, n, 30, n + 20]
        bylo.add(n)
    assert len(bylo) >= 3


@pytest.mark.parametrize("kier", [1, -1])
def test_ote_przyklad(kier):
    """The move from 20 to 85 of docs/moduly/ict.md, broken at the close of candle 11."""
    m1 = m15(UKLAD, kier)
    s = zloz(m1, "M15")
    przelamanie = s.znane[13 + 11]
    bylo = []
    for los in range(12):
        od = 10 + 72 * ulamki(los, przelamanie, kier)
        z = losowe("ote", m1, los, korpus=1)
        z = z.wybierz((z.kier == kier) & (z.pkt_t[:, 2] == przelamanie - 900))
        poziom = 85 - (od + 8.5) / 100 * 65
        # Candle 13 falls to 69 and candle 14 to 30, both in the second minute.
        if poziom < 30:
            assert not len(z)
            continue
        assert z.znane[0] == s.t[13 + (13 if poziom >= 69 else 14)] + 120
        assert z.limit[0] == cena(poziom, kier) and z.tp1[0] == cena(85, kier)
        strefa(z, 85 - od / 100 * 65, 85 - (od + 17) / 100 * 65, kier)
        a = atr(s.h, s.l, s.c, 14)[13 + 11]
        assert z.sl[0] == pytest.approx(1.1 + kier * (20e-4 - BUFOR * a), abs=1e-9)
        bylo.append(od)
    assert len(bylo) >= 6 and max(bylo) - min(bylo) > 30


def test_krotkie_dane():
    d = bladzenie(czas.z_ny("2024-03-06 11:07"), 8, 8, krok=0.0002)
    for minut in (0, 1, 15, 45, 1500, 6000):
        m1 = d.do(int(d.t[0]) + minut * 60)
        for klocek, p in WSZYSTKIE:
            for interwal in ("M15", "D"):
                assert (losowe(klocek, m1, 0, interwal, **p).znane <= m1.wiedza_do).all()
