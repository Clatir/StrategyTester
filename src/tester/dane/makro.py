"""Two-year yields and COT reports: download from the publishers, storage and the moment each number was known.

`known_at` is kept on the safe side of the real publication time; the reasons are in docs/runda-3.md.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path

import httpx
import numpy as np
import python_calamine as pc

from .. import czas, pliki
from ..makro import Makro, Szereg
from .magazyn import BrakDanych

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2&cosd=2006-01-01"
EBC = (
    "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y"
    "?startPeriod=2006-01-01&format=csvdata&detail=dataonly"
)
SNB = "https://data.snb.ch/api/cube/rendoblid/data/csv/en?dimSel=D0(2J)&fromDate=2006-01-01"
RBA = "https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"
RBA_DAWNE = "https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls"
ANGLIA = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip"
CFTC = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
# The Bank of England refuses clients under the default name of a library, FRED drops those under any other.
NAZWA = {"User-Agent": "strategy-tester"}
KONTRAKTY = {"EUR": "099741", "GBP": "096742", "CHF": "092741", "AUD": "232741"}
POLA_COT = ("open_interest_all", "noncomm_positions_long_all", "noncomm_positions_short_all")
WALUTY = ("USD", "EUR", "GBP", "CHF", "AUD")
NAZWY = (*(f"stopa_{w}" for w in WALUTY), *(f"cot_{w}" for w in KONTRAKTY))
OD = dt.date(2006, 1, 1)
DZIEN = np.timedelta64(1, "D")
# Reports of these days (first, last) came out late; the third day is when all of them were out.
ZALEGLE = (
    (dt.date(2013, 10, 1), dt.date(2013, 11, 5), dt.date(2013, 11, 12)),
    (dt.date(2018, 12, 24), dt.date(2019, 3, 5), dt.date(2019, 3, 11)),
    (dt.date(2023, 1, 31), dt.date(2023, 3, 14), dt.date(2023, 3, 27)),
    (dt.date(2025, 9, 30), dt.date(2026, 1, 13), dt.date(2026, 1, 26)),
    # Two free days in one week or a closed Washington push the third working day past Monday;
    # the report of 27.11.2012 was published again, corrected.
    *((dt.date.fromisoformat(d), dt.date.fromisoformat(d), dt.date.fromisoformat(k)) for d, k in (
        ("2010-02-09", "2010-02-17"), ("2012-11-27", "2012-12-05"), ("2014-02-11", "2014-02-18"),
        ("2014-12-23", "2014-12-30"), ("2015-12-22", "2015-12-29"), ("2021-12-28", "2022-01-04"),
        ("2022-01-04", "2022-01-11"), ("2024-12-31", "2025-01-07"), ("2025-02-11", "2025-02-18"),
    )),
)  # fmt: skip
Dni = dict[dt.date, float]


class BladMakro(BrakDanych):
    pass


def _dzien(x: object) -> dt.date | None:
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    for wzor in ("%Y-%m-%d", "%d-%b-%Y"):
        try:
            return dt.datetime.strptime(str(x), wzor).date()
        except ValueError:
            continue
    return None


def _zbierz(wiersze: Iterable[tuple[object, object]]) -> Dni:
    """Rows with a day and a number; headers and days without a quote fall out."""
    w: Dni = {}
    for a, b in wiersze:
        d = _dzien(a)
        try:
            x = float(b)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        if d and d >= OD:
            w[d] = x
    return w


def _csv(tresc: bytes, separator: str = ",") -> list[list[str]]:
    return list(csv.reader(io.StringIO(tresc.decode("utf-8-sig")), delimiter=separator))


def czytaj_fred(tresc: bytes) -> Dni:
    return _zbierz((r[0], r[1]) for r in _csv(tresc) if len(r) > 1)


def czytaj_ebc(tresc: bytes) -> Dni:
    return _zbierz(
        (r["TIME_PERIOD"], r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(tresc.decode("utf-8-sig")))
    )


def czytaj_snb(tresc: bytes) -> Dni:
    return _zbierz((r[0], r[2]) for r in _csv(tresc, ";") if len(r) == 3 and r[1] == "2J")


def _kolumna(wiersze: list[list], szukane: object) -> int:
    for r in wiersze[:20]:
        if szukane in r:
            return r.index(szukane)
    raise BladMakro(f"W pliku ze stopami nie ma kolumny {szukane}. Bank zmienił układ pliku.")


def czytaj_rba(nowe: bytes, dawne: bytes) -> Dni:
    stare = pc.CalamineWorkbook.from_filelike(io.BytesIO(dawne)).get_sheet_by_name("Data").to_python()
    swieze = _csv(nowe)
    w: Dni = {}
    for wiersze in (stare, swieze):
        k = _kolumna(wiersze, "FCMYGBAG2D")
        w |= _zbierz((r[0], r[k]) for r in wiersze if len(r) > k)
    return w


def czytaj_anglie(tresc: bytes) -> Dni:
    w: Dni = {}
    with zipfile.ZipFile(io.BytesIO(tresc)) as z:
        for nazwa in sorted(z.namelist()):
            lata = re.search(r"Nominal daily data_\d{4} to (\d{4}|present)", nazwa)
            if not lata or (lata[1] != "present" and int(lata[1]) < OD.year):
                continue
            ksiazka = pc.CalamineWorkbook.from_filelike(io.BytesIO(z.read(nazwa)))
            wiersze = ksiazka.get_sheet_by_name("4. spot curve").to_python()
            naglowek = next(r for r in wiersze[:20] if str(r[0]).startswith("years"))
            k = naglowek.index(2.0)
            w |= _zbierz((r[0], r[k]) for r in wiersze if len(r) > k)
    return w


def czytaj_cot(wiersze: list[dict]) -> Dni:
    w: Dni = {}
    for r in wiersze:
        razem, kupione, sprzedane = (float(r[p]) for p in POLA_COT)
        if razem > 0:
            w[dt.date.fromisoformat(r["report_date_as_yyyy_mm_dd"][:10])] = (kupione - sprzedane) / razem
    return w


def _sprawdz(nazwa: str, x: Dni, od: float, do: float) -> Dni:
    if len(x) < 100 or not all(od <= v <= do for v in x.values()):
        raise BladMakro(
            f"Pobrane dane „{nazwa}” są niepełne albo mają niemożliwe wartości. Nic nie zapisano."
        )
    return dict(sorted(x.items()))


def pobierz(
    folder: Path, transport: httpx.BaseTransport | None = None, postep: Callable[[str], None] = print
) -> None:
    """All series again, whole: publishers correct them, and together they take under a minute."""
    with httpx.Client(timeout=120, follow_redirects=True, transport=transport) as k:

        def plik(adres: str, **pytanie: str) -> httpx.Response:
            try:
                r = k.get(adres, params=pytanie or None, headers=NAZWA if adres == ANGLIA else None)
                r.raise_for_status()
            except httpx.HTTPError as e:
                raise BladMakro(
                    f"Nie udało się pobrać danych z {httpx.URL(adres).host}. Spróbuj później."
                ) from e
            return r

        w = {}
        for nazwa, czytaj in (
            ("stopa_USD", lambda: czytaj_fred(plik(FRED).content)), ("stopa_EUR", lambda: czytaj_ebc(plik(EBC).content)),
            ("stopa_CHF", lambda: czytaj_snb(plik(SNB).content)), ("stopa_AUD", lambda: czytaj_rba(plik(RBA).content, plik(RBA_DAWNE).content)),
            ("stopa_GBP", lambda: czytaj_anglie(plik(ANGLIA).content)),
        ):  # fmt: skip
            w[nazwa] = _sprawdz(nazwa, czytaj(), -5, 25)
            postep(f"{nazwa}: {len(w[nazwa])} dni do {max(w[nazwa]):%d.%m.%Y}")
        for waluta, kod in KONTRAKTY.items():
            pytanie = {
                "$select": ",".join(("report_date_as_yyyy_mm_dd", *POLA_COT)), "$order": "report_date_as_yyyy_mm_dd", "$limit": "5000",
                "$where": f"cftc_contract_market_code='{kod}' and report_date_as_yyyy_mm_dd>='{OD}'",
            }  # fmt: skip
            nazwa = f"cot_{waluta}"
            w[nazwa] = _sprawdz(nazwa, czytaj_cot(plik(CFTC, **pytanie).json()), -1, 1)
            postep(f"{nazwa}: {len(w[nazwa])} raportów do {max(w[nazwa]):%d.%m.%Y}")
    for nazwa, x in w.items():
        pliki.zapisz_tekst(_folder(folder) / f"{nazwa}.csv", "".join(f"{d};{v!r}\n" for d, v in x.items()))


def _folder(folder: Path) -> Path:
    return folder / "makro"


def _w_ny(dni: np.ndarray) -> np.ndarray:
    """17:00 New York of the given days."""
    return czas.z_lokalnego(dni.astype("datetime64[D]").astype(np.int64) * czas.DOBA + 17 * czas.GODZINA)


def znane_stopy(dni: np.ndarray) -> np.ndarray:
    """First working day after the next quote: a national holiday delays both the quote and its publication."""
    nastepny = np.r_[dni[1:], np.busday_offset(dni[-1:] + DZIEN, 0, roll="forward")]
    return _w_ny(np.busday_offset(nastepny + DZIEN, 0, roll="forward"))


def znane_cot(dni: np.ndarray) -> np.ndarray:
    """The Monday after the report's week; the usual Friday slips when that week has a holiday."""
    w = np.busday_offset(dni + DZIEN, 0, roll="forward", weekmask="Mon")
    for od, do, kiedy in ZALEGLE:
        m = (dni >= np.datetime64(od)) & (dni <= np.datetime64(do))
        w[m] = np.maximum(w[m], np.datetime64(kiedy))
    return _w_ny(w)


def _wczytaj(plik: Path, znane: Callable[[np.ndarray], np.ndarray]) -> Szereg:
    x = [r.split(";") for r in pliki.czytaj_tekst(plik).splitlines()]
    dni = np.array([r[0] for r in x], "datetime64[D]")
    return Szereg(dni.astype(np.int64) * czas.DOBA, znane(dni), np.array([float(r[1]) for r in x]))


def wczytaj(folder: Path, do: int) -> Makro:
    """What was known by `do`, the same end as for prices, so nothing from the vault comes in this way."""
    f = _folder(folder)
    if brak := [n for n in NAZWY if not (f / f"{n}.csv").exists()]:
        raise BrakDanych(
            f"Brakuje stóp procentowych i raportów COT ({', '.join(brak)}). Pobierz je na ekranie „Dane”."
        )
    return Makro(
        {w: _wczytaj(f / f"stopa_{w}.csv", znane_stopy) for w in WALUTY},
        {w: _wczytaj(f / f"cot_{w}.csv", znane_cot) for w in KONTRAKTY},
    ).do(do)


def odcisk(folder: Path) -> str:
    return wczytaj(folder, 2**62).odcisk()
