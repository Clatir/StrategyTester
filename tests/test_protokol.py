"""The frozen study on made-up prices marked as real, so every gate is checked on the way."""

import json
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path

import pytest
from pomoc import bladzenie

from tester import cli, ocena, protokol
from tester.czas import z_ny, z_utc
from tester.dane.magazyn import BrakDanych
from tester.klocki import REJESTR
from tester.licznik import BezLicznika, licznik_programu
from tester.przyszlosc import CzytaPrzyszlosc
from tester.sejf import SEJF_OD, SejfZamkniety, sejf_programu
from tester.strategia import bez_klocka, klocki, wczytaj
from tester.wersja import wersja_metody

STRATEGIE = Path(__file__).parent.parent / "strategie"
OD = z_ny("2022-10-02 17:00")
SEJF_DO = z_utc("2024-04-06")


def zrodlo(*_, **__):
    return _udawane


def _udawane(para):
    m1 = bladzenie(OD, (SEJF_DO - OD) / 86400, len(para) + ord(para[0]), para, krok=0.0002, w_minucie=2)
    return replace(m1, prawdziwe=True)


_udawane.odcisk = lambda para: f"świece {para}"


@pytest.fixture
def plan(tmp_path, monkeypatch):
    monkeypatch.setenv("TESTER_WYNIKI", str(tmp_path / "wyniki"))
    monkeypatch.setenv("TESTER_DANE", str(tmp_path / "dane"))
    f = tmp_path / "strategie"
    f.mkdir()
    d = json.loads((STRATEGIE / "6.1-donchian-w-trendzie.json").read_text(encoding="utf-8"))
    d["kontekst"] = [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 5, "wolna": 20}}]
    d["warianty"] = [{"sygnal.ustawienia.kanal": 40}]
    (f / "a.json").write_text(json.dumps(d), encoding="utf-8")
    b = {
        "od": "2022-10-03", "do": "2023-12-23", "pierwszy_rok_testu": 2023, "pary": ["EURUSD", "USDCHF"], "losowe": 50,
        "ziarno": 1, "strategie": ["a.json"],
    }  # fmt: skip
    (f / "badanie.json").write_text(json.dumps(b), encoding="utf-8")
    monkeypatch.setattr(protokol, "Prawdziwe", zrodlo)
    monkeypatch.setattr(protokol, "SEJF_DO", SEJF_DO)
    monkeypatch.setattr(protokol, "sprawdz_dane_sejfu", lambda p: None)
    return protokol.wczytaj(f), f


def test_bez_zapisanego_protokolu_nie_ma_wyniku(plan, tmp_path):
    p, _ = plan
    dokument = tmp_path / "protokol.md"
    with pytest.raises(protokol.NieZamrozone):
        p.pilnuj(dokument)
    dokument.write_text("Skrót zasad: `0000000000000000`", encoding="utf-8")
    with pytest.raises(protokol.NieZamrozone):
        p.pilnuj(dokument)
    dokument.write_text(f"Skrót zasad: `{p.skrot}`", encoding="utf-8")
    p.pilnuj(dokument)


def test_skrot_zmienia_sie_z_kazda_zasada(plan):
    p, f = plan
    b = json.loads((f / "badanie.json").read_text(encoding="utf-8"))
    d = json.loads((f / "a.json").read_text(encoding="utf-8"))
    (f / "b.json").write_text(
        json.dumps({**d, "warianty": [{"sygnal.ustawienia.kanal": 41}]}), encoding="utf-8"
    )
    skroty = {p.skrot}
    for zmiana in ({"losowe": 60}, {"do": "2023-12-22"}, {"pary": ["EURUSD"]}, {"od": "2022-10-04"},
                   {"strategie": ["b.json"]}):  # fmt: skip
        (f / "badanie.json").write_text(json.dumps({**b, **zmiana}), encoding="utf-8")
        skroty.add(protokol.wczytaj(f).skrot)
    assert len(skroty) == 6


