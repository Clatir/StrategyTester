"""Drugie wykonanie klocków rundy 1: wolne, napisane tylko z opisów w `docs/runda-1.md`.

Służy do wykrywania błędów w klockach głównych, więc nie importuje niczego z `tester`.

Reguły w dokumencie są opisane dla long. Short liczymy tym samym kodem na świecach odbitych
w pionie (cena → −cena), żeby obie strony nie mogły się rozjechać.
"""

from bisect import bisect_left
from datetime import datetime
from functools import cache
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
TOLERANCJA = 1e-9
MINUTA = 60
DOBA = 24 * 60 * MINUTA

G16_45 = 16 * 60 + 45
G18_00 = 18 * 60

MAKS_WIEK = 28 * DOBA

SZCZYT, DOLEK = "szczyt", "dołek"


# --- porównania cen ---


def _wyzej(a, b):
    return a - b > TOLERANCJA


def _nizej(a, b):
    return b - a > TOLERANCJA


# --- świece, minuty i swingi ---


def _odbij_swiece(swiece):
    return [
        {
            "t": s["t"],
            "znane": s["znane"],
            "o": -s["o"],
            "h": -s["l"],
            "l": -s["h"],
            "c": -s["c"],
            "h_t": s["l_t"],
            "l_t": s["h_t"],
        }
        for s in swiece
    ]


def _odbij_minuty(m1):
    return [(t, -o, -l, -h, -c) for t, o, h, l, c in m1]


def _pierwsza_od(m1, t):
    """Numer pierwszej minuty, która zaczyna się w `t` albo później."""
    return bisect_left(m1, t, key=lambda minuta: minuta[0])


@cache
def _w_oknie_1700(t):
    czas = datetime.fromtimestamp(t, NY)
    return G16_45 <= czas.hour * 60 + czas.minute < G18_00


def _oczysc(swiece, m1):
    """Świece ze szczytem i dołkiem bez minut 16:45–18:00 NY. Te bez innych minut są pominięte."""
    czyste = []
    for s in swiece:
        minuty = [
            m for m in m1[_pierwsza_od(m1, s["t"]) : _pierwsza_od(m1, s["znane"])] if not _w_oknie_1700(m[0])
        ]
        if minuty:
            czyste.append(
                {
                    "znane": s["znane"],
                    "h": max(m[2] for m in minuty),
                    "l": min(m[3] for m in minuty),
                    "c": s["c"],
                }
            )
    return czyste


def _szczyty(ceny):
    """Numery świec, które są szczytem z 5 świec. Dołki: to samo na cenach ze zmienionym znakiem."""
    return [
        i
        for i in range(2, len(ceny) - 2)
        if _wyzej(ceny[i], ceny[i + 1])
        and _wyzej(ceny[i], ceny[i + 2])
        and not _nizej(ceny[i], ceny[i - 1])
        and not _nizej(ceny[i], ceny[i - 2])
    ]


def _odcinki(stany):
    """Zamienia stan po każdej świecy, (znane, kier albo 0), na listę (początek, kier, koniec)."""
    odcinki = []
    trwa, od = 0, None
    for znane, kier in stany:
        if kier == trwa:
            continue
        if trwa != 0:
            odcinki.append((od, trwa, znane))
        trwa, od = kier, znane
    if trwa != 0:
        odcinki.append((od, trwa, None))
    return odcinki


# --- sekwencja szczytów i dołków ---


def sekwencja_wolno(swiece):
    long = _sekwencja_long(swiece)
    short = _sekwencja_long(_odbij_swiece(swiece))
    # Highs cannot rise and fall at once, so at most one side is on.
    return _odcinki(
        [
            (s["znane"], 1 if w_gore else -1 if w_dol else 0)
            for s, w_gore, w_dol in zip(swiece, long, short, strict=True)
        ]
    )


