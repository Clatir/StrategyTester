"""The study as one HTML file: everything the verdicts rest on, weak strategies included."""

from __future__ import annotations

import itertools
import re
from collections import Counter
from collections.abc import Iterable
from html import escape

import numpy as np

from . import ocena
from . import statystyka as st
from .czas import tekst_ny
from .klocki import REJESTR
from .klocki.narzedzia import odmien

OCENY_KLOCKOW = (
    "poprawia wynik",
    "pogarsza wynik",
    f"poprawia wynik, {ocena.NIEPEWNE}",
    f"pogarsza wynik, {ocena.NIEPEWNE}",
    "bez wyraźnego wpływu",
    "tylko zmniejsza liczbę transakcji",
)
SERIE_WIDOCZNE = 2.0  # weeks; in noise without memory the estimate is almost always shorter

STYL = """
:root { color-scheme: light dark; --tlo: light-dark(#f4f5f7,#121518); --panel: light-dark(#fff,#1a1e22);
  --tekst: light-dark(#1b1f24,#e6e9ec); --cichy: light-dark(#55606b,#a6b0ba); --linia: light-dark(#d9dde3,#2f353c);
  --os: light-dark(#828c96,#6e7882); --seria: light-dark(#257de0,#338ced); }
* { box-sizing: border-box; }
body { margin: 0; background: var(--tlo); color: var(--tekst); font: 1rem/1.5 "Segoe UI", system-ui, sans-serif;
  font-variant-numeric: tabular-nums; }
main { max-width: 68rem; margin: 0 auto; padding: 1.25rem 1rem 4rem; }
h1 { font-size: 1.6rem; line-height: 1.25; margin: 0 0 .5rem; } h2 { font-size: 1.2rem; margin: 2.25rem 0 .5rem; }
h3 { font-size: 1rem; margin: 1.25rem 0 .35rem; } p { margin: .35rem 0; max-width: 46rem; }
.odpowiedz { font-size: 1.15rem; } .cichy { color: var(--cichy); } .uwaga { border-left: 3px solid var(--seria); padding-left: .75rem; }
.przewin { overflow-x: auto; } table { border-collapse: collapse; width: 100%; background: var(--panel); font-size: .92rem; }
th, td { padding: .4rem .6rem; text-align: right; border-bottom: 1px solid var(--linia); white-space: nowrap; }
th:first-child, td:first-child { text-align: left; white-space: normal; min-width: 11rem; } th { font-weight: 600; vertical-align: bottom; white-space: normal; }
td.tekst, th.tekst { text-align: left; white-space: normal; }
.las { background: var(--panel); padding: .75rem 1rem; }
.wiersz { display: grid; grid-template-columns: 15rem 1fr 6rem; gap: .75rem; align-items: center; padding: .2rem 0; }
.wiersz .liczba { text-align: right; } .pas { position: relative; height: 1.1rem; }
.pas i, .pas b, .pas u { position: absolute; top: 0; } .pas i { width: 1px; height: 100%; background: var(--os); }
.pas b { height: 2px; top: calc(50% - 1px); background: var(--seria); }
.pas u { width: 9px; height: 9px; top: calc(50% - 4.5px); margin-left: -4.5px; border-radius: 50%; background: var(--seria); }
details { background: var(--panel); border: 1px solid var(--linia); border-radius: 4px; margin: .5rem 0; padding: .6rem .9rem; }
summary { cursor: pointer; } summary strong { margin-right: .5rem; } details table { font-size: .88rem; }
svg.krzywa { width: 100%; height: 9rem; display: block; } svg.krzywa path { fill: none; stroke: var(--seria); stroke-width: 2; vector-effect: non-scaling-stroke; }
svg.krzywa line { stroke: var(--os); stroke-width: 1; vector-effect: non-scaling-stroke; }
@media (max-width: 40rem) { .wiersz { grid-template-columns: 1fr 5.5rem; } .wiersz .pas { grid-column: 1 / -1; grid-row: 2; } }
"""


