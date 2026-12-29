"""ICT models that enter in a zone after a sweep and a break. Rules: docs/moduly/ict.md."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from numba import njit

from ..silnik.stale import CENA, R
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .fibo import SWING
from .narzedzia import BUFOR, EPS, NA_MIEJSCU, odmien, ulamki
from .plynnosc import (
    BRZEGI,
    CEL,
    KORPUS,
    LUKA_WYSOKOSC,
    MAKS_BLOK,
    MIN_RR,
    MIN_SL,
    NURT,
    WSTECZ_DO_BLOKU,
    Czyste,
    cale_swingi,
    czyste,
    koniec_waznosci,
    luki,
    niewazne_od,
    opis_celu,
    powroty,
    przelamania_rynku,
    spokojne,
    z_celem,
    z_dosc_dalekim_sl,
)

OTE_OD, OTE_DO = 62.0, 79.0  # the zone the model is named after, in % of the move
RUCH_OD, RUCH_DO = 10.0, 99.0  # a random zone lies here: not at the very end of the move nor at the stop


def _skraj(x: Czyste, i: np.ndarray, k: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Minute and price: the high of candle `i` where k = 1, the low where k = -1."""
    return np.where(k > 0, x.h_t[i], x.l_t[i]), x.wybrany(i, k)


# --- breaker ---


@njit(cache=True)
def _pierwsza_luka(gi, gk, gblisko, gdaleko, b, e, k, blisko, daleko):
    """First gap of each move that overlaps its zone, known at the latest a candle after the break; -1: none."""
    w = np.full(len(b), -1)
    for x in range(len(b)):
        for g in range(np.searchsorted(gi, e[x] + 2), len(gi)):
            if gi[g] > b[x] + 1:
                break
            gora, dol = min(k[x] * gblisko[g], k[x] * blisko[x]), max(k[x] * gdaleko[g], k[x] * daleko[x])
            if gk[g] == k[x] and gora - dol > EPS:
                w[x] = g
                break
    return w


def breaker(s: Swiece, m1: DaneM1, p: dict, los: int | None = None) -> Zdarzenia:
    spokojna = spokojne(m1)
    x = czyste(s, m1, spokojna)
    b, j, e, k = przelamania_rynku(s, x, p, p["okno"])
    # The high was confirmed before the new low came, so every swing before that high was too.
    zebrany = np.full(len(b), -1)
    for kier in (1, -1):
        m, i = k == kier, cale_swingi(x, p["swing"], -kier)[1]
        zebrany[m] = np.r_[i, -1][np.searchsorted(i, j[m]) - 1]
    nr, kolor = np.full(len(b), -1), k if p["swieca"] == "przeciwna" else -k
    for q in range(WSTECZ_DO_BLOKU, -1, -1):  # the candle nearest to the high is written last
        i = np.maximum(j - q, 0)
        nr = np.where(x.jest[i] & (kolor * (s.c[i] - s.o[i]) > EPS), i, nr)
    blisko, daleko, start = x.wybrany(nr, k), x.wybrany(nr, -k), x.wybrany(e, -k)
    ok = (zebrany >= 0) & (k * (start - x.wybrany(zebrany, -k)) < -EPS)
    ok &= (nr >= 0) & (k * (blisko - daleko) <= MAKS_BLOK * x.a[b] + EPS) & (k * (s.c[b] - blisko) > EPS)
    za = start if p["sl"] == "dolek" else daleko
    punkty = {
        "wymieciony swing": _skraj(x, zebrany, -k), "swing": _skraj(x, j, k), "początek ruchu": _skraj(x, e, -k),
        "breaker": (s.t[nr], daleko), "przełamanie": (s.t[b], s.c[b]),
    }  # fmt: skip
    znany, pominiete = b, {}
    if p["luka"] == "tak":
        gi, gk, gblisko, gdaleko = luki(s, x, p["korpus"], LUKA_WYSOKOSC)
        g = _pierwsza_luka(gi, gk, gblisko, gdaleko, b, e, k, blisko, daleko)
        pominiete["bez luki"] = int((ok & (g < 0)).sum())
        ok &= g >= 0
        # -1 has to point at something also when there is no gap at all.
        gi, gblisko, gdaleko = np.r_[gi, 1], np.r_[gblisko, np.nan], np.r_[gdaleko, np.nan]
        punkty["luka"] = (s.t[gi[g] - 1], gdaleko[g])
        blisko, daleko = (
            k * np.minimum(k * blisko, k * gblisko[g]),
            k * np.maximum(k * daleko, k * gdaleko[g]),
        )
        znany = np.maximum(b, gi[g])
        # Price came back in the very candle that completed the gap: the first touch is gone.
        ok &= (znany == b) | (k * (x.wybrany(znany, -k) - blisko) > EPS)
    znany, k, blisko, daleko, za = (v[ok] for v in (znany, k, blisko, daleko, za))
    punkty = {n: (t[ok], c[ok]) for n, (t, c) in punkty.items()}
    w = powroty(s, m1, x, spokojna, znany, k, blisko, daleko, za, p, punkty, los)
    w.pominiete.update(pominiete)
    return z_celem(w, w.limit, m1, spokojna, p["min_rr"]) if p["cel"] == "plynnosc" else w