def _sekwencja_long(swiece):
    """Dla każdej świecy: czy po jej zamknięciu trwa sekwencja rosnąca."""
    szczyty_na = set(_szczyty([s["h"] for s in swiece]))
    dolki_na = set(_szczyty([-s["l"] for s in swiece]))

    stany = []
    szczyty, dolki = [], []
    przerwana = False
    for i, s in enumerate(swiece):
        # The close of candle i confirms the swing on candle i - 2.
        nowy_szczyt = i - 2 in szczyty_na
        nowy_dolek = i - 2 in dolki_na
        if nowy_szczyt:
            szczyty.append(swiece[i - 2]["h"])
        if nowy_dolek:
            dolki.append(swiece[i - 2]["l"])

        if dolki and _nizej(s["c"], dolki[-1]):
            przerwana = True
        elif nowy_szczyt or nowy_dolek:
            przerwana = False

        rosna = (
            len(szczyty) >= 2
            and len(dolki) >= 2
            and _wyzej(szczyty[-1], szczyty[-2])
            and _wyzej(dolki[-1], dolki[-2])
        )
        stany.append(rosna and not przerwana)
    return stany


# --- kierunek dnia ---


def kierunek_dnia_wolno(dni, m1):
    stany = []
    kier = 0
    poprzedni = None
    for dzien in _oczysc(dni, m1):
        if poprzedni is not None:
            kier = _kierunek_po_dniu(dzien, poprzedni, kier)
        stany.append((dzien["znane"], kier))
        poprzedni = dzien
    return _odcinki(stany)


def _kierunek_po_dniu(dzien, poprzedni, dotychczasowy):
    if _wyzej(dzien["c"], poprzedni["h"]):
        return 1
    if _nizej(dzien["c"], poprzedni["l"]):
        return -1
    # From here the close is inside the previous day.
    nad_szczyt = _wyzej(dzien["h"], poprzedni["h"])
    pod_dolek = _nizej(dzien["l"], poprzedni["l"])
    if nad_szczyt and pod_dolek:
        return 0
    if pod_dolek:
        return 1
    if nad_szczyt:
        return -1
    return dotychczasowy


# --- korekta w impulsie ---


def korekta_wolno(swiece, m1, wiedza_do, pip, p):
    swiece = [s for s in swiece if s["znane"] <= wiedza_do]
    m1 = [m for m in m1 if m[0] + MINUTA <= wiedza_do]

    sygnaly = _korekty_long(swiece, m1, pip, p)
    for s in _korekty_long(_odbij_swiece(swiece), _odbij_minuty(m1), pip, p):
        sygnaly.append(_odbij_sygnal(s))
    return sorted(sygnaly, key=lambda s: (s["znane"], -s["kier"]))


def _odbij_sygnal(s):
    odbity = dict(s, kier=-s["kier"], strefa_od=-s["strefa_do"], strefa_do=-s["strefa_od"])
    for pole in ("limit", "sl", "tp1", "tp2"):
        odbity[pole] = None if s[pole] is None else -s[pole]
    return odbity


def _korekty_long(swiece, m1, pip, p):
    sygnaly = []
    for a, b, c in _trojki(swiece):
        plan = _plan(swiece, a, b, c, pip, p)
        if plan is None or _dotkniete_za_wczesnie(swiece, m1, c, plan["wejscie"]):
            continue
        if p["wejscie"] == "zamkniecie":
            sygnal = _wejscie_po_zamknieciu(swiece, c, plan, p)
        else:
            sygnal = _wejscie_z_dotyku(swiece, m1, c, plan, p)
        if sygnal is not None:
            sygnaly.append(sygnal)
    return sygnaly


def _swingi_w_kolejnosci(swiece):
    """Lista (numer świecy, rodzaj) w kolejności powstania."""
    szczyty = set(_szczyty([s["h"] for s in swiece]))
    dolki = set(_szczyty([-s["l"] for s in swiece]))
    swingi = []
    for i, s in enumerate(swiece):
        if i in szczyty and i in dolki:
            if s["h_t"] < s["l_t"]:
                swingi += [(i, SZCZYT), (i, DOLEK)]
            elif s["l_t"] < s["h_t"]:
                swingi += [(i, DOLEK), (i, SZCZYT)]
        elif i in szczyty:
            swingi.append((i, SZCZYT))
        elif i in dolki:
            swingi.append((i, DOLEK))
    return swingi