def r(x: float | None, miejsca: int = 2) -> str:
    if x is None:
        return "–"
    y = round(x, miejsca)
    return (f"{y:+.{miejsca}f}R" if y else f"{0:.{miejsca}f}R").replace(".", ",").replace("-", "−")


def _u(x: float | None, miejsca: int = 1) -> str:
    return "–" if x is None else f"{x:.{miejsca}f}".replace(".", ",").replace("-", "−")


def _dzien(t: int) -> str:
    return tekst_ny(t)[:10].replace("-", "\N{NON-BREAKING HYPHEN}")


def _przedzial(p: dict) -> str:
    return "–" if p["od"] is None else f"{r(p['od'])} do {r(p['do'])}"


def _na_losowych_poziomach(s: dict, x: dict) -> str:
    nazwy = ", ".join(f"„{REJESTR[k].nazwa}”" if k in REJESTR else k for k in x["klocki"])
    dopisek = (
        f" Liczy się tu {x['n_prawdziwych']} z {s['n']} transakcji strategii: tylko te, przy których dało się wylosować inny poziom."
        if x["n_prawdziwych"] < s["n"] else ""
    )  # fmt: skip
    if x["lepsza_od"] is None:
        return (
            f"Losowe poziomy zamiast prawdziwych ({nazwy}): wersje losowe miały średnio {_u(x['n'], 0)}, a strategia {_transakcji(x['n_prawdziwych'])}. "
            f"Z tylu transakcji nie da się ich porównać.{dopisek}"
        )
    if max(abs(x["do"] - x["od"]), abs(x["srednia"] - x["srednia_prawdziwych"])) < 1e-9:
        return (
            f"Losowe poziomy zamiast prawdziwych ({nazwy}) dały ten sam wynik co strategia, więc porównanie nic nie mówi. "
            "Tak jest, gdy strefa jest za szeroka, żeby ją gdzieś przesunąć."
        )
    return (
        f"Losowe poziomy zamiast prawdziwych ({nazwy}), {x['ile']} wersji: średnio {r(x['srednia'])}, w 90 na 100 od {r(x['od'])} do {r(x['do'])}. "
        f"Prawdziwe poziomy dały {r(x['srednia_prawdziwych'])}. Gorzej, przy tej samej liczbie transakcji, wypadło {_u(x['lepsza_od'], 0)}% wersji losowych. "
        f"To tylko opis, werdyktu nie zmienia.{dopisek}"
    )


def _transakcji(n: int) -> str:
    return f"{n} {odmien(n, 'transakcja', 'transakcje', 'transakcji')}"


def _ile(x: dict) -> str:
    n = _transakcji(x["n"])
    if x["od"] is None:
        return f"{n}, za mało na przedział" if x["n"] else n
    return f"{n}, przedział {_przedzial(x)}"


def _tabela(
    naglowki: Iterable[str], wiersze: Iterable[Iterable[object]], tekstowe: tuple[int, ...] = ()
) -> str:
    def rzad(znak: str, pola: Iterable[object]) -> str:
        return "<tr>" + "".join(
            f"<{znak}{' class=tekst' if i in tekstowe else ''}>{escape(str(x))}</{znak}>" for i, x in enumerate(pola)
        ) + "</tr>"  # fmt: skip

    return f'<div class="przewin"><table>{rzad("th", naglowki)}{"".join(rzad("td", w) for w in wiersze)}</table></div>'