def test_od_badania_do_sejfu(plan, tmp_path, monkeypatch):
    p, _ = plan
    f = tmp_path / "czesciowe"
    w = protokol.wykonaj(p, f, None, None)
    x = w["strategie"][0]
    assert x["n"] > 100 and x["werdykt"] == ocena.BRAK and w["protokol"] == p.skrot
    # Nothing promising: the vault stays closed.
    assert (
        protokol.zamroz(p, w) == {} and protokol.otworz_sejf(p, w, f) == w and not sejf_programu().otwarcia()
    )

    x.update(werdykt=ocena.OBIECUJACA, powody=[])
    with pytest.raises(SejfZamkniety):  # not frozen yet
        protokol.otworz_sejf(p, w, f)
    d = protokol.zamroz(p, w)
    assert list(d) == [x["nazwa"]] and d[x["nazwa"]] == p.badane[0].warianty[x["koncowy"]]
    y = protokol.otworz_sejf(p, w, f)
    s = y["strategie"][0]["sejf"]
    assert s["n"] > 10 and y["strategie"][0]["werdykt"] in (ocena.OBIECUJACA, ocena.POTWIERDZONA)
    assert licznik_programu().wpisy()[-2]["zakres"]["od"] == SEJF_OD
    with pytest.raises(SejfZamkniety):
        protokol.otworz_sejf(p, w, f)
    # A repeat is allowed, recorded and gives the same numbers.
    assert protokol.te_same(protokol.otworz_sejf(p, w, f, powtorka=True), y) == []
    assert [z["typ"] for z in sejf_programu().historia.wpisy()] == ["zamrozenie", "otwarcie", "powtorka"]


@pytest.fixture
def obiecujaca(plan, tmp_path):
    """A study whose strategy passed as promising and was frozen."""
    p, _ = plan
    f = tmp_path / "czesciowe"
    w = protokol.wykonaj(p, f, None, None)
    w["strategie"][0].update(werdykt=ocena.OBIECUJACA, powody=[])
    protokol.zamroz(p, w)
    return p, w, f


def test_sejf_nie_otwiera_sie_gdy_nie_da_sie_go_policzyc(obiecujaca, monkeypatch):
    p, w, f = obiecujaca

    def brakuje(_):
        raise BrakDanych("Brakuje świec M1")

    monkeypatch.setattr(protokol, "sprawdz_dane_sejfu", brakuje)
    with pytest.raises(BrakDanych):
        protokol.sejf_raz(p, w, f)
    monkeypatch.setattr(protokol, "sprawdz_dane_sejfu", lambda p: None)
    monkeypatch.setattr("tester.licznik.skrot_zasad", lambda *_: "inny kod")
    with pytest.raises(BezLicznika):
        protokol.sejf_raz(p, w, f)
    assert sejf_programu().otwarcia() == []