# --- optimal trade entry ---


@njit(cache=True)
def _cofniecia(t, h, l, spokojna, t_startu, start, od, do, kier, poziom):
    """First minute in [od, do) that takes back `poziom` of the move, and the minute of the end of the move.

    The end is read only from the minutes between the start and the touch, without both of them: what came
    first inside one minute is unknown, and an order has to stand at its level before it is filled.
    """
    w = np.full((len(od), 2), -1)
    for x in range(len(od)):
        k, e = kier[x], -1
        dobry, zly = (h, l) if k > 0 else (l, h)
        for i in range(np.searchsorted(t, t_startu[x], side="right"), len(t)):
            if t[i] >= do[x]:
                break
            if not spokojna[i]:
                continue
            if e >= 0 and t[i] >= od[x]:
                limit = dobry[e] - poziom[x] * (dobry[e] - start[x])
                if k * (zly[i] - limit) <= EPS:
                    w[x, 0], w[x, 1] = i, e
                    break
            if e < 0 or k * (dobry[i] - dobry[e]) >= 0:
                e = i
    return w


def ote(s: Swiece, m1: DaneM1, p: dict, los: int | None = None) -> Zdarzenia:
    if los == NA_MIEJSCU:
        los = None
    spokojna = spokojne(m1)
    x = czyste(s, m1, spokojna)
    b, j, e, k = przelamania_rynku(s, x, p, p["okno"])
    t_startu, start = _skraj(x, e, -k)
    do = niewazne_od(s, b + 1, koniec_waznosci(s, b, p["waznosc"]), start, k)
    blizej, dalej, o_ile = min(OTE_OD, p["poziom"]), max(OTE_DO, p["poziom"]), np.zeros(len(b))
    if los is not None:  # the whole zone moves, and the order keeps its place inside
        miejsce = RUCH_DO - RUCH_OD - (dalej - blizej)
        o_ile = RUCH_OD + miejsce * ulamki(los, s.znane[b], k) - blizej
    i, i_konca = _cofniecia(
        m1.t, m1.h, m1.l, spokojna, t_startu, start, s.znane[b], do, k, (p["poziom"] + o_ile) / 100
    ).T  # fmt: skip
    m = i >= 0
    b, j, k, t_startu, start, do, i, i_konca, o_ile = (
        v[m] for v in (b, j, k, t_startu, start, do, i, i_konca, o_ile)
    )
    koniec = np.where(k > 0, m1.h[i_konca], m1.l[i_konca])

    def zniesienie(procent: float) -> np.ndarray:
        return koniec - (procent + o_ile) / 100 * (koniec - start)

    limit = zniesienie(p["poziom"])
    brzegi = zniesienie(blizej), zniesienie(dalej)
    do_konca = p["cel"] == "ruch"
    w = zdarzenia(
        m1.t[i] + 60, k, strefa_od=np.minimum(*brzegi), strefa_do=np.maximum(*brzegi), niewazne=do, limit=limit,
        sl=start - k * BUFOR * x.a[b], tp_typ=CENA if do_konca else R,
        tp1=koniec + p["odch"] * (koniec - start) if do_konca else 2.0,
        punkty={
            "swing": _skraj(x, j, k), "początek ruchu": (t_startu, start), "przełamanie": (s.t[b], s.c[b]),
            "koniec ruchu": (m1.t[i_konca], koniec), "powrót": (m1.t[i], limit),
        },
    )  # fmt: skip
    if los is not None:
        # A shallow zone lies far from the stop. Without this, moves too small for the strategy would come in.
        a, z = (w.pkt_c[:, w.punkty.index(x)] for x in ("początek ruchu", "koniec ruchu"))
        w = z_dosc_dalekim_sl(w, z - p["poziom"] / 100 * (z - a), m1, p)
    w = z_dosc_dalekim_sl(w, w.limit, m1, p)
    return z_celem(w, w.limit, m1, spokojna, p["min_rr"]) if p["cel"] == "plynnosc" else w


# --- registration ---

NOWY_CEL, NOWY_RR = replace(CEL, dodany=False), replace(
    MIN_RR, dodany=False, podpowiedz="Większa wartość pomija bliskie szczyty i dołki. Bez znaczenia przy innym celu."
)  # fmt: skip


def _swiece(n: int) -> str:
    return f"{n} {odmien(n, 'świecę', 'świece', 'świec')}"


def _opis_celu(p: dict) -> str:
    if p["cel"] == "ruch":
        return "koniec ruchu przed cofnięciem" + (
            f" i jeszcze {p['odch']:g} jego długości" if p["odch"] else ""
        )
    return opis_celu(p)


