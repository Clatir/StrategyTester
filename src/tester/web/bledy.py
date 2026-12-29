"""What the user reads when something goes wrong. Text of the language or of a library never gets there."""

from __future__ import annotations

import errno
from concurrent.futures.process import BrokenProcessPool

from ..bledy import BladUzytkownika
from ..dane.eodhd import BladEODHD
from ..dane.magazyn import BrakDanych
from ..dane.maskowanie import zamaskuj
from ..historia import HistoriaNaruszona
from ..licznik import BezLicznika
from ..przyszlosc import CzytaPrzyszlosc
from ..sejf import SejfZamkniety
from ..strategia import ZlaStrategia
from ..zamek import ZajetyPlik

# Classes whose text is written for the user. A plain ValueError is not here on purpose.
ZROZUMIALE = (BladUzytkownika, ZlaStrategia, BrakDanych, BladEODHD, SejfZamkniety, BezLicznika, HistoriaNaruszona, ZajetyPlik, CzytaPrzyszlosc)  # fmt: skip
OGOLNY = "Błąd programu. Wyniki i strategie na dysku są nienaruszone, a szczegóły zapisał dziennik tester.log (folder danych)."
_Z_DYSKU = {
    errno.ENOSPC: "Na dysku nie ma już miejsca. Zwolnij trochę i spróbuj jeszcze raz.",
    errno.EROFS: "Dysk jest tylko do odczytu, więc program nie może niczego zapisać.",
    errno.EACCES: "System nie pozwolił otworzyć pliku{plik}. Zamknij program, który go używa, i spróbuj jeszcze raz.",
}
_Z_DYSKU[errno.EPERM] = _Z_DYSKU[errno.EACCES]


def po_ludzku(e: BaseException) -> str:
    if isinstance(e, ZROZUMIALE):
        return zamaskuj(e)
    if isinstance(e, MemoryError | BrokenProcessPool):
        return "Zabrakło pamięci albo system zatrzymał liczenie. Zamknij inne programy i spróbuj jeszcze raz: gotowe części nie liczą się od nowa."
    if isinstance(e, OSError) and e.errno in _Z_DYSKU:
        return _Z_DYSKU[e.errno].format(plik=f" {e.filename}" if e.filename else "")
    return OGOLNY
