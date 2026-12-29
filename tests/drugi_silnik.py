"""Drugi silnik realizacji: wolny, napisany tylko z `docs/moduly/silnik.md` i specyfikacji.

Służy do wykrywania błędów w silniku głównym, więc nie importuje niczego z `tester`.
"""

import math
from bisect import bisect_left, bisect_right
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
TOLERANCJA = 1e-9
MINUTA = 60
DOBA = 24 * 60 * MINUTA

PIATEK, SOBOTA, NIEDZIELA = 4, 5, 6
# Monday first. Wednesday is triple, weekend days do not count.
NOCE_SWAP = (1, 1, 3, 1, 1, 0, 0)

G16_00 = 16 * 60
G16_45 = 16 * 60 + 45
G17_00 = 17 * 60
G18_00 = 18 * 60

MIN_LUKA = 30
KARENCJA_PO_LUCE = 60 * MINUTA
DOMYSLNE_TRZYMANIE = (5, False)
ZAPAS_PRZED_KONCEM = DOBA

WYGASLO = "wygasło"
UNIEWAZNIONE = "unieważnione"
SL_PRZED = "SL przed wejściem"
TP_PRZED = "TP przed wejściem"
CENA_ZA = "cena za SL lub TP"
WYJSCIE_SPELNIONE = "warunek wyjścia już spełniony"
JUZ_OTWARTA = "pozycja już otwarta"
POZA_GRANICAMI = "SL lub TP poza granicami"
POWODY_ODRZUCENIA = (
    WYGASLO,
    UNIEWAZNIONE,
    SL_PRZED,
    TP_PRZED,
    CENA_ZA,
    WYJSCIE_SPELNIONE,
    JUZ_OTWARTA,
    POZA_GRANICAMI,
)

POWOD_SL = "SL"
POWOD_SL_WEJSCIE = "SL na cenie wejścia"
POWOD_SL_KROCZACY = "SL kroczący"
# Which level the winning stop came from. Three sources share one reason, so tests need to tell them apart.
Z_PIERWSZEGO, Z_NA_ZERO, Z_WEJSCIA = "pierwszy", "na_zero zlecenia", "cena wejścia"
Z_KROCZACEGO, Z_SWINGA, Z_WYJSC = "kroczący × ryzyko", "za swingiem", "wyjścia strategii"


class Minuta:
    """Świeca M1 przeliczona na ceny, po których da się wejść i wyjść."""

    __slots__ = ("luka_przed", "noce", "pol_spreadu", "t", "wejscie", "wolno_wejsc", "wyjscie")


class Stany:
    """Wyjścia strategii: stan obowiązujący w danej chwili."""

    def __init__(self, wyjscia):
        self.wpisy = wyjscia
        self.znane = [wpis["znane"] for wpis in wyjscia]

    def w_chwili(self, t, kier):
        """Zwraca (warunek wyjścia spełniony, poziom kroczącego SL albo None)."""
        numer = bisect_right(self.znane, t) - 1
        if numer < 0:
            return False, None
        wpis = self.wpisy[numer]
        if kier > 0:
            return bool(wpis["long"]), wpis["sl_long"]
        return bool(wpis["short"]), wpis["sl_short"]


class Stop:
    """SL prowadzony przez pozycję: tylko się zbliża i pamięta, skąd jest."""

    def __init__(self, kier, poziom, t):
        self.kier = kier
        self.poziom = poziom
        self.powod = POWOD_SL
        self.zrodlo = Z_PIERWSZEGO
        self.przesuniety_t = t

    def zbliz(self, poziom, powod, zrodlo, t):
        if self.kier * (poziom - self.poziom) > TOLERANCJA:
            self.poziom, self.powod, self.zrodlo, self.przesuniety_t = poziom, powod, zrodlo, t