def _trojki(swiece):
    """Numery świec A, B, C za każdym razem, gdy ostatnim punktem staje się nowy szczyt C."""
    trojki = []
    punkty = []
    for numer, rodzaj in _swingi_w_kolejnosci(swiece):
        if punkty and punkty[-1][1] == rodzaj:
            poprzedni = punkty[-1][0]
            if rodzaj == SZCZYT and _nizej(swiece[numer]["h"], swiece[poprzedni]["h"]):
                continue
            if rodzaj == DOLEK and _wyzej(swiece[numer]["l"], swiece[poprzedni]["l"]):
                continue
            punkty.pop()
        punkty.append((numer, rodzaj))
        if rodzaj == SZCZYT and len(punkty) >= 3:
            trojki.append((punkty[-3][0], punkty[-2][0], numer))
    return trojki


def _poczatek_impulsu(swiece, a, impuls):
    """Cena X: najniższa ze świec przed A, do pierwszej ze szczytem wyższym niż A."""
    x = None
    for i in range(a - 1, max(a - impuls, 0) - 1, -1):
        if _wyzej(swiece[i]["h"], swiece[a]["h"]):
            break
        if x is None or swiece[i]["l"] < x:
            x = swiece[i]["l"]
    return x


def _plan(swiece, nr_a, nr_b, nr_c, pip, p):
    """Poziomy układu albo None, gdy układ nie spełnia warunków."""
    a, b, c = swiece[nr_a]["h"], swiece[nr_b]["l"], swiece[nr_c]["h"]
    if not (_wyzej(a, b) and _wyzej(c, b)):
        return None
    x = _poczatek_impulsu(swiece, nr_a, p["impuls"])
    if x is None or not _nizej(a - b, a - x):
        return None

    ab, bc, xa = a - b, c - b, a - x
    klaster = p["klaster"] * pip
    if p["uklad"] == "zloty_srodek":
        if not _nizej(c, a):
            return None
        poziomy = (a - 0.618 * xa, c - 1.618 * bc)
        if _wyzej(max(poziomy) - min(poziomy), klaster):
            return None
        if not all(_nizej(poziom, b) for poziom in poziomy):
            return None
        d = max(poziomy)
        strefa_od, strefa_do = min(poziomy), max(poziomy)
        tp = a
    else:
        if p["uklad"] == "pedzaca":
            pasuje = _wyzej(c, a)
            poziomy = (c - 0.5 * bc, c - 0.618 * bc)
        else:
            pasuje = _nizej(c, a)
            poziomy = (a - 0.5 * xa, a - 0.618 * xa)
        if not pasuje:
            return None
        d = c - ab
        if p["poziomy"] == "tak" and all(_wyzej(abs(poziom - d), klaster) for poziom in poziomy):
            return None
        margines = p["tolerancja"] / 100 * ab
        strefa_od, strefa_do = d - margines, d + margines
        tp = c

    sl = strefa_od - p["sl"] * pip
    dzielona = p["polowa"] > 0
    return {
        "wejscie": strefa_do if p["wejscie"] == "zamkniecie" else d,
        "szczyt_c": c,
        "tp": tp,
        "sygnal": {
            "znane": None,
            "kier": 1,
            "limit": None if p["wejscie"] == "zamkniecie" else d,
            "sl": sl,
            "tp1": None,
            "tp2": tp if dzielona else None,
            "udzial1": 0.5 if dzielona else 1.0,
            "na_zero": dzielona,
            "strefa_od": strefa_od,
            "strefa_do": strefa_do,
            "niewazne": None,
        },
    }


def _z_wejsciem(sygnal, plan, wejscie, p, **pola):
    """Gotowy sygnał albo None, gdy z tej ceny wejścia zysk jest za mały do ryzyka."""
    droga = plan["tp"] - wejscie
    if _nizej(droga, p["min_rr"] * (wejscie - sygnal["sl"])):
        return None
    tp1 = wejscie + p["polowa"] / 100 * droga if p["polowa"] > 0 else plan["tp"]
    return dict(sygnal, tp1=tp1, **pola)