def _las(strategie: list[dict]) -> str:
    """Mean with its interval for every strategy on one scale; the numbers are also in the table."""
    konce = [
        x
        for s in strategie
        for x in (s["przedzial"]["od"], s["przedzial"]["do"], s["srednia"], 0.0)
        if x is not None
    ]
    lo, hi = min(konce, default=0.0), max(konce, default=0.0)
    zapas = 0.03 * (hi - lo) or 1.0
    lo, hi = lo - zapas, hi + zapas

    def x(v: float) -> str:
        return f"{100 * (v - lo) / (hi - lo):.2f}%"

    wiersze = []
    for s in sorted(strategie, key=lambda s: -np.inf if s["srednia"] is None else s["srednia"], reverse=True):
        p, m = s["przedzial"], s["srednia"]
        pas = f'<i style="left:{x(0)}"></i>'
        if p["od"] is not None:
            pas += f'<b style="left:{x(p["od"])};width:{100 * (p["do"] - p["od"]) / (hi - lo):.2f}%"></b>'
        if m is not None:
            pas += f'<u style="left:{x(m)}"></u>'
        opis = escape(f"{s['nazwa']}: {r(m)}, przedział {_przedzial(p)}, {_transakcji(s['n'])}")
        wiersze.append(
            f'<div class="wiersz" title="{opis}"><span>{escape(s["nazwa"])}</span><div class="pas">{pas}</div>'
            f'<span class="liczba">{r(m)}</span></div>'
        )
    return f'<div class="las">{"".join(wiersze)}</div>'


def _krzywa(s: dict) -> str:
    k = np.r_[0.0, np.cumsum([t["r"] for t in s["transakcje"]])]
    if len(k) < 3:
        return ""
    lo, hi = float(k.min()), float(k.max())
    k = k[np.unique(np.linspace(0, len(k) - 1, min(len(k), 600)).astype(int))]
    y = 98 - 96 * (k - lo) / (hi - lo or 1)
    punkty = " L".join(f"{i * 1000 / (len(k) - 1):.1f} {v:.2f}" for i, v in enumerate(y))
    zero = 98 - 96 * (0 - lo) / (hi - lo or 1)
    return (
        f'<svg class="krzywa" viewBox="0 0 1000 100" preserveAspectRatio="none" role="img" aria-label="Suma wyników w R">'
        f'<line x1="0" x2="1000" y1="{zero:.2f}" y2="{zero:.2f}"/><path d="M{punkty}"/></svg>'
        f'<p class="cichy">Suma wyników kolejnych transakcji: najniżej {r(lo, 1)}, najwyżej {r(hi, 1)}, na końcu {r(s["suma"], 1)}. '
        "Pozioma linia to 0R.</p>"
    )


def odpowiedz(w: dict) -> str:
    """The answer to the owner's question in one paragraph."""
    s, n = w["strategie"], len(w["strategie"])
    dobre = [x["nazwa"] for x in s if x["werdykt"] in (ocena.OBIECUJACA, ocena.POTWIERDZONA)]
    malo = sum(x["werdykt"] == ocena.ZA_MALO for x in s)
    ogon = f" Dla {malo} z nich danych jest za mało, żeby to ocenić." if malo else ""
    if not dobre:
        return f"Żadna z {n} strategii nie pokazała przewagi po kosztach.{ogon}"
    potwierdzone = [x["nazwa"] for x in s if x["werdykt"] == ocena.POTWIERDZONA]
    sejf = (
        f" W sejfie potwierdziły się: {', '.join(potwierdzone)}." if potwierdzone
        else " W sejfie nie potwierdziła się żadna." if w.get("sejf") else " Sejf nie był jeszcze otwarty."
    )  # fmt: skip
    return f"Warunki przewagi po kosztach spełniło w teście {len(dobre)} z {n} strategii: {', '.join(dobre)}.{sejf}{ogon}"


