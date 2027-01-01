import pytest
from program import maly_wynik

from tester import ocena, raport_badania


def test_raport_mowi_o_kazdej_strategii_i_o_danych_syntetycznych():
    w = maly_wynik((20, 0.4), (40, 0.9))
    w["strategie"][1] |= {"werdykt": ocena.ZA_MALO, "nazwa": "Słaba <b>"}
    h = raport_badania.html(w)
    assert "Dane syntetyczne" in h and "Dane syntetyczne" not in raport_badania.html(w | {"dane": "EODHD M1"})
    assert h.count("<details>") == 2 and "Słaba &lt;b&gt;" in h and "Słaba <b>" not in h
    assert "Żadna z 2 strategii nie pokazała przewagi po kosztach. Dla 1 z nich danych jest za mało" in h


def test_runda_mowi_ze_wynik_to_dopiero_kandydat():
    w = maly_wynik((20, 0.4))
    x = {
        **w,
        "strategie": [{**w["strategie"][0], "szansa_w_sejfie": {"przewaga": 0.5, "bez_przewagi": 0.02}}],
    }
    zwykly, runda = raport_badania.html(x), raport_badania.html(x, 2)
    assert "docs/protokol.md" in zwykly and "kandydata" not in zwykly and "Sejf: jeśli przewaga" in zwykly
    assert "docs/runda-2.md" in runda and "kandydata" in runda and "Sejf: jeśli przewaga" not in runda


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


@pytest.mark.parametrize(
    ("holm", "holm_seriami", "dlugosc", "mowi", "serie"),
    [
        (0.02, 0.27, 6.0, True, True),
        (0.02, 0.27, 1.0, True, False),  # nothing shows that weeks remember each other
        (0.02, 0.03, 6.0, False, False),
        (0.30, 0.60, 6.0, False, False),  # there was nothing to weaken
    ],
)
def test_ostrzezenie_gdy_losowanie_seriami_zmienia_wniosek(holm, holm_seriami, dlugosc, mowi, serie):
    """The interval alone hid it: it stayed above zero while p no longer passed the correction."""
    w = maly_wynik((20, 0.001))
    w["strategie"][0] |= {
        "p_holm": holm, "przedzial": {"srednia": 0.1, "od": 0.04, "do": 0.16, "p": 0.001},
        "seriami": {"srednia": 0.1, "od": 0.01, "do": 0.19, "p": 0.01, "p_holm": holm_seriami, "dlugosc": dlugosc},
    }  # fmt: skip
    h = raport_badania.html(w)
    assert ("Traktuj go ostrożniej" in h, "chodzą tu seriami" in h) == (mowi, serie)


@pytest.mark.parametrize(
    ("zmiana", "zdanie"),
    [
        ({"prog_spreadu": {"razy": 1.37, "wiecej": False}}, "przestaje zarabiać przy spreadzie 1,37 raza większym od założonego"),
        ({"prog_spreadu": {"razy": 0.4, "wiecej": False}}, "przestaje zarabiać już przy 0,40 założonego spreadu"),
        ({"prog_spreadu": {"razy": 0.0, "wiecej": False}}, "traci nawet bez spreadu"),
        ({"prog_spreadu": {"razy": 3.0, "wiecej": True}}, "zarabia jeszcze przy spreadzie 3,0 razy większym"),
    ],
)  # fmt: skip
def test_raport_podaje_spread_przy_ktorym_strategia_przestaje_zarabiac(zmiana, zdanie):
    w = maly_wynik((20, 0.4))
    w["strategie"][0]["koszty"] |= zmiana
    assert zdanie in raport_badania.html(w)


