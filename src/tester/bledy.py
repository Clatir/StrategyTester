"""Mistakes the user can fix. Only the text of these classes goes to the screen as it is."""

from __future__ import annotations


class BladUzytkownika(Exception):
    """`pole`: the field on the screen the message is about, e.g. "od" or "koszty.spread.EURUSD"."""

    def __init__(self, tekst: str, pole: str | None = None) -> None:
        super().__init__(tekst)
        self.pole = pole