class Zarzad:
    """Zarządzanie pozycją przeliczone na zwykłe liczby; None = tej części nie ma."""

    def __init__(self, zarzadzanie, za_swingiem, pips):
        self.prog_wejscia = self.prog_czesci = self.kroczacy = None
        self.zapas = self.czesc = 0.0
        if zarzadzanie is not None:
            self.prog_wejscia = _albo_brak(zarzadzanie.na_zero_po)
            self.zapas = float(zarzadzanie.zapas) * pips
            self.czesc = float(zarzadzanie.czesc)
            if self.czesc > 0:
                self.prog_czesci = _albo_brak(zarzadzanie.czesc_po)
            self.kroczacy = _albo_brak(zarzadzanie.kroczacy)
        if self.prog_czesci is not None and self.czesc >= 1:
            # The document gives no reason of closing for a part that is the whole position.
            raise ValueError("zamykana część musi być mniejsza niż całość")
        self.swingi = []
        if za_swingiem is not None:
            for znane, dla_long, dla_short in zip(
                za_swingiem.znane, za_swingiem.sl_long, za_swingiem.sl_short, strict=True
            ):
                self.swingi.append((int(znane), {1: _albo_brak(dla_long), -1: _albo_brak(dla_short)}))

    def poznane(self, po, do, kier):
        """Poziomy „za swingiem” z chwilą `znane` w (po, do]."""
        return [
            poziomy[kier] for znane, poziomy in self.swingi if po < znane <= do and poziomy[kier] is not None
        ]


def _albo_brak(liczba):
    liczba = float(liczba)
    return liczba if math.isfinite(liczba) else None


class Wejscie:
    """Wejście, które przeszło wszystkie warunki. Ceny już bezwzględne."""

    def __init__(self, numer, zlecenie, minuta, cena, sl, tp1, tp2):
        self.numer = numer
        self.zlecenie = zlecenie
        self.minuta = minuta
        self.cena = cena
        self.sl = sl
        self.tp1 = tp1
        self.tp2 = tp2


def symuluj_wolno(
    para,
    swiece,
    zlecenia,
    wyjscia,
    godziny,
    koszty,
    trzymanie=DOMYSLNE_TRZYMANIE,
    wiedza_do=None,
    dni_wejsc=(),
    zarzadzanie=None,
    za_swingiem=None,
):
    for numer, zlecenie in enumerate(zlecenia):
        if zlecenie["tp1"] is None and zlecenie["tp2"] is not None:
            raise ValueError(f"zlecenie {numer}: TP2 bez TP1")

    pips = 0.01 if "JPY" in para else 0.0001
    poslizg = koszty["poslizg"] * pips
    swap = koszty["swap"] * pips
    dni, przez_weekend = trzymanie
    limit_czasu = dni * DOBA
    if wiedza_do is None:
        wiedza_do = swiece[-1][0] + MINUTA if len(swiece) else 0
    wejscia_przed = wiedza_do - limit_czasu - ZAPAS_PRZED_KONCEM if przez_weekend else math.inf

    minuty = _przygotuj_minuty(swiece, godziny, koszty, pips, wejscia_przed, dni_wejsc)
    czasy = [m.t for m in minuty]
    stany = Stany(wyjscia)
    zarzad = Zarzad(zarzadzanie, za_swingiem, pips)

    odrzucone = dict.fromkeys(POWODY_ODRZUCENIA, 0)
    wejscia = []
    for numer, zlecenie in enumerate(zlecenia):
        wynik = _znajdz_wejscie(numer, zlecenie, minuty, czasy, stany, poslizg)
        if isinstance(wynik, Wejscie):
            wejscia.append(wynik)
        else:
            odrzucone[wynik] += 1
    wejscia.sort(key=lambda w: (w.minuta, w.zlecenie["gotowe"], w.numer))

    transakcje = []
    otwarta_od = None
    zajete_do = -1
    for wejscie in wejscia:
        if wejscie.minuta <= zajete_do:
            odrzucone[JUZ_OTWARTA] += 1
            continue
        transakcja, ostatnia = _prowadz(
            wejscie, minuty, stany, zarzad, poslizg, swap, limit_czasu, przez_weekend
        )
        zajete_do = ostatnia
        if transakcja is None:
            otwarta_od = minuty[wejscie.minuta].t
        else:
            transakcje.append(transakcja)
    return transakcje, odrzucone, otwarta_od


# --- świece, czas i koszty ---


