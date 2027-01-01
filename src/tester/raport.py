"""Report of one run as Markdown. Costs, data range and the number of trials are always in it."""

from __future__ import annotations

from .czas import tekst_ny
from .klocki.narzedzia import odmien
from .licznik import Licznik
from .przebieg import Wynik
from .strategia import opisz


def _l(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _r(x: float | None) -> str:
    return "–" if x is None else f"{x:+.2f}R".replace(".", ",").replace("-", "−")


def raport(w: Wynik, licznik: Licznik, *, syntetyczne: bool = False) -> str:
    s, t = w.skrot(), w.tabela()
    ile, prob = licznik.przebiegi(), licznik.proby()
    k = w.koszty
    wiersze = [
        f"# {w.strategia.nazwa}",
        "",
        *(["**Dane syntetyczne. To nie jest wynik badania.**", ""] if syntetyczne else []),
        opisz(w.strategia),
        "",
        "| Para | Transakcje | Średni wynik | Koszty na transakcję |",
        "|---|---|---|---|",
    ]
    for p in w.pary:
        r = p.transakcje.r
        n = len(r)
        wiersze.append(
            f"| {p.para} | {n} | {_r(float(r.mean()) if n else None)} | {_r(float(p.transakcje.koszt.mean()) if n else None)} |"
        )
    otwarte = [p.para for p in w.pary if p.transakcje.otwarta_od is not None]
    if otwarte:
        wiersze += [
            "",
            f"Na końcu zakresu była otwarta transakcja: {', '.join(otwarte)}. Nie ma jej w wynikach.",
        ]
    wiersze += [
        "",
        f"Razem: {s['transakcje']} {odmien(s['transakcje'], 'transakcja', 'transakcje', 'transakcji')}, średnio {_r(s['sredni_r'])}, suma {_r(s['suma_r'])}, "
        f"największe obsunięcie {_r(-s['obsuniecie_r'])}. Transakcje przez lukę: {int(t['przez_luke'].sum())}.",
        "",
        f"Zakres: {tekst_ny(w.zakres.od)} – {tekst_ny(w.zakres.do)} (NY). "
        f"Koszty: spread {', '.join(f'{p} {_l(k.spread[p])}' for p in w.zakres.pary)} pipsa, poślizg {_l(k.poslizg)}, "
        f"swap {_l(k.swap)} za noc, spread × {_l(k.mnoznik_1700)} wokół 17:00 NY.",
        f"Próba nr {w.nr}. Licznik: {ile} {odmien(ile, 'przebieg', 'przebiegi', 'przebiegów')}, {prob} {odmien(prob, 'różna próba', 'różne próby', 'różnych prób')}.",
    ]
    return "\n".join(wiersze) + "\n"
