"""Second, slow version of `sila_walut` and `smt`, written only from the words of `docs/runda-2.md`.

It exists to expose mistakes in the first version, so it imports nothing from `tester`.
"""

from bisect import bisect_left, bisect_right
from datetime import datetime
from functools import cache
from itertools import pairwise
from math import log
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
TOLERANCE = 1e-9
SL_PIPS = 2

BASKET_PAIRS = ("EURUSD", "AUDUSD", "USDCHF", "EURGBP")
BASKET = ("EUR", "AUD", "CHF", "GBP", "USD")

# Traded pair -> (partner, +1 moves the same way / -1 the opposite way).
PARTNERS = {
    "AUDUSD": ("EURUSD", 1),
    "EURAUD": ("AUDUSD", -1),
    "EURGBP": ("EURUSD", 1),
    "EURUSD": ("USDCHF", -1),
    "USDCHF": ("EURUSD", -1),
    "USDCAD": ("AUDUSD", -1),
    "USDJPY": ("USDCHF", 1),
    "XAUUSD": ("EURUSD", 1),
}

AGREEMENT = ("wiekszosc", "wszystkie", "sredni", "dlugi")
EITHER, TRADED_ONLY = "obie", "ta"


def _pip(para):
    # Gold gets the general pip too, which makes its 2 pips 0.0002 USD.
    return 0.01 if para.endswith("JPY") else 0.0001


def _above(a, b):
    return a - b > TOLERANCE


# --- strength of both currencies ---


def _log_values(para, closes):
    """Log price in dollars of every currency needed, from the last known closes of the pairs."""
    v = {
        "USD": 0.0,
        "EUR": log(closes["EURUSD"]),
        "AUD": log(closes["AUDUSD"]),
        "CHF": -log(closes["USDCHF"]),
        "GBP": log(closes["EURUSD"]) - log(closes["EURGBP"]),
    }
    first, second = para[:3], para[3:]
    if first not in v and second not in v:
        raise ValueError(f"{para}: neither currency has a price in dollars")
    if first not in v:
        v[first] = v[second] + log(closes[para])
    elif second not in v:
        v[second] = v[first] - log(closes[para])
    return v


def _values_at(para, swiece, moment):
    """None when any of the pairs has no closed candle yet."""
    closes = {}
    for p in {*BASKET_PAIRS, para}:
        # No age limit, a pair that stopped quoting keeps its last close.
        i = bisect_right(swiece[p].znane, moment) - 1
        if i < 0:
            return None
        closes[p] = float(swiece[p].c[i])
    return _log_values(para, closes)


def _vote(para, now, before):
    change = {w: now[w] - before[w] for w in now}
    first, second = para[:3], para[3:]
    # The dollar belongs to the basket: its change is 0 and it still counts in the mean.
    others = [change[w] for w in BASKET if w not in (first, second)]
    rest = sum(others) / len(others)
    if _above(change[first], rest) and _above(rest, change[second]):
        return 1
    if _above(rest, change[first]) and _above(change[second], rest):
        return -1
    return 0


def _direction(votes, zgodnosc):
    """`votes`: short, middle and long window; None where the window has no price at its start."""
    if zgodnosc == "sredni":
        votes = votes[1:2]
    elif zgodnosc == "dlugi":
        votes = votes[2:3]
    # A window without history silences all three, as in `momentum`; it is not a vote of 0.
    if None in votes:
        return 0
    # The formula wins over the word "majority", so one vote against two zeros is enough.
    need = 3 if zgodnosc == "wszystkie" else 1
    if sum(votes) >= need:
        return 1
    if sum(votes) <= -need:
        return -1
    return 0


def sila_walut(para, swiece, okna, zgodnosc):
    """List of (known, direction, invalid from or None)."""
    if zgodnosc not in AGREEMENT:
        raise ValueError(f"zgodnosc: {zgodnosc!r}, allowed: {AGREEMENT}")
    if len(okna) != 3:
        raise ValueError("okna: short, middle and long window")
    moments = [int(t) for t in swiece[para].znane]
    values = [_values_at(para, swiece, t) for t in moments]

    contexts = []
    lasting, since = 0, None
    for i, moment in enumerate(moments):
        votes = []
        for n in okna:
            known = i >= n and values[i] is not None and values[i - n] is not None
            votes.append(_vote(para, values[i], values[i - n]) if known else None)
        d = _direction(votes, zgodnosc)
        if d == lasting:
            continue
        if lasting:
            contexts.append((since, lasting, moment))
        lasting, since = d, moment
    if lasting:
        contexts.append((since, lasting, None))
    return contexts