def _klocki(strategie: list[dict]) -> str:
    """What each block adds, over all strategies that use it."""
    oceny: dict[str, Counter] = {}
    gdzie: dict[str, dict[str, list[str]]] = {}
    for s in strategie:
        for k in s["wklad"]:
            oceny.setdefault(k["klocek"], Counter())[k["ocena"]] += 1
            if k["ocena"] in OCENY_KLOCKOW[:2]:
                numer = re.match(r"\d+\.\d+(?= )", s["nazwa"])
                wpis = gdzie.setdefault(k["klocek"], {}).setdefault(k["ocena"].split()[0], [])
                wpis.append(numer[0] if numer else s["nazwa"])
    if not oceny:
        return ""
    byly = {o for c in oceny.values() for o in c}
    kolumny = [o for o in OCENY_KLOCKOW if o in byly] + sorted(byly - set(OCENY_KLOCKOW))
    nazwa = {k: REJESTR[k].nazwa if k in REJESTR else k for k in oceny}
    ile = sum(c.total() for c in oceny.values())
    # Each side of a 95% interval is wrong in 2.5% of cases.
    wstep = (
        "<p>W ilu miejscach badania dany klocek tak wypadł, gdy porównać strategię z nim i bez niego. "
        f"Ocen jest {ile}, więc na samym przypadku wyjdzie ok. {_u(ile * 0.025)} „poprawia wynik” i tyle samo „pogarsza wynik”. "
        "Klocek, który poprawia wynik, może być w strategii, która nadal traci. Szczegóły są przy strategiach.</p>"
    )
    wiersze = [
        [nazwa[k], *(c[o] or "" for o in kolumny), *(["; ".join(f"{o}: {', '.join(x)}" for o, x in gdzie.get(k, {}).items())] if gdzie else [])]
        for k, c in sorted(oceny.items(), key=lambda x: nazwa[x[0]])
    ]  # fmt: skip
    return (
        "<h2>Co wnosi każdy klocek</h2>"
        + wstep
        + _tabela(["Klocek", *kolumny, *(["Gdzie"] if gdzie else [])], wiersze, (len(kolumny) + 1,))
    )


def _grajace(s: dict) -> str:
    """Which versions gave the result. The description above it is always of the base one."""
    okna = [x for x in s["okna"] if x["n"]]
    if all(x["wariant"] == 0 for x in okna):
        return ""
    wersje: dict[int, list[dict]] = {}
    for x in okna:
        wersje.setdefault(x["wariant"], []).append(x)
    ile = {v: sum(x["n"] for x in o) for v, o in wersje.items()}
    opisy = [
        ("wersja z opisu" if v == 0 else f"wersja ze zmianą: {wersje[v][0]['opis']}")
        + f" (okna: {len(wersje[v])} z {len(s['okna'])}, transakcje: {ile[v]})"
        for v in sorted(wersje, key=lambda v: -ile[v])
    ]
    return (
        '<p class="uwaga"><strong>To opis wersji podstawowej.</strong> Na każdy rok program wybierał wersję najlepszą '
        f"w latach poprzednich. W teście grała: {escape('; '.join(opisy))}.</p>"
    )


def _sesja(nazwa: str, s: dict) -> str:
    """The session cut to the hours of the versions that played: „Azja (02:15–03:00)” instead of „(17–3)”."""
    okna = [s["warianty"][v]["definicja"].get("godziny") for v in {o["wariant"] for o in s["okna"] if o["n"]}]
    m = re.fullmatch(r"(.*) \((\d+)–(\d+)\)", nazwa)
    if not m or not all(okna):
        return nazwa
    od, do = int(m[2]) * 60, int(m[3]) * 60
    minuta = np.arange(od, do if od < do else do + 1440)
    wolno = np.zeros(len(minuta) + 2, bool)
    for a, b in (map(_minuta, x) for x in itertools.chain(*okna)):
        wolno[1:-1] |= (minuta - a) % 1440 < (b - a) % 1440
    zmiany = np.flatnonzero(np.diff(wolno)) + od
    if not len(zmiany) or wolno[1:-1].all():
        return nazwa
    czesci = [f"{x // 60 % 24:02d}:{x % 60:02d}" for x in zmiany]
    return f"{m[1]} ({' i '.join('–'.join(x) for x in itertools.batched(czesci, 2))})"


def _minuta(g: str) -> int:
    return int(g[:2]) * 60 + int(g[3:])


