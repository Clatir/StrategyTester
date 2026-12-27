from program import maly_wynik

from tester import ocena, raport_badania


def test_raport_mowi_o_kazdej_strategii_i_o_danych_syntetycznych():
    w = maly_wynik((20, 0.4), (40, 0.9))
    w["strategie"][1] |= {"werdykt": ocena.ZA_MALO, "nazwa": "Słaba <b>"}
    h = raport_badania.html(w)
    assert "Dane syntetyczne" in h and "Dane syntetyczne" not in raport_badania.html(w | {"dane": "EODHD M1"})
    assert h.count("<details>") == 2 and "Słaba &lt;b&gt;" in h and "Słaba <b>" not in h
    assert "Żadna z 2 strategii nie pokazała przewagi po kosztach. Dla 1 z nich danych jest za mało" in h


def test_odpowiedz_po_otwarciu_sejfu():
    w = maly_wynik((20, 0.01), (40, 0.9))
    w["strategie"][0]["werdykt"] = ocena.OBIECUJACA
    assert "spełniło w teście 1 z 2" in raport_badania.odpowiedz(w)
    assert "Sejf nie był jeszcze otwarty" in raport_badania.odpowiedz(w)
    assert "nie potwierdziła się żadna" in raport_badania.odpowiedz(w | {"sejf": {"od": 0}})
    w["strategie"][0]["werdykt"] = ocena.POTWIERDZONA
    assert "potwierdziły się: Strategia 20" in raport_badania.odpowiedz(w | {"sejf": {"od": 0}})


def test_brak_transakcji_nie_psuje_raportu():
    w = maly_wynik((20, 1.0))
    w["strategie"][0] |= {
        "n": 0, "srednia": None, "suma": 0.0, "trafne": None, "obsuniecie": 0.0, "transakcje": [],
        "przedzial": {"srednia": None, "od": None, "do": None, "p": 1.0}, "losowe": {"lepsza_od": None, "srednia": None},
        "werdykt": ocena.ZA_MALO,
    }  # fmt: skip
    assert "–" in raport_badania.html(w)


def test_zero_nie_ma_znaku():
    assert [raport_badania.r(x) for x in (-0.004, 0.0, 0.006, -0.2, None)] == [
        "0,00R",
        "0,00R",
        "+0,01R",
        "−0,20R",
        "–",
    ]
