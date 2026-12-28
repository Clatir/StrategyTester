"""Second version of the ICT blocks: slow, written only from `docs/moduly/ict.md`.

It exists to catch mistakes in the main blocks, so it imports nothing from `tester`. What the document
takes for granted (swings, ATR, how long a level lives) was read from the events of the older blocks, never
from their code.

Every function takes minutes `(t, o, h, l, c)`, candles of one interval (dicts with `t`, `znane`, `o`,
`h`, `l`, `c`) and settings, with the size of a pip added under `pip`. It returns a list of events:

    znane, kier, limit (None: enter at once), sl, tp (None: twice the risk), od, do, niewazne

The rules are written for long. Short is the same code on prices turned upside down (price → −price), so
that the two sides cannot drift apart.
"""

from bisect import bisect_left, bisect_right
from datetime import datetime, timedelta
from functools import cache
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
EPS = 1e-9
MINUTA = 60
GODZINA = 60 * MINUTA

BUFOR = 0.1
MAKS_BLOK = 1.0
LUKA_W_UKLADZIE = 0.25
WAZNE_PO_ZAMKNIECIU = 120
POWROT_PIPSY = 5
CEL_DNI = 28
MIN_MINUT_SESJI = 120
MIN_DOB_TYGODNIA = 3
MIN_WIEK_SKRAJU = 4
MAKS_PRZERWA = 30 * MINUTA
MAKS_SPOZNIENIE = 5 * MINUTA
OKNA_SB = (3, 10, 14)


# --- clock ---


@cache
def _ny(t):
    return datetime.fromtimestamp(t, NY)


def _chwila(dzien, godzina, minuta=0):
    return int(datetime(dzien.year, dzien.month, dzien.day, godzina, minuta, tzinfo=NY).timestamp())


@cache
def _szeroki_spread(t):
    x = _ny(t)
    return 16 * 60 + 45 <= x.hour * 60 + x.minute < 18 * 60


@cache
def _doba(t):
    """Trading day of a moment. Seven hours on, the day from 17:00 to 17:00 is a calendar day."""
    return (_ny(t).replace(tzinfo=None) + timedelta(hours=7)).date()


def _poczatek_doby(doba):
    return _chwila(doba - timedelta(days=1), 17)


@cache
def _dodaj_rynek(t, minut):
    """`t` moved by minutes of open market: from Friday 17:00 to Sunday 17:00 the clock stands."""
    x = _ny(t).replace(tzinfo=None) + timedelta(hours=7)
    while minut > 0:
        sobota = datetime(x.year, x.month, x.day) + timedelta(days=5 - x.weekday())
        if x >= sobota:
            x = sobota + timedelta(days=2)
            continue
        do_konca = int((sobota - x).total_seconds()) // 60
        x += timedelta(minutes=min(minut, do_konca))
        minut -= min(minut, do_konca)
    return int((x - timedelta(hours=7)).replace(tzinfo=NY).timestamp())


# --- one side of the market ---