# --- divergence between pairs ---


@cache
def _wide_spread(minute):
    clock = datetime.fromtimestamp(minute, NY)
    return (16, 45) <= (clock.hour, clock.minute) < (18, 0)


def _clean(s, minutes, prices):
    """Highest price of every candle without the minutes 16:45-18:00 New York; None when no other is left."""
    best = [None] * len(s.t)
    candle = 0
    for minute, price in zip(minutes, prices, strict=True):
        while candle < len(s.t) and s.znane[candle] <= minute:
            candle += 1
        if candle == len(s.t):
            break
        if minute >= s.t[candle] and not _wide_spread(minute):
            best[candle] = price if best[candle] is None else max(best[candle], price)
    return best


def _swing_highs(x, half):
    return [
        i
        for i in range(half, len(x) - half)
        if all(not _above(x[i - k], x[i]) and _above(x[i], x[i + k]) for k in range(1, half + 1))
    ]


def _highest_between(t, znane, x, start, end):
    """Highest price of the candles inside [start, end], None when there are none."""
    inside = [v for v in x[bisect_left(t, start) : bisect_right(znane, end)] if v is not None]
    return max(inside, default=None)


def _expiry(s, close, far, confirmed, aktywne):
    # The count begins with the first candle after the signal is known, not after the peak.
    last = confirmed + aktywne
    for k in range(confirmed + 1, min(last, len(close) - 1) + 1):
        if _above(close[k], far) or k == last:
            return int(s.znane[k])
    # The candle that would end it has not closed yet.
    return None


def _one_side(para, swiece, minuty, okno, kto, aktywne, swing, side):
    """Short (side -1) in the words of the document; long is the same on prices turned upside down."""
    partner, same = PARTNERS[para]
    s, q = swiece[para], swiece[partner]

    def highs(p, up):
        m = minuty[p]
        return _clean(swiece[p], m.t.tolist(), m.h.tolist() if up else [-v for v in m.l.tolist()])

    own = highs(para, side == -1)
    close = [-side * float(v) for v in s.c]
    # A partner that moves the opposite way answers a high with a low, so its prices are turned over.
    other = highs(partner, side * same == -1)
    half = swing // 2
    # A candle made only of skipped minutes takes no part in a swing, but it still counts as time.
    left = [i for i, v in enumerate(own) if v is not None]

    signals = []
    peaks = _swing_highs([own[i] for i in left], half)
    for peak_before, peak_new in pairwise(peaks):
        before, new = left[peak_before], left[peak_new]
        # Distance from peak to peak, `okno` itself still allowed; an older peak is not replaced.
        if new - before > okno:
            continue
        # The time runs without a break from the open of the first candle to the close of the last.
        # One partner candle in that time is enough; with none the peaks cannot be compared.
        partner_before, partner_new = (
            _highest_between(q.t, q.znane, other, s.t[left[k - half]], s.znane[left[k + half]])
            for k in (peak_before, peak_new)
        )
        if partner_before is None or partner_new is None:
            continue
        own_higher = _above(own[new], own[before])
        partner_higher = _above(partner_new, partner_before)
        if own_higher == partner_higher or (kto == TRADED_ONLY and not own_higher):
            continue
        far = max(own[new], own[before])
        confirmed = left[peak_new + half]
        if _above(close[confirmed], far + SL_PIPS * _pip(para)):
            continue  # price is beyond the stop before anyone could act on the signal
        signals.append((
            int(s.znane[confirmed]), side, _expiry(s, close, far, confirmed, aktywne),
            -side * (far + SL_PIPS * _pip(para)), -side * own[new], -side * own[before],
        ))  # fmt: skip
    return signals


def smt(para, swiece, minuty, okno, kto, aktywne, swing=5):
    """List of (known, direction, invalid from or None, SL, new swing, earlier swing)."""
    if kto not in (EITHER, TRADED_ONLY):
        raise ValueError(f"kto: {kto!r}, allowed: {(EITHER, TRADED_ONLY)}")
    if para not in PARTNERS:
        raise ValueError(f"{para}: no partner in the list")
    # A newer signal does not end an older one, also of the opposite direction.
    signals = [
        x for side in (-1, 1) for x in _one_side(para, swiece, minuty, okno, kto, aktywne, swing, side)
    ]
    return sorted(signals, key=lambda x: (x[0], x[1]))
