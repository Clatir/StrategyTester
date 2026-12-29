from dataclasses import replace

import numpy as np
import pytest
from pomoc import bladzenie, sciezka, ze_swiec

from tester.czas import z_ny
from tester.klocki import REJESTR
from tester.klocki.harmoniczne import NAZWY, _najlepsze
from tester.swiece import zloz

OD = z_ny("2024-03-04 17:00")
K = REJESTR["harmoniczne"]
WSZYSTKIE = {"formacje": list(NAZWY)}
# From the specification, for XA = 1.
PRZYKLADY = {
    "Gartley": (0.618, 0.618, 0.786),
    "Bat": (0.500, 0.618, 0.886),
    "Butterfly": (0.786, 0.618, 1.272),
    "Crab": (0.618, 0.700, 1.618),
}


def formacja(b, c, d, kier=1, xa=0.0200, po=None, noga=8):
    """Path X-A-B-C-D, then a bounce. Every leg takes `noga` hours."""
    x = 1.1000
    a = x + kier * xa
    pb = a - kier * b * xa
    pc = pb + kier * c * abs(a - pb)
    pd = a - kier * d * xa
    ceny = [x + kier * 0.4 * xa, x, a, pb, pc, pd, pd + kier * 0.5 * xa if po is None else po]
    return sciezka(OD, [(i * noga, y) for i, y in enumerate(ceny)]), dict(x=x, a=a, b=pb, c=pc, d=pd)


def zdarzenia(m1, **p):
    return K.zdarzenia(zloz(m1, "H1"), m1, K.ustawienia(p))


@pytest.mark.parametrize("kier", [1, -1])
@pytest.mark.parametrize("nazwa", PRZYKLADY)
def test_przyklad_ze_specyfikacji_to_dokladnie_jedna_formacja(nazwa, kier):
    m1, p = formacja(*PRZYKLADY[nazwa], kier=kier)
    z = zdarzenia(m1)
    # On the way to a deep D price also crosses shallower zones; a close beyond such a zone cancels it.
    zywe = [i for i in range(len(z)) if z.niewazne[i] > m1.wiedza_do]
    assert [z.rodzaje[z.rodzaj[i]] for i in zywe] == [nazwa]
    i = zywe[0]
    assert z.kier[i] == kier and z.strefa_od[i] <= p["d"] <= z.strefa_do[i]
    assert np.allclose(z.pkt_c[i, :4], [p["x"], p["a"], p["b"], p["c"]])
    # The event is known one minute after price came to the nearer edge, not at D itself.
    blizej = z.limit[i]
    j = np.searchsorted(m1.t, z.znane[i] - 60)
    assert blizej == (z.strefa_do[i] if kier > 0 else z.strefa_od[i])
    assert m1.l[j] <= blizej + 1e-9 if kier > 0 else m1.h[j] >= blizej - 1e-9
    w_drodze = (m1.t > OD + 3600 * 33) & (m1.t < m1.t[j])
    assert (kier * ((m1.l if kier > 0 else m1.h)[w_drodze] - blizej) > 0).all() and w_drodze.sum() > 60
    # Targets: 38.2% and 61.8% of the way from A to D; half of the position on each.
    assert z.tp1[i] == pytest.approx(blizej + 0.382 * (p["a"] - blizej))
    assert z.tp2[i] == pytest.approx(blizej + 0.618 * (p["a"] - blizej)) and z.udzial1[i] == 0.5
    if nazwa in ("Gartley", "Bat"):
        assert kier * (p["x"] - z.sl[i]) > 0 and abs(p["x"] - z.sl[i]) < 0.001
    else:
        dalej = z.strefa_od[i] if kier > 0 else z.strefa_do[i]
        assert kier * (p["x"] - dalej) > 0, "D leży za X"
        assert kier * (dalej - z.sl[i]) > 0 and abs(dalej - z.sl[i]) < 0.001


def test_deep_crab_tylko_na_zyczenie():
    m1, _ = formacja(0.886, 0.700, 1.618)
    assert "Deep Crab" not in {"Deep Crab" for i in range(len(zdarzenia(m1))) if zdarzenia(m1).rodzaj[i] == 4}
    z = zdarzenia(m1, **WSZYSTKIE)
    assert [NAZWY[r] for r, n in zip(z.rodzaj, z.niewazne, strict=True) if n > m1.wiedza_do] == ["Deep Crab"]


@pytest.mark.parametrize(("b", "jest"), [(0.647, True), (0.649, False), (0.587, False), (0.589, True)])
def test_tolerancja_trzech_punktow(b, jest):
    m1, _ = formacja(b, 0.618, 0.786)
    assert bool(len(zdarzenia(m1, formacje=["Gartley"]))) == jest