def test_raport_podaje_dsr_i_mowi_z_czym_porownano_sygnal():
    w = maly_wynik((20, 0.4))
    w["strategie"][0]["dsr"] = 0.37
    wklad = {
        "rola": "sygnal", "klocek": "przeciecie", "interwal": "H1", "bez_srednia": 0.0, "bez_n": 90, "ocena": "za mało danych",
        "roznica": {"srednia": 0.1, "od": -0.1, "do": 0.3, "p": 0.2},
    }  # fmt: skip
    w["strategie"][0]["wklad"] = [wklad | {"losowo": True}]
    assert "Deflated Sharpe Ratio" in raport_badania.html(w) and "0,37" in raport_badania.html(w)
    assert "porównanie z losowymi chwilami wejścia" in raport_badania.html(w)
    w["strategie"][0]["wklad"] = [wklad | {"losowo": False}]
    assert "porównanie z losowymi chwilami wejścia" not in raport_badania.html(w)


def test_tabela_klockow_mowi_gdzie_pomogl_i_ile_wychodzi_z_przypadku():
    w = maly_wynik((20, 0.4), (30, 0.1))
    for s, nazwa, slowa in zip(
        w["strategie"],
        ("7.15 Przed Fed", "6.1 Wybicie"),
        ("poprawia wynik", "bez wyraźnego wpływu"),
        strict=True,
    ):
        s["nazwa"] = nazwa
        s["wklad"] = [{
            "rola": "kontekst", "klocek": "trend", "interwal": "D", "losowo": False, "bez_srednia": 0.0, "bez_n": 90,
            "roznica": {"srednia": 0.1, "od": -0.1, "do": 0.3, "p": 0.2}, "ocena": slowa,
        }]  # fmt: skip
    t = raport_badania.html(w)
    t = t[t.index("Co wnosi każdy klocek") : t.index("Każda strategia osobno")]
    assert "Ocen jest 2" in t and "ok. 0,1" in t
    assert "<td class=tekst>poprawia: 7.15</td>" in t and "6.1" not in t
    assert t.index("poprawia wynik</th>") < t.index("bez wyraźnego wpływu</th>")


def test_zero_nie_ma_znaku():
    assert [raport_badania.r(x) for x in (-0.004, 0.0, 0.006, -0.2, None)] == [
        "0,00R",
        "0,00R",
        "+0,01R",
        "−0,20R",
        "–",
    ]


def test_raport_mowi_ktora_wersja_grala_w_tescie():
    """The description shows the base version, while the test could have been played by another one."""
    w = maly_wynik((20, 0.4))
    okno = w["strategie"][0]["okna"][0]
    w["strategie"][0]["okna"] = [okno | {"wariant": 1, "opis": "wejście inaczej", "n": 70}] * 2 + [
        okno | {"wariant": 0, "opis": "bez zmian", "n": 9}
    ]
    h = raport_badania.html(w)
    assert "wersja ze zmianą: wejście inaczej (okna: 2 z 3, transakcje: 140)" in h
    assert "wersja z opisu (okna: 1 z 3, transakcje: 9)" in h
    w["strategie"][0]["okna"] = [okno | {"wariant": 0, "opis": "bez zmian"}]
    assert "W teście grała" not in raport_badania.html(w)


def test_szczyt_i_dolek_krzywej_licza_wszystkie_transakcje():
    w = maly_wynik((20, 0.4))
    t = w["strategie"][0]["transakcje"][0]
    r = [0.001] * 2000
    r[1001:1003] = [5.0, -5.0]  # one trade up and back, between the points of the chart
    w["strategie"][0]["transakcje"] = [t | {"r": x} for x in r]
    assert "najwyżej +6,0R" in raport_badania.html(w)


def test_kiedy_przestac_jest_tylko_przy_strategii_z_przewaga():
    w = maly_wynik((20, 0.4))
    w["strategie"][0] |= {"prog_przerwania": 12.0, "werdykt": ocena.BRAK}
    assert "Kiedy przestać" not in raport_badania.html(w)
    w["strategie"][0]["werdykt"] = ocena.OBIECUJACA
    assert "Kiedy przestać" in raport_badania.html(w)


