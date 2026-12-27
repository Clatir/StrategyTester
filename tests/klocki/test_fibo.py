import json

import numpy as np
import pytest
from pomoc import bladzenie, godzina, sciezka, ze_swiec
from test_harmoniczne import OD, PRZYKLADY, formacja

from tester.klocki import REJESTR
from tester.klocki.narzedzia import atr, ruchy, swingi
from tester.strategia import Rynek, ZlaStrategia, wczytaj, zbuduj
from tester.swiece import zloz

K = REJESTR["fibo"]


def zdarzenia(m1, interwal="H1", **p):
    return K.zdarzenia(zloz(m1, interwal), m1, K.ustawienia(p))


# Up from 1.1000 to 1.1200, back to 1.1060 (70%), up again.
RUCH = [(0, 1.104), (8, 1.1), (24, 1.12), (36.2, 1.106), (48, 1.115)]


@pytest.mark.parametrize("kier", [1, -1])
def test_reakcja_w_strefie(kier):
    pkt = RUCH if kier > 0 else [(g, 2.2 - c) for g, c in RUCH]
    m1 = sciezka(OD, pkt)
    z, s = zdarzenia(m1), zloz(m1, "H1")
    assert len(z) == 1 and z.kier[0] == kier
    pocz, kon = (1.1, 1.12) if kier > 0 else (1.1, 1.08)
    assert np.allclose(z.pkt_c[0, :2], [pocz, kon])
    strefa = sorted([kon - 0.618 * (kon - pocz), kon - 0.786 * (kon - pocz)])
    assert np.allclose([z.strefa_od[0], z.strefa_do[0]], strefa)
    # The reaction candle is the first one that touches the zone and closes in our direction.
    i = np.searchsorted(s.znane, z.znane[0])
    assert s.znane[i] == z.znane[0] and kier * (s.c[i] - s.o[i]) > 0 and s.t[i] == OD + 36 * 3600
    assert kier * (pocz - z.sl[0]) > 0 and abs(pocz - z.sl[0]) < 0.0005
    assert z.tp1[0] == pytest.approx(kon) and z.tp2[0] == pytest.approx(kon + 0.272 * (kon - pocz))


@pytest.mark.parametrize(
    ("dno", "jest"),
    [(1.1077, False), (1.1075, True), (1.1045, True), (1.1035, False)],  # 61.5%, 62.5%, 77.5%, 82.5%
)
def test_granice_strefy(dno, jest):
    assert bool(len(zdarzenia(sciezka(OD, [*RUCH[:3], (36.2, dno), (48, 1.115)])))) == jest


def test_za_maly_ruch_i_przebity_koniec():
    # The same shape, but the move must be larger than it is.
    s = zloz(sciezka(OD, RUCH), "H1")
    a = atr(s.h, s.l, s.c, 14)
    ile = 0.02 / a[26]
    assert len(zdarzenia(sciezka(OD, RUCH), min_atr=round(ile - 0.3, 1))) == 1
    assert len(zdarzenia(sciezka(OD, RUCH), min_atr=round(ile + 0.3, 1))) == 0
    # Price makes a new high first: the retracement is measured from the new end only.
    z = zdarzenia(sciezka(OD, [*RUCH[:3], (28, 1.115), (36, 1.13), (50, 1.1185), (60, 1.125)]))
    assert np.allclose(z.pkt_c[:, 1], 1.13) or len(z) == 0


def test_ruch_znany_dopiero_po_potwierdzeniu():
    s = zloz(sciezka(OD, RUCH), "H1")
    r = ruchy(s.h, s.l, s.h_t, s.l_t, atr(s.h, s.l, s.c, 14), swingi(s.h, s.l, 5), 2, 2.0)
    assert (r[:, 2] == r[:, 1] + 2).all()


