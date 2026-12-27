"""One simple strategy all the way from synthetic candles to the report."""

import json
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie

from tester.czas import z_ny
from tester.licznik import Licznik
from tester.przebieg import Przerwane, Zakres, uruchom
from tester.raport import raport
from tester.silnik import Koszty
from tester.strategia import wczytaj

STRATEGIE = Path(__file__).parent.parent / "strategie"
OD = z_ny("2020-01-05 17:00")


@pytest.fixture(scope="module")
def dane():
    return {p: bladzenie(OD, 900, i, p, 0.0002) for i, p in enumerate(("EURUSD", "USDCHF"))}


def strategia(nazwa="5.4-przeciecie-srednich"):
    return wczytaj(json.loads((STRATEGIE / f"{nazwa}.json").read_text(encoding="utf-8")))


@pytest.mark.dymny
def test_od_swiec_do_raportu(dane, tmp_path):
    l = Licznik(tmp_path)
    z = Zakres(tuple(dane), OD, OD + 900 * 86400)
    w = uruchom(strategia(), dane.__getitem__, z, Koszty(), l, dane="syntetyczne")
    t = w.tabela()
    assert len(t["r"]) > 20 and (np.diff(t["wyjscie_t"]) >= 0).all() and set(t["para"]) == set(dane)
    tekst = raport(w, l, syntetyczne=True)
    for x in (
        "Dane syntetyczne",
        "SMA 50",
        "EURUSD 1, USDCHF 1,6 pipsa",
        "poślizg 0,5",
        "Próba nr 1",
        "1 różnych prób",
        "piątek",
    ):
        assert x in tekst
    # Same data, settings and seed: exactly the same result.
    w2 = uruchom(strategia(), dane.__getitem__, z, Koszty(), l, dane="syntetyczne")
    for a, b in zip(w.pary, w2.pary, strict=True):
        assert all(
            np.array_equal(x, y, equal_nan=x.dtype.kind == "f")
            for x, y in zip(a.transakcje.kolumny().values(), b.transakcje.kolumny().values(), strict=True)
        )
        assert a.dane == b.dane
    assert l.przebiegi() == 2 and l.proby() == 1
    # Every order rests on a trend known before the signal and enters after it.
    for x in w.pary:
        p, tr = x.plan, x.transakcje
        k = p.konteksty[0]
        assert (k.znane[p.nr_kontekstu[:, 0]] <= p.zlecenia.sygnal).all()
        assert (k.niewazne[p.nr_kontekstu[:, 0]] > p.zlecenia.sygnal).all()
        assert (tr.wejscie_t >= p.zlecenia.gotowe[tr.zlecenie]).all()
        assert (tr.wejscie_t <= p.zlecenia.wazne_do[tr.zlecenie]).all()


def test_przerwany_test_tez_jest_policzony(dane, tmp_path):
    l = Licznik(tmp_path)
    ile = iter([False, True])
    with pytest.raises(Przerwane):
        uruchom(
            strategia(), dane.__getitem__, Zakres(tuple(dane), 0, 1), Koszty(), l, przerwij=lambda: next(ile)
        )
    assert l.przebiegi() == 1 and "Przerwane" in l.wpisy()[-1]["wynik"]["blad"]


def test_definicja_przechodzi_przez_plik_bez_zmian():
    s = strategia()
    assert wczytaj(json.loads(json.dumps(s.slownik()))) == s
    assert {p.name for p in fields(s)} <= set(s.slownik())