def test_przebicie_c_przed_strefa_kasuje_formacje():
    _m1, p = formacja(*PRZYKLADY["Gartley"])
    # C to a higher C2, then down: the old C is broken, the new one has other proportions.
    noga = 8
    pkt = [
        (0, 1.108),
        (8, 1.1),
        (16, 1.12),
        (24, p["b"]),
        (32, p["c"]),
        (36, p["c"] - 0.002),
        (40, 1.1195),
        (56, 1.10),
        (64, 1.105),
    ]
    z = zdarzenia(sciezka(OD, pkt), formacje=["Gartley"])
    assert len(z) == 0 and z.pominiete["cena przebiła C przed strefą D"] == 1 and noga == 8


@pytest.mark.parametrize("kier", [1, -1])
def test_minuta_dotyku_ktora_wyszla_za_c_nie_kasuje_zlecenia(kier):
    """A waiting order fills before anyone knows how far its minute will go. A minute earlier it is void."""
    m1, p = formacja(*PRZYKLADY["Gartley"], kier=kier)
    z = zdarzenia(m1, formacje=["Gartley"])
    i = int(np.searchsorted(m1.t, z.znane[0] - 60))

    def za_c(i):
        x = "h" if kier > 0 else "l"
        ceny = getattr(m1, x).copy()
        ceny[i] = p["c"] + kier * 0.0005
        return zdarzenia(replace(m1, **{x: ceny}), formacje=["Gartley"])

    w = za_c(i)
    assert len(z) == len(w) == 1
    assert (w.znane[0], w.limit[0], w.sl[0], w.tp1[0]) == (z.znane[0], z.limit[0], z.sl[0], z.tp1[0])
    w = za_c(i - 1)
    assert len(w) == 0 and w.pominiete["cena przebiła C przed strefą D"] == 1


def test_strefa_dotknieta_przed_potwierdzeniem_c_trafia_do_pominietych():
    _, p = formacja(*PRZYKLADY["Gartley"])
    # From C to D in one hour: C is a swing only after two more candles.
    pkt = [(0, 1.108), (8, 1.1), (16, 1.12), (24, p["b"]), (32.5, p["c"]), (33.2, p["d"]), (40, 1.105)]
    z = zdarzenia(sciezka(OD, pkt), formacje=["Gartley"])
    assert len(z) == 0 and z.pominiete["strefa D dotknięta przed potwierdzeniem C"] == 1


def test_zamkniecie_za_strefa_uniewaznia():
    m1, p = formacja(*PRZYKLADY["Gartley"], po=1.0950)
    z = zdarzenia(m1, formacje=["Gartley"])
    s = zloz(m1, "H1")
    za = s.znane[(s.c < z.strefa_od[0]) & (s.znane > z.znane[0])]
    assert len(z) == 1 and z.niewazne[0] == za[0] and p["d"] > 1.1


def test_formacja_z_drobnymi_swingami_w_srodku_nog():
    """A pause inside a leg makes extra swings; the large formation has to be found anyway."""
    _, p = formacja(*PRZYKLADY["Gartley"], noga=20)
    pkt = [(0, 1.108), (20, 1.1), (30, 1.112), (33, 1.1095), (40, 1.12), (50, 1.1135), (53, 1.115), (60, p["b"]),
           (80, p["c"]), (100, p["d"]), (120, 1.11)]  # fmt: skip
    z = zdarzenia(sciezka(OD, pkt), formacje=["Gartley"])
    assert [tuple(np.round(x[:4], 5)) for x in z.pkt_c] == [tuple(np.round([1.1, 1.12, p["b"], p["c"]], 5))]


def test_najlepsza_nie_przegrywa_z_formacja_ktora_sama_odpadla():
    # One C, three zones: the first overlaps the second, the second the third, the first and third are apart.
    pkt = np.array([(3, 5, 7, 9, 1, 0), (2, 5, 7, 9, 1, 1), (1, 5, 7, 9, 1, 2)])
    st = np.array([(1.10, 1.08, 0.03), (1.085, 1.06, 0.02), (1.065, 1.05, 0.01)])
    assert _najlepsze(pkt, st).tolist() == [True, False, True]


def test_z_tych_samych_punktow_zostaje_najblizsza_wzorcowi():
    pkt = np.array([(1, 5, 7, 9, 1, 0), (1, 5, 7, 9, 1, 3)])
    assert _najlepsze(pkt, np.array([(1.10, 1.09, 0.03), (1.05, 1.04, 0.01)])).tolist() == [False, True]
    # Equal deviations: the points cannot decide, separate zones both wait for price.
    assert _najlepsze(pkt, np.array([(1.10, 1.09, 0.0), (1.05, 1.04, 0.0)])).tolist() == [True, True]


def lamana(b, c, d, *po, noga=8, xa=0.02):
    """Gartley-like path up to C, then the given (hours after C, price) points."""
    k = [
        (0, 1.108),
        (noga, 1.1),
        (2 * noga, 1.12),
        (3 * noga, 1.12 - b * xa),
        (4 * noga, 1.12 - b * xa + c * b * xa),
    ]
    return [*k, *((4 * noga + g, y) for g, y in po)]