def _przygotuj_minuty(swiece, godziny, koszty, pips, wejscia_przed, dni_wejsc):
    minuty = []
    poprzedni_t = None
    koniec_luki = -math.inf
    for t, o, h, l, _c, zakaz in swiece:
        czas = datetime.fromtimestamp(t, NY)
        minuta_doby = czas.hour * 60 + czas.minute
        przy_1700 = G16_45 <= minuta_doby < G18_00

        spread = koszty["spread"] * pips * (koszty["mnoznik_1700"] if przy_1700 else 1)
        do_bid, do_ask = (0.0, spread) if koszty["wykres"] == "bid" else (-spread / 2, spread / 2)

        m = Minuta()
        m.t = t
        m.pol_spreadu = spread / 2
        # Keyed by direction. Exit side: open, worst and best price of the minute for the position.
        # Entry side: open and the price most favourable for a waiting limit.
        m.wyjscie = {
            1: (o + do_bid, l + do_bid, h + do_bid),
            -1: (o + do_ask, h + do_ask, l + do_ask),
        }
        m.wejscie = {1: (o + do_ask, l + do_ask), -1: (o + do_bid, h + do_bid)}

        m.luka_przed = poprzedni_t is not None and _jest_luka(poprzedni_t, t)
        m.noce = 0 if poprzedni_t is None else _noce_swapu(poprzedni_t, t)
        if m.luka_przed:
            koniec_luki = t
        m.wolno_wejsc = (
            _w_godzinach(minuta_doby, godziny)
            and (not dni_wejsc or czas.weekday() in dni_wejsc)
            and not przy_1700
            and not (czas.weekday() == PIATEK and minuta_doby >= G16_00)
            and not zakaz
            and t - koniec_luki >= KARENCJA_PO_LUCE
            and t < wejscia_przed
        )
        minuty.append(m)
        poprzedni_t = t
    return minuty


def _w_godzinach(minuta_doby, godziny):
    if not godziny:
        return True
    for od, do in godziny:
        if od <= do and od <= minuta_doby < do:
            return True
        if od > do and (minuta_doby >= od or minuta_doby < do):
            return True
    return False


def _rynek_otwarty(t):
    czas = datetime.fromtimestamp(t, NY)
    minuta_doby = czas.hour * 60 + czas.minute
    if czas.weekday() == SOBOTA:
        return False
    if czas.weekday() == PIATEK:
        return minuta_doby < G17_00
    if czas.weekday() == NIEDZIELA:
        return minuta_doby >= G17_00
    return True


def _jest_luka(poprzedni_t, t):
    brakuje = 0
    for brakujaca in range(poprzedni_t + MINUTA, t, MINUTA):
        if _rynek_otwarty(brakujaca):
            brakuje += 1
            if brakuje >= MIN_LUKA:
                return True
    return False


def _noce_swapu(poprzedni_t, t):
    noce = 0
    dzien = datetime.fromtimestamp(poprzedni_t, NY).date()
    ostatni = datetime.fromtimestamp(t, NY).date()
    while dzien <= ostatni:
        if poprzedni_t < _chwila_ny(dzien, 17) <= t:
            noce += NOCE_SWAP[dzien.weekday()]
        dzien += timedelta(days=1)
    return noce


def _chwila_ny(dzien, godzina):
    return int(datetime.combine(dzien, time(godzina), NY).timestamp())


def _piatek_1600(t):
    # Sunday evening belongs to the trading week that ends on the following Friday.
    dzien = datetime.fromtimestamp(t, NY).date()
    return _chwila_ny(dzien + timedelta(days=(PIATEK - dzien.weekday()) % 7), 16)


# --- poziomy ---


def _dotyka_straty(kier, cena, poziom):
    """Cena jest na poziomie albo dalej w stronę straty (long: niżej)."""
    return kier * (cena - poziom) <= TOLERANCJA


def _dotyka_zysku(kier, cena, poziom):
    """Cena jest na poziomie albo dalej w stronę zysku (long: wyżej)."""
    return kier * (cena - poziom) >= -TOLERANCJA


def _poziom_tp(typ, wartosc, cena_wejscia, kier, ryzyko):
    if wartosc is None or typ == "cena":
        return wartosc
    if typ == "dystans":
        return cena_wejscia + kier * wartosc
    return cena_wejscia + kier * wartosc * ryzyko


def _przekroczona_granica(odleglosc, najmniejsza, najwieksza):
    """Zwraca granicę, poza którą leży odległość, albo None."""
    if najmniejsza is not None and odleglosc - najmniejsza < -TOLERANCJA:
        return najmniejsza
    if najwieksza is not None and odleglosc - najwieksza > TOLERANCJA:
        return najwieksza
    return None


# --- wejście ---