def strategia(pomiar="odbicie", waznosc=24):
    return {
        "nazwa": "test", "kontekst": [], "sygnal": {"klocek": "harmoniczne", "interwal": "H4", "ustawienia": {}},
        "potwierdzenie": [{"klocek": "fibo", "interwal": "H1", "ustawienia": {"pomiar": pomiar}}],
        "waznosc": {"swiece": waznosc, "interwal": "H1"},
    }  # fmt: skip


def gartley(po, noga=40):
    _m1, p = formacja(*PRZYKLADY["Gartley"], noga=noga)
    d = p["d"]
    baza = [(0, 1.108), (noga, 1.1), (2 * noga, 1.12), (3 * noga, p["b"]), (4 * noga, p["c"])]
    return sciezka(OD, baza + [(4 * noga + g, d + x) for g, x in po]), d


def test_potwierdzenie_od_pierwszego_odbicia_ze_strefy_d():
    # D, bounce of 40 pips, 70% back down, up again.
    m1, d = gartley([(20, 0), (26, 0.0040), (30.2, 0.0012), (40, 0.004)])
    p = zbuduj(wczytaj(strategia()), Rynek(m1))
    g = [i for i in range(len(p.zlecenia)) if p.sygnaly.rodzaj[p.nr_sygnalu[i]] == 0]
    assert len(g) == 1
    pot = p.potwierdzenia[0]
    e = p.nr_potwierdzenia[g[0], 0]
    assert pot.start_c[e] == pytest.approx(d) and pot.znane[e] == godzina(OD, 191)
    assert p.zlecenia.gotowe[g[0]] == pot.znane[e] and np.isnan(p.zlecenia.limit[g[0]])
    # Without the bounce there is no order.
    m1, _ = gartley([(20, 0), (40, 0.004)])
    p = zbuduj(wczytaj(strategia()), Rynek(m1))
    assert len(p.zlecenia) == 0 and p.lejek["bez potwierdzenia"] >= 1


def test_ruch_zaczety_w_swiecy_dotkniecia_potwierdza():
    # A fast fall: the edge of zone D and the low of the move are in one H1 candle.
    m1, d = gartley([(16, 0.0040), (18.9, 0), (26, 0.0060), (31.2, 0.0018), (40, 0.006)])
    p = zbuduj(wczytaj(strategia()), Rynek(m1))
    e = p.nr_potwierdzenia[:, 0]
    s = zloz(m1, "H1")
    i = np.searchsorted(s.t, p.potwierdzenia[0].pkt_t[e, 0])
    assert len(e) == 1 and p.potwierdzenia[0].start_c[e[0]] == pytest.approx(d)
    assert s.t[i[0]] < p.sygnaly.znane[p.nr_sygnalu[0]] - 60 < s.znane[i[0]]


def test_ruch_zaczety_nad_strefa_d_nie_potwierdza():
    # From D up 40 pips, back 15, up to 70: the retracement to 40 counts for the second move only,
    # and that one started above zone D.
    m1, d = gartley([(20, 0), (28, 0.0040), (32, 0.0025), (40, 0.0070), (46, 0.0040), (52, 0.0060)])
    p = zbuduj(wczytaj(strategia(waznosc=48)), Rynek(m1))
    g = np.flatnonzero(p.sygnaly.rodzaj == 0)
    pot = p.potwierdzenia[0]
    po = pot.wybierz((pot.kier == 1) & (pot.znane > p.sygnaly.znane[g[0]]))
    assert len(g) == len(po) == 1 and np.allclose(po.start_c, d + 0.0025, atol=1e-4)
    assert g[0] not in p.nr_sygnalu and p.lejek["bez potwierdzenia"] >= 1


def test_pomiar_od_xa_przepuszcza_tylko_gartleya():
    for nazwa, ile in (("Gartley", 1), ("Bat", 0), ("Butterfly", 0), ("Crab", 0)):
        m1, _ = formacja(*PRZYKLADY[nazwa], noga=40)
        p = zbuduj(wczytaj(strategia("xa")), Rynek(m1))
        rodzaje = p.sygnaly.rodzaj[p.nr_sygnalu]
        assert len(p.zlecenia) >= ile and (rodzaje == 0).all()
        assert (p.zlecenia.gotowe == p.sygnaly.znane[p.nr_sygnalu]).all()


