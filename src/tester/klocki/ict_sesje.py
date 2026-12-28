"""ICT models that start from a session or a series of candles. Rules: docs/moduly/ict.md."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from numba import njit

from .. import czas
from ..silnik.stale import R
from ..swiece import INTERWALY, DaneM1, Swiece, zloz
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .narzedzia import BUFOR, EPS, atr, odmien
from .plynnosc import (
    AZJA_DO,
    AZJA_MIN,
    AZJA_OD,
    CEL_DNI,
    DLUGO,
    KORPUS,
    MIN_SL,
    NURT,
    SPREAD_OD,
    TP,
    czyste,
    koniec_waznosci,
    niewazne_od,
    powroty,
    spokojne,
    z_celem,
    z_dosc_dalekim_sl,
)

DOBA_MINUT = 1440
# Minutes after 17:00 New York: the opening, then the session before it whose stops the move may take.
OTWARCIA = {"polnoc": (420, (AZJA_OD, AZJA_DO)), "0830": (930, (540, 720))}
SPOZNIENIE = 300  # a first minute later than this is no longer the opening


# --- the false move from the opening ---


def _chwila(doba: np.ndarray, minuta: int) -> np.ndarray:
    """The moment `minuta` minutes after the FX day `doba` started, by the New York clock."""
    return czas.z_lokalnego(doba * czas.DOBA - czas.PRZESUNIECIE_DOBY + minuta * czas.MINUTA)


@njit(cache=True)
def _skraje_okien(t, h, l, od, do, minut):
    w = np.full((len(od), 2), np.nan)
    for e in range(len(od)):
        a, b = np.searchsorted(t, od[e]), np.searchsorted(t, do[e])
        if b - a >= minut:
            w[e, 0], w[e, 1] = h[a:b].max(), l[a:b].min()
    return w


def skraje_okna(m1: DaneM1, doba: np.ndarray, od: int, do: int) -> tuple[np.ndarray, np.ndarray]:
    """High and low of the hours [od, do) of every given day, NaN when too few minutes have prices."""
    w = _skraje_okien(m1.t, m1.h, m1.l, _chwila(doba, od), _chwila(doba, do), AZJA_MIN)
    return w[:, 0], w[:, 1]


@njit(cache=True)
def _falszywy_ruch(t, h, l, znane, c, i, do, otwarcie, najmniej, najwiecej):
    """At most one return per opening. Rows: opening, direction, minute of the extreme, candle.

    Everything is read forward: the side is the first one that got far enough, not the bigger one.
    """
    w, ile = np.empty((len(i), 4), np.int64), 0
    for e in range(len(i)):
        k, a = 0, i[e]
        while a < len(t) and t[a] < do[e]:
            dol = otwarcie[e] - l[a] >= najmniej[e] - EPS
            gora = h[a] - otwarcie[e] >= najmniej[e] - EPS
            if dol or gora:
                k = int(dol) - int(gora)
                break
            a += 1
        if k == 0:  # no move, or both sides in one minute
            continue
        x = l if k > 0 else h
        m = j = i[e]
        for q in range(np.searchsorted(znane, t[a], side="right"), len(znane)):
            if znane[q] > do[e]:
                break
            while j < len(t) and t[j] < znane[q]:
                if k * (x[j] - x[m]) <= 0:
                    m = j
                j += 1
            if k * (otwarcie[e] - x[m]) > najwiecej[e] + EPS:
                break
            if k * (c[q] - otwarcie[e]) > EPS:
                w[ile, 0], w[ile, 1], w[ile, 2], w[ile, 3] = e, k, m, q
                ile += 1
                break
    return w[:ile]


def otwarcie(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    d = zloz(m1, "D")
    minuta, sesja = OTWARCIA[p["od"]]
    konce = czas.numer_doby_fx(np.r_[m1.t[:1], m1.t[-1:]])
    doba = np.arange(konce[0], konce[1] + 1) if len(m1) else konce
    start = _chwila(doba, minuta)
    i = np.searchsorted(m1.t, start)
    na_czas = i < np.searchsorted(m1.t, start + SPOZNIENIE, side="right")
    doba, start, i = doba[na_czas], start[na_czas], i[na_czas]
    atr_d = np.r_[np.nan, atr(d.h, d.l, d.c, 14)][np.searchsorted(d.znane, start, side="right")]
    koniec = _chwila(doba, DOBA_MINUT)
    # From 16:45 the spread is wide, and an event known only at 17:00 would be over at once.
    do = np.minimum(start + p["godzin"] * czas.GODZINA, _chwila(doba, SPREAD_OD))
    e, k, m, q = _falszywy_ruch(
        m1.t, m1.h, m1.l, s.znane, s.c, i, do, m1.o[i], p["min_odejscie"] * atr_d, p["maks_odejscie"] * atr_d
    ).T  # fmt: skip
    if p["sesja"] == "tak":
        szczyt, dolek = skraje_okna(m1, doba[e], *sesja)
        za = k * (np.where(k > 0, m1.l[m], m1.h[m]) - np.where(k > 0, dolek, szczyt)) < -EPS
        e, k, m, q = e[za], k[za], m[za], q[za]
    i, cena, skraj = i[e], m1.o[i[e]], np.where(k > 0, m1.l[m], m1.h[m])
    w = zdarzenia(
        s.znane[q], k, strefa_od=np.minimum(cena, skraj), strefa_do=np.maximum(cena, skraj),
        niewazne=niewazne_od(s, q + 1, koniec[e], skraj, k),
        sl=skraj - k * BUFOR * atr(s.h, s.l, s.c, 14)[q], tp_typ=R, tp1=2.0,
        punkty={"otwarcie": (m1.t[i], cena), "skraj": (m1.t[m], skraj), "powrót": (s.t[q], s.c[q])},
    )  # fmt: skip
    return z_dosc_dalekim_sl(w, w.pkt_c[:, -1], m1, p)


# --- change in the state of delivery ---


@njit(cache=True)
def _przejecia(o, c, x, jest, w_serii, ciagla, a, k, okno, min_serii, korpus, od_ostatniej):
    """First closes beyond the open of the series that made the low. Rows: candle, candle of the level, low.

    The low is the lowest of the last candles as of candle `i`. A swing would be known two candles later.
    """
    w, ile = np.empty((len(c), 3), np.int64), 0
    for i in range(1, len(c)):
        cialo = k * (c[i] - o[i])
        if not jest[i] or not cialo > EPS or not cialo >= korpus * a[i - 1] - EPS:
            continue
        e = i
        for q in range(i - 1, max(0, i - okno) - 1, -1):
            if k * (x[q] - x[e]) < 0:  # false for NaN
                e = q
        r1 = e
        if not w_serii[e]:
            if not ciagla[e] or not w_serii[e - 1]:
                continue
            r1 = e - 1
        r0 = r1
        while ciagla[r0] and w_serii[r0 - 1]:
            r0 -= 1
        if r1 - r0 + 1 < min_serii:
            continue
        r = r1 if od_ostatniej else r0
        if k * (c[i] - o[r]) <= EPS:
            continue
        pierwsze = True
        for q in range(r1 + 1, i):
            if k * (c[q] - o[r]) > EPS:
                pierwsze = False
                break
        if pierwsze:
            w[ile, 0], w[ile, 1], w[ile, 2] = i, r, e
            ile += 1
    return w[:ile]


def cisd(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    spokojna = spokojne(m1)
    x = czyste(s, m1, spokojna)
    # False for the first candle, so a series never reaches before the data.
    ciagla = np.diff(s.t, prepend=s.t[:1]) == INTERWALY[s.interwal]
    czesci = []
    for k in (1, -1):
        w = _przejecia(
            s.o, s.c, x.skraj(-k)[0], x.jest, x.jest & (k * (s.c - s.o) < -EPS), ciagla, x.a, k,
            p["okno"], p["min_serii"], float(p["korpus"]), p["poziom"] == "ostatnia",
        )  # fmt: skip
        czesci.append(np.column_stack([w, np.full(len(w), k)]))
    i, r, e, k = np.concatenate(czesci).T
    poziom, skraj = s.o[r], x.wybrany(e, -k)
    punkty = {
        "seria": (s.t[r], poziom),
        "skraj": (np.where(k > 0, x.l_t[e], x.h_t[e]), skraj),
        "zamknięcie za poziomem": (s.t[i], s.c[i]),
    }
    if p["wejscie"] == "poziom":
        z = powroty(s, m1, x, spokojna, i, k, poziom, skraj, skraj, {**p, "wejscie": "krawedz"}, punkty)
    else:
        w = zdarzenia(
            s.znane[i], k, strefa_od=np.minimum(poziom, skraj), strefa_do=np.maximum(poziom, skraj),
            niewazne=niewazne_od(s, i + 1, koniec_waznosci(s, i, DLUGO), skraj, k), sl=skraj - k * BUFOR * x.a[i],
            tp_typ=R, tp1=2.0, punkty=punkty,
        )  # fmt: skip
        z = z_dosc_dalekim_sl(w, w.pkt_c[:, -1], m1, p)
    return z_celem(z, z.pkt_c[:, -1], m1, spokojna, p["min_rr"]) if p["cel"] == "plynnosc" else z


# --- registration ---

CEL = Parametr(
    "cel", "Cel (TP)", "ryzyko",
    opcje=(("ryzyko", "2 × ryzyko"), ("plynnosc", "najbliższy nietknięty szczyt dnia albo swingu H4 (dla short dołek)")),
    podpowiedz="Płynność: bez takiego szczytu w rozsądnej odległości nie ma transakcji.",
)  # fmt: skip
MIN_RR = Parametr(
    "min_rr", "Cel na płynności co najmniej", 2.0, 0.5, 20, 0.5, jednostka="× ryzyko",
    podpowiedz="Większa wartość pomija bliskie szczyty i dołki. Bez znaczenia przy celu 2 × ryzyko.",
)  # fmt: skip


def _swiec(n: int) -> str:
    return f"{n} {odmien(n, 'świecę', 'świece', 'świec')}"


def _sprawdz_otwarcie(p: dict) -> None:
    if p["min_odejscie"] > p["maks_odejscie"]:
        raise ValueError("Najmniejszy fałszywy ruch nie może być większy niż największy fałszywy ruch.")


def _opis_otwarcia(p: dict) -> str:
    godzina, zakres = {"polnoc": ("00:00", "20:00–00:00"), "0830": ("08:30", "02:00–05:00")}[p["od"]]
    sesja = f", także pod dołek zakresu {zakres} NY," if p["sesja"] == "tak" else ""
    do_konca = OTWARCIA[p["od"]][0] + 60 * p["godzin"] > SPREAD_OD
    return (
        f"po {godzina} NY cena najpierw schodzi pod cenę otwarcia o co najmniej {p['min_odejscie']:g} i najwyżej "
        f"{p['maks_odejscie']:g} × ATR(14) z D{sesja} i najpóźniej {p['godzin']} {odmien(p['godzin'], 'godzinę', 'godziny', 'godzin')} "
        f"po otwarciu{', jeszcze przed 16:45 NY,' if do_konca else ''} świeca zamyka się z powrotem nad nim (dla short odwrotnie)"
    )


def _opis_cisd(p: dict) -> str:
    korpus = f" z korpusem co najmniej {p['korpus']:g} × ATR(14)" if p["korpus"] else ""
    ktorej, n = {"pierwsza": "pierwszej", "ostatnia": "ostatniej"}[p["poziom"]], p["min_serii"]
    seria = f" (co najmniej {n} {odmien(n, 'świeca', 'świece', 'świec')})" if n > 1 else ""
    powrot = f", a potem cena wraca do tego otwarcia, najpóźniej {_swiec(p['waznosc'])} po tym zamknięciu"
    return (
        f"świeca{korpus} zamyka się nad otwarciem {ktorej} świecy z ostatniej serii spadkowych świec{seria}, "
        f"która doszła do najniższego dołka z {p['okno']} świec, najpóźniej {_swiec(p['okno'])} po tym dołku"
        f"{powrot if p['wejscie'] == 'poziom' else ''} (dla short odwrotnie)"
    )


zarejestruj(Klocek(
    "otwarcie", NURT, "Fałszywy ruch od otwarcia (Judas swing)", ("kontekst", "sygnal", "potwierdzenie"),
    (
        Parametr("od", "Od którego otwarcia", "polnoc", opcje=(("polnoc", "00:00 NY (północ)"), ("0830", "08:30 NY (dane z USA)")), podpowiedz="Cena z otwarcia tej minuty dzieli dzień na część tanią i drogą."),
        Parametr("min_odejscie", "Najmniejszy fałszywy ruch", 0.15, 0.02, 2, 0.01, jednostka="× ATR(14) z D", podpowiedz="Większa wartość odrzuca zwykłe drgania wokół otwarcia."),
        Parametr("maks_odejscie", "Największy fałszywy ruch", 0.5, 0.05, 5, 0.05, jednostka="× ATR(14) z D", podpowiedz="Dłuższy ruch to już prawdziwy kierunek. Większa wartość to więcej sygnałów i dalszy SL."),
        Parametr("godzin", "Powrót najpóźniej po", 5, 1, 12, jednostka="godzinach", podpowiedz="Liczone od otwarcia, najdalej do 16:45 NY."),
        Parametr("sesja", "Musi zebrać SL za poprzednią sesją", "nie", opcje=(("nie", "nie"), ("tak", "tak")), podpowiedz="Od północy liczy się zakres Asia 20:00–00:00, od 08:30 zakres Londyn 02:00–05:00."),
        MIN_SL,
    ),
    otwarcie, _opis_otwarcia, sprawdz=_sprawdz_otwarcie, opis_sl="za najdalszym punktem fałszywego ruchu", **TP,
))  # fmt: skip
zarejestruj(Klocek(
    "cisd", NURT, "Zmiana stanu dostawy ceny (CISD)", ("sygnal", "potwierdzenie", "kontekst"),
    (
        Parametr("poziom", "Poziom", "pierwsza", opcje=(("pierwsza", "otwarcie pierwszej świecy serii"), ("ostatnia", "otwarcie ostatniej świecy serii")), podpowiedz="Ostatnia świeca daje wcześniejsze i częstsze sygnały."),
        Parametr("min_serii", "Świec w serii co najmniej", 1, 1, 10, podpowiedz="Większa wartość zostawia tylko dłuższe serie. Bez wymiecenia płynności w kontekście ten sygnał jest bardzo częsty."),
        Parametr("okno", "Najpóźniej po dołku", 24, 2, 200, jednostka="świec", podpowiedz="Dołek ma być też najniższy z tylu świec. Większa wartość to rzadsze i ważniejsze dołki."),
        replace(KORPUS, nazwa="Korpus świecy sygnału co najmniej", domyslna=0.0),
        Parametr("wejscie", "Wejście", "zamkniecie", opcje=(("zamkniecie", "na zamknięciu świecy sygnału"), ("poziom", "zlecenie na poziomie, na powrocie ceny")), podpowiedz="Powrót do poziomu daje lepszą cenę, ale część ruchów odjeżdża bez wejścia."),
        Parametr("waznosc", "Zlecenie na poziomie czeka", 24, 1, 500, jednostka="świec", podpowiedz="Bez znaczenia przy wejściu na zamknięciu."),
        MIN_SL, CEL, MIN_RR,
    ),
    cisd, _opis_cisd, kontekst_bez_strefy=True, opis_sl="za dołkiem, od którego odbiła się cena",
    opis_tp=lambda p: TP["opis_tp"] if p["cel"] == "ryzyko" else f"najbliższy nietknięty szczyt dnia albo swingu H4 z ostatnich {CEL_DNI} dni, co najmniej {p['min_rr']:g} × ryzyko od wejścia",
))  # fmt: skip
