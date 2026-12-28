"""Days and hours: what the calendar alone says, and the slow direction of the last months.

Hours are read on the clock of the market that makes the effect. Frankfurt, London and New York change
their clocks in different weeks, so a fixed New York hour would be wrong for a month every year.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .. import czas
from ..silnik.stale import DYSTANS
from ..silnik.zlecenia import Wyjscia
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .kalendarz_dane import dni, minuta_fed, przesuniecie
from .narzedzia import EPS, ZA_BLISKO, atr, odcinki

NURT = "Kalendarz i godziny"
ATR_N = 20  # twenty H1 candles cover most of a day, so a quiet morning does not narrow the SL
ZAPAS = 31 * czas.DOBA  # exit hours are known in advance, also for days whose candles are not there yet
PRZED_FED = 5  # minutes
SWIEZA = 15 * 60  # an older price says nothing about the moment it stands for
DNI_MEDIANY = 20
KALENDARZE = (
    ("roboczy", "dzień roboczy w krajach euro (bez świąt TARGET)"),
    ("koniec_miesiaca", "ostatni dzień roboczy miesiąca w Londynie"),
    ("fed", "dzień planowej decyzji Fed"),
    ("ebc", "dzień planowej decyzji EBC"),
)
STREFY = (
    ("Europe/Berlin", "Frankfurt"),
    ("Europe/London", "Londyn"),
    ("America/New_York", "Nowy Jork"),
    ("UTC", "UTC, bez czasu letniego"),
)
GDZIE = {
    "Europe/Berlin": "we Frankfurcie", "Europe/London": "w Londynie", "America/New_York": "w Nowym Jorku", "UTC": "UTC",
}  # fmt: skip
# Side taken on each pair; a pair without the currency is not traded.
_DOLAR = {"EURUSD": -1, "AUDUSD": -1, "USDCHF": 1}
KIERUNKI = {
    "euro_dol": ("euro w dół (tylko EURUSD)", {"EURUSD": -1}),
    "euro_gora": ("euro w górę (tylko EURUSD)", {"EURUSD": 1}),
    "dolar_gora": ("dolar w górę (EURUSD i AUDUSD short, USDCHF long)", _DOLAR),
    "dolar_dol": ("dolar w dół (EURUSD i AUDUSD long, USDCHF short)", {p: -k for p, k in _DOLAR.items()}),
}
PARY = {
    "wszystkie": ("wszystkie pary", None),
    "eurusd": ("tylko EURUSD", ("EURUSD",)),
    "euro": ("EURUSD, EURGBP i EURAUD", ("EURUSD", "EURGBP", "EURAUD")),
}
ZMIANY = (
    ("brak", "te same godziny przez cały okres"),
    ("fixing", "fixing w Londynie: do 13 lutego 2015 wejście 2 minuty wcześniej"),
    ("ebc", "decyzje EBC: od 21 lipca 2022 wejście 30 minut później, wyjście bez zmian"),
)
DNI_TYGODNIA = (
    ("0", "poniedziałek"), ("1", "wtorek"), ("2", "środa"), ("3", "czwartek"), ("4", "piątek"),
)  # fmt: skip
W_DNIU = ("w poniedziałek", "we wtorek", "w środę", "w czwartek", "w piątek")


def _doby(od: int, do: int) -> np.ndarray:
    """Numbers of FX days from Monday to Friday that touch [od, do]."""
    a, b = czas.numer_doby_fx(np.array([od, do]))
    n = np.arange(a, b + 1)
    return n[(n + 3) % 7 < 5]


def _poczatek(doba: np.ndarray) -> np.ndarray:
    return czas.z_lokalnego(doba * czas.DOBA - czas.PRZESUNIECIE_DOBY)


def _nastepna(t: np.ndarray, strefa: str, minuta: int) -> np.ndarray:
    """The first moment from `t` on when the clock of `strefa` shows this minute.

    Every zone changes its clock while the market is closed, so within a trading day an hour is unique.
    """
    return t + (minuta * 60 - czas.lokalny(t, strefa)) % czas.DOBA


def _minuta(p: dict, ktora: str) -> int:
    return p[f"{ktora}_g"] * 60 + p[f"{ktora}_m"]


def _wejscia(doba: np.ndarray, p: dict) -> tuple[np.ndarray, np.ndarray]:
    """Moments of entry, and the moments from which the move before them is counted back."""
    t = _nastepna(_poczatek(doba), p["strefa"], _minuta(p, "wejscie"))
    wejscie, ruch = przesuniecie(p.get("zmiany", "brak"), doba)
    return t + wejscie * 60, t + ruch * 60


def _sygnaly(
    s: Swiece, m1: DaneM1, p: dict, t: np.ndarray, kier: np.ndarray, atr_t: np.ndarray, pominiete: dict[str, int],
    punkty: dict[str, tuple[np.ndarray, np.ndarray]],
) -> Zdarzenia:  # fmt: skip
    """`atr_t`: moment until which candles may count into the ATR."""
    a = np.r_[np.nan, atr(s.h, s.l, s.c, ATR_N)][np.searchsorted(s.znane, atr_t, side="right")]
    sl = p["sl_atr"] * a
    jest = (kier != 0) & ~np.isnan(sl)
    za_blisko = jest & (sl < p["min_sl"] * m1.pip - EPS)
    z = zdarzenia(
        t, kier, sl_typ=DYSTANS, sl=sl, punkty=punkty,
        pominiete={**pominiete, ZA_BLISKO: int(za_blisko.sum())},
    )  # fmt: skip
    return z.wybierz((z.kier != 0) & ~np.isnan(z.sl) & ~(z.sl < p["min_sl"] * m1.pip - EPS))


def _chwile(m1: DaneM1, p: dict) -> tuple[np.ndarray, np.ndarray]:
    """Entries on every working day that are known by now."""
    doba = _doby(int(m1.t[0]), m1.wiedza_do) if len(m1) else np.empty(0, np.int64)
    t, ruch = _wejscia(doba, p)
    m = t <= m1.wiedza_do
    return t[m], ruch[m]


def _cena(m1: DaneM1, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Last price known at `t` and the minute it comes from; NaN when it is not fresh."""
    i = np.searchsorted(m1.t, t - 60, side="right") - 1
    swieza = (i >= 0) & (t - m1.t[i] - 60 < SWIEZA)
    return np.where(swieza, m1.c[i], np.nan), m1.t[i]


