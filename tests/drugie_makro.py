"""Second, slow version of the rate and COT rules, written only from the words of `docs/runda-3.md`.

It exists to expose mistakes in the first version, so it imports nothing from `tester`.
"""

from datetime import date, datetime, timedelta
from math import fsum, sqrt
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
DAY = 86400
TOLERANCE = 1e-9

RATE_MAX_AGE_DAYS = 12
REPORT_MAX_AGE_DAYS = 21
REPORT_MIN_GAP_DAYS = 4
USUAL_MOVE_CANDLES = 252
USUAL_MOVE_MIN_CHANGES = 126

AGREEMENT = ("wiekszosc", "wszystkie", "sredni", "dlugi")
AGAINST, WITH = "przeciw", "za"

# First and last date of the delayed reports, and the day all of them count as known.
SUSPENSIONS = (
    (date(2013, 10, 1), date(2013, 11, 5), date(2013, 11, 12)),
    (date(2018, 12, 24), date(2019, 3, 5), date(2019, 3, 11)),
    (date(2023, 1, 31), date(2023, 3, 14), date(2023, 3, 27)),
    (date(2025, 9, 30), date(2026, 1, 13), date(2026, 1, 26)),
    (date(2010, 2, 9), date(2010, 2, 9), date(2010, 2, 17)),
    (date(2012, 11, 27), date(2012, 11, 27), date(2012, 12, 5)),
    (date(2014, 2, 11), date(2014, 2, 11), date(2014, 2, 18)),
    (date(2014, 12, 23), date(2014, 12, 23), date(2014, 12, 30)),
    (date(2015, 12, 22), date(2015, 12, 22), date(2015, 12, 29)),
    (date(2021, 12, 28), date(2021, 12, 28), date(2022, 1, 4)),
    (date(2022, 1, 4), date(2022, 1, 4), date(2022, 1, 11)),
    (date(2024, 12, 31), date(2024, 12, 31), date(2025, 1, 7)),
    (date(2025, 2, 11), date(2025, 2, 11), date(2025, 2, 18)),
)

Szereg = list[tuple[int, int, float]]
Kontekst = tuple[int, int, int | None]


# --- when a number becomes known ---


def _five_pm(day):
    return int(datetime(day.year, day.month, day.day, 17, tzinfo=NY).timestamp())


def znane_stopy(dni):
    """One moment per observation; None for the last one, because its next observation has not come yet."""
    known = []
    for i in range(len(dni)):
        if i + 1 == len(dni):
            known.append(None)
            continue
        day = dni[i + 1] + timedelta(days=1)
        # Business day means Monday to Friday; the document names no holiday calendar.
        while day.weekday() >= 5:
            day += timedelta(days=1)
        known.append(_five_pm(day))
    return known


def znane_cot(dni):
    known = []
    for report in dni:
        # Strictly after the report: one dated on a Monday waits for the Monday a week later.
        day = report + timedelta(days=1)
        while day.weekday() != 0:
            day += timedelta(days=1)
        for first, last, caught_up in SUSPENSIONS:
            if first <= report <= last:
                day = caught_up
        known.append(_five_pm(day))
    return known


# --- shared parts ---


def _equal(a, b):
    return abs(a - b) < TOLERANCE


def _above(a, b):
    return a > b and not _equal(a, b)


def _contexts(moments, directions) -> list[Kontekst]:
    contexts = []
    lasting, since = 0, None
    for moment, d in zip(moments, directions, strict=True):
        if d == lasting:
            continue
        if lasting:
            contexts.append((since, lasting, moment))
        lasting, since = d, moment
    if lasting:
        contexts.append((since, lasting, None))
    return contexts


def _rate_at(szereg, moments):
    """Rate of one currency at every moment, None when nothing is known or it is too old."""
    by_known = sorted(szereg, key=lambda row: (row[1], row[0]))
    out = []
    taken, newest = 0, None
    for moment in moments:
        while taken < len(by_known) and by_known[taken][1] <= moment:
            row = by_known[taken]
            if newest is None or row[0] >= newest[0]:
                newest = row
            taken += 1
        # Age runs from the day the rate is about, not from the day it became known.
        if newest is None or moment - newest[0] > RATE_MAX_AGE_DAYS * DAY:
            out.append(None)
        else:
            out.append(float(newest[2]))
    return out


def _rate_differences(para, moments, stopy):
    first, second = para[:3], para[3:]
    if not stopy.get(first) or not stopy.get(second):
        return [None] * len(moments)
    a = _rate_at(stopy[first], moments)
    b = _rate_at(stopy[second], moments)
    return [None if x is None or y is None else x - y for x, y in zip(a, b, strict=True)]


def _change(values, i, n):
    """Change over the last `n` candles, each end as it was known on its own candle."""
    if i < n or values[i] is None or values[i - n] is None:
        return None
    return values[i] - values[i - n]


# --- change of the rate difference ---


def _direction(votes, zgodnosc):
    """`votes`: short, middle and long window; None where the window has no value at one of its ends."""
    if zgodnosc == "sredni":
        votes = votes[1:2]
    elif zgodnosc == "dlugi":
        votes = votes[2:3]
    if None in votes:
        return 0
    if zgodnosc == "wszystkie":
        if all(v == 1 for v in votes):
            return 1
        return -1 if all(v == -1 for v in votes) else 0
    # "Majority" is more votes for than against, so one vote and two zeros give a direction.
    up, down = votes.count(1), votes.count(-1)
    return 1 if up > down else -1 if down > up else 0