def _opis_breakera(p: dict) -> str:
    gdzie = "breakera"
    if p["luka"] == "tak":
        gdzie = (
            "części breakera, na którą zachodzi luka z trzech świec (FVG; korpus środkowej co najmniej "
            f"{p['korpus']:g} × ATR(14), luka co najmniej {LUKA_WYSOKOSC:g} × ATR(14)), pierwsza taka w ruchu od nowego "
            "dołka i znana najpóźniej świecę po przełamaniu"
        )
    return (
        f"cena wraca do {'połowy ' if p['wejscie'] == 'srodek' else ''}{gdzie}; breaker to ostatnia "
        f"{'wzrostowa' if p['swieca'] == 'przeciwna' else 'spadkowa'} świeca przed szczytem (świeca szczytu albo do "
        f"{WSTECZ_DO_BLOKU} świec wcześniej, wysokość najwyżej {MAKS_BLOK:g} × ATR(14)), po którym cena zeszła pod poprzedni "
        f"dołek, a świeca z korpusem co najmniej {p['korpus']:g} × ATR(14) zamknęła się nad tym szczytem najpóźniej "
        f"{_swiece(p['okno'])} po nowym dołku; powrót najpóźniej {_swiece(p['waznosc'])} później (dla short odwrotnie)"
    )


def _opis_ote(p: dict) -> str:
    return (
        f"świeca z korpusem co najmniej {p['korpus']:g} × ATR(14) zamyka się nad szczytem sprzed dołka ruchu, najpóźniej "
        f"{_swiece(p['okno'])} po dołku (zmiana struktury, MSS), a potem cena cofa się o {p['poziom']:g}% całego ruchu od "
        f"dołka do najwyższej ceny, najpóźniej {_swiece(p['waznosc'])} po przełamaniu (dla short odwrotnie)"
    )


zarejestruj(Klocek(
    "breaker", NURT, "Breaker po wymieceniu, z luką (Unicorn)", ("sygnal", "kontekst"),
    (
        Parametr("luka", "Luka (FVG) musi zachodzić na blok", "tak", opcje=(("tak", "tak (Unicorn)"), ("nie", "nie (sam breaker)")), podpowiedz="„Tak” zostawia mniej sygnałów i węższą strefę wejścia."),
        Parametr("swieca", "Która świeca jest breakerem", "przeciwna", opcje=(("przeciwna", "ostatnia wzrostowa przed szczytem (dla short spadkowa przed dołkiem)"), ("z_ruchem", "ostatnia spadkowa przed szczytem (dla short wzrostowa przed dołkiem)")), podpowiedz="Obie definicje są w użyciu."),
        Parametr("okno", "Przełamanie najpóźniej po dołku", 24, 2, 200, jednostka="świec", podpowiedz="Większa wartość dopuszcza wolniejsze odwrócenia."),
        KORPUS,
        SWING,
        Parametr("wejscie", "Wejście", "krawedz", opcje=BRZEGI, podpowiedz="Połowa strefy daje lepszą cenę i mniej wejść."),
        Parametr("sl", "SL", "dolek", opcje=(("dolek", "za nowym dołkiem (dla short szczytem)"), ("blok", "za breakerem")), podpowiedz="Za breakerem SL jest bliżej, więc koszty ważą więcej."),
        Parametr("waznosc", "Strefa działa przez", 48, 1, 500, jednostka="świec", podpowiedz="Większa wartość dopuszcza późniejsze powroty."),
        MIN_SL,
        NOWY_CEL,
        NOWY_RR,
    ),
    breaker, _opis_breakera, losowy=breaker, opis_sl=lambda p: "za nowym dołkiem" if p["sl"] == "dolek" else "za breakerem", opis_tp=_opis_celu,
))  # fmt: skip
zarejestruj(Klocek(
    "ote", NURT, "Głębokie cofnięcie po zmianie struktury (OTE)", ("sygnal", "kontekst"),
    (
        Parametr("poziom", "Zlecenie na zniesieniu", 70.5, 50, 90, 0.5, jednostka="%", podpowiedz="Większa wartość daje lepszą cenę i mniej wejść."),
        Parametr("okno", "Zmiana struktury najpóźniej po dołku", 24, 2, 200, jednostka="świec", podpowiedz="Większa wartość dopuszcza wolniejsze odwrócenia."),
        KORPUS,
        SWING,
        Parametr("waznosc", "Zlecenie czeka przez", 24, 1, 500, jednostka="świec", podpowiedz="Liczone od przełamania. Większa wartość dopuszcza późniejsze cofnięcia."),
        MIN_SL,
        Parametr("cel", "Cel (TP)", "ruch", opcje=(("ruch", "koniec ruchu przed cofnięciem"), *CEL.opcje), podpowiedz=CEL.podpowiedz),
        Parametr("odch", "Cel za końcem ruchu o", 0.0, 0, 2, 0.01, jednostka="× ruch", podpowiedz="Działa tylko z celem na końcu ruchu. Popularne wartości: 0,27 i 0,62."),
        NOWY_RR,
    ),
    ote, _opis_ote, losowy=ote, opis_sl="za początkiem ruchu", opis_tp=_opis_celu,
))  # fmt: skip