def _swiece_z_minut(m1, godzin):
    """Candles of 1, 4 or 24 hours, counted from 17:00."""
    kosze = {}
    for m in m1:
        x = _ny(m[0]).replace(tzinfo=None) + timedelta(hours=7)
        kosze.setdefault((x.date(), x.hour // godzin), []).append(m)
    w = []
    for (doba, nr), q in kosze.items():
        od = (datetime(doba.year, doba.month, doba.day) + timedelta(hours=nr * godzin - 7)).replace(tzinfo=NY)
        do = (od.replace(tzinfo=None) + timedelta(hours=godzin)).replace(tzinfo=NY)
        w.append(
            {
                "t": int(od.timestamp()),
                "znane": int(do.timestamp()),
                "o": q[0][1],
                "h": max(m[2] for m in q),
                "l": min(m[3] for m in q),
                "c": q[-1][4],
            }
        )
    return w


class Strona:
    """Prices seen from one side, with what the rules need about every candle."""

    def __init__(self, m1, swiece, kier):
        self.m1 = m1 if kier > 0 else [(t, -o, -l, -h, -c) for t, o, h, l, c in m1]
        self.mt = [m[0] for m in m1]
        self.spokojne = [m for m in self.m1 if not _szeroki_spread(m[0])]
        self.st = [m[0] for m in self.spokojne]
        self.s = self._przygotuj(swiece, kier)
        self.znane = [x["znane"] for x in self.s]
        self.minut = (swiece[0]["znane"] - swiece[0]["t"]) // 60 if swiece else 0
        self.atr = _atr(self.s)
        self._wyzsze = {}
        self._m1, self._kier = m1, kier

    def _przygotuj(self, swiece, kier):
        w = []
        for x in swiece:
            y = dict(x) if kier > 0 else {**x, "o": -x["o"], "h": -x["l"], "l": -x["h"], "c": -x["c"]}
            q = self.minuty(x["t"], x["znane"])
            y["hs"], y["hs_t"] = _szczyt(q)
            y["ls"], y["ls_t"] = _dolek(q)
            w.append(y)
        return w

    def minuty(self, od, do):
        """Calm minutes that start in [od, do)."""
        return self.spokojne[bisect_left(self.st, od) : bisect_left(self.st, do)]

    def wyzszy(self, godzin):
        """The same side in candles of 1, 4 or 24 hours."""
        if godzin not in self._wyzsze:
            swiece = _swiece_z_minut(self._m1, godzin)
            self._wyzsze[godzin] = Strona(self._m1, swiece, self._kier)
        return self._wyzsze[godzin]

    def atr_doby(self, chwila):
        """ATR(14) of the last day closed by then."""
        d = self.wyzszy(24)
        i = bisect_right(d.znane, chwila) - 1
        return d.atr[i] if i >= 0 else None


def _szczyt(minuty):
    if not minuty:
        return None, None
    h = max(m[2] for m in minuty)
    return h, max(m[0] for m in minuty if m[2] == h)


def _dolek(minuty):
    if not minuty:
        return None, None
    d = min(m[3] for m in minuty)
    return d, max(m[0] for m in minuty if m[3] == d)


def _atr(s):
    w, zakresy = [None] * len(s), []
    for i, x in enumerate(s):
        poprzednie = s[i - 1]["c"] if i else x["o"]
        zakresy.append(max(x["h"], poprzednie) - min(x["l"], poprzednie) if i else x["h"] - x["l"])
        if i == 13:
            w[i] = sum(zakresy) / 14
        elif i > 13:
            w[i] = (w[i - 1] * 13 + zakresy[i]) / 14
    return w


_strony = {}


def _obie(m1, swiece, p, szukaj):
    """Runs the long rules on both sides and turns the short events back."""
    klucz = id(m1), id(swiece)
    if klucz not in _strony:
        # The lists are kept with the result: an id may be given again to a list that came later.
        strony = {k: Strona(m1, swiece, k) for k in (1, -1)}
        strony[1].druga, strony[-1].druga = strony[-1], strony[1]
        _strony[klucz] = m1, swiece, strony
    w = []
    for kier, r in _strony[klucz][2].items():
        w += [{**(x if kier > 0 else _odbij(x)), "kier": kier} for x in szukaj(r, p)]
    return sorted(w, key=lambda x: (x["znane"], -x["kier"]))


def _odbij(x):
    ceny = {k: None if x[k] is None else -x[k] for k in ("limit", "sl", "tp")}
    return {**x, **ceny, "od": -x["do"], "do": -x["od"]}


# --- shared rules ---


def _wzrostowa(x):
    return x["c"] - x["o"] > EPS


def _spadkowa(x):
    return x["o"] - x["c"] > EPS


def _korpus(r, i, prog):
    """Is the body long enough, measured with the ATR known before the candle? With 0 also no body at all."""
    a = r.atr[i - 1] if i > 0 else None
    return a is not None and r.s[i]["c"] - r.s[i]["o"] >= prog * a - EPS


def _do_zamkniecia_pod(r, od, poziom, granica):
    """Moment of the first close below the level among candles from `od` on, `granica` at the latest."""
    for x in r.s[od:]:
        if x["znane"] >= granica:
            break
        if x["c"] < poziom - EPS:
            return x["znane"]
    return granica


def _dotyk(r, od, do, poziom):
    """First calm minute from `od` on, started before `do`, that comes down to the level."""
    return next((m for m in r.minuty(od, do) if m[3] <= poziom + EPS), None)


def _ryzyko_ok(r, p, wejscie, sl):
    return wejscie - sl > EPS and wejscie - sl >= p["min_sl"] * p["pip"] - EPS


def _swingi(r, pol, pole):
    """Swing highs (`hs`) or lows (`ls`): candle, candle that confirms it."""
    ix = [k for k, x in enumerate(r.s) if x[pole] is not None]
    v = [r.s[k][pole] if pole == "hs" else -r.s[k][pole] for k in ix]
    return [
        (ix[a], ix[a + pol])
        for a in range(pol, len(ix) - pol)
        if all(v[a] > v[a + k] + EPS and v[a] >= v[a - k] - EPS for k in range(1, pol + 1))
    ]


def _cel_na_plynnosci(r, chwila, wejscie, sl, min_rr):
    """Nearest day high or H4 swing high of the last weeks that no calm minute has passed since."""
    dni, h4 = r.wyzszy(24), r.wyzszy(4)
    cele = [(x["hs"], x["znane"]) for x in dni.s if x["hs"] is not None]
    cele += [(h4.s[a]["hs"], h4.s[b]["znane"]) for a, b in _swingi(h4, 2, "hs")]
    for poziom, znane in sorted(cele):
        if not chwila - CEL_DNI * 24 * GODZINA <= znane <= chwila:
            continue
        if poziom - wejscie < min_rr * (wejscie - sl) - EPS:
            continue
        # A minute is known when it closes.
        if all(m[2] <= poziom + EPS for m in r.minuty(znane, chwila - MINUTA + 1)):
            return poziom
    return None


def _z_celem(r, p, x, wejscie):
    """The event with its TP, or None when there is no price to aim at."""
    if p["cel"] == "ryzyko":
        return {**x, "tp": None}
    # With an order at a level the target is chosen before the minute that fills it.
    chwila = x["znane"] - (MINUTA if x["limit"] is not None else 0)
    tp = _cel_na_plynnosci(r, chwila, wejscie, x["sl"], p["min_rr"])
    return None if tp is None else {**x, "tp": tp}


def _powrot_do_strefy(r, p, znany, od_swiecy, do, strefa, limit, sl):
    """Order at `limit` that waits from `znany` until a close beyond the far edge of the zone."""
    niewazne = _do_zamkniecia_pod(r, od_swiecy, strefa[0], do)
    m = _dotyk(r, znany, niewazne, limit)
    if m is None or not _ryzyko_ok(r, p, limit, sl):
        return None
    x = {"znane": m[0] + MINUTA, "limit": limit, "sl": sl, "od": strefa[0], "do": strefa[1]}
    return _z_celem(r, p, {**x, "niewazne": niewazne}, limit)


def _przelamania(r, p):
    """Market structure shifts: breaking candle b, high H on candle j, low L on candle e."""
    s, w = r.s, []
    szczyty = _swingi(r, p["swing"] // 2, "hs")
    for b in range(1, len(s)):
        if s[b]["ls"] is None or not _korpus(r, b, p["korpus"]):
            continue
        okno = [k for k in range(max(0, b - p["okno"]), b + 1) if s[k]["ls"] is not None]
        dno = min(s[k]["ls"] for k in okno)
        e = max(k for k in okno if s[k]["ls"] <= dno + EPS)
        przed = [j for j, potw in szczyty if j < e and s[potw]["znane"] <= s[e]["ls_t"]]
        if not przed:
            continue
        j = przed[-1]
        szczyt = s[j]["hs"]
        if s[b]["c"] <= szczyt + EPS or any(s[k]["c"] > szczyt + EPS for k in range(j + 1, b)):
            continue
        # The candle of the high counts only with the lows that came after the high.
        po_szczycie = [k for k in range(j, b + 1) if s[k]["ls"] is not None and s[k]["ls_t"] > s[j]["hs_t"]]
        if any(s[k]["ls"] < dno - EPS for k in po_szczycie):
            continue
        w.append((b, j, e))
    return w


def _luki(r, korpus, wysokosc):
    """Gaps up: number of the middle candle, bottom, top."""
    s, w = r.s, []
    for i in range(1, len(s) - 1):
        x, y, z = s[i - 1], s[i], s[i + 1]
        if x["znane"] != y["t"] or y["znane"] != z["t"]:
            continue
        if None in (x["hs"], y["hs"], z["ls"]) or not _wzrostowa(y) or not _korpus(r, i, korpus):
            continue
        if z["ls"] - x["hs"] > EPS and z["ls"] - x["hs"] >= wysokosc * r.atr[i - 1] - EPS:
            w.append((i, x["hs"], z["ls"]))
    return w


# --- blocks ---


def otwarcie(m1, swiece, p):
    return _obie(m1, swiece, p, _otwarcie)


def _otwarcie(r, p):
    w = []
    godzina, minuta = (0, 0) if p["od"] == "polnoc" else (8, 30)
    for dzien in sorted({_ny(t).date() for t in r.mt}):
        start = _chwila(dzien, godzina, minuta)
        i = bisect_left(r.mt, start)
        if i == len(r.mt) or r.mt[i] > start + MAKS_SPOZNIENIE:
            continue
        o, atr = r.m1[i][1], r.atr_doby(r.mt[i])
        if atr is None:
            continue
        koniec = _chwila(dzien, 17)
        odejscie = _pierwsze_odejscie(r.minuty(r.mt[i], koniec), o, p["min_odejscie"] * atr)
        if odejscie is None:
            continue
        # Later prices come from the wide spread and the event would end at 17:00 anyway.
        do = min(start + p["godzin"] * GODZINA, _chwila(dzien, 16, 45))
        k = next((k for k, x in enumerate(r.s) if x["znane"] > odejscie and x["c"] > o + EPS), None)
        if k is None or r.s[k]["znane"] > do or r.atr[k] is None:
            continue
        x = r.s[k]
        skraj, _ = _dolek(r.minuty(r.mt[i], x["znane"]))
        if o - skraj > p["maks_odejscie"] * atr + EPS:
            continue
        if p["sesja"] == "tak":
            sesja = _zakres_sesji(r, dzien, "asia" if p["od"] == "polnoc" else "londyn")
            if sesja is None or skraj >= sesja[0] - EPS:
                continue
        sl = skraj - BUFOR * r.atr[k]
        if _ryzyko_ok(r, p, x["c"], sl):
            niewazne = _do_zamkniecia_pod(r, k + 1, skraj, koniec)
            w.append(
                {"znane": x["znane"], "limit": None, "sl": sl, "tp": None, "od": skraj, "do": o}
                | {"niewazne": niewazne}
            )
    return w


def _pierwsze_odejscie(minuty, o, prog):
    """Minute in which the price went far enough down, unless it had gone up first (or in the same one)."""
    for t, _, h, d, _ in minuty:
        w_gore, w_dol = h - o >= prog - EPS, o - d >= prog - EPS
        if w_gore:
            return None
        if w_dol:
            return t
    return None


def _zakres_sesji(r, dzien, ktora):
    """Low, high of the session known in the morning of `dzien`."""
    if ktora == "asia":
        minuty = r.minuty(_chwila(dzien - timedelta(days=1), 20), _chwila(dzien, 0))
    else:
        minuty = r.minuty(_chwila(dzien, 2), _chwila(dzien, 5))
    if len(minuty) < MIN_MINUT_SESJI:
        return None
    return _dolek(minuty)[0], _szczyt(minuty)[0]


def cisd(m1, swiece, p):
    return _obie(m1, swiece, p, _cisd)


def _cisd(r, p):
    s, w = r.s, []
    for i in range(1, len(s)):
        if s[i]["ls"] is None or r.atr[i] is None or not _wzrostowa(s[i]) or not _korpus(r, i, p["korpus"]):
            continue
        okno = [k for k in range(max(0, i - p["okno"]), i + 1) if s[k]["ls"] is not None]
        dolek = min(s[k]["ls"] for k in okno)
        e = max(k for k in okno if s[k]["ls"] <= dolek + EPS)
        r1 = e
        if not _w_serii(s[e]):
            r1 = e - 1
            if r1 < 0 or not _w_serii(s[r1]) or s[r1]["znane"] != s[e]["t"]:
                continue
        if i <= r1:
            continue
        r0 = r1
        while r0 > 0 and _w_serii(s[r0 - 1]) and s[r0 - 1]["znane"] == s[r0]["t"]:
            r0 -= 1
        if r1 - r0 + 1 < p["min_serii"]:
            continue
        poziom = s[r0 if p["poziom"] == "pierwsza" else r1]["o"]
        if s[i]["c"] <= poziom + EPS or any(s[k]["c"] > poziom + EPS for k in range(r1 + 1, i)):
            continue
        sl = dolek - BUFOR * r.atr[i]
        znane = s[i]["znane"]
        if p["wejscie"] == "poziom":
            do = _dodaj_rynek(znane, p["waznosc"] * r.minut)
            x = _powrot_do_strefy(r, p, znane, i + 1, do, (dolek, poziom), poziom, sl)
        elif _ryzyko_ok(r, p, s[i]["c"], sl):
            do = _dodaj_rynek(znane, WAZNE_PO_ZAMKNIECIU * r.minut)
            x = {"znane": znane, "limit": None, "sl": sl, "od": dolek, "do": poziom}
            x = _z_celem(r, p, x | {"niewazne": _do_zamkniecia_pod(r, i + 1, dolek, do)}, s[i]["c"])
        else:
            x = None
        if x is not None:
            w.append(x)
    return w


def _w_serii(x):
    return x["ls"] is not None and _spadkowa(x)


def breaker(m1, swiece, p):
    return _obie(m1, swiece, p, _breaker)


def _breaker(r, p):
    s, w = r.s, []
    dolki = _swingi(r, p["swing"] // 2, "ls")
    luki = _luki(r, p["korpus"], LUKA_W_UKLADZIE) if p["luka"] == "tak" else []
    kolor = _wzrostowa if p["swieca"] == "przeciwna" else _spadkowa
    for b, j, e in _przelamania(r, p):
        if r.atr[b] is None:
            continue
        l2 = s[e]["ls"]
        l1 = [s[k]["ls"] for k, potw in dolki if k < j and s[potw]["znane"] <= s[e]["ls_t"]]
        if not l1 or l2 >= l1[-1] - EPS:
            continue
        blok = next(
            (s[k] for k in range(j, max(-1, j - 6), -1) if s[k]["ls"] is not None and kolor(s[k])), None
        )
        if (
            blok is None
            or blok["hs"] - blok["ls"] > MAKS_BLOK * r.atr[b] + EPS
            or s[b]["c"] <= blok["hs"] + EPS
        ):
            continue
        k, strefa, znany = b, (blok["ls"], blok["hs"]), s[b]["znane"]
        if p["luka"] == "tak":
            wspolne = [
                (i, max(dol, blok["ls"]), min(gora, blok["hs"]))
                for i, dol, gora in luki
                if i - 1 >= e and i + 1 <= b + 1
            ]
            pierwsza = next((x for x in wspolne if x[2] - x[1] > EPS), None)
            if pierwsza is None:
                continue
            k = max(b, pierwsza[0] + 1)
            strefa, znany = pierwsza[1:], s[k]["znane"]
        if _dotyk(r, s[b]["znane"], znany, strefa[1]):
            continue
        limit = strefa[1] if p["wejscie"] == "krawedz" else (strefa[0] + strefa[1]) / 2
        sl = (l2 if p["sl"] == "dolek" else blok["ls"]) - BUFOR * r.atr[k]
        do = _dodaj_rynek(znany, p["waznosc"] * r.minut)
        x = _powrot_do_strefy(r, p, znany, b + 1, do, strefa, limit, sl)
        if x is not None:
            w.append(x)
    return w


def ote(m1, swiece, p):
    return _obie(m1, swiece, p, _ote)


def _ote(r, p):
    s, w = r.s, []
    for b, _, e in _przelamania(r, p):
        if r.atr[b] is None:
            continue
        dolek = s[e]["ls"]
        do = _dodaj_rynek(s[b]["znane"], p["waznosc"] * r.minut)
        niewazne = _do_zamkniecia_pod(r, b + 1, dolek, do)
        szczyt, _ = _szczyt(r.minuty(s[e]["ls_t"] + MINUTA, s[b]["znane"]))
        for t, _, h, d, _ in r.minuty(s[b]["znane"], niewazne):
            if szczyt is None:
                # The low was the last calm minute: there is no move yet to measure.
                szczyt = h
                continue
            ruch = szczyt - dolek
            limit = szczyt - p["poziom"] / 100 * ruch
            if d > limit + EPS:
                szczyt = max(szczyt, h)
                continue
            sl = dolek - BUFOR * r.atr[b]
            if _ryzyko_ok(r, p, limit, sl):
                x = {"znane": t + MINUTA, "limit": limit, "sl": sl, "niewazne": niewazne}
                x |= {"od": min(limit, szczyt - 0.79 * ruch), "do": max(limit, szczyt - 0.62 * ruch)}
                if p["cel"] == "ruch":
                    x["tp"] = szczyt + p["odch"] * ruch
                else:
                    x = _z_celem(r, p, x, limit)
                if x is not None:
                    w.append(x)
            break
    return w


def wymiatanie(m1, swiece, p):
    if p["zrodlo"] == "swing" or p["powrot"] == "nastepny_dzien":
        raise NotImplementedError("Second version only for what the ICT models add.")
    return _obie(m1, swiece, p, _wymiatanie)


def _poziomy(r, p):
    """Ranges whose low may be swept: known, until, low, high. A low of None cannot be swept."""
    zrodlo, w = p["zrodlo"], []
    dni = r.wyzszy(24)
    if zrodlo in ("dzien", "n_dni"):
        for i, x in enumerate(dni.s):
            q = dni.s[max(0, i - p["dni"] + 1) : i + 1] if zrodlo == "n_dni" else [x]
            # A day with nothing but the wide spread is a day, but has no range of its own.
            z_cenami = [y for y in q if y["ls"] is not None]
            if not z_cenami or (zrodlo == "n_dni" and len(q) < p["dni"]):
                continue
            dno = min(y["ls"] for y in z_cenami)
            if zrodlo == "n_dni":
                wiek = min(
                    len(q) - k for k, y in enumerate(q) if y["ls"] is not None and y["ls"] <= dno + EPS
                )
                dno = dno if wiek >= MIN_WIEK_SKRAJU else None
            elif p["wczoraj"] == "80_20":
                piata = 0.2 * (x["hs"] - x["ls"])
                dno = dno if x["o"] >= x["hs"] - piata - EPS and x["c"] <= x["ls"] + piata + EPS else None
            w.append((x["znane"], _dodaj_rynek(x["znane"], 24 * 60), dno, max(y["hs"] for y in z_cenami)))
    elif zrodlo == "swieca":
        wyzszy = r.wyzszy(1 if p["poziom_z"] == "H1" else 4)
        for x in wyzszy.s:
            if x["ls"] is not None:
                w.append((x["znane"], _dodaj_rynek(x["znane"], wyzszy.minut), x["ls"], x["hs"]))
    elif zrodlo in ("asia", "londyn"):
        for dzien in sorted({_ny(t).date() for t in r.mt}):
            if zakres := _zakres_sesji(r, dzien, zrodlo):
                w.append((_chwila(dzien, 0 if zrodlo == "asia" else 5), _chwila(dzien, 17), *zakres))
    elif zrodlo == "tydzien":
        tygodnie = {}
        for x in dni.s:
            doba = _doba(x["t"])
            if x["ls"] is not None:
                tygodnie.setdefault(doba - timedelta(days=doba.weekday()), []).append(x)
        for poniedzialek, q in tygodnie.items():
            if len(q) >= MIN_DOB_TYGODNIA:
                znane = _poczatek_doby(poniedzialek + timedelta(days=7))
                piatek = _chwila(poniedzialek + timedelta(days=11), 17)
                w.append((znane, piatek, min(x["ls"] for x in q), max(x["hs"] for x in q)))
    return w


def _wymiatanie(r, p):
    w = []
    for znane, do, dno, szczyt in _poziomy(r, p):
        if dno is None:
            continue
        x = (_powrot_ceny if p["powrot"] == "cena" else _powrot_zamkniecia)(r, p, znane, do, dno)
        if x is None:
            continue
        chwila, wejscie, skraj, k, od_powrotu = x
        # A return candle that swept both ends itself says nothing about the direction.
        swieca = r.minuty(max(znane, od_powrotu), chwila)
        if swieca and _dolek(swieca)[0] < dno - EPS and _szczyt(swieca)[0] > szczyt + EPS:
            continue
        # The depth is judged with what was known when the level appeared, also days later.
        atr = r.atr_doby(znane)
        if atr is None or r.atr[k] is None or dno - skraj > p["maks_gl"] * atr + EPS:
            continue
        sl = skraj - BUFOR * r.atr[k]
        if not _ryzyko_ok(r, p, wejscie, sl):
            continue
        tp = None
        if p["cel"] == "zakres":
            tp = szczyt + p["odch"] * (szczyt - dno)
            if any(m[2] > szczyt + EPS for m in r.minuty(znane, chwila)):
                continue
            if tp - wejscie < p["min_rr"] * (wejscie - sl) - EPS:
                continue
        niewazne = _do_zamkniecia_pod(r, k + 1, skraj, _dodaj_rynek(chwila, p["aktywne"] * 60))
        w.append(
            {"znane": chwila, "limit": None, "sl": sl, "tp": tp, "od": skraj, "do": dno, "niewazne": niewazne}
        )
    return w


def _weszla_z_przerwy(r, minuta, znane, poziom):
    """Did the price show up beyond the level after a break? Then nobody saw it being swept."""
    if minuta[1] >= poziom - EPS:
        return False
    i = bisect_left(r.st, minuta[0])
    return i == 0 or r.st[i - 1] < znane or minuta[0] - r.st[i - 1] > MAKS_PRZERWA


def _powrot_zamkniecia(r, p, znane, do, poziom):
    """Return moment, price, lowest price, candle, start of what is judged as one moment."""
    pierwsza = skraj = None
    for k in range(bisect_right(r.znane, znane), len(r.s)):
        x = r.s[k]
        if x["znane"] > do:
            return None
        minuty = r.minuty(max(znane, x["t"]), x["znane"])
        if not minuty:
            continue
        if pierwsza is None:
            m = next((m for m in minuty if m[3] < poziom - EPS), None)
            if m is None:
                continue
            if _weszla_z_przerwy(r, m, znane, poziom):
                return None
            pierwsza, skraj = k, m[3]
        if k - pierwsza >= p["swiec"]:
            return None
        skraj = min(skraj, _dolek(minuty)[0])
        if x["c"] > poziom + EPS:
            if poziom - skraj < p["min_gl"] * p["pip"] - EPS:
                pierwsza = None
                continue
            return x["znane"], x["c"], skraj, k, x["t"]
    return None


def _powrot_ceny(r, p, znane, do, poziom):
    skraj = poczatek = None
    for m in r.minuty(znane, do):
        if skraj is None:
            if m[3] < poziom - EPS:
                if _weszla_z_przerwy(r, m, znane, poziom):
                    return None
                skraj, poczatek = m[3], m[0]
            # The order of prices inside the first minute is not known.
            continue
        if m[0] - poczatek > 24 * GODZINA:
            return None
        skraj = min(skraj, m[3])
        if m[2] > poziom + POWROT_PIPSY * p["pip"] + EPS:
            if poziom - skraj < p["min_gl"] * p["pip"] - EPS:
                skraj = None
                continue
            chwila = m[0] + MINUTA
            return chwila, m[4], skraj, bisect_right(r.znane, chwila) - 1, chwila
    return None


def luka(m1, swiece, p):
    return _obie(m1, swiece, p, _luka_odwrocona if p["rodzaj"] == "odwrocona" else _luka_zwykla)


def _okno_sb(r, i):
    """Window in which the whole gap was made: its day and hour."""
    s = r.s
    x = _ny(s[i]["t"])
    if x.hour in OKNA_SB and s[i + 1]["znane"] <= _chwila(x.date(), x.hour + 1):
        return x.date(), x.hour
    return None


def _luka_zwykla(r, p):
    s, w, zajete = r.s, [], set()
    for i, dol, gora in _luki(r, p["korpus"], p["wysokosc"]):
        if p["powstanie"] != "zawsze":
            okno = _okno_sb(r, i)
            if okno is None or (p["powstanie"] == "sb_pierwsza" and okno in zajete):
                continue
            zajete.add(okno)
        if r.atr[i + 1] is None:
            continue
        dno = min(x["ls"] for x in s[i - 1 : i + 2]) if p["sl"] == "swiece" else dol
        x = _wejscie_w_luce(r, p, i + 1, (dol, gora), dno - BUFOR * r.atr[i + 1])
        if x is not None:
            w.append(x)
    return w


def _wejscie_w_luce(r, p, k, strefa, sl):
    """Entries into a zone known at the close of candle k."""
    s, znany = r.s, r.s[k]["znane"]
    do = _dodaj_rynek(znany, p["waznosc"] * r.minut)
    if p["wejscie"] != "zamkniecie":
        limit = strefa[1] if p["wejscie"] == "krawedz" else (strefa[0] + strefa[1]) / 2
        return _powrot_do_strefy(r, p, znany, k + 1, do, strefa, limit, sl)
    for q in range(k + 1, len(s)):
        y = s[q]
        if y["znane"] >= do or y["c"] < strefa[0] - EPS:
            return None
        if y["ls"] is not None and y["ls"] <= strefa[1] + EPS and y["c"] > strefa[1] + EPS:
            if not _ryzyko_ok(r, p, y["c"], sl):
                return None
            x = {"znane": y["znane"], "limit": None, "sl": sl, "od": strefa[0], "do": strefa[1]}
            x["niewazne"] = _do_zamkniecia_pod(r, q + 1, strefa[0], do)
            return _z_celem(r, p, x, y["c"])
    return None


def _luka_odwrocona(r, p):
    """Long from a gap down that a close has broken."""
    s, w = r.s, []
    for i, odbity_dol, odbita_gora in _luki(r.druga, p["korpus"], p["wysokosc"]):
        dol, gora = -odbita_gora, -odbity_dol
        do = _dodaj_rynek(s[i + 1]["znane"], p["waznosc"] * r.minut)
        b = next((k for k in range(i + 2, len(s)) if s[k]["c"] > gora + EPS), None)
        if b is None or s[b]["znane"] > do or r.atr[b] is None:
            continue
        dolki = [x["ls"] for x in s[b - 1 : b + 1] if x["ls"] is not None]
        if p["sl"] == "swiece" and not dolki:
            continue
        sl = (min(dolki) if p["sl"] == "swiece" else dol) - BUFOR * r.atr[b]
        if p["wejscie"] == "przebicie":
            # Prices of the wide spread break the gap, but say nothing about who won.
            if s[b]["ls"] is None or not _korpus(r, b, p["korpus"]) or not _ryzyko_ok(r, p, s[b]["c"], sl):
                continue
            x = {"znane": s[b]["znane"], "limit": None, "sl": sl, "od": dol, "do": gora}
            koniec = _dodaj_rynek(s[b]["znane"], p["waznosc"] * r.minut)
            x["niewazne"] = _do_zamkniecia_pod(r, b + 1, dol, koniec)
            x = _z_celem(r, p, x, s[b]["c"])
        else:
            x = _wejscie_w_luce(r, p, b, (dol, gora), sl)
        if x is not None:
            w.append(x)
    return w