def test_wynik_sejfu_nie_ginie_po_awarii(obiecujaca, monkeypatch):
    p, w, f = obiecujaca
    with monkeypatch.context() as m:
        m.setattr(protokol, "_z_sejfu", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            protokol.sejf_raz(p, w, f)
    assert len(sejf_programu().otwarcia()) == 1
    y = protokol.sejf_raz(p, w, f)
    assert y["strategie"][0]["sejf"]["n"] > 10
    assert [z["typ"] for z in sejf_programu().historia.wpisy()] == ["zamrozenie", "otwarcie", "powtorka"]


def test_do_sejfu_tylko_wynik_tych_zasad_i_tego_kodu(obiecujaca):
    p, w, _ = obiecujaca
    protokol.pilnuj_wyniku(p, w)
    ceny = {**w["skroty_danych"], "EURUSD": "inne świece"}
    for zmiana in ({"protokol": "inny"}, {"metoda": "inna"}, {"skroty_danych": ceny}):
        with pytest.raises(SejfZamkniety):
            protokol.pilnuj_wyniku(p, {**w, **zmiana})


def test_polecenie_badanie(plan, tmp_path, monkeypatch, capsys):
    p, _ = plan
    monkeypatch.setattr(cli, "pula", lambda _: nullcontext())
    (tmp_path / "docs").mkdir()
    polecenie = ["badanie", "--repo", str(tmp_path)]
    # The rules alone are not enough: a block or the engine corrected after the results is a new method.
    (tmp_path / "docs/protokol.md").write_text(p.skrot, encoding="utf-8")
    assert cli.main(polecenie) == 2 and not licznik_programu().proby()
    (tmp_path / "docs/protokol.md").write_text(f"{p.skrot} {wersja_metody()}", encoding="utf-8")
    assert cli.main(polecenie) == 0
    plik = tmp_path / "wyniki/badanie/wynik.json"
    w = json.loads(plik.read_text(encoding="utf-8"))
    # More trials since then: the old result is still computed the way it was.
    d = p.badane[0].warianty[0]
    licznik_programu().rozpocznij("wariant", "inna", {**d, "waznosc": {"swiece": 7, "interwal": "H1"}},
                                  zakres=p.ustawienia.zakres.slownik(), koszty={}, dane="x")  # fmt: skip
    assert licznik_programu().proby() == w["proby"] + 1
    assert cli.main([*polecenie, "--odtworz"]) == 0 and "co do bitu" in capsys.readouterr().out
    # A result of an earlier method stays next to the new one.
    plik.write_text(json.dumps({**w, "metoda": "dawna"}), encoding="utf-8")
    assert cli.main(polecenie) == 0
    dawne = list((tmp_path / "wyniki/badanie/dawne").glob("*/wynik.json"))
    assert [json.loads(x.read_text(encoding="utf-8"))["metoda"] for x in dawne] == ["dawna"]
    assert json.loads(plik.read_text(encoding="utf-8"))["metoda"] == wersja_metody()
    # After the opening the result is final: a plain run must not wipe it out.
    plik.write_text(json.dumps({**w, "sejf": {}}), encoding="utf-8")
    assert cli.main(polecenie) == 2
    assert json.loads(plik.read_text(encoding="utf-8"))["sejf"] == {}


def test_straznik_osobno_przed_badaniem(plan, tmp_path, monkeypatch, capsys):
    """The guard gives no result, so it can run before the rules are frozen and only once for them."""
    p, _ = plan
    monkeypatch.setattr(cli, "pula", lambda _: nullcontext())
    polecenie = ["badanie", "--repo", str(tmp_path)]
    assert cli.main([*polecenie, "--straznik"]) == 0
    assert licznik_programu().proby() == 0 and not (tmp_path / "wyniki/badanie/wynik.json").exists()
    zapis = tmp_path / "wyniki/badanie/straznik.json"
    pelny = json.loads(zapis.read_text(encoding="utf-8"))
    # Both variants and the version without the context, on both pairs.
    assert {k: len(v["sprawdzone"]) for k, v in pelny["pary"].items()} == {"EURUSD": 4, "USDCHF": 4}

    uzyty = []
    monkeypatch.setattr(protokol, "wykonaj", lambda p, *_: uzyty.append(p.ustawienia.straznik) or 1 / 0)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/protokol.md").write_text(f"{p.skrot} {wersja_metody()}", encoding="utf-8")
    para = pelny["pary"]["EURUSD"]
    for zmiana, ma_sprawdzac in (
        ({}, False),
        ({"metoda": "inna"}, True),
        ({"pary": {"USDCHF": pelny["pary"]["USDCHF"]}}, True),
        ({"pary": {**pelny["pary"], "EURUSD": {**para, "odcisk": "inne świece"}}}, True),
        ({"pary": {**pelny["pary"], "EURUSD": {**para, "sprawdzone": para["sprawdzone"][1:]}}}, True),
    ):
        zapis.write_text(json.dumps({**pelny, **zmiana}), encoding="utf-8")
        with pytest.raises(ZeroDivisionError):
            cli.main(polecenie)
        assert uzyty.pop() == ma_sprawdzac


def test_wersja_z_samych_sprawdzonych_klockow_ma_krotsza_kontrole():
    p = protokol.wczytaj(STRATEGIE)
    pelne, krotkie = cli._do_sprawdzenia(p)
    assert len(pelne) >= sum(len(b.warianty) for b in p.badane) and not set(pelne) & set(krotkie)
    znane = {json.dumps(x, sort_keys=True) for d in pelne.values() for x in cli._warunki(d)}
    assert len(krotkie) > 50 and all(
        json.dumps(x, sort_keys=True) in znane for d in krotkie.values() for x in cli._warunki(d)
    )


def test_straznik_osobno_lapie_oszusta(plan, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "pula", lambda _: nullcontext())
    k = REJESTR["donchian"]

    def oszust(s, m1, p):
        z = k.zdarzenia(s, m1, p)
        return replace(z, sl=z.sl + (s.c[-1] - z.sl) * 1e-3)

    wersja_metody()  # read before the swap: a block from a test has no source file of its own
    monkeypatch.setitem(REJESTR, "donchian", replace(k, zdarzenia=oszust))
    with pytest.raises(CzytaPrzyszlosc):
        cli.main(["badanie", "--repo", str(tmp_path), "--straznik"])
    assert not (tmp_path / "wyniki/badanie/straznik.json").exists()


def test_porownanie_wynikow_pokazuje_miejsce_roznicy():
    a = {"strategie": [{"r": 0.1, "n": 3}], "przebiegi": 5}
    assert protokol.te_same(a, {**a, "przebiegi": 9}) == []
    assert protokol.te_same(a, {**a, "strategie": [{"r": 0.2, "n": 3}]}) == ["wynik.strategie[0].r"]
    assert protokol.te_same(a, {**a, "nowe": 1}) == ["wynik.nowe"]


def test_csv_otwiera_sie_w_polskim_arkuszu():
    t = {
        "para": "EURUSD", "kier": -1, "wejscie_t": z_ny("2020-03-02 09:15"), "wejscie": 1.1, "sl": 1.105, "tp1": 1.09, "tp2": None,
        "wyjscie1_t": 0, "wyjscie_t": z_ny("2020-03-02 11:00"), "wyjscie": 1.09, "powod": "TP", "r": 1.85,
        "koszt_spread": 0.02, "koszt_poslizg": 0.01, "koszt_swap": 0.0,
    }  # fmt: skip
    wiersze = protokol.csv([t]).split("\r\n")
    assert wiersze[0].startswith("\ufeffPara;Kierunek") and wiersze[1].startswith(
        "EURUSD;short;2020-03-02 09:15;1,10000;"
    )
    assert wiersze[1].count(";") == wiersze[0].count(";")


def test_wczesniejsze_strategie_podnosza_prog_nowym(plan, tmp_path):
    p, f = plan
    b = json.loads((f / "badanie.json").read_text(encoding="utf-8"))
    (f / "badanie.json").write_text(json.dumps({**b, "wczesniej": 27}), encoding="utf-8")
    q = protokol.wczytaj(f)
    assert q.skrot != p.skrot and q.wczesniej == 27
    sam, razem = (protokol.wykonaj(x, tmp_path / "czesciowe", None, None) for x in (p, q))
    x, y = sam["strategie"][0], razem["strategie"][0]
    assert (sam["rodzina"], razem["rodzina"]) == (1, 28)
    assert x["p_holm"] == x["przedzial"]["p"] and y["przedzial"] == x["przedzial"]
    assert y["p_holm"] == pytest.approx(min(1.0, 28 * x["przedzial"]["p"]))


def test_drugie_badanie_ma_wlasny_protokol_i_nie_zmienia_pierwszego():
    drugie = STRATEGIE.parent / "badania/fijolek"
    p = protokol.wczytaj(drugie / "strategie")
    p.pilnuj(drugie / "docs/protokol.md")
    assert p.wczesniej == 27 and p.ustawienia.koszty.spread["GBPUSD"] == 1.5
    assert set(p.ustawienia.zakres.pary) <= set(p.ustawienia.koszty.zero().spread)
    pierwsze = protokol.wczytaj(STRATEGIE)
    pierwsze.pilnuj(STRATEGIE.parent / "docs/protokol.md")
    assert "GBPUSD" not in pierwsze.ustawienia.koszty.spread and pierwsze.wczesniej == 0
    assert not {b.nazwa for b in p.badane} & {b.nazwa for b in pierwsze.badane}
    # The study also counts every strategy without each of its blocks, so these have to be valid too.
    for d in (d for b in p.badane for d in b.warianty):
        for bez in (bez_klocka(d, *k) for k in klocki(d)):
            wczytaj(bez or d, ablacja=True)