def test_pomiar_z_rozszerzenia_ostatniego_ruchu():
    # Last move down from C by 0.0060, a pause, then on to D: 127.2% of it lands in zone D or not.
    for zasieg, jest in ((0.0091, True), (0.0060, False)):
        _, p = formacja(*PRZYKLADY["Gartley"], noga=40)
        c = p["c"]
        pkt = [
            (0, 1.108),
            (40, 1.1),
            (80, 1.12),
            (120, p["b"]),
            (160, c),
            (175, c - zasieg),
            (181, c - zasieg + 0.003),
            (195, p["d"]),
            (210, 1.11),
        ]
        plan = zbuduj(wczytaj(strategia("rozszerzenie")), Rynek(sciezka(OD, pkt)))
        assert bool((plan.sygnaly.rodzaj[plan.nr_sygnalu] == 0).any()) == jest


def test_rozszerzenie_nie_bierze_ruchu_sprzed_c():
    # C to D without a pause: the last known move towards D is still A-B, and 127.2% of it is 78.6% of XA.
    m1, _ = formacja(*PRZYKLADY["Gartley"], noga=40)
    p = zbuduj(wczytaj(strategia("rozszerzenie")), Rynek(m1))
    assert (p.sygnaly.rodzaj == 0).any() and len(p.zlecenia) == 0


def test_pomiar_xa_wymaga_harmonicznej():
    d = strategia("xa")
    d["sygnal"] = {"klocek": "rsi", "interwal": "H4"}
    with pytest.raises(ZlaStrategia, match="Formacja harmoniczna"):
        wczytaj(json.loads(json.dumps(d)))


def ruchy_z(h, l, a, *, gora_pozniej=None, lustro=False, min_atr=1.0):
    """`gora_pozniej`: whether highs come after lows inside candles; None: in the same minute."""
    h, l, a = np.array(h, float), np.array(l, float), np.broadcast_to(a, len(h)).astype(float)
    t = np.arange(len(h)) * 100
    h_t, l_t = t + {None: 0, True: 5, False: -5}[gora_pozniej], t
    if lustro:
        h, l, h_t, l_t = -l, -h, l_t, h_t
    return [tuple(int(v) for v in x) for x in ruchy(h, l, h_t, l_t, a, swingi(h, l, 5), 2, min_atr)]


# Low in candle 2, high in 6, then candle 10 goes beyond both sides at once.
OBIE_H = [1.1, 1.0, 0.9, 1.0, 1.1, 1.2, 1.4, 1.3, 1.2, 1.2, 5.0, 1.2, 1.1, 1.0]
OBIE_L = [0.9, 0.8, 0.7, 0.8, 0.9, 1.0, 1.1, 1.0, 1.0, 1.0, 0.1, 1.0, 0.9, 0.8]


@pytest.mark.parametrize("lustro", [False, True])
def test_swieca_bedaca_dolkiem_i_szczytem(lustro):
    k = -1 if lustro else 1
    wynik = {g: ruchy_z(OBIE_H, OBIE_L, 0.1, gora_pozniej=g, lustro=lustro) for g in (None, True, False)}
    pierwszy = (2, 6, 8, k)
    # Both in one minute: the order is unknown, so the candle may only extend the move.
    assert wynik[None] == [pierwszy, (2, 10, 12, k)]
    assert wynik[True] == [pierwszy, (6, 10, 12, -k), (10, 10, 12, k)]
    assert wynik[False] == [pierwszy, (2, 10, 12, k), (10, 10, 12, -k)]