def _znajdz_wejscie(numer, zlecenie, minuty, czasy, stany, poslizg):
    """Zwraca Wejscie albo powód odrzucenia."""
    kier = zlecenie["kier"]
    wazne_do = zlecenie["wazne_do"]
    niewazne_od = math.inf if zlecenie["niewazne_od"] is None else zlecenie["niewazne_od"]
    sl_na_wykresie = zlecenie["sl"] if zlecenie["sl_typ"] == "cena" else None
    tp_na_wykresie = zlecenie["tp1"] if zlecenie["tp_typ"] == "cena" else None

    for i in range(bisect_left(czasy, zlecenie["sygnal"]), len(minuty)):
        m = minuty[i]
        if m.t > wazne_do or m.t >= niewazne_od:
            # After a hole in the data both can be true at once; the earlier event decides.
            return UNIEWAZNIONE if niewazne_od <= wazne_do else WYGASLO

        if m.t >= zlecenie["gotowe"] and m.wolno_wejsc:
            cena = _cena_wejscia(zlecenie, m, poslizg)
            if cena is not None:
                return _sprawdz_warunki(numer, zlecenie, i, m, cena, stany)

        _otwarcie, najgorsza, najlepsza = m.wyjscie[kier]
        if sl_na_wykresie is not None and _dotyka_straty(kier, najgorsza, sl_na_wykresie):
            return SL_PRZED
        if tp_na_wykresie is not None and _dotyka_zysku(kier, najlepsza, tp_na_wykresie):
            return TP_PRZED

    return WYGASLO


def _cena_wejscia(zlecenie, m, poslizg):
    kier = zlecenie["kier"]
    limit = zlecenie["limit"]
    otwarcie, najkorzystniejsza = m.wejscie[kier]
    rynkowa = otwarcie + kier * poslizg
    if limit is None:
        return rynkowa
    if not _dotyka_straty(kier, najkorzystniejsza, limit):
        return None
    return min(limit, rynkowa) if kier > 0 else max(limit, rynkowa)


def _sprawdz_warunki(numer, zlecenie, i, m, cena, stany):
    kier = zlecenie["kier"]
    otwarcie = m.wyjscie[kier][0]

    sl_na_wykresie = zlecenie["sl_typ"] == "cena"
    sl = zlecenie["sl"] if sl_na_wykresie else cena - kier * zlecenie["sl"]
    # A level that has already failed must not come back to life through a wider stop.
    if sl_na_wykresie and _za_sl(kier, otwarcie, cena, sl):
        return CENA_ZA
    granica = _przekroczona_granica(kier * (cena - sl), zlecenie.get("sl_min"), zlecenie.get("sl_max"))
    if granica is not None:
        if zlecenie.get("sl_pomin", False):
            return POZA_GRANICAMI
        sl = cena - kier * granica
        # The other side of the market is a whole spread away from the entry price in every minute.
        if granica <= 2 * m.pol_spreadu + 1e-9:
            return CENA_ZA
    # Checked again, because a stop pulled closer can end up inside the spread.
    if _za_sl(kier, otwarcie, cena, sl):
        return CENA_ZA

    ryzyko = abs(cena - sl)
    tp1 = _poziom_tp(zlecenie["tp_typ"], zlecenie["tp1"], cena, kier, ryzyko)
    tp2 = _poziom_tp(zlecenie["tp_typ"], zlecenie["tp2"], cena, kier, ryzyko)
    if tp1 is not None and _dotyka_straty(kier, tp1, cena):
        return CENA_ZA
    if tp1 is not None and tp2 is not None and _dotyka_straty(kier, tp2, tp1):
        return CENA_ZA

    tp_min, tp_max = zlecenie.get("tp_min"), zlecenie.get("tp_max")
    granica1 = None if tp1 is None else _przekroczona_granica(kier * (tp1 - cena), tp_min, tp_max)
    granica2 = None if tp2 is None else _przekroczona_granica(kier * (tp2 - cena), tp_min, tp_max)
    if zlecenie.get("tp_pomin", False) and (granica1 is not None or granica2 is not None):
        return POZA_GRANICAMI
    if granica1 is not None:
        tp1 = cena + kier * granica1
    if granica2 is not None:
        tp2 = cena + kier * granica2
    # Both targets can land on the same limit; then there is nothing left to split.
    if tp2 is not None and _dotyka_straty(kier, tp2, tp1):
        tp2 = None

    warunek_wyjscia, kroczacy = stany.w_chwili(m.t, kier)
    if warunek_wyjscia:
        return WYJSCIE_SPELNIONE
    if kroczacy is not None and _za_sl(kier, otwarcie, cena, kroczacy):
        return WYJSCIE_SPELNIONE
    return Wejscie(numer, zlecenie, i, cena, sl, tp1, tp2)


