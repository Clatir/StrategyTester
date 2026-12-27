"""Command line entry point. Every number in the report comes from one of these commands."""

from __future__ import annotations

import argparse
import datetime as dt
import sys

from . import __version__, sciezki
from .dane.eodhd import BladEODHD, KlientEODHD, LicznikWywolan

PARY = ("EURUSD", "AUDUSD", "EURAUD", "EURGBP", "USDCHF")


def _klient() -> KlientEODHD:
    return KlientEODHD(licznik=LicznikWywolan(sciezki.dane() / "limit_eodhd.json"))


def proba(_: argparse.Namespace) -> int:
    dzis = dt.datetime.now(dt.UTC).date()
    dzien = dzis - dt.timedelta(days=(dzis.weekday() - 2) % 7 or 7)  # last Wednesday
    od = int(dt.datetime.combine(dzien, dt.time(), dt.UTC).timestamp())
    s = _klient().pobierz("EURGBP", "M1", od, od + 86400)
    print(f"EODHD działa: EURGBP, {dzien}, {len(s)} świec M1.")
    return 0 if len(s) else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tester", description="Tester strategii na parach walutowych")
    p.add_argument("--version", action="version", version=__version__)
    pod = p.add_subparsers(dest="polecenie", required=True)
    pod.add_parser("proba", help="zapytanie próbne do EODHD").set_defaults(f=proba)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except BladEODHD as e:
        print(f"Błąd: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