@pytest.mark.parametrize("lustro", [False, True])
def test_przedluzony_ruch_tez_musi_miec_najmniejsza_dlugosc(lustro):
    k = -1 if lustro else 1
    # Up from 10 to 14, a shallow dip, up to 15 when ATR is already 4.
    h, l = lamana((0, 15), (4, 10), (8, 14), (11, 13), (15, 15), (19, 13))
    a = np.where(np.arange(20) < 11, 1.0, 4.0)
    assert ruchy_z(h, l, a, min_atr=2, lustro=lustro) == [(4, 8, 10, k)]
    assert ruchy_z(h, l, 1.0, min_atr=2, lustro=lustro) == [(4, 8, 10, k), (4, 15, 17, k)]


def lamana(*punkty):
    """Highs and lows of candles along straight lines between (candle, price)."""
    i, c = zip(*punkty, strict=True)
    x = np.interp(np.arange(i[-1] + 1), i, c)
    return x + 0.1, x - 0.1


@pytest.mark.parametrize("lustro", [False, True])
def test_koncem_ruchu_jest_skrajna_cena_a_nie_pozniejszy_plytszy_swing(lustro):
    # Down to 10, up to 14 (too small while ATR is 3), a dip, then only 13 when ATR is already 1.
    h, l = lamana((0, 30), (5, 10), (10, 14), (13, 12), (16, 13), (20, 11))
    a = np.where(np.arange(21) < 14, 3.0, 1.0)
    assert ruchy_z(h, l, a, min_atr=2, lustro=lustro) == []


@pytest.mark.parametrize("lustro", [False, True])
def test_zejscie_ponizej_poczatku_konczy_ruch(lustro):
    k = -1 if lustro else 1
    # Up from 10 to 14; then to 9, which is not enough to turn while ATR is 4; then up to 20.
    h, l = lamana((0, 15), (4, 10), (8, 14), (12, 9), (18, 20), (22, 15))
    a = np.where(np.arange(23) < 11, 1.0, 4.0)
    # The new move starts from the lower low.
    assert ruchy_z(h, l, a, min_atr=2, lustro=lustro) == [(4, 8, 10, k), (12, 18, 20, k)]


@pytest.mark.parametrize("lustro", [False, True])
@pytest.mark.parametrize(("gora_pozniej", "koniec"), [(True, 5), (False, 6), (None, 6)])
def test_koncem_ruchu_jest_szczyt_tuz_po_poczatku_choc_nie_jest_swingiem(lustro, gora_pozniej, koniec):
    # Low 10 in candle 5. The later swing high is only 14, but price was at 16 in candle 5 and 15 in 6.
    h = [24, 22, 20, 19, 18, 16, 15, 12, 13, 14, 13, 12]
    l = [23, 21, 19, 18, 17, 10, 11, 11, 12, 13, 12, 11]
    k = -1 if lustro else 1
    assert ruchy_z(h, l, 1, gora_pozniej=gora_pozniej, lustro=lustro) == [(5, koniec, 11, k)]


@pytest.mark.parametrize("lustro", [False, True])
def test_nowy_ruch_po_zejsciu_ponizej_poczatku_liczy_sie_od_szczytu(lustro):
    k = -1 if lustro else 1
    # Up from 10 to 14, down to 9 while ATR is 4 (too short to count), a bounce, then down to 5.
    h, l = lamana((0, 15), (4, 10), (8, 14), (12, 9), (15, 11), (19, 5), (22, 7))
    a = np.where(np.arange(23) < 11, 1.0, 4.0)
    assert ruchy_z(h, l, a, min_atr=2, lustro=lustro) == [(4, 8, 10, k), (8, 19, 21, -k)]


