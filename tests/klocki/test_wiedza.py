"""Known_at of every block, checked at every candle close: nothing appears late, changes or vanishes."""

import numpy as np
import pytest
from pomoc import bladzenie, z_makro, z_sasiadami, zdarzenia
from test_harmoniczne import OD

from tester.klocki import REJESTR
from tester.swiece import zloz

WARIANTY = [
    *((k, {}) for k in REJESTR),
    ("harmoniczne", {"formacje": ["Gartley", "Bat", "Butterfly", "Crab", "Deep Crab"], "tolerancja": 8, "swing": 3}),
    ("fibo", {"strefa_od": 38.2, "strefa_do": 88.6, "min_atr": 1}),
    ("trend", {"szybka": 5, "wolna": 20}), ("przeciecie", {"szybka": 5, "wolna": 20}),
    ("dywergencja", {"swing": 3}), ("poziom", {"strefa": 1}), ("pin_bar", {"knot": 55}), ("donchian", {"kanal": 8}), ("zakres", {"od": 19, "do": 2}),
    ("macd", {"zero": "przed"}), ("supertrend", {"okres": 7, "razy": 1.5, "min_sl": 0}), ("keltner", {"tryb": "powrot"}),
    ("ichimoku", {"tenkan": 5, "kijun": 13, "senkou": 26, "przesuniecie": 13, "chikou": "tak"}), ("stochastic", {"okres": 5, "prog": 30, "min_sl": 0}),
    ("cci", {"tryb": "wybicie"}), ("sar", {"krok": 0.05, "maks": 0.5, "min_sl": 0}), ("kama", {"filtr": 0}), ("serie", {"tryb": "za", "ile": 2}),
    ("zmiennosc", {"stan": "nie_wysoka", "okno": 20}), ("zmiennosc", {"stan": "niska", "okno": 20, "miara": "rm"}), ("sciesnienie", {"uklad": "id", "swiece": 3}),
    ("od_otwarcia", {"miara": "stretch", "k": 1}), ("od_otwarcia", {"miara": "dual"}), ("dzien_nietypowy", {"n": 10, "k": 1}), ("dzien_nietypowy", {"tryb": "po_dniu", "n": 10, "k": 1}),
    ("luka_weekendowa", {"prog": "atr", "prog_atr": 0.1, "cel": "piatek"}), ("luka_weekendowa", {"kwantyl": 25, "min_weekendow": 5}),
    ("dzien", {"kalendarz": "koniec_miesiaca"}), ("pora", {"strefa": "America/New_York", "wejscie_g": 18, "wejscie_m": 5, "koniec": "fed"}),
    ("po_ruchu", {"zmiany": "ebc", "prog": 1, "koniec": "tydzien"}), ("momentum", {"krotki": 5, "sredni": 10, "dlugi": 20, "zgodnosc": "wszystkie"}), ("tydzien", {"dzien": "2", "sl_atr": 2}),
    ("bollinger", {"wejscie": "od_razu", "okres": 5, "odchylenia": 1}), ("przesada", {"prog": 1.2, "horyzont": 8}),
    ("trend_phi", {"horyzont": 16}), ("trend_phi", {"horyzont": 16, "tryb": "spokoj"}), ("sila_trendu", {"tryb": "slaby", "prog": 20}),
    ("okragle", {"siatka": 50, "cel": "poziom", "wyjscie": "brak", "swiezosc": 6}), ("okragle", {"siatka": 50, "tryb": "odbicie", "swiezosc": 6}),
    ("cofniecie", {"adx": 12, "seria": 3, "min_sl": 1, "kroczacy": 10}), ("cofniecie", {"adx": 12, "seria": 3, "wejscie": "zamkniecie"}),
    ("wymiatanie", {"zrodlo": "asia", "min_sl": 0}), ("wymiatanie", {"zrodlo": "swing", "poziom_z": "H1", "maks_gl": 1}), ("wymiatanie", {"zrodlo": "swieca", "min_sl": 0}),
    ("wymiatanie", {"zrodlo": "swing", "powrot": "cena", "maks_gl": 1}), ("wymiatanie", {"powrot": "nastepny_dzien", "maks_gl": 5, "min_gl": 0, "min_sl": 0}),
    ("luka", {"wejscie": "zamkniecie"}), ("luka", {"rodzaj": "odwrocona", "korpus": 0.5}), ("struktura", {"rodzaj": "bos"}), ("struktura", {"wejscie": "luka", "korpus": 0.5}),
    ("struktura", {"cel": "plynnosc", "min_rr": 1, "min_sl": 0}), ("struktura", {"cel": "plynnosc", "wejscie": "luka", "korpus": 0.5, "min_sl": 0}),
    ("donchian", {"kanal": 8, "kanal_wyjscia": 25}), ("korekta", {"poziomy": "nie", "min_rr": 0.5, "polowa": 33.3}), ("korekta", {"wejscie": "dotyk", "poziomy": "nie", "min_rr": 1}),
    ("korekta", {"uklad": "prosta", "poziomy": "nie", "min_rr": 0.5}), ("korekta", {"uklad": "prosta", "wejscie": "dotyk", "klaster": 30}),
    ("korekta", {"uklad": "zloty_srodek", "klaster": 40, "min_rr": 0.5}), ("korekta", {"uklad": "zloty_srodek", "klaster": 40, "wejscie": "dotyk", "min_rr": 1}),
    ("sila_walut", {"krotki": 3, "sredni": 8, "dlugi": 20}), ("sila_walut", {"krotki": 3, "sredni": 8, "dlugi": 20, "zgodnosc": "wszystkie"}), ("smt", {"swing": 3, "kto": "ta"}),
    ("zmiana_stop", {"krotki": 3, "sredni": 30, "dlugi": 60, "zgodnosc": "wszystkie"}), ("poziom_stop", {"prog": 0}), ("stopy_kurs", {"okno": 10, "prog": 0}),
    ("cot", {"raporty": 20, "skrajne": 30, "strona": "za"}), ("blok", {"rodzaj": "przelamany"}), ("blok", {"luka": "tak", "korpus": 0.5, "wybor": "skrajna"}),
]  # fmt: skip


