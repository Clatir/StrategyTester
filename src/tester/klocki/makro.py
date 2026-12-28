"""Blocks that read numbers from outside the charts: yields of two countries and positions of large traders."""

from __future__ import annotations

import numpy as np
from numba import njit

from ..makro import DNI_COT, DNI_STOPY, DOLAR, Makro, Szereg
from ..swiece import DaneM1, Swiece
from .baza import Klocek, Parametr, Zdarzenia, zarejestruj, zdarzenia
from .kalendarz import OKNA_ZMIAN, zgodne_okna
from .narzedzia import EPS, odcinki

NURT = "Dane spoza wykresu"
ZWYKLE = 252  # candles that show how much yields usually move
MIN_ZWYKLE = ZWYKLE // 2
BLISKO = 4 * 86400  # since December 2026 there are two reports a week


def _makro(m1: DaneM1) -> Makro:
    if m1.makro is None:
        raise ValueError("Ta strategia czyta stopy procentowe albo raporty COT, a tych danych tu nie ma.")
    return m1.makro


def roznica_stop(s: Swiece, m1: DaneM1) -> np.ndarray:
    """Yield of the first currency minus yield of the second at the closes of `s`."""
    stopy = _makro(m1).stopy
    a, b = (stopy.get(w) for w in (s.para[:3], s.para[3:]))
    if a is None or b is None:
        return np.full(len(s), np.nan)
    return a.na(s.znane, DNI_STOPY) - b.na(s.znane, DNI_STOPY)


def _zmiana(x: np.ndarray, n: int) -> np.ndarray:
    w = np.full(len(x), np.nan)
    w[n:] = x[n:] - x[:-n]
    return w


def _stan(s: Swiece, gora: np.ndarray, dol: np.ndarray, nazwa: str) -> Zdarzenia:
    a, b = odcinki(gora, s.znane), odcinki(dol, s.znane)
    x = np.r_[a, b]
    return zdarzenia(
        x[:, 1], np.r_[np.ones(len(a)), -np.ones(len(b))], niewazne=x[:, 2],
        punkty={nazwa: (s.t[x[:, 0]], s.c[x[:, 0]])},
    )  # fmt: skip