@pytest.mark.parametrize("ziarno", range(4))
def test_oba_konce_kazdego_ruchu_sa_skrajne(ziarno):
    s = zloz(bladzenie(OD, 250, ziarno, krok=0.0002, w_minucie=2), "H1")
    a = atr(s.h, s.l, s.c, 14)
    r = ruchy(s.h, s.l, s.h_t, s.l_t, a, swingi(s.h, s.l, 5), 2, 1.0)
    assert len(r) > 500
    for x, y, znany, k in r:
        od, do = (s.l_t[x], s.h_t[y]) if k > 0 else (s.h_t[x], s.l_t[y])
        assert od < do and y < znany
        start, koniec = (s.l[x], s.h[y]) if k > 0 else (s.h[x], s.l[y])
        # Extremes of candles that fell inside the move, by their minutes.
        t, c = np.r_[s.h_t[x : y + 1], s.l_t[x : y + 1]], np.r_[s.h[x : y + 1], s.l[x : y + 1]]
        c = c[(t >= od) & (t <= do)]
        assert (k * (c - start)).min() >= 0 and (k * (koniec - c)).min() >= 0
        assert k * (koniec - start) >= a[znany] - 1e-12


# Flat, then up from 1.1000 to 1.1200 in candles of 40 pips; the zone is 1.10428-1.10764.
def _swiece(*reszta):
    x = [(1.104, 1.106, 1.102, 1.104)] * 16
    x += [(1.104, 1.104, 1.101, 1.101), (1.101, 1.102, 1.1, 1.102)]
    x += [(1.102 + 0.004 * i, 1.106 + 0.004 * i, 1.102 + 0.004 * i, 1.106 + 0.004 * i) for i in range(4)]
    return ze_swiec(OD, [*x, *reszta])


SPADEK = [(1.118, 1.1185, 1.112, 1.1125), (1.1125, 1.113, 1.109, 1.1095)]


def test_swieca_konca_ruchu_zamknieta_za_strefa_konczy_ruch():
    reakcja = [(1.1095, 1.11, 1.106, 1.107), (1.106, 1.109, 1.1055, 1.1085), (1.1085, 1.11, 1.108, 1.109)]
    dobrze = _swiece((1.118, 1.12, 1.117, 1.118), *SPADEK, *reakcja)
    zle = _swiece((1.118, 1.12, 1.1035, 1.104), (1.104, 1.1185, 1.104, 1.1125), SPADEK[1], *reakcja)
    assert len(zdarzenia(dobrze)) == 1 and len(zdarzenia(zle)) == 0


@pytest.mark.parametrize(("knot", "jest"), [(1.1001, True), (1.0999, False)])
def test_knot_za_poczatkiem_ruchu_konczy_ruch(knot, jest):
    m1 = _swiece((1.118, 1.12, 1.117, 1.118), *SPADEK, (1.1095, 1.11, knot, 1.107), (1.1055, 1.109, 1.105, 1.1085),
                 (1.1085, 1.11, 1.108, 1.109))  # fmt: skip
    assert bool(len(zdarzenia(m1))) == jest


@pytest.mark.parametrize(("knot", "jest"), [(1.1001, True), (1.0999, False)])
def test_knot_za_poczatkiem_po_szczycie_tej_samej_swiecy_konczy_ruch(knot, jest):
    x = [(1.104, 1.106, 1.102, 1.104)] * 16 + [(1.104, 1.104, 1.101, 1.101), (1.101, 1.102, 1.1, 1.102)]
    x += [(1.102 + 0.004 * i, 1.106 + 0.004 * i, 1.102 + 0.004 * i, 1.106 + 0.004 * i) for i in range(4)]
    # The last candle of the move first makes the high, then the wick; it closes above the zone.
    x += [(1.118, 1.12, knot, 1.118), *SPADEK]
    x += [(1.1095, 1.11, 1.106, 1.107), (1.106, 1.109, 1.1055, 1.1085), (1.1085, 1.11, 1.108, 1.109)]
    # Upside down, because `ze_swiec` makes the low of a candle first.
    m1 = ze_swiec(OD, [(2.2 - o, 2.2 - n, 2.2 - w, 2.2 - c) for o, w, n, c in x])
    s = zloz(m1, "H1")
    b = int(np.argmin(s.l))
    assert s.l_t[b] < s.h_t[b] and bool(len(zdarzenia(m1))) == jest