@pytest.fixture(scope="module")
def dane():
    def pary(ziarno):
        return lambda para, i=0: bladzenie(OD, 75, ziarno + i, para, krok=0.0002)

    return z_makro(z_sasiadami(pary(21)("EURUSD"), pary(22)), 12)


@pytest.mark.parametrize(("klocek", "p"), WARIANTY, ids=lambda x: x if isinstance(x, str) else str(len(x)))
def test_kazde_zdarzenie_jest_znane_na_czas_i_nie_zmienia_sie(dane, klocek, p):
    k = REJESTR[klocek]
    p = k.ustawienia(p)
    s = zloz(dane, "H1")
    pelne = zdarzenia(k, s, dane, p)
    g = np.random.default_rng(1)
    # Every candle close, plus moments inside candles right around every event.
    chwile = set(s.znane[30:].tolist()) | {int(t) + d for t in pelne.znane for d in (-60, 0, 60)}
    chwile |= set(g.choice(dane.t, 100).tolist())
    for t in sorted(chwile):
        m = dane.do(t)
        obciete = zdarzenia(k, s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), m, p)
        assert not (obciete.znane > t).any()
        assert pelne.rowne_do(obciete, t), (klocek, t)
        if k.wyjscia:
            a, b = k.wyjscia(s, p), k.wyjscia(s.pierwsze(int(np.searchsorted(s.znane, t, side="right"))), p)
            n = len(b.znane)
            for x in ("znane", "long", "short", "sl_long", "sl_short"):
                assert np.array_equal(getattr(a, x)[:n], getattr(b, x), equal_nan=x.startswith("sl"))


def test_probka_ma_zdarzenia_kazdego_klocka(dane):
    s = zloz(dane, "H1")
    ile = {}
    for klocek, p in WARIANTY:
        k = REJESTR[klocek]
        ile[klocek] = max(ile.get(klocek, 0), len(zdarzenia(k, s, dane, k.ustawienia(p))))
    assert min(ile.values()) >= 5, ile