def test_raport_mowi_co_znacza_polowy_i_swap():
    w = maly_wynik((20, 0.4))
    grupa = {"grupa": "2013", "srednia": 0.1}
    w["strategie"][0]["odpornosc"] = {
        "polowy": [grupa, grupa],
        "bez_roku": grupa,
        "bez_tygodnia": grupa,
        "bez_pieciu": 0.1,
    }
    h = raport_badania.html(w)
    assert "Połowy czasu od pierwszej do ostatniej transakcji:" in h
    assert "Swap jest tu zawsze kosztem, choć u brokera zależy od różnicy stóp i bywa dopłatą." in h


def test_raport_podaje_pozniejsze_wejscie_i_podzial_wedlug_zmiennosci():
    w = maly_wynik((20, 0.4))
    assert "nerwowe" not in raport_badania.html(w)  # a result from before
    w["strategie"][0] |= {
        "pozniej": [{"minuty": m, "n": 9, "srednia": 0.1} for m in (1, 5, 22)],
        "zmiennosc": [
            {"grupa": "spokojne", "n": 80, "srednia": 0.2, "od": -0.1, "do": 0.5},
            {"grupa": "zwykłe", "n": 1, "srednia": -1.0, "od": None, "do": None},
            {"grupa": "nerwowe", "n": 0, "srednia": None, "od": None, "do": None},
        ],
    }
    h = raport_badania.html(w)
    assert "o 1 minutę +0,10R, o 5 minut +0,10R, o 22 minuty +0,10R." in h
    assert (
        "spokojne +0,20R (80 transakcji, przedział −0,10R do +0,50R), zwykłe −1,00R (1 transakcja, za mało na przedział), nerwowe – (0 transakcji)."
        in h
    )
    assert "To tylko opis" in h


def test_raport_podaje_losowe_poziomy():
    w = maly_wynik((20, 0.4))
    assert "Losowe poziomy" not in raport_badania.html(w)
    p = {"klocki": ["poziom"], "ile": 100, "n": 118.4, "srednia": -0.05, "od": -0.2, "do": 0.1, "n_prawdziwych": 120, "srednia_prawdziwych": 0.02, "lepsza_od": 78}  # fmt: skip
    w["strategie"][0]["poziomy"] = p
    h = raport_badania.html(w)
    assert (
        "(„Cena na wsparciu lub oporze”), 100 wersji: średnio −0,05R, w 90 na 100 od −0,20R do +0,10R." in h
    )
    assert "Prawdziwe poziomy dały +0,02R. Gorzej, przy tej samej liczbie transakcji, wypadło 78% wersji losowych." in h  # fmt: skip
    assert "tylko te, przy których" not in h
    p |= {"n_prawdziwych": 90}
    assert (
        "Liczy się tu 90 z 120 transakcji strategii: tylko te, przy których dało się wylosować inny poziom."
        in raport_badania.html(w)
    )
    w["strategie"][0]["poziomy"] = p | {"srednia": 0.02, "od": 0.02, "do": 0.02, "lepsza_od": 50}
    h = raport_badania.html(w)
    assert "dały ten sam wynik co strategia, więc porównanie nic nie mówi" in h and "wypadło 50%" not in h
    w["strategie"][0]["poziomy"] = p
    p |= {"lepsza_od": None, "n": 0.4, "n_prawdziwych": 120}
    assert (
        "średnio 0, a strategia 120 transakcji. Z tylu transakcji nie da się ich porównać."
        in raport_badania.html(w)
    )


def test_strata_bez_spreadu_nie_przeczy_wynikowi_bez_kosztow():
    w = maly_wynik((20, 0.4))
    w["strategie"][0]["koszty"] |= {"prog_spreadu": {"razy": 0.0, "wiecej": False}, "bez": 0.02}
    assert "traci nawet bez spreadu, bo zostają poślizg i swap" in raport_badania.html(w)
    w["strategie"][0]["koszty"]["bez"] = -0.02
    assert "traci nawet bez spreadu." in raport_badania.html(w)