def zmiana_stop(para, znane, stopy, okna, zgodnosc):
    if zgodnosc not in AGREEMENT:
        raise ValueError(f"zgodnosc: {zgodnosc!r}, allowed: {AGREEMENT}")
    if len(okna) != 3:
        raise ValueError("okna: short, middle and long window")
    moments = [int(t) for t in znane]
    diff = _rate_differences(para, moments, stopy)
    directions = []
    for i in range(len(moments)):
        votes = []
        for n in okna:
            change = _change(diff, i, n)
            if change is None:
                votes.append(None)
            else:
                votes.append(1 if _above(change, 0) else -1 if _above(0, change) else 0)
        directions.append(_direction(votes, zgodnosc))
    return _contexts(moments, directions)


# --- level of the rate difference ---


def poziom_stop(para, znane, stopy, prog):
    if prog < 0:
        raise ValueError(f"prog: {prog!r}, must not be negative")
    moments = [int(t) for t in znane]
    directions = []
    for d in _rate_differences(para, moments, stopy):
        # At a threshold of 0 both conditions hold for equal rates, and the document wants neither.
        if d is None or _equal(d, 0):
            directions.append(0)
        elif not _above(prog, d):
            directions.append(1)
        elif not _above(d, -prog):
            directions.append(-1)
        else:
            directions.append(0)
    return _contexts(moments, directions)


# --- price lagging behind the rates ---


def _usual_move(diff, i, okno):
    """None with too few changes."""
    changes = []
    # Every one of the last 252 candles brings its own change, so the oldest one looks at candle 253.
    for k in range(i - USUAL_MOVE_CANDLES + 1, i + 1):
        change = _change(diff, k, 1) if k >= 1 else None
        if change is not None:
            changes.append(change)
    if len(changes) < USUAL_MOVE_MIN_CHANGES:
        return None
    mean = fsum(changes) / len(changes)
    return sqrt(fsum((x - mean) ** 2 for x in changes) / len(changes)) * sqrt(okno)


def stopy_kurs(para, znane, c, stopy, okno, prog):
    moments = [int(t) for t in znane]
    close = [float(v) for v in c]
    if len(close) != len(moments):
        raise ValueError("znane and c differ in length")
    diff = _rate_differences(para, moments, stopy)
    directions = []
    for i in range(len(moments)):
        d = 0
        change = _change(diff, i, okno)
        usual = _usual_move(diff, i, okno) if change is not None else None
        if usual is not None:
            needed = prog * usual
            if _above(change, needed) and not _above(close[i], close[i - okno]):
                d = 1
            elif _above(-change, needed) and not _above(close[i - okno], close[i]):
                d = -1
        directions.append(d)
    return _contexts(moments, directions)


# --- positions of large traders ---


def _pair_reports(para, pozycje):
    """(day, known, position of the pair) for the days both currencies have, too frequent reports left out."""
    first, second = para[:3], para[3:]
    sides = []
    for w in (first, second):
        if w == "USD":
            continue
        if not pozycje.get(w):
            return []
        sides.append((1 if w == first else -1, {int(r[0]): r for r in pozycje[w]}))
    if not sides:
        return []
    common = set(sides[0][1])
    for _, rows in sides[1:]:
        common &= set(rows)

    reports = []
    for day in sorted(common):
        # The gap is counted from the last report kept, a skipped one is as if it never came out.
        if reports and round((day - reports[-1][0]) / DAY) < REPORT_MIN_GAP_DAYS:
            continue
        known = max(int(rows[day][1]) for _, rows in sides)
        value = sum(sign * float(rows[day][2]) for sign, rows in sides)
        reports.append((day, known, value))
    return reports


def _crowd(values, skrajne):
    """+1 the crowd has bought, -1 it has sold, 0 neither or both; the last value is the present one."""
    now = values[-1]
    higher = sum(1 for v in values if _above(v, now))
    lower = sum(1 for v in values if _above(now, v))
    # Multiplied out, because a share like 10/100 against 0.1 would hang on rounding.
    bought = higher * 100 < skrajne * len(values)
    sold = lower * 100 < skrajne * len(values)
    return int(bought) - int(sold)


def cot(para, znane, pozycje, raporty, skrajne, strona):
    if strona not in (AGAINST, WITH):
        raise ValueError(f"strona: {strona!r}, allowed: {(AGAINST, WITH)}")
    moments = [int(t) for t in znane]
    reports = _pair_reports(para, pozycje)
    directions = []
    known_before, crowd, newest_day = -1, 0, None
    for moment in moments:
        known = [r for r in reports if r[1] <= moment]
        if len(known) != known_before:
            known_before = len(known)
            newest_day = known[-1][0] if known else None
            crowd = 0
            if len(known) >= raporty:
                crowd = _crowd([r[2] for r in known[-raporty:]], skrajne)
        # Age matters for the present report only, the older ones are there just to compare with.
        if newest_day is None or moment - newest_day > REPORT_MAX_AGE_DAYS * DAY:
            directions.append(0)
        else:
            directions.append(crowd if strona == WITH else -crowd)
    return _contexts(moments, directions)
