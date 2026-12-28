"""EODHD client. The key travels only in the Authorization header, never in the URL.

In the cloud the network proxy adds the header; on a user's computer the client sets it.
EODHD documents that a URL parameter wins over the header, so even an empty `api_token`
would hide the real key.
"""

from __future__ import annotations

import datetime as dt
import email.utils
import logging
import os
import ssl
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import httpx
import numpy as np

from .. import pliki, zegar
from .maskowanie import FiltrKlucza, zamaskuj
from .zrodlo import SwieceSurowe

log = logging.getLogger("tester.eodhd")
log.addFilter(FiltrKlucza())
# httpx logs full request lines; keep them quiet and masked.
logging.getLogger("httpx").addFilter(FiltrKlucza())
logging.getLogger("httpx").setLevel(logging.WARNING)

ADRES = "https://eodhd.com/api/intraday/"
KOSZT_ZAPYTANIA = 5
LIMIT_DOBOWY = 20_000
PROBY = 5
MAKS_CZEKANIE = 600.0
INTERWALY = {"M1": "1m", "M5": "5m", "H1": "1h"}
MAKS_DNI = {"M1": 120, "M5": 600, "H1": 7200}


class BladEODHD(Exception):
    """Message is already masked and written for the user."""


class LimitWywolan(BladEODHD):
    pass


class LicznikWywolan:
    """Daily budget of API calls kept on disk, so restarts do not reset it."""

    def __init__(self, plik: Path, limit: int = LIMIT_DOBOWY) -> None:
        self.plik, self.limit = plik, limit
        self._zamek = threading.Lock()

    def _dzis(self) -> str:
        return dt.datetime.fromtimestamp(zegar.teraz(), dt.UTC).date().isoformat()

    def zuzyte(self) -> int:
        if not self.plik.exists():
            return 0
        try:
            stan = pliki.czytaj_slownik(self.plik)
            ile = int(stan["wywolania"])
            return ile if stan["dzien"] == self._dzis() else 0
        except (pliki.ZlyPlik, KeyError, TypeError, ValueError):
            # What was used on another day does not matter any more.
            if (
                dt.datetime.fromtimestamp(self.plik.stat().st_mtime, dt.UTC).date().isoformat()
                != self._dzis()
            ):
                return 0
            # A damaged counter must not hand out a fresh budget.
            raise LimitWywolan(
                f"Licznik dzisiejszych wywołań EODHD jest uszkodzony ({self.plik}). Naprawi się sam o północy UTC. "
                "Jeśli wiesz, że dzisiejszy limit nie jest zużyty, usuń ten plik i pobieraj od razu."
            ) from None

    def dolicz(self, ile: int) -> None:
        with self._zamek:
            self._dolicz(ile)

    def _dolicz(self, ile: int) -> None:
        suma = self.zuzyte() + ile
        if suma > self.limit:
            raise LimitWywolan(
                f"Dobowy limit {self.limit} wywołań EODHD jest wyczerpany. Pobieranie ruszy po północy UTC."
            )
        pliki.zapisz_json(self.plik, {"dzien": self._dzis(), "wywolania": suma})