def dzien(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    if not len(m1):
        return zdarzenia(np.empty(0), np.empty(0))
    a, b = (int(x) for x in czas.numer_doby_fx(np.array([m1.t[0], m1.wiedza_do])))
    d = dni(p["kalendarz"], a, b)
    # A day that began before the first candle would be known before there are any data.
    d = d[_poczatek(d) > m1.t[0]]
    od, do = _poczatek(d), _poczatek(d + 1)
    return zdarzenia(np.r_[od, od], np.repeat([1, -1], len(d)), niewazne=np.r_[do, do])


def pora(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    t, _ = _chwile(m1, p)
    kier = np.full(len(t), KIERUNKI[p["kierunek"]][1].get(m1.para, 0))
    return _sygnaly(s, m1, p, t, kier, t, {}, {})


def _typowy(ruch: np.ndarray) -> np.ndarray:
    """Median size of the move on the previous days, today not included; NaN on the first ones."""
    w = np.full(len(ruch), np.nan)
    if len(ruch) > DNI_MEDIANY:
        okna = np.lib.stride_tricks.sliding_window_view(np.abs(ruch), DNI_MEDIANY)
        w[DNI_MEDIANY:] = np.median(okna, axis=1)[:-1]
    return w


def po_ruchu(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    pary = PARY[p["pary"]][1]
    if not len(m1) or (pary and m1.para not in pary):
        return zdarzenia(np.empty(0), np.empty(0))
    t, ruch = _chwile(m1, p)
    pocz = ruch - p["ruch_od"] * 60
    (c0, t0), (c1, t1) = _cena(m1, pocz), _cena(m1, t - p["ruch_do"] * 60)
    m = ~np.isnan(c0 - c1)
    pominiete = {"brak świeżej ceny": int((~m).sum())}
    t, pocz, c0, t0, c1, t1 = (x[m] for x in (t, pocz, c0, t0, c1, t1))
    r = c1 - c0
    duzy = np.abs(r) > EPS
    if p["prog"] > 0:
        dosc = np.abs(r) >= p["prog"] * _typowy(r) - EPS
        pominiete["ruch mniejszy niż zwykle"] = int((duzy & ~dosc).sum())
        duzy &= dosc
    kier = np.where(duzy, np.sign(r), 0) * (1 if p["jak"] == "za" else -1)
    # The hour of the news itself would widen the SL, so only candles from before the move count.
    return _sygnaly(
        s, m1, p, t, kier, pocz, pominiete, {"początek ruchu": (t0, c0), "koniec ruchu": (t1, c1)}
    )


def wyjscia(s: Swiece, p: dict) -> Wyjscia:
    """The way out is closed only from the hour of entry to the hour of exit, on every working day.

    Also on days the calendar does not choose: random entries and the version without the calendar need
    the same rule there.
    """
    if p["koniec"] == "tydzien" or not len(s):
        return Wyjscia.brak()
    # Three days back there is always a working day, so the state is known from the first candle.
    doba = _doby(int(s.t[0]) - 3 * czas.DOBA, int(s.znane[-1]) + ZAPAS)
    t, _ = _wejscia(doba, p)
    if p["koniec"] == "fed":
        koniec = czas.z_lokalnego(doba * czas.DOBA + (minuta_fed(doba) - PRZED_FED) * 60)
        t, koniec = t[koniec > t], koniec[koniec > t]
        if not len(t):
            return Wyjscia.stany(_poczatek(doba[:1]), np.ones(1), np.ones(1))
    else:
        koniec = _nastepna(t + 60, p["strefa_wyjscia"], _minuta(p, "wyjscie"))
    # When one window ends exactly where the next one begins, the position may stay.
    m = np.r_[koniec[:-1] != t[1:], True]
    chwile = np.r_[t[0] - czas.DOBA, t, koniec[m]]
    poza = np.r_[True, np.zeros(len(t), bool), np.ones(int(m.sum()), bool)]
    kolej = np.argsort(chwile, kind="stable")
    return Wyjscia.stany(chwile[kolej], poza[kolej], poza[kolej])


OKNA_ZMIAN = (
    Parametr(
        "krotki",
        "Krótkie okno",
        21,
        1,
        500,
        jednostka="świec",
        podpowiedz="Większa wartość wolniej reaguje na zmianę kierunku.",
    ),
    Parametr(
        "sredni",
        "Średnie okno",
        63,
        1,
        500,
        jednostka="świec",
        podpowiedz="Większa wartość wolniej reaguje na zmianę kierunku.",
    ),
    Parametr(
        "dlugi",
        "Długie okno",
        252,
        1,
        1000,
        jednostka="świec",
        podpowiedz="Większa wartość patrzy dalej wstecz i potrzebuje dłuższej historii przed pierwszym sygnałem.",
    ),
    Parametr(
        "zgodnosc",
        "Które okna decydują",
        "wiekszosc",
        opcje=(
            ("wiekszosc", "więcej okien za niż przeciw"),
            ("wszystkie", "wszystkie trzy zgodnie"),
            ("sredni", "tylko średnie"),
            ("dlugi", "tylko długie"),
        ),
        podpowiedz="Zgodność wszystkich trzech zostawia mniej tygodni z transakcją.",
    ),
)


def zgodne_okna(znak: Callable[[int], np.ndarray], p: dict) -> tuple[np.ndarray, int]:
    """Votes of the windows from `OKNA_ZMIAN` and how many of them make a direction."""
    krotki, sredni, dlugi = (znak(p[x]) for x in ("krotki", "sredni", "dlugi"))
    g = {"sredni": sredni, "dlugi": dlugi}.get(p["zgodnosc"], krotki + sredni + dlugi)
    return g, 3 if p["zgodnosc"] == "wszystkie" else 1


def momentum(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    def znak(n: int) -> np.ndarray:
        w = np.full(len(s), np.nan)
        zmiana = s.c[n:] - s.c[:-n]
        w[n:] = np.where(np.abs(zmiana) > EPS, np.sign(zmiana), 0)
        return w

    g, prog = zgodne_okna(znak, p)
    gora, dol = odcinki(g >= prog, s.znane), odcinki(g <= -prog, s.znane)
    w = np.r_[gora, dol]
    return zdarzenia(
        w[:, 1], np.r_[np.ones(len(gora)), -np.ones(len(dol))], niewazne=w[:, 2],
        punkty={"zmiana kierunku": (s.t[w[:, 0]], s.c[w[:, 0]])},
    )  # fmt: skip


def tydzien(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    l = czas.lokalny(s.znane)
    dobry = (czas.dzien_tygodnia(s.znane) == int(p["dzien"])) & (l % czas.DOBA == p["godzina"] * czas.GODZINA)
    a = p["sl_atr"] * atr(s.h, s.l, s.c, 14)
    i = np.flatnonzero(dobry & ~np.isnan(a))
    return zdarzenia(
        np.r_[s.znane[i], s.znane[i]], np.repeat([1, -1], len(i)), sl_typ=DYSTANS, sl=np.r_[a[i], a[i]]
    )


def _bez_sprzecznosci(p: dict) -> None:
    if (
        p["koniec"] == "godzina"
        and p["strefa"] == p["strefa_wyjscia"]
        and _minuta(p, "wejscie") == _minuta(p, "wyjscie")
    ):
        raise ValueError("Godzina wyjścia musi być inna niż godzina wejścia.")
    if "ruch_od" in p and p["ruch_od"] <= p["ruch_do"]:
        raise ValueError("Początek mierzonego ruchu musi być wcześniejszy niż jego koniec.")


def _o_godzinie(p: dict, ktora: str, strefa: str) -> str:
    return f"{p[f'{ktora}_g']:02d}:{p[f'{ktora}_m']:02d} {GDZIE[p[strefa]]}"


def _opis_tp(p: dict) -> str:
    if p["koniec"] == "fed":
        return f"brak, wychodzę {PRZED_FED} minut przed ogłoszeniem decyzji Fed"
    if p["koniec"] == "tydzien":
        return "brak, trzymam do piątku"
    return f"brak, wychodzę o {_o_godzinie(p, 'wyjscie', 'strefa_wyjscia')}"


def _opis_ruchu(p: dict) -> str:
    n, k = p["ruch_od"], p["ruch_do"]
    ruch = f"z ostatnich {n} minut" if not k else f"z czasu od {n} do {k} minut przed wejściem"
    w = f"o {_o_godzinie(p, 'wejscie', 'strefa')} gram {'za ruchem' if p['jak'] == 'za' else 'przeciw ruchowi'} {ruch}"
    if p["prog"]:
        w += f", gdy ma co najmniej {p['prog']:g} × typowy ruch o tej porze (mediana z {DNI_MEDIANY} dni)"
    if p["zmiany"] != "brak":
        w += f" ({dict(ZMIANY)[p['zmiany']]})"
    return w + ("" if p["pary"] == "wszystkie" else f"; {PARY[p['pary']][0]}")


def _opis_momentum(p: dict) -> str:
    okna = f"{p['krotki']}, {p['sredni']} i {p['dlugi']} świec"
    return {
        "wiekszosc": f"większość zmian ceny z {okna} jest w stronę transakcji",
        "wszystkie": f"wszystkie zmiany ceny z {okna} są w stronę transakcji",
        "sredni": f"zmiana ceny z {p['sredni']} świec jest w stronę transakcji",
        "dlugi": f"zmiana ceny z {p['dlugi']} świec jest w stronę transakcji",
    }[p["zgodnosc"]]


def _godzina(klucz: str, nazwa: str, g: int, m: int) -> tuple[Parametr, Parametr]:
    return (
        Parametr(f"{klucz}_g", f"{nazwa}: godzina", g, 0, 23, podpowiedz="Godzina na zegarze wybranego miasta."),
        Parametr(f"{klucz}_m", f"{nazwa}: minuta", m, 0, 59, podpowiedz="Minuta na zegarze wybranego miasta."),
    )  # fmt: skip


def _wejscie_par(strefa: str, g: int, m: int) -> tuple[Parametr, ...]:
    return (
        Parametr("strefa", "Zegar wejścia", strefa, opcje=STREFY,
                 podpowiedz="Miasta zmieniają czas w różnych tygodniach, więc wybierz to, w którym powstaje efekt."),
        *_godzina("wejscie", "Wejście", g, m),
    )  # fmt: skip


def _wyjscie_par(strefa: str, g: int, m: int) -> tuple[Parametr, ...]:
    return (
        Parametr("koniec", "Kiedy wychodzę", "godzina", opcje=(
            ("godzina", "o podanej godzinie"), ("fed", f"{PRZED_FED} minut przed ogłoszeniem decyzji Fed"),
            ("tydzien", "w piątek o 16:00 w Nowym Jorku"),
        ), podpowiedz="Przy dwóch ostatnich możliwościach zegar i godzina wyjścia się nie liczą."),
        Parametr("strefa_wyjscia", "Zegar wyjścia", strefa, opcje=STREFY,
                 podpowiedz="Zegar, na którym czytam godzinę wyjścia."),
        *_godzina("wyjscie", "Wyjście", g, m),
    )  # fmt: skip


def _sl_par(razy: float) -> tuple[Parametr, ...]:
    return (
        Parametr("sl_atr", f"SL: ile razy ATR({ATR_N}) od wejścia", razy, 0.5, 20, 0.5,
                 podpowiedz="Większa wartość odsuwa SL, więc rzadziej przerywa transakcję przed godziną wyjścia."),
        Parametr("min_sl", "Najbliższy dozwolony SL", 10.0, 0, 200, 1, jednostka="pipsów",
                 podpowiedz="Większa wartość odrzuca więcej spokojnych dni, w których koszt byłby dużą częścią ryzyka."),
    )  # fmt: skip


zarejestruj(Klocek(
    "dzien", NURT, "Dzień z kalendarza", ("kontekst",),
    (Parametr("kalendarz", "Jaki dzień", "roboczy", opcje=KALENDARZE,
              podpowiedz="Dzień liczy się od 17:00 poprzedniego dnia do 17:00 w Nowym Jorku."),),
    dzien, lambda p: f"jest {dict(KALENDARZE)[p['kalendarz']]}",
))  # fmt: skip
zarejestruj(Klocek(
    "pora", NURT, "Stała godzina", ("sygnal",),
    (
        Parametr("kierunek", "Co ma zrobić cena", "euro_dol", opcje=tuple((k, v[0]) for k, v in KIERUNKI.items()),
                 podpowiedz="Pary bez tej waluty nie dają sygnału."),
        *_wejscie_par("Europe/Berlin", 8, 0), *_wyjscie_par("Europe/Berlin", 14, 10), *_sl_par(3.0),
    ),
    pora, lambda p: f"każdego dnia o {_o_godzinie(p, 'wejscie', 'strefa')} gram: {KIERUNKI[p['kierunek']][0]}",
    wyjscia, sprawdz=_bez_sprzecznosci, zegar=lambda p: True,
    opis_sl=f"{{sl_atr:g}} × ATR({ATR_N}) od wejścia", opis_tp=_opis_tp,
))  # fmt: skip
zarejestruj(Klocek(
    "po_ruchu", NURT, "Godzina po ruchu ceny", ("sygnal",),
    (
        Parametr("jak", "Kierunek", "przeciw", opcje=(("przeciw", "przeciw ruchowi"), ("za", "za ruchem")),
                 podpowiedz="Czy liczę na powrót ceny, czy na dalszy ruch."),
        *_wejscie_par("Europe/London", 16, 3),
        Parametr("ruch_od", "Ruch liczony od: ile minut przed wejściem", 18, 1, 1440, jednostka="minut",
                 podpowiedz="Większa wartość mierzy dłuższy ruch, który łatwiej przeważa nad przypadkowym drganiem."),
        Parametr("ruch_do", "Ruch liczony do: ile minut przed wejściem", 0, 0, 1439, jednostka="minut",
                 podpowiedz="Zero oznacza ostatnią cenę znaną w chwili wejścia."),
        Parametr("prog", "Najmniejszy ruch: ile razy typowy o tej porze", 0.0, 0, 10, 0.25,
                 podpowiedz=f"Większa wartość zostawia tylko duże ruchy; typowy to mediana z {DNI_MEDIANY} poprzednich dni."),
        Parametr("zmiany", "Zmiany godzin w historii", "fixing", opcje=ZMIANY,
                 podpowiedz="Dopasowuje godziny do dnia, w którym zmienił je bank albo operator fixingu."),
        Parametr("pary", "Pary", "wszystkie", opcje=tuple((k, v[0]) for k, v in PARY.items()),
                 podpowiedz="Pozostałe pary nie dają sygnału."),
        *_wyjscie_par("Europe/London", 16, 15), *_sl_par(2.0),
    ),
    po_ruchu, _opis_ruchu, wyjscia, sprawdz=_bez_sprzecznosci,
    opis_sl=f"{{sl_atr:g}} × ATR({ATR_N}) sprzed mierzonego ruchu, od wejścia", opis_tp=_opis_tp,
))  # fmt: skip
zarejestruj(Klocek(
    "momentum", "Podążanie za trendem", "Kierunek ostatnich miesięcy", ("kontekst",),
    OKNA_ZMIAN,
    momentum, _opis_momentum,
))  # fmt: skip
zarejestruj(Klocek(
    "tydzien", NURT, "Początek tygodnia", ("sygnal",),
    (
        Parametr("dzien", "Dzień tygodnia", "0", opcje=DNI_TYGODNIA,
                 podpowiedz="Późniejszy dzień skraca transakcję, bo w piątek o 16:00 i tak wychodzę."),
        Parametr("godzina", "Zamknięcie świecy o godzinie (NY)", 5, 0, 23,
                 podpowiedz="Świeca musi się o tej godzinie zamykać; na H4 to 1, 5, 9, 13, 17 albo 21."),
        Parametr("sl_atr", "SL: ile razy ATR(14) od wejścia", 5.0, 0.5, 20, 0.5,
                 podpowiedz="Większa wartość odsuwa SL, więc rzadziej przerywa transakcję przed końcem tygodnia."),
    ),
    tydzien, lambda p: f"świeca zamyka się {W_DNIU[int(p['dzien'])]} o {p['godzina']:02d}:00 w Nowym Jorku (kierunek wybiera kontekst, a gdy pasują oba, rzut monetą)",
    opis_sl="{sl_atr:g} × ATR(14) od wejścia", opis_tp="brak, trzymam do piątku", obie_strony=True,
))  # fmt: skip
