import json
from pathlib import Path

import pytest

from tester.bledy import BladUzytkownika
from tester.czas import z_ny
from tester.szukanie.umowa import podziel_lata

TYDZIEN = 7 * 86400


@pytest.mark.parametrize(("od", "do", "granica"), [
    ("2009-09-25 00:00", "2021-01-08 00:00", "2015-01-01 00:00"),
    ("2012-01-01 17:00", "2018-01-01 00:00", "2015-01-01 00:00"),
    ("2010-07-01 00:00", "2015-07-01 00:00", "2013-01-01 00:00"),  # as near as 2014: the earlier one
])  # fmt: skip
def test_podzial_lat_wynika_z_reguly(od, do, granica):
    od, do, g = z_ny(od), z_ny(do), z_ny(granica)
    x = podziel_lata(od, do, TYDZIEN)
    assert x.przesiew == (od, g - TYDZIEN) and x.sprawdzian == (g, do)


def test_za_krotki_zakres_jest_odrzucony():
    with pytest.raises(BladUzytkownika, match="4 lat"):
        podziel_lata(z_ny("2015-01-01 00:00"), z_ny("2018-06-01 00:00"), TYDZIEN)


def test_przyklad_dla_ekranow_jest_zgodny_z_opisem():
    """Every column has the same length and every finalist stands in the table."""
    x = json.loads((Path(__file__).parent / "szukanie_przyklad.json").read_text(encoding="utf-8"))
    k = x["konfiguracje"]
    assert {len(v) for v in k.values()} == {x["policzono"]}
    assert [f["nr"] for f in x["finalisci"]] == [
        nr for nr, p in zip(k["nr"], k["powod"], strict=True) if p is None
    ]