def test_reakcja_w_swiecy_ktora_potwierdza_koniec_ruchu():
    # The second candle after the high confirms it and is itself the reaction: both known at its close.
    spadek = (1.118, 1.118, 1.108, 1.1085)
    m1 = _swiece(
        (1.118, 1.12, 1.117, 1.118), spadek, (1.1065, 1.1105, 1.106, 1.11), (1.11, 1.111, 1.109, 1.11)
    )
    s, z = zloz(m1, "H1"), zdarzenia(m1)
    assert list(z.znane) == [s.znane[int(np.argmax(s.h)) + 2]]
    # One candle earlier nobody could have drawn the move yet.
    m1 = _swiece(
        (1.118, 1.12, 1.117, 1.118), (1.1065, 1.1105, 1.106, 1.11), *[(1.11, 1.111, 1.109, 1.11)] * 3
    )
    assert len(zdarzenia(m1)) == 0


def test_nowe_ekstremum_konczy_ruch():
    # The reaction follows a wick to `szczyt` at once, before that new high could be confirmed.
    koniec = [(1.118, 1.12, 1.117, 1.118), SPADEK[0], (1.1125, 1.1126, 1.112, 1.1124)]
    dalej = [(1.1085, 1.109, 1.108, 1.1082)] * 3
    for szczyt, ile in ((1.1199, 1), (1.1201, 0)):
        nawrot = [(1.1125, szczyt, 1.112, 1.1125), (1.1065, 1.109, 1.106, 1.1085)]
        assert len(zdarzenia(_swiece(*koniec, *nawrot, *dalej))) == ile


def test_dwa_rozne_ruchy_moga_zareagowac_w_jednej_swiecy():
    x = [(1.104, 1.106, 1.102, 1.104)] * 16 + [(1.104, 1.104, 1.1, 1.102)]
    x += [(1.102 + 0.004 * i, 1.106 + 0.004 * i, 1.102 + 0.004 * i, 1.106 + 0.004 * i) for i in range(11)]
    # Zone of the move 1.1000-1.1500 starts at 1.1191. The low 1.1190 is only a wick of a falling candle.
    x += [(1.146 - 0.004 * i, 1.146 - 0.004 * i, 1.142 - 0.004 * i, 1.142 - 0.004 * i) for i in range(6)]
    x += [(1.122, 1.122, 1.119, 1.12), (1.12, 1.124, 1.12, 1.124), (1.124, 1.128, 1.124, 1.128)]
    x += [(1.128, 1.13, 1.128, 1.129), (1.129, 1.129, 1.126, 1.126), (1.126, 1.126, 1.1235, 1.1236)]
    # One candle reaches both zones: of the large move and of 1.1190-1.1300 (1.1214-1.1232).
    x += [(1.1216, 1.1228, 1.11905, 1.1225), (1.1225, 1.123, 1.122, 1.1228)]
    x[27] = (1.146, 1.15, 1.146, 1.146)
    z = zdarzenia(ze_swiec(OD, x))
    assert len(z) == 2 and len(set(z.znane)) == 1
    assert np.allclose(z.start_c, [1.1, 1.119])


def test_reakcja_liczy_sie_najdalej_200_swiec_po_koncu_ruchu():
    koniec, bok = (1.118, 1.12, 1.117, 1.118), (1.1125, 1.113, 1.112, 1.1124)
    reakcja = [(1.1065, 1.109, 1.106, 1.1085), (1.1085, 1.109, 1.108, 1.1082)]
    for ile, jest in ((293, True), (294, False)):  # those from two weekends disappear
        m1 = _swiece(koniec, SPADEK[0], *[bok] * ile, *reakcja)
        h = zloz(m1, "H1").h
        assert len(h) - 2 - np.argmax(h) == (200 if jest else 201)
        assert bool(len(zdarzenia(m1))) == jest