class KlientEODHD:
    nazwa = "EODHD"
    maks_dni_m1 = MAKS_DNI["M1"]

    def __init__(
        self,
        klucz: str | None = None,
        licznik: LicznikWywolan | None = None,
        transport: httpx.BaseTransport | None = None,
        czekaj: Callable[[float], None] = time.sleep,
        proby: int = PROBY,
        limit_s: float = 60,
    ) -> None:
        self._klucz = (klucz or os.environ.get("EODHD_API_TOKEN") or "").strip() or None
        naglowki = {"User-Agent": "tester-strategii", "Accept": "application/json"}
        if self._klucz:
            naglowki["Authorization"] = f"Bearer {self._klucz}"
        # trust_env=True (default) makes httpx use HTTPS_PROXY, which adds the key in the cloud.
        self._http = httpx.Client(
            headers=naglowki,
            timeout=httpx.Timeout(limit_s, connect=15),
            transport=transport,
            verify=_zaufane(),
        )
        self._licznik = licznik
        self._czekaj, self._proby = czekaj, proby

    def __repr__(self) -> str:
        return f"KlientEODHD(klucz={'ustawiony' if self._klucz else 'z sieci'})"

    @staticmethod
    def adres(para: str, interwal: str, od: int, do: int) -> str:
        # The API includes both ends, so the last second is left out.
        return str(
            httpx.URL(
                f"{ADRES}{para}.FOREX",
                params={"interval": INTERWALY[interwal], "from": od, "to": do - 1, "fmt": "json"},
            )
        )

    def pobierz(self, para: str, interwal: str, od: int, do: int) -> SwieceSurowe:
        if do - od > MAKS_DNI[interwal] * 86400:
            raise ValueError(f"Zakres dłuższy niż {MAKS_DNI[interwal]} dni dla {interwal}")
        dane = self._zapytaj(self.adres(para, interwal, od, do))
        try:
            wiersze = [
                (w["timestamp"], w["open"], w["high"], w["low"], w["close"])
                for w in dane
                if None not in (w["open"], w["high"], w["low"], w["close"]) and od <= w["timestamp"] < do
            ]
            if not wiersze:
                return SwieceSurowe.puste()
            t, o, h, l, c = zip(*wiersze, strict=True)
            return SwieceSurowe(np.array(t, np.int64), *(np.array(x, np.float64) for x in (o, h, l, c)))
        except (KeyError, TypeError, ValueError):
            raise BladEODHD(
                f"Nieoczekiwana odpowiedź EODHD: {zamaskuj(dane[:1], self._klucz)[:200]}"
            ) from None

    def _zapytaj(self, adres: str) -> list[dict]:
        opis = ""
        czekanie = 0.0
        for proba in range(self._proby):
            if czekanie:
                self._czekaj(czekanie)
            if self._licznik:
                self._licznik.dolicz(KOSZT_ZAPYTANIA)
            try:
                odp = self._http.get(adres)
            except httpx.ProxyError as e:
                raise BladEODHD(
                    "Sieć zablokowała połączenie z eodhd.com, zanim dotarło do EODHD: "
                    f"{zamaskuj(e, self._klucz)}"
                ) from None
            except httpx.HTTPError as e:
                log.warning("Próba %d nieudana: %s", proba + 1, zamaskuj(e, self._klucz) or type(e).__name__)
                opis = _polaczenie(e)
                czekanie = 2.0**proba
                continue
            if odp.status_code == 200:
                try:
                    dane = odp.json()
                except ValueError:
                    opis = "odpowiedź nie jest w formacie JSON"
                    czekanie = 2.0**proba
                    continue
                if not isinstance(dane, list):
                    raise BladEODHD(f"Nieoczekiwana odpowiedź EODHD: {zamaskuj(dane, self._klucz)[:200]}")
                return dane
            tresc = zamaskuj(odp.text, self._klucz)[:200]
            if odp.status_code == 401:
                raise BladEODHD(f"EODHD odrzuciło klucz (401). Sprawdź klucz API. Odpowiedź: {tresc}")
            if odp.status_code == 403:
                raise BladEODHD(f"Plan EODHD nie obejmuje tych danych (403). Odpowiedź: {tresc}")
            opis = f"kod {odp.status_code}: {tresc}"
            if odp.status_code == 429:
                czekanie = _sekundy(odp.headers.get("Retry-After"), 60.0)
                if czekanie > MAKS_CZEKANIE:
                    raise LimitWywolan(
                        f"EODHD każe odczekać {czekanie / 60:.0f} min. Spróbuj ponownie później."
                    )
                if self._proby == 1:
                    raise LimitWywolan("EODHD przyjmuje teraz za dużo zapytań. Spróbuj ponownie za minutę.")
            elif odp.status_code >= 500:
                czekanie = 2.0**proba
            else:
                break
        if opis.endswith("."):
            raise BladEODHD(opis)
        raise BladEODHD(f"EODHD nie odpowiedziało poprawnie. Ostatni błąd: {opis}")


def _zaufane() -> ssl.SSLContext:
    """On Windows also the certificates of the system: an antivirus that reads HTTPS adds its own there."""
    x = httpx.create_ssl_context()
    if sys.platform == "win32":
        x.load_default_certs()
    return x


def _polaczenie(e: httpx.HTTPError) -> str:
    if "CERTIFICATE" in str(e).upper():
        return (
            "Komputer nie ufa połączeniu z eodhd.com. Zwykle to skutek antywirusa albo sieci, która podgląda "
            "ruch. Wyłącz skanowanie HTTPS dla tego programu albo użyj innej sieci."
        )
    if isinstance(e, httpx.ConnectError | httpx.ConnectTimeout):
        return "Nie ma połączenia z eodhd.com. Sprawdź internet i spróbuj jeszcze raz."
    if isinstance(e, httpx.TimeoutException):
        return "EODHD nie odpowiedziało na czas. Spróbuj ponownie za kilka minut."
    return "Połączenie z eodhd.com zerwało się. Spróbuj jeszcze raz."


def _sekundy(wartosc: str | None, domyslnie: float) -> float:
    """Retry-After is either a number of seconds or an HTTP date."""
    if not wartosc:
        return domyslnie
    try:
        return max(1.0, float(wartosc))
    except ValueError:
        pass
    try:
        kiedy = email.utils.parsedate_to_datetime(wartosc)
    except ValueError:
        return domyslnie
    return max(1.0, kiedy.timestamp() - zegar.teraz())
