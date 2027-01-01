"""One simple strategy all the way from synthetic candles to the report."""

import json
import re
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest
from pomoc import bladzenie

from tester.czas import dzien_tygodnia, z_ny
from tester.licznik import Licznik
from tester.przebieg import Przerwane, Zakres, policz_pare, uruchom
from tester.raport import raport
from tester.sejf import skrot_definicji
from tester.silnik import Koszty
from tester.strategia import ZlaStrategia, bez_klocka, opisz, wczytaj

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
        "1 przebieg, 1 różna próba",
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
    # Written only when they are not the usual ones, so older strategies keep their fingerprints.
    assert {p.name for p in fields(s)} - set(s.slownik()) == {"trzymanie", "dni", "zarzadzanie"}
    d = strategia("9.5-ict-na-kilka-dni")
    assert d.slownik()["trzymanie"] == {"dni": 20, "weekend": True}
    assert wczytaj(json.loads(json.dumps(d.slownik()))) == d


def test_transakcje_tylko_z_podanego_zakresu(dane, tmp_path):
    l = Licznik(tmp_path)
    od, do = OD + 400 * 86400, OD + 700 * 86400
    w = uruchom(strategia(), dane.__getitem__, Zakres(tuple(dane), od, do), Koszty(), l)
    t = w.tabela()
    assert len(t["r"]) > 5 and (t["wejscie_t"] >= od).all() and (t["wyjscie_t"] < do).all()
    # The warm-up is used: the first trade comes before SMA 200 on D could be ready from `od` alone.
    assert t["wejscie_t"].min() < od + 200 * 86400
    with pytest.raises(ValueError, match="kończą się przed końcem"):
        uruchom(strategia(), dane.__getitem__, Zakres(tuple(dane), od, OD + 2000 * 86400), Koszty(), l)


def test_sprzeczne_ustawienia_nie_staja_sie_proba():
    d = strategia().slownik()
    d["sygnal"]["ustawienia"] = {"szybka": 200, "wolna": 50}
    with pytest.raises(ZlaStrategia, match="Szybka średnia"):
        wczytaj(d)