def _za_sl(kier, otwarcie, cena_wejscia, sl):
    # A limit can fill beyond a stop that the open had not reached yet, so the entry price needs
    # its own check. Otherwise such a stop would close the trade with a profit.
    return _dotyka_straty(kier, otwarcie, sl) or _dotyka_straty(kier, cena_wejscia, sl)


# --- prowadzenie pozycji ---


def _prowadz(wejscie, minuty, stany, zarzad, poslizg, swap, limit_czasu, przez_weekend):
    """Zwraca (transakcja, numer minuty zamknięcia); transakcja = None, gdy zabrakło danych."""
    zlecenie = wejscie.zlecenie
    kier = zlecenie["kier"]
    limitem = zlecenie["limit"] is not None
    ryzyko = abs(wejscie.cena - wejscie.sl)
    wejscie_t = minuty[wejscie.minuta].t
    koniec_tygodnia = math.inf if przez_weekend else _piatek_1600(wejscie_t)
    stop = Stop(kier, wejscie.sl, wejscie_t)
    cena_czesci = _cena_czesci(wejscie, zarzad, ryzyko)

    otwarte = 1.0
    wynik = 0.0
    koszt_spread = minuty[wejscie.minuta].pol_spreadu
    # A limit filled at the open pays slippage only up to its level; filled later it pays none.
    otwarcie_wejscia = minuty[wejscie.minuta].wejscie[kier][0]
    koszt_poslizg = max(0.0, kier * (wejscie.cena - otwarcie_wejscia))
    koszt_swap = 0.0
    wyjscie1_t = None
    czesc_t = None
    przez_luke = False

    for i in range(wejscie.minuta, len(minuty)):
        m = minuty[i]
        minuta_wejscia = i == wejscie.minuta
        otwarcie, najgorsza, najlepsza = m.wyjscie[kier]

        if not minuta_wejscia:
            przez_luke = przez_luke or m.luka_przed
            koszt_swap += otwarte * m.noce * swap
            # Several levels can become known in missing minutes; each of them was a new level.
            for poziom in zarzad.poznane(minuty[i - 1].t, m.t, kier):
                stop.zbliz(poziom, POWOD_SL_KROCZACY, Z_SWINGA, m.t)

        warunek_wyjscia, kroczacy = stany.w_chwili(m.t, kier)
        sl, powod_sl, zrodlo_sl = _najblizszy_sl(stop, kroczacy)

        powod = None
        cena = None
        if not minuta_wejscia:
            if _dotyka_straty(kier, otwarcie, sl):
                powod, cena = powod_sl, otwarcie
            elif m.t >= koniec_tygodnia:
                powod, cena = "weekend", otwarcie
            elif m.t >= wejscie_t + limit_czasu:
                powod, cena = "czas", otwarcie
            elif warunek_wyjscia:
                powod, cena = "sygnał wyjścia", otwarcie
        na_otwarciu = powod is not None
        if powod is None and _dotyka_straty(kier, najgorsza, sl):
            powod, cena = powod_sl, sl

        if powod is not None:
            cena -= kier * poslizg
            koszt_poslizg += otwarte * poslizg
        elif not (minuta_wejscia and limitem):
            # The nearer level is reached first; on equal ones the part goes before TP1.
            for co in _kolejnosc(kier, cena_czesci, wejscie.tp1):
                if co == "czesc" and czesc_t is None and _dotyka_zysku(kier, najlepsza, cena_czesci):
                    zamykane = otwarte * zarzad.czesc
                    wynik += zamykane * (cena_czesci - wejscie.cena) * kier
                    koszt_spread += zamykane * m.pol_spreadu
                    otwarte -= zamykane
                    czesc_t = m.t
                if co == "tp1" and wyjscie1_t is None and _dotyka_zysku(kier, najlepsza, wejscie.tp1):
                    if _tp1_zamyka_reszte(wejscie):
                        powod, cena = "TP", wejscie.tp1
                        break
                    zamykane = otwarte * zlecenie["udzial1"]
                    wynik += zamykane * (wejscie.tp1 - wejscie.cena) * kier
                    koszt_spread += zamykane * m.pol_spreadu
                    otwarte -= zamykane
                    wyjscie1_t = m.t
            if wyjscie1_t is not None and _dotyka_zysku(kier, najlepsza, wejscie.tp2):
                powod, cena = "TP", wejscie.tp2

            # Moved only after this minute was settled, so the new stop works from the next one.
            # On equal levels the first one keeps its reason: TP1 is settled before the end of the minute.
            if wyjscie1_t is not None and zlecenie.get("na_zero", False):
                stop.zbliz(wejscie.cena, POWOD_SL, Z_NA_ZERO, m.t)
            if zarzad.prog_wejscia is not None:
                prog = wejscie.cena + kier * zarzad.prog_wejscia * ryzyko
                if _dotyka_zysku(kier, najlepsza, prog):
                    poziom = wejscie.cena + kier * zarzad.zapas
                    stop.zbliz(poziom, POWOD_SL_WEJSCIE, Z_WEJSCIA, m.t)
            if zarzad.kroczacy is not None:
                poziom = najlepsza - kier * zarzad.kroczacy * ryzyko
                if _dotyka_zysku(kier, poziom, wejscie.cena):
                    stop.zbliz(poziom, POWOD_SL_KROCZACY, Z_KROCZACEGO, m.t)

        if powod is not None:
            wynik += otwarte * (cena - wejscie.cena) * kier
            koszt_spread += otwarte * m.pol_spreadu
            transakcja = {
                "zlecenie": wejscie.numer,
                "wejscie_t": wejscie_t,
                "wejscie": wejscie.cena,
                "sl": wejscie.sl,
                "tp1": wejscie.tp1,
                "tp2": wejscie.tp2,
                "limitem": limitem,
                "czesc_t": czesc_t,
                "czesc": None if czesc_t is None else cena_czesci,
                "wyjscie1_t": wyjscie1_t,
                "wyjscie_t": m.t,
                "wyjscie": cena,
                "powod": powod,
                "r": (wynik - koszt_swap) / ryzyko,
                "koszt_spread": koszt_spread / ryzyko,
                "koszt_poslizg": koszt_poslizg / ryzyko,
                "koszt_swap": koszt_swap / ryzyko,
                "przez_luke": przez_luke,
                "na_otwarciu": na_otwarciu,
                "zrodlo_sl": zrodlo_sl if powod == powod_sl else None,
                "sl_przesuniety_t": stop.przesuniety_t,
            }
            return transakcja, i - 1 if na_otwarciu else i
    return None, len(minuty)