def _dotkniete_za_wczesnie(swiece, m1, nr_c, poziom):
    od = _pierwsza_od(m1, swiece[nr_c]["h_t"] + MINUTA)
    do = _pierwsza_od(m1, swiece[nr_c + 2]["znane"])
    return any(not _wyzej(m[3], poziom) for m in m1[od:do])


def _wejscie_po_zamknieciu(swiece, nr_c, plan, p):
    sygnal = plan["sygnal"]
    potwierdzone = swiece[nr_c + 2]["znane"]
    for i in range(nr_c + 1, min(nr_c + p["czekaj"], len(swiece) - 1) + 1):
        s = swiece[i]
        if s["t"] < potwierdzone:
            continue
        if _wyzej(s["h"], plan["szczyt_c"]):
            return None
        if _wyzej(s["l"], plan["wejscie"]):
            continue
        if not _wyzej(s["l"], sygnal["sl"]) or _nizej(s["c"], sygnal["strefa_od"]):
            return None
        niewazne = _koniec_waznosci(swiece, i + 1, sygnal)
        return _z_wejsciem(sygnal, plan, s["c"], p, znane=s["znane"], niewazne=niewazne)
    return None


def _wejscie_z_dotyku(swiece, m1, nr_c, plan, p):
    sygnal = plan["sygnal"]
    ostatnia = nr_c + p["czekaj"]
    od = _pierwsza_od(m1, swiece[nr_c + 2]["znane"])
    # When the last awaited candle is not closed yet, every known minute still counts.
    do = _pierwsza_od(m1, swiece[ostatnia]["znane"]) if ostatnia < len(swiece) else len(m1)
    for t, _o, h, l, _c in m1[od:do]:
        # A waiting order fills before anyone knows how high this minute will go.
        if _wyzej(l, plan["wejscie"]):
            if _wyzej(h, plan["szczyt_c"]):
                return None
            continue
        z_dotykiem = nr_c
        while z_dotykiem < len(swiece) and swiece[z_dotykiem]["znane"] <= t:
            z_dotykiem += 1
        niewazne = _koniec_waznosci(swiece, z_dotykiem, sygnal)
        return _z_wejsciem(sygnal, plan, plan["wejscie"], p, znane=t + MINUTA, niewazne=niewazne)
    return None


def _koniec_waznosci(swiece, od, sygnal):
    """Zamknięcie pierwszej świecy od numeru `od`, która zamknęła się za dalszą krawędzią strefy."""
    for s in swiece[od:]:
        if _nizej(s["c"], sygnal["strefa_od"]):
            return s["znane"]
    return None


# --- cel na płynności ---


def cel_wolno(chwila, kier, wejscie, sl, m1, dni, h4, min_rr):
    if kier < 0:
        odbity = cel_wolno(
            chwila, 1, -wejscie, -sl, _odbij_minuty(m1), _odbij_swiece(dni), _odbij_swiece(h4), min_rr
        )
        return None if odbity is None else -odbity

    # A minute is closed 60 seconds after it opens.
    znane_m1 = m1[: _pierwsza_od(m1, chwila - MINUTA + 1)]
    znane_dni = _oczysc([s for s in dni if s["znane"] <= chwila], znane_m1)
    znane_h4 = _oczysc([s for s in h4 if s["znane"] <= chwila], znane_m1)

    szczyty = [(s["znane"], s["h"]) for s in znane_dni]
    for i in _szczyty([s["h"] for s in znane_h4]):
        szczyty.append((znane_h4[i + 2]["znane"], znane_h4[i]["h"]))

    najblizej = min_rr * abs(wejscie - sl)
    cele = [
        (poziom, znane)
        for znane, poziom in szczyty
        if chwila - znane <= MAKS_WIEK and not _nizej(poziom - wejscie, najblizej)
    ]
    for poziom, znane in sorted(cele):
        pozniejsze = znane_m1[_pierwsza_od(znane_m1, znane) :]
        if not any(_wyzej(m[2], poziom) and not _w_oknie_1700(m[0]) for m in pozniejsze):
            return poziom
    return None