def test_zmiana_stalej_uniewaznia_skompilowany_kod(tmp_path, monkeypatch):
    import shutil

    from tester import wersja

    kopia = tmp_path / "tester"
    shutil.copytree(wersja.FOLDER, kopia, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(wersja, "FOLDER", kopia)
    przed = wersja.skrot_kompilacji()
    p = kopia / "silnik" / "stale.py"
    p.write_text(p.read_text().replace("CENA, DYSTANS, R = 0, 1, 2", "CENA, DYSTANS, R = 0, 2, 1"))
    assert wersja.skrot_kompilacji() != przed


def test_skompilowany_kod_bierze_stale_tylko_ze_sledzonych_plikow():
    import ast

    from tester import wersja

    for p in wersja.FOLDER.rglob("*.py"):
        if "@njit" not in p.read_text(encoding="utf-8"):
            continue
        for w in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(w, ast.ImportFrom) and any(n.name.isupper() for n in w.names):
                zrodlo = (w.module or "").split(".")[-1]
                plik = next((q for q in wersja.FOLDER.rglob(f"{zrodlo}.py")), None) if zrodlo else None
                ok = plik and (plik.name == "stale.py" or "njit" in plik.read_text(encoding="utf-8"))
                # Names of settings and lists that no compiled function reads.
                inne = {
                    "INTERWALY",
                    "REJESTR",
                    "DO_PIATKU",
                    "BEZ_ZARZADZANIA",
                    "OKNA_ZMIAN",
                    "DNI_COT",
                    "DNI_STOPY",
                    "DOLAR",
                }
                uzyte = {n.name for n in w.names if n.name.isupper()} - inne
                assert ok or not uzyte, (p.name, uzyte)


def test_zakres_bez_powtorzonych_par():
    for pary, od, do in ((("EURUSD", "EURUSD"), 0, 1), ((), 0, 1), (("EURUSD",), 1, 1)):
        with pytest.raises(ValueError):
            Zakres(pary, od, do)


def test_te_same_godziny_zapisane_inaczej_to_ta_sama_strategia():
    d = strategia().slownik()

    def okna(*g):
        return wczytaj({**d, "godziny": [list(x) for x in g]}).godziny

    assert okna(("00:00", "12:00"), ("12:00", "00:00")) == () == okna()
    assert okna(("07:00", "10:00"), ("02:00", "04:40")) == okna(
        ("02:00", "03:00"), ("03:00", "04:40"), ("07:00", "10:00")
    )
    assert okna(("22:00", "02:00")) == (("22:00", "02:00"),) == okna(("00:00", "02:00"), ("22:00", "00:00"))
    with pytest.raises(ZlaStrategia, match="Godziny wejścia: początek i koniec to 03:00"):
        okna(("02:00", "04:40"), ("03:00", "03:00"))


def test_dni_wejscia_w_definicji():
    d = strategia().slownik()

    def z(dni):
        return wczytaj({**d, "dni": dni})

    # All days are the usual case and leave no trace, so older strategies keep their fingerprints.
    assert "dni" not in d
    for wszystkie in ([], None, ["pt", "cz", "sr", "wt", "pn", "nd"]):
        assert z(wszystkie).slownik() == d
    s = z(["sr", "nd", "pn", "sr"])
    assert s.slownik()["dni"] == ["nd", "pn", "sr"] and s.numery_dni == (6, 0, 2)
    assert wczytaj(s.slownik()) == s and skrot_definicji(s.slownik()) != skrot_definicji(d)
    assert "tylko w niedziele (od 17:00), poniedziałki i środy" in opisz(s)
    assert "tylko w piątki." in opisz(z(["pt"])) and "tylko we wtorki." in opisz(z(["wt"]))
    assert "tylko w" not in opisz(z([])).replace("tylko wtedy", "")
    for zle in (["so"], "pn", [1], [["pn"]], {"pn": True}, 3):
        with pytest.raises(ZlaStrategia, match="Dni wejścia"):
            z(zle)


def test_dni_wejscia_ograniczaja_transakcje():
    s = strategia("5.3-rsi-na-wsparciu")
    d = bladzenie(OD, 400, 3, krok=0.0002)
    wszystkie = policz_pare(s, d, Koszty()).transakcje
    czesc = policz_pare(wczytaj({**s.slownik(), "dni": ["wt", "cz"]}), d, Koszty()).transakcje
    assert set(dzien_tygodnia(wszystkie.wejscie_t)) > {1, 3} == set(dzien_tygodnia(czesc.wejscie_t))


def test_granice_sl_i_tp_w_definicji():
    d = strategia("5.3-rsi-na-wsparciu").slownik()

    def z(**x):
        return wczytaj({**d, **x})

    # Without bounds nothing is added, so older strategies keep their fingerprints.
    assert z(sl={"typ": "sygnal", "min": None, "max": None, "poza": "pomin"}).slownik() == d
    sl, tp = {"typ": "sygnal", "min": 10, "max": 30}, {"typ": "r", "razy": 2, "max": 62.5, "poza": "pomin"}
    s = z(sl={**sl, "poza": "przesun"}, tp=tp)
    assert (s.slownik()["sl"], s.slownik()["tp"]) == (sl, tp) and wczytaj(s.slownik()) == s
    assert skrot_definicji(s.slownik()) != skrot_definicji(d)
    opis = opisz(s)
    assert (
        "Gdy SL wypada bliżej niż 10 albo dalej niż 30 pipsów od wejścia, przesuwam go do tej granicy."
        in opis
    )
    assert "Gdy TP wypada dalej niż 62,5 pipsów od wejścia, nie ma transakcji." in opis
    assert "Gdy SL wypada bliżej niż 5 albo dalej niż 9 pipsów od wejścia, nie ma transakcji." in opisz(
        z(sl={"typ": "atr", "razy": 1, "min": 5, "max": 9, "poza": "pomin"})
    )
    for zle in (
        {"min": 0.5},
        {"max": 5001},
        {"min": 20, "max": 10},
        {"min": True},
        {"min": "5"},
        {"min": 5, "poza": "x"},
    ):
        for nazwa in ("sl", "tp"):
            with pytest.raises(ZlaStrategia, match=f"^{nazwa.upper()}: "):
                z(
                    **{
                        nazwa: {"typ": "sygnal", **zle},
                        **({"tp": {"typ": "r", "razy": 2, **zle}} if nazwa == "tp" else {}),
                    }
                )


def test_granic_tp_nie_mozna_podac_bez_tp():
    d = strategia("5.3-rsi-na-wsparciu").slownik()  # leaves when RSI is back at 50
    for typ in ("sygnal", "kontekst"):
        with pytest.raises(ZlaStrategia, match="nie ma czego ograniczać"):
            wczytaj({**d, "tp": {"typ": typ, "min": 10}})
    # The version without its signal is made by the program, so it has to be accepted.
    assert wczytaj({**d, "tp": {"typ": "sygnal", "min": 10}}, ablacja=True).tp["min"] == 10


def test_opis_granic_nie_obiecuje_za_duzo():
    """A bound stands in a sentence of its own, and a target from the chart does not follow a moved stop."""

    def opis(nazwa, **x):
        return opisz(wczytaj({**strategia(nazwa).slownik(), **x}))

    sl = {"sl": {"typ": "sygnal", "min": 40}}
    zostaje = "TP z wykresu zostaje wtedy na swoim miejscu, więc stosunek zysku do ryzyka może być inny niż w opisie."
    ile = 0
    for p in STRATEGIE.glob("*.*-*.json"):
        s = strategia(p.stem)
        tp = s.sygnal.klocek.opis_poziomu("tp", s.sygnal.ustawienia)
        if s.tp["typ"] != "sygnal" or tp.startswith("brak"):
            continue
        z_wykresu = not re.match(r"[\d.]+ ?(× ryzyko|R)", tp)
        assert (zostaje in opis(p.stem, **sl)) == z_wykresu, p.stem
        ile += z_wykresu
    assert ile > 3
    assert zostaje not in opis(
        "9.4-ict-kierunek-dnia-i-cel", sl={"typ": "sygnal", "max": 40, "poza": "pomin"}
    )
    assert zostaje not in opis("9.4-ict-kierunek-dnia-i-cel", **sl, tp={"typ": "r", "razy": 2})
    okragle = opis("7.11-okragle-poziomy", tp={"typ": "sygnal", "max": 40})
    assert (
        "zamykam pozycję." in okragle
        and "Gdy TP wypada dalej niż 40 pipsów od wejścia, przesuwam go do tej granicy." in okragle
    )


def test_najmniejszy_sl_nie_udaje_zmiany_przy_kroczacym_sl():
    """The trailing stop starts where the signal put it, so a wider one would change nothing but the R."""
    sl = {"typ": "sygnal", "min": 100}
    d = strategia("8.2-supertrend").slownik()
    for typ in (sl, {"typ": "atr", "razy": 2, "min": 100}):
        with pytest.raises(ZlaStrategia, match=r"^SL: .*kroczący SL"):
            wczytaj({**d, "sl": typ})
    for dobre in (
        {"sl": {**sl, "poza": "pomin"}}, {"sl": {"typ": "sygnal", "max": 100}},
        {"sl": sl, "tp": {"typ": "r", "razy": 2}},
    ):  # fmt: skip
        wczytaj({**d, **dobre})
    assert wczytaj({**d, "sl": sl}, ablacja=True).sl == sl
    c = strategia("7.12-pierwsze-cofniecie").slownik()
    wczytaj({**c, "sl": sl})
    with pytest.raises(ZlaStrategia, match="kroczący SL"):
        wczytaj(
            {
                **c,
                "sl": sl,
                "sygnal": {**c["sygnal"], "ustawienia": {**c["sygnal"]["ustawienia"], "kroczacy": 5}},
            }
        )


def test_granice_dzialaja_w_calej_drodze():
    s, d = strategia("5.3-rsi-na-wsparciu"), bladzenie(OD, 400, 3, krok=0.0002)

    def odleglosci(**x):
        w = policz_pare(wczytaj({**s.slownik(), **x}), d, Koszty()).transakcje
        return w, w.kier * (w.wejscie - w.sl) / d.pip, w.kier * (w.tp1 - w.wejscie) / d.pip

    bez, sl, _ = odleglosci()
    dol, gora = np.percentile(sl, [30, 70]).round(1).tolist()
    granice = {"min": dol, "max": gora}
    r2 = {"typ": "r", "razy": 2}
    w, sl, tp = odleglosci(sl={"typ": "sygnal", **granice}, tp={**r2, "max": 2 * gora - 5})
    assert len(w) > 0.7 * len(bez) and sl.min() == pytest.approx(dol) and sl.max() == pytest.approx(gora)
    assert tp.max() == pytest.approx(2 * gora - 5) and tp.min() == pytest.approx(2 * dol)
    w, sl, _ = odleglosci(sl={"typ": "sygnal", **granice, "poza": "pomin"})
    assert 0 < len(w) < len(bez) and dol - 1e-6 <= sl.min() and sl.max() <= gora + 1e-6
    assert w.odrzucone["SL lub TP poza granicami"] > 0
    assert not np.isin(sl.round(6), [dol, gora]).any()


def test_klocki_nie_maja_pamieci_miedzy_wywolaniami():
    """A cache inside a block could hold later candles, and the future guard would never see it."""
    import ast

    from tester import wersja

    for p in wersja.FOLDER.glob("klocki/*.py"):
        drzewo = ast.parse(p.read_text(encoding="utf-8"))
        nazwy = {n.id for n in ast.walk(drzewo) if isinstance(n, ast.Name)} | {
            n.attr for n in ast.walk(drzewo) if isinstance(n, ast.Attribute)
        }
        assert not nazwy & {"lru_cache", "cache", "cached_property"}, p.name
        for f in ast.walk(drzewo):
            assert not isinstance(f, ast.Global | ast.Nonlocal), p.name
        # Module-level containers may not be changed from inside functions.
        pojemniki = {
            c.id
            for w in drzewo.body
            if isinstance(w, ast.Assign | ast.AnnAssign)
            and isinstance(w.value, ast.Dict | ast.List | ast.Set | ast.Call)
            for c in (w.targets if isinstance(w, ast.Assign) else [w.target])
            if isinstance(c, ast.Name)
        } - {"REJESTR"}
        for f in (x for x in ast.walk(drzewo) if isinstance(x, ast.FunctionDef)):
            for n in ast.walk(f):
                if (
                    isinstance(n, ast.Subscript)
                    and isinstance(n.ctx, ast.Store)
                    and isinstance(n.value, ast.Name)
                ):
                    assert n.value.id not in pojemniki, (p.name, n.value.id)


def test_raport_mowi_o_transakcji_otwartej_na_koncu(dane, tmp_path):
    m1 = dane["EURUSD"]
    s, licznik = strategia(), Licznik(tmp_path)
    pelny = policz_pare(s, m1, Koszty()).transakcje
    srodek = int((pelny.wejscie_t[5] + pelny.wyjscie_t[5]) // 2)
    w = uruchom(s, lambda p: m1, Zakres(("EURUSD",), int(m1.t[0]), srodek), Koszty(), licznik)
    assert len(w.tabela()["r"]) == 5
    assert "otwarta transakcja: EURUSD" in raport(w, licznik)


def test_wlasny_kod_nie_dziala_na_prawdziwych_cenach(dane):
    from dataclasses import replace

    with pytest.raises(ValueError, match="syntetycznych"):
        policz_pare(strategia(), replace(dane["EURUSD"], prawdziwe=True), Koszty(), buduj=lambda m1: None)


def test_opis_jest_poprawna_polszczyzna():
    s = wczytaj({**json.loads((STRATEGIE / "5.2-fibo-w-trendzie.json").read_text(encoding="utf-8"))})
    assert "61,8–78,6%" in opisz(s) and "w ciągu 12 świec H1" in opisz(s)
    d = json.loads((STRATEGIE / "5.3-rsi-na-wsparciu.json").read_text(encoding="utf-8"))
    for n, tekst in ((1, "przez 1 świecę H1"), (4, "przez 4 świece H1"), (12, "przez 12 świec H1")):
        assert tekst in opisz(wczytaj({**d, "waznosc": {"swiece": n, "interwal": "H1"}}))
    d["kontekst"][0]["ustawienia"]["odbicia"] = 5
    assert "co najmniej 5 odbić" in opisz(wczytaj(d)) and "0,25 × ATR(14)" in opisz(wczytaj(d))


def _z_potwierdzeniami(*potwierdzenia):
    return {
        **json.loads((STRATEGIE / "5.1-harmoniczna-fibo.json").read_text(encoding="utf-8")),
        "potwierdzenie": list(potwierdzenia), "warianty": [],
    }  # fmt: skip


def test_bez_sygnalu_zaczyna_od_potwierdzenia_z_najwyzszego_interwalu():
    h1 = {"klocek": "pin_bar", "interwal": "H1", "ustawienia": {}}
    h4 = {"klocek": "objecie", "interwal": "H4", "ustawienia": {}}
    inne_h4 = {"klocek": "pin_bar", "interwal": "H4", "ustawienia": {}}
    a = bez_klocka(wczytaj(_z_potwierdzeniami(h1, h4)).slownik(), "sygnal", 0)
    assert a["sygnal"]["klocek"] == "objecie" and [x["interwal"] for x in a["potwierdzenie"]] == ["H1"]
    wczytaj(a, ablacja=True)
    # The order of confirmations means nothing, so it cannot change what is left.
    b, c = (
        skrot_definicji(bez_klocka(wczytaj(_z_potwierdzeniami(*x)).slownik(), "sygnal", 0))
        for x in ((h4, inne_h4, h1), (h1, inne_h4, h4))
    )
    assert b == c


def test_bez_harmonicznej_fibo_mierzy_zwykle_odbicie():
    """Measured against zone D it means nothing once the pattern is gone."""
    fibo = [{"klocek": "fibo", "interwal": "H1", "ustawienia": {"pomiar": x}} for x in ("xa", "rozszerzenie")]
    d = bez_klocka(wczytaj(_z_potwierdzeniami(*fibo)).slownik(), "sygnal", 0)
    assert [x["ustawienia"]["pomiar"] for x in (d["sygnal"], *d["potwierdzenie"])] == ["odbicie", "odbicie"]
    wczytaj(d, ablacja=True)


def test_kontekst_bez_strefy_pasuje_do_sygnalu_przy_kazdej_cenie(dane, monkeypatch):
    """A swept low is over once price has come back, so as a context it must not ask where price is now."""
    from dataclasses import replace

    from tester.klocki import REJESTR
    from tester.strategia import Rynek, zbuduj

    d = json.loads((STRATEGIE / "6.4-pin-bar-na-poziomie-d.json").read_text(encoding="utf-8"))
    rynek = Rynek(dane["EURUSD"])
    zwykle = zbuduj(wczytaj(d), rynek)
    monkeypatch.setitem(REJESTR, "poziom", replace(REJESTR["poziom"], kontekst_bez_strefy=True))
    wszedzie = zbuduj(wczytaj(d), rynek)
    assert wszedzie.lejek["bez kontekstu"] < zwykle.lejek["bez kontekstu"]
    assert np.isinf(wszedzie.konteksty[0].strefa_do).all()


def test_strategia_z_godziny_nie_obiecuje_odwrotnego_kierunku():
    d = json.loads((STRATEGIE / "7.13-euro-przed-fixingiem-ebc.json").read_text(encoding="utf-8"))
    assert "odwrotnie" not in opisz(wczytaj(d))
    d = json.loads((STRATEGIE / "7.14-koniec-miesiaca-po-fixingu.json").read_text(encoding="utf-8"))
    assert "Dla short wszystko działa odwrotnie." in opisz(wczytaj(d))


def test_moneta_nie_zna_przyszlego_potwierdzenia():
    """With one side confirmed and the other not, the winner of the coin changed after the fact."""
    d = json.loads((STRATEGIE / "7.17-momentum-tygodniowe.json").read_text(encoding="utf-8"))
    d |= {
        "potwierdzenie": [{"klocek": "pin_bar", "interwal": "H1", "ustawienia": {}}],
        "waznosc": {"swiece": 48, "interwal": "H1"},
    }
    m1 = bladzenie(z_ny("2015-01-04 17:00"), 900, 5, krok=0.0002, w_minucie=4)
    x = policz_pare(
        wczytaj(bez_klocka(d, "kontekst", 0), ablacja=True), m1, Koszty(), straznik=True
    ).transakcje
    assert len(x) > 20


def test_moneta_zastepuje_kontekst_ktory_wybieral_kierunek():
    """Without the context both directions are left at the same moment and the engine always took the long one."""
    d = json.loads((STRATEGIE / "7.17-momentum-tygodniowe.json").read_text(encoding="utf-8"))
    m1 = bladzenie(z_ny("2015-01-04 17:00"), 900, 5, krok=0.0002, w_minucie=4)
    x = policz_pare(wczytaj(bez_klocka(d, "kontekst", 0), ablacja=True), m1, Koszty()).transakcje
    assert len(x) > 80 and 0.35 < (x.kier > 0).mean() < 0.65