def test_kolumna_gdzie_znika_gdy_jest_pusta():
    w = maly_wynik((20, 0.4))
    wklad = {
        "rola": "sygnal", "klocek": "przeciecie", "interwal": "H1", "bez_srednia": 0.0, "bez_n": 90, "ocena": "bez wyraźnego wpływu",
        "roznica": {"srednia": 0.1, "od": -0.1, "do": 0.3, "p": 0.2}, "losowo": True,
    }  # fmt: skip
    w["strategie"][0]["wklad"] = [wklad]
    assert ">Gdzie<" not in raport_badania.html(w)
    w["strategie"][0]["wklad"] = [wklad | {"ocena": "poprawia wynik"}]
    assert ">Gdzie<" in raport_badania.html(w)


@pytest.mark.parametrize(
    "godziny,sesja,nazwa",
    [
        ([["02:15", "04:45"]], "Azja (17–3)", "Azja (02:15–03:00)"),
        ([["02:15", "04:45"]], "Londyn (3–8)", "Londyn (03:00–04:45)"),
        ([["09:30", "10:00"], ["11:00", "13:00"]], "Nowy Jork (8–12)", "Nowy Jork (09:30–10:00 i 11:00–12:00)"),
        ([["20:00", "02:00"]], "Azja (17–3)", "Azja (20:00–02:00)"),
        ([["16:00", "04:00"]], "Azja (17–3)", "Azja (17–3)"),
        ([], "Azja (17–3)", "Azja (17–3)"),
    ],
)  # fmt: skip
def test_sesja_ma_w_nazwie_tylko_godziny_strategii(godziny, sesja, nazwa):
    """Entries from 02:15 were called „Azja (17–3)”, as if the strategy had also entered before."""
    w = maly_wynik((20, 0.4))
    s = w["strategie"][0]
    s["podzial"] = {"sesja": [{"grupa": sesja, "n": 20, "srednia": 0.4, "suma": 8.0}]}
    for v in s["warianty"]:
        v["definicja"] = {**v["definicja"], "godziny": godziny}
    assert f"<td>{nazwa}</td>" in raport_badania.html(w)


def test_sesja_zna_godziny_wariantu_ktory_gral():
    """The version from the window counts, and one that was never chosen does not."""
    w = maly_wynik((20, 0.4))
    s = w["strategie"][0]
    s["podzial"] = {"sesja": [{"grupa": "Londyn (3–8)", "n": 20, "srednia": 0.4, "suma": 8.0}]}
    d = s["warianty"][0]["definicja"]
    s["warianty"] = [
        {**s["warianty"][0], "definicja": {**d, "godziny": g}} for g in ([["03:00", "04:00"]], [["06:00", "07:00"]], [])
    ]  # fmt: skip
    for okna, nazwa in (((0,), "03:00–04:00"), ((0, 1), "03:00–04:00 i 06:00–07:00"), ((0, 2), "3–8")):
        s["okna"] = [{**s["okna"][0], "wariant": v} for v in okna]
        assert f"<td>Londyn ({nazwa})</td>" in raport_badania.html(w)
    s["okna"][1]["n"] = 0
    assert "<td>Londyn (03:00–04:00)</td>" in raport_badania.html(w), "okno bez transakcji nie dodaje godzin"


def test_raport_odmienia_jedna_transakcje():
    w = maly_wynik((20, 0.4))
    s = w["strategie"][0]
    s |= {
        "n": 1,
        "sejf": {"n": 1, "srednia": 0.1, "obsuniecie": 0.0, "od": None, "do": None, "p": 1.0, "suma": 0.1},
    }
    s["poziomy"] = {"klocki": ["poziom"], "ile": 100, "n": 0.4, "srednia": None, "od": None, "do": None, "n_prawdziwych": 1, "srednia_prawdziwych": 0.02, "lepsza_od": None}  # fmt: skip
    h = raport_badania.html(w)
    assert "1 transakcji" not in h and h.count("1 transakcja") >= 3