def _strategia(s: dict) -> str:
    p, k, o = s["przedzial"], s["koszty"], s.get("odpornosc") or {}
    cz = [
        f"<details><summary><strong>{escape(s['nazwa'])}</strong> {escape(s['werdykt'])}, {r(s['srednia'])}</summary>",
        f"<p>{escape(s['opis'])}</p>", _grajace(s), f'<p class="cichy">Dlaczego może działać: {escape(s["definicja"].get("uzasadnienie", ""))}</p>',
    ]  # fmt: skip
    if s["powody"]:
        cz.append(f"<p><strong>Dlaczego taki werdykt:</strong> {escape('; '.join(s['powody']))}.</p>")
    if "sejf" in s:
        j = s["sejf"]
        cz.append(
            f"<p><strong>Sejf:</strong> {_transakcji(j['n'])}, średnio {r(j['srednia'])}, obsunięcie {_u(j['obsuniecie'])}R.</p>"
        )
    cz.append(_krzywa(s))
    zdania = [
        f"Przedział 95%: {_przedzial(p)}. Trafność {_u(100 * (s['trafne'] or 0), 0)}% przy średnio {r(s['srednia'])} na transakcję."
    ]
    if m := s.get("obsuniecie_mozliwe"):
        zdania.append(
            f"Największe obsunięcie w historii: {_u(s['obsuniecie'])}R. Przy innej kolejności tygodni w 95 na 100 przypadków nie przekracza {_u(m['p95'])}R."
        )
    if s.get("prog_przerwania") and s["werdykt"] in (ocena.OBIECUJACA, ocena.POTWIERDZONA):
        zdania.append(
            f"Kiedy przestać: spadek większy niż {_u(s['prog_przerwania'])}R w ciągu roku, liczony od początku tego roku, zdarza się tej strategii raz na 20 lat. Po takim spadku sprawdź ją od nowa."
        )
    if s.get("sciagniete") is not None:
        zdania.append(
            f"Najlepsze wyniki są zwykle po części szczęściem. Patrząc na wszystkie badane strategie, rozsądniej spodziewać się {r(s['sciagniete'])} niż {r(s['srednia'])}."
            if s["srednia"] > s["sciagniete"] else f"Po uwzględnieniu wyników pozostałych strategii: {r(s['sciagniete'])}."
        )  # fmt: skip
    if (y := s.get("seriami")) and s["p_holm"] <= st.ALFA < y["p_holm"]:
        zdania.append(
            ("Dobre i złe tygodnie chodzą tu seriami. " if y["dlugosc"] >= SERIE_WIDOCZNE else "")
            + f"Gdy losować tygodnie całymi seriami, przedział to {_przedzial(y)}, a wynik nie przechodzi poprawki na liczbę strategii. Traktuj go ostrożniej."
        )
    if s.get("na_granicy"):
        zdania.append(
            "Wartość p po poprawce leży na granicy 5%: inne losowanie próbek mogłoby zmienić werdykt."
        )
    if y := s.get("szansa_w_sejfie"):
        zdania.append(
            f"Sejf: jeśli przewaga jest prawdziwa i się nie zmieniła, potwierdzi ją w {_u(100 * y['przewaga'], 0)} przypadkach na 100. Strategia bez przewagi przeszłaby w {_u(100 * y['bez_przewagi'], 0)}."
        )
    if s["losowe"]["lepsza_od"] is not None:
        zdania.append(
            f"Lepsza od {_u(s['losowe']['lepsza_od'])}% losowych strategii, które dały średnio {r(s['losowe']['srednia'])} po kosztach."
        )
    if "bez" in k:
        zdania.append(
            f"Bez żadnych kosztów: {r(k['bez'])}. Przy kosztach większych o połowę: {r(k['razy_1_5'])}."
        )
    if y := k.get("prog_spreadu"):
        zdania.append(
            "Ta strategia traci nawet bez spreadu" + (", bo zostają poślizg i swap." if (k.get("bez") or 0) > 0 else ".")
            if y["razy"] == 0 else f"Strategia zarabia jeszcze przy spreadzie {_u(y['razy'])} razy większym od założonego."
            if y["wiecej"] else f"Strategia przestaje zarabiać przy spreadzie {_u(y['razy'], 2)} raza większym od założonego."
            if y["razy"] > 1 else f"Strategia przestaje zarabiać już przy {_u(y['razy'], 2)} założonego spreadu."
        )  # fmt: skip
    if s.get("dsr") is not None:
        zdania.append(
            f"Deflated Sharpe Ratio: {_u(s['dsr'], 2)} w skali od 0 do 1. Uwzględnia liczbę prób: im bliżej 1, tym mniej wynik wygląda na szczęśliwy traf."
        )
    if k.get("sl_najgorzej") is not None:
        zdania.append(
            f"Gdyby każdy SL wypełnił się po najgorszej cenie swojej minuty: {r(k['sl_najgorzej'])}."
        )
    if s.get("wykrywalna"):
        zdania.append(
            f"Test tej wielkości wykrywa zwykle przewagę od {_u(s['wykrywalna'], 2)}R na transakcję; mniejsza mogła pozostać niezauważona."
        )
    if o:
        zdania.append(
            f"Połowy czasu od pierwszej do ostatniej transakcji: {r(o['polowy'][0]['srednia'])} i {r(o['polowy'][1]['srednia'])}. Bez najlepszego roku ({o['bez_roku']['grupa']}): {r(o['bez_roku']['srednia'])}. Bez pięciu najlepszych transakcji: {r(o['bez_pieciu'])}."
        )
    if s.get("pozniej"):
        zdania.append(
            "Wejście później: "
            + ", ".join(
                f"o {x['minuty']} {odmien(x['minuty'], 'minutę', 'minuty', 'minut')} {r(x['srednia'])}"
                for x in s["pozniej"]
            )
            + "."
        )
    if s.get("zmiennosc"):
        zdania.append(
            "Spokojne i nerwowe dni, według zmienności pary znanej przy wejściu na tle poprzednich 250 dni: "
            + ", ".join(f"{x['grupa']} {r(x['srednia'])} ({_ile(x)})" for x in s["zmiennosc"])
            + ". To tylko opis. Jedna z trzech grup często wypada dobrze przez przypadek, a wybór samych „dobrych” dni po obejrzeniu wyniku byłby kolejną próbą."
        )
    if x := s.get("poziomy"):
        zdania.append(_na_losowych_poziomach(s, x))
    if (x := s.get("ustawienia")) and x["ile"] > 1:
        zdania.append(
            f"Nad zerem jest {x['nad_zerem']} z {x['ile']} wariantów, mediana {r(x['mediana'])}. Wybrane warianty: w nauce {r(x['nauka'])}, w teście {r(x['test'])}."
        )
    cz.append("".join(f"<p>{escape(z)}</p>" for z in zdania))
    if s["wklad"]:
        cz += ["<h3>Wkład klocków</h3>", _tabela(
            ["Klocek", "Interwał", "Bez niego", "Transakcje bez niego", "Różnica", "Przedział różnicy", "Ocena"],
            [[REJESTR[x["klocek"]].nazwa if x["klocek"] in REJESTR else x["klocek"], x["interwal"],
              r(x["bez_srednia"]) + (" (porównanie z losowymi chwilami wejścia)" if x["losowo"] else ""), x["bez_n"], r(x["roznica"]["srednia"]), _przedzial(x["roznica"]), x["ocena"]] for x in s["wklad"]], (1, 6),
        )]  # fmt: skip
    cz += ["<h3>Okna testu</h3>", _tabela(
        ["Okno", "Wybrany wariant", "W nauce", "W teście", "Transakcje"],
        [[f"{_dzien(x['od'])} – {_dzien(x['do'])}", x["opis"], r(x.get("nauka_srednia")), r(x["srednia"]), x["n"]] for x in s["okna"]], (1,),
    )]  # fmt: skip
    for klucz, tytul in (
        ("para", "Pary"),
        ("sesja", "Sesje (czas nowojorski)"),
        ("kierunek", "Kierunek"),
        ("powod", "Sposób wyjścia"),
    ):
        if grupy := s["podzial"].get(klucz):
            cz += [
                f"<h3>{tytul}</h3>",
                _tabela(
                    [tytul, "Transakcje", "Średni wynik", "Suma"],
                    [
                        [
                            _sesja(g["grupa"], s) if klucz == "sesja" else g["grupa"],
                            g["n"],
                            r(g["srednia"]),
                            r(g["suma"], 1),
                        ]
                        for g in grupy
                    ],
                ),
            ]
    return "".join(cz) + "</details>"


