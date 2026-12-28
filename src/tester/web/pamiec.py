"""What the screens want to remember between runs: last choices, drafts, the version already seen."""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

from .. import pliki, sciezki
from ..bledy import BladUzytkownika

log = logging.getLogger(__name__)
MAKS_BAJTOW = 64 * 1024
_ZAMEK = threading.Lock()


class ZleUstawienia(BladUzytkownika):
    pass


def _plik(probny: bool) -> Path:
    return sciezki.dane() / ("ustawienia_probne.json" if probny else "ustawienia_ekranow.json")


def ustawienia(probny: bool) -> dict:
    """Losing them costs a few clicks, so a damaged file is put aside and never stops the program."""
    plik = _plik(probny)
    try:
        return pliki.czytaj_slownik(plik) if plik.exists() else {}
    except pliki.ZlyPlik as e:
        log.warning("Ustawienia ekranów zaczynają od nowa: %s", e)
        pliki.podmien(plik, plik.with_suffix(".uszkodzone"))
        return {}


def zmien(probny: bool, zmiany: dict) -> dict:
    """Only the given keys change. A key with null disappears."""
    with _ZAMEK:
        x = {k: v for k, v in {**ustawienia(probny), **zmiany}.items() if v is not None}
        if len(json.dumps(x, ensure_ascii=False).encode()) > MAKS_BAJTOW:
            raise ZleUstawienia(
                "Ustawienia ekranów są za duże. Zapisz albo odrzuć niezapisane szkice strategii."
            )
        pliki.zapisz_json(_plik(probny), x)
        return x