def zmiana_stop(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    r = roznica_stop(s, m1)

    def znak(n: int) -> np.ndarray:
        z = _zmiana(r, n)
        return np.where(np.isnan(z), np.nan, np.where(np.abs(z) > EPS, np.sign(z), 0))

    g, prog = zgodne_okna(znak, p)
    return _stan(s, g >= prog, g <= -prog, "zmiana kierunku stóp")


def poziom_stop(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    r = roznica_stop(s, m1)
    if p["prog"]:
        return _stan(s, r >= p["prog"] - EPS, r <= -p["prog"] + EPS, "wyższa stopa")
    return _stan(s, r > EPS, r < -EPS, "wyższa stopa")


@njit(cache=True)
def _odchylenie(x, n, minimum):
    """Standard deviation of the last `n` values without the missing ones; NaN when too few are left."""
    w = np.full(len(x), np.nan)
    for i in range(len(x)):
        okno = x[max(0, i - n + 1) : i + 1]
        okno = okno[~np.isnan(okno)]
        if len(okno) >= minimum:
            w[i] = okno.std()
    return w


def stopy_kurs(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    r, n = roznica_stop(s, m1), p["okno"]
    zwykly = _odchylenie(_zmiana(r, 1), ZWYKLE, MIN_ZWYKLE) * np.sqrt(n)
    stopy, kurs = _zmiana(r, n), _zmiana(s.c, n)
    prog = p["prog"] * zwykly + EPS
    return _stan(s, (stopy > prog) & (kurs <= EPS), (stopy < -prog) & (kurs >= -EPS), "kurs nie nadążył")


def pozycja_pary(para: str, cot: dict[str, Szereg]) -> Szereg | None:
    """Position in the first currency minus position in the second, from reports of the same day."""
    strony = [(w, cot.get(w)) for w in (para[:3], para[3:])]
    if any(x is None and w != DOLAR for w, x in strony):
        return None
    znane = [x for _, x in strony if x is not None]
    if not znane:
        return None
    dni = znane[0].dzien
    for x in znane[1:]:
        dni = np.intersect1d(dni, x.dzien)
    kiedy, ile = np.full(len(dni), np.iinfo(np.int64).min), np.zeros(len(dni))
    for (_, strona), znak in zip(strony, (1, -1), strict=True):
        if strona is not None:
            i = np.searchsorted(strona.dzien, dni)
            kiedy, ile = np.maximum(kiedy, strona.znane[i]), ile + znak * strona.wartosc[i]
    return Szereg(dni, kiedy, ile)


@njit(cache=True)
def _rzadkie(dzien, blisko):
    """Reports without those that follow the last kept one too closely."""
    w = np.zeros(len(dzien), np.bool_)
    ostatni = -(2**62)
    for i in range(len(dzien)):
        if dzien[i] - ostatni >= blisko:
            w[i], ostatni = True, dzien[i]
    return w


@njit(cache=True)
def _tlum(x, n, czesc):
    """1: fewer than `czesc` of the last `n` reports have a higher position, -1: a lower one."""
    w = np.zeros(len(x))
    for i in range(n - 1, len(x)):
        okno = x[i - n + 1 : i + 1]
        kupil = (okno > x[i] + 1e-9).sum() < czesc * n
        sprzedal = (okno < x[i] - 1e-9).sum() < czesc * n
        w[i] = int(kupil) - int(sprzedal)
    return w


def cot(s: Swiece, m1: DaneM1, p: dict) -> Zdarzenia:
    x = pozycja_pary(s.para, _makro(m1).cot)
    if x is None or not len(x):
        return zdarzenia(np.empty(0, np.int64), np.empty(0, np.int64))
    m = _rzadkie(x.dzien, BLISKO)
    x = Szereg(x.dzien[m], x.znane[m], _tlum(x.wartosc[m], p["raporty"], p["skrajne"] / 100))
    g = x.na(s.znane, DNI_COT) * (-1 if p["strona"] == "przeciw" else 1)
    return _stan(s, g > 0, g < 0, "skrajna pozycja")


def _opis_zmiany(p: dict) -> str:
    trzy = f"{p['krotki']}, {p['sredni']} i {p['dlugi']} świec"
    okna = {
        "wiekszosc": f"; z okien {trzy} więcej musi być za niż przeciw", "wszystkie": f" we wszystkich oknach: {trzy}",
        "sredni": f" w ciągu {p['sredni']} świec", "dlugi": f" w ciągu {p['dlugi']} świec",
    }[p["zgodnosc"]]  # fmt: skip
    return f"dwuletnia stopa pierwszej waluty pary rośnie wobec stopy drugiej (short, gdy spada){okna}"


def _opis_poziomu(p: dict) -> str:
    o_ile = f"o co najmniej {p['prog']:g} punktu procentowego" if p["prog"] else "choć trochę"
    return f"pierwsza waluta pary ma dwuletnią stopę wyższą {o_ile} niż druga (short, gdy o tyle niższą)".replace(
        ".", ","
    )


def _opis_kursu(p: dict) -> str:
    return (
        f"w ciągu {p['okno']} świec różnica stóp ruszyła o więcej niż {p['prog']:g} × zwykły ruch, a kurs nie poszedł w tę stronę "
        "(gram w stronę stóp)"
    ).replace(".", ",")


def _opis_cot(p: dict) -> str:
    strona = (
        "gram przeciw nim, gdy ich pozycja"
        if p["strona"] == "przeciw"
        else "gram razem z nimi, gdy ich pozycja"
    )
    return f"duzi gracze są ustawieni skrajnie: {strona} jest wśród {p['skrajne']:g}% największych albo najmniejszych z {p['raporty']} ostatnich raportów COT"


zarejestruj(Klocek(
    "zmiana_stop", NURT, "Zmiana różnicy stóp", ("kontekst",), OKNA_ZMIAN, zmiana_stop, _opis_zmiany, makro=True,
))  # fmt: skip
zarejestruj(Klocek(
    "poziom_stop", NURT, "Wyższa stopa (carry)", ("kontekst",),
    (Parametr("prog", "Najmniejsza różnica stóp", 0.5, 0, 10, 0.25, jednostka="punktu proc.",
              podpowiedz="Większa wartość zostawia tylko pary, w których stopy różnią się wyraźnie."),),
    poziom_stop, _opis_poziomu, makro=True,
))  # fmt: skip
zarejestruj(Klocek(
    "stopy_kurs", NURT, "Kurs nie nadąża za stopami", ("kontekst",),
    (
        Parametr("okno", "Z ilu świec liczyć ruch", 63, 2, 500, jednostka="świec",
                 podpowiedz="Większa wartość porównuje ruch stóp i kursu z dłuższego czasu."),
        Parametr("prog", "Ruch stóp: ile razy większy od zwykłego", 0.5, 0, 5, 0.25,
                 podpowiedz="Większa wartość zostawia tylko wyjątkowo duże zmiany stóp."),
    ),
    stopy_kurs, _opis_kursu, makro=True,
))  # fmt: skip
zarejestruj(Klocek(
    "cot", NURT, "Pozycje dużych graczy (COT)", ("kontekst",),
    (
        Parametr("raporty", "Z ilu ostatnich raportów", 156, 10, 520, jednostka="tygodni",
                 podpowiedz="Większa wartość porównuje obecną pozycję z dłuższą historią."),
        Parametr("skrajne", "Które pozycje są skrajne", 10.0, 1, 45, 1, jednostka="%",
                 podpowiedz="Większa wartość częściej uznaje pozycję za skrajną."),
        Parametr("strona", "W którą stronę grać", "przeciw", opcje=(("przeciw", "przeciw dużym graczom"), ("za", "razem z nimi")),
                 podpowiedz="Przeciw: short, gdy prawie wszyscy już kupili."),
    ),
    cot, _opis_cot, makro=True,
))  # fmt: skip
