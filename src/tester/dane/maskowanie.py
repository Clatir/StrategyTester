"""Removes credentials from any text that may end up in a log, an exception or a screen."""

import logging
import re

_WZORCE = [
    (re.compile(r"(api_token=)[^&\s\"']+", re.I), r"\1***"),
    (re.compile(r"(authorization[\"']?\s*[:=,]\s*[\"']?)(?:bearer\s+)?[^\s\"',)}\]]+", re.I), r"\1***"),
    (re.compile(r"(bearer\s+)[^\s\"',)}\]]+", re.I), r"\1***"),
    (re.compile(r"\b[0-9a-f]{13,16}\.\d{8}\b", re.I), "***"),
]


def zamaskuj(tekst: object, klucz: str | None = None) -> str:
    t = str(tekst)
    if klucz:
        t = t.replace(klucz, "***")
    for wzor, na in _WZORCE:
        t = wzor.sub(na, t)
    return t


class FiltrKlucza(logging.Filter):
    """Masks the final log message, including interpolated arguments."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = zamaskuj(record.getMessage())
        record.args = ()
        if record.exc_info and record.exc_info[1] is not None:
            record.exc_text = zamaskuj(logging.Formatter().formatException(record.exc_info))
            record.exc_info = None
        return True