def _kolejnosc(kier, cena_czesci, tp1):
    if cena_czesci is None:
        return () if tp1 is None else ("tp1",)
    if tp1 is None:
        return ("czesc",)
    return ("tp1", "czesc") if kier * (cena_czesci - tp1) > TOLERANCJA else ("czesc", "tp1")


def _tp1_zamyka_reszte(wejscie):
    return wejscie.tp2 is None or wejscie.zlecenie["udzial1"] >= 1


def _cena_czesci(wejscie, zarzad, ryzyko):
    """Cena, po której zamyka się część, albo None, gdy to nigdy nie nastąpi."""
    if zarzad.prog_czesci is None:
        return None
    kier = wejscie.zlecenie["kier"]
    cena = wejscie.cena + kier * zarzad.prog_czesci * ryzyko
    ostatni_tp = wejscie.tp1 if _tp1_zamyka_reszte(wejscie) else wejscie.tp2
    # One minute can reach both, and the part is settled first, so the order of prices is checked here.
    if ostatni_tp is not None and kier * (cena - ostatni_tp) > TOLERANCJA:
        return None
    return cena


def _najblizszy_sl(stop, kroczacy):
    """Kroczący z wyjść strategii może się cofać, więc nie zmienia `stop`, tylko go zastępuje."""
    if kroczacy is not None and stop.kier * (kroczacy - stop.poziom) > TOLERANCJA:
        return kroczacy, POWOD_SL_KROCZACY, Z_WYJSC
    return stop.poziom, stop.powod, stop.zrodlo