def html(w: dict, runda: int = 0) -> str:
    """`runda`: a later study on years already seen, so a good verdict makes only a candidate."""
    s = w["strategie"]
    if runda:
        s = [{k: v for k, v in x.items() if k != "szansa_w_sejfie"} for x in s]
    k, z = w["koszty"], w["zakres"]
    tabela = _tabela(
        ["Strategia", "Werdykt", "Średni wynik", "Przedział 95%", "Transakcje", "Obsunięcie", "Lepsza od losowych", "p po poprawce", "Bez kosztów"],
        [[x["nazwa"], x["werdykt"], r(x["srednia"]), _przedzial(x["przedzial"]), x["n"], f"{_u(x['obsuniecie'])}R",
          "–" if x["losowe"]["lepsza_od"] is None else f"{_u(x['losowe']['lepsza_od'])}%", _u(x["p_holm"], 3), r(x["koszty"].get("bez"))] for x in s], (1,),
    )  # fmt: skip
    syntetyczne = (
        '<p class="uwaga"><strong>Dane syntetyczne. To nie jest wynik badania.</strong></p>'
        if w["dane"] == "syntetyczne"
        else ""
    )
    spready = ", ".join(f"{p} {_u(x)}" for p, x in k["spread"].items() if p in z["pary"])
    tresc = [
        "<h1>Badanie strategii na parach walutowych</h1>", syntetyczne, f'<p class="odpowiedz">{escape(odpowiedz(w))}</p>',
        f"<p>Prób w liczniku: {w['proby']}. Sejf: {'otwarty raz' if w.get('sejf') else 'zamknięty'}. "
        "Wynik z przeszłości nie mówi, co będzie dalej.</p>",
        f'<p class="uwaga">Runda {runda}. Te same lata były już użyte we wcześniejszych badaniach, więc „Obiecująca” znaczy tu tylko kandydata do sprawdzenia na parach, których jeszcze nie oglądano.</p>' if runda else "",
        "<h2>Wszystkie strategie</h2>", tabela, "<h2>Średni wynik z przedziałem 95%</h2>",
        "<p>Kropka to średni wynik transakcji po kosztach, kreska to przedział 95%. Pionowa linia to 0R.</p>", _las(s),
        _klocki(s), "<h2>Każda strategia osobno</h2>", *map(_strategia, s), "<h2>Jak to policzono</h2>",
        f"<p>Dane: {escape(w['dane'])}, {', '.join(z['pary'])}, od {tekst_ny(z['od'])[:10]} do {tekst_ny(z['do'])[:10]}. "
        f"Wynik pochodzi tylko z okien testu od {tekst_ny(w['okna'][0][0])[:10]}; wcześniejsze lata służą do wyboru wariantu.</p>",
        f"<p>Koszty: spread w pipsach {spready}; poślizg {_u(k['poslizg'])}, swap {_u(k['swap'])} za noc; między 16:45 a 18:00 czasu nowojorskiego spread × {_u(k['mnoznik_1700'], 0)}. Swap jest tu zawsze kosztem, choć u brokera zależy od różnicy stóp i bywa dopłatą.</p>",
        f"<p>Porównanie z {w['ile_losowych']} losowymi strategiami. Poprawka Holma na liczbę strategii: {w['rodzina']}. Zasady: docs/{f'runda-{runda}' if runda else 'protokol'}.md, skrót {escape(str(w.get('protokol', '–')))}. "
        f"Wersja metody: {escape(w['metoda'])}, ziarno {w['ziarno']}.</p>",
    ]  # fmt: skip
    return (
        '<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Badanie strategii</title><style>{STYL}</style></head><body><main>{''.join(tresc)}</main></body></html>\n"
    )
