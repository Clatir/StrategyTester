"""Settings of the ICT blocks for `test_wiedza.py`: every value of every option at least once."""

# The random walk of that test makes few of these patterns, so the versions ask for weaker candles.
WARIANTY: list[tuple[str, dict]] = [
    ("breaker", {"luka": "nie", "korpus": 0.5, "min_sl": 0}),
    # At the edge of the zone, where a gap known a candle too early would show.
    ("breaker", {"luka": "tak", "korpus": 0, "min_sl": 0, "wejscie": "krawedz", "okno": 40}),
    ("breaker", {"luka": "nie", "korpus": 0.5, "min_sl": 0, "wejscie": "srodek", "swieca": "z_ruchem", "sl": "blok", "waznosc": 20}),
    ("breaker", {"luka": "nie", "korpus": 0.5, "min_sl": 0, "swing": 3, "cel": "plynnosc", "min_rr": 1}),
    ("ote", {"korpus": 0.5, "min_sl": 0, "odch": 0.27}),
    ("ote", {"korpus": 0.5, "min_sl": 0, "poziom": 50, "swing": 3, "cel": "ryzyko", "waznosc": 48}),
    ("ote", {"korpus": 0.5, "min_sl": 0, "poziom": 85, "okno": 40, "cel": "plynnosc", "min_rr": 1}),
]  # fmt: skip