def test_strefa_dotknieta_w_samej_swiecy_c():
    # C in the 30th minute of its candle; twenty minutes later price touches zone D and leaves it.
    d = 1.12 - PRZYKLADY["Gartley"][2] * 0.02
    pkt = lamana(*PRZYKLADY["Gartley"], (0.35, d), (0.48, 1.110), (4, 1.109), (8, d), (12, 1.11))
    z = zdarzenia(sciezka(OD, [(0, 1.108), *((g + 0.5, y) for g, y in pkt[1:])]), formacje=["Gartley"])
    assert len(z) == 0 and z.pominiete["strefa D dotknięta przed potwierdzeniem C"] >= 1


def test_dwa_rowne_szczyty_c_to_jeden_sygnal():
    b, c, d = PRZYKLADY["Gartley"]
    pc = 1.12 - b * 0.02 + c * b * 0.02
    pkt = lamana(b, c, d, (4, pc - 0.002), (8, pc), (20, 1.12 - d * 0.02), (28, 1.11))
    z = zdarzenia(sciezka(OD, pkt), formacje=["Gartley"])
    assert len(z) == 1


def test_czekanie_na_strefe_liczy_swiece_a_nie_weekend():
    # Seven days of clock time between C and D, of which two are a weekend: 80 candles from X, not 128.
    pkt = lamana(*PRZYKLADY["Gartley"], (30, 1.113), (56, 1.12 - 0.786 * 0.02), (64, 1.11))
    m1 = sciezka(z_ny("2024-03-05 17:00"), pkt)
    assert len(zdarzenia(m1, formacje=["Gartley"], maks_swiec=90)) == 1
    assert len(zdarzenia(m1, formacje=["Gartley"], maks_swiec=70)) == 0


@pytest.mark.parametrize(("najpierw_szczyt", "jest"), [(True, True), (False, False)])
def test_kolejnosc_wewnatrz_swiecy_punktu_b(najpierw_szczyt, jest):
    """Candle B also holds a price above C. Before its low that is still the leg A-B; after it C is broken."""
    b, c, d = PRZYKLADY["Gartley"]
    pb = 1.12 - b * 0.02
    pc, wyzej = pb + c * b * 0.02, 1.1185
    x = [(1.108, 1.108, 1.106, 1.106), (1.106, 1.106, 1.103, 1.103), (1.103, 1.103, 1.1, 1.101)]
    x += [(1.101, 1.108, 1.101, 1.108), (1.108, 1.115, 1.108, 1.115), (1.115, 1.12, 1.115, 1.119)]
    x += [(1.119, 1.1195, 1.118, 1.118), (1.118, 1.1182, 1.117, 1.1175)]
    x += [
        (1.1175, wyzej, pb, 1.109),
        (1.109, 1.11, 1.1085, 1.11),
        (1.11, 1.112, 1.11, 1.112),
        (1.112, pc, 1.112, 1.114),
    ]
    x += [(1.114, 1.1145, 1.111, 1.111), (1.111, 1.111, 1.108, 1.108), (1.108, 1.108, 1.12 - d * 0.02, 1.106)]
    m1 = ze_swiec(OD, x)
    if najpierw_szczyt:  # `ze_swiec` puts the low first
        i = 8 * 60
        m1.l[i + 1], m1.h[i + 1], m1.o[i + 1], m1.c[i + 1] = 1.1175, wyzej, 1.1175, wyzej
        m1.h[i + 2], m1.l[i + 2], m1.o[i + 2], m1.c[i + 2] = wyzej, pb, wyzej, pb
        m1.o[i + 3], m1.h[i + 3], m1.l[i + 3] = pb, 1.109, pb
    assert bool(len(zdarzenia(m1, formacje=["Gartley"]))) == jest


@pytest.mark.parametrize("ziarno", [1, 35, 65, 100])
def test_lustrzany_rynek_daje_lustrzane_formacje(ziarno):
    # B exactly at 50% once chose another X for a long than for a short, by the last bit of a float.
    m1 = bladzenie(OD, 60, ziarno, krok=0.0001)
    m1 = replace(m1, **{x: np.round(getattr(m1, x), 5) for x in "ohlc"})
    o, h, l, c = (np.round(2.4 - x, 5) for x in (m1.o, m1.l, m1.h, m1.c))
    w = []
    for m, q in ((m1, 1), (replace(m1, o=o, h=h, l=l, c=c), -1)):
        z = K.zdarzenia(zloz(m, "M15"), m, K.ustawienia({}))
        w.append(sorted((*map(int, z.pkt_t[e]), q * int(z.kier[e]), int(z.rodzaj[e])) for e in range(len(z))))
    assert w[0] == w[1] and len(w[0]) > 50
