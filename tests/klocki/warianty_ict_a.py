"""Settings of the ICT blocks for `test_wiedza.py`: every value of every option at least once."""

# A week gives at most two sweeps of its level, and the hours of Silver Bullet need candles of at most M30.
# Both are cut again in test_ict_rozszerzenia.py, on longer data and on shorter candles.
WARIANTY: list[tuple[str, dict]] = [
    ("wymiatanie", {"zrodlo": "londyn", "min_sl": 0}),
    ("wymiatanie", {"zrodlo": "tydzien", "min_sl": 0, "maks_gl": 5, "swiec": 50}),
    ("wymiatanie", {"zrodlo": "tydzien", "powrot": "cena", "min_sl": 0, "maks_gl": 5}),
    ("wymiatanie", {"zrodlo": "tydzien", "cel": "zakres", "min_sl": 0, "maks_gl": 5, "swiec": 50}),
    ("wymiatanie", {"zrodlo": "swieca", "cel": "zakres", "odch": -0.5, "min_rr": 0.5, "min_sl": 0}),
    ("wymiatanie", {"zrodlo": "asia", "cel": "zakres", "odch": 1, "powrot": "cena", "min_sl": 0}),
    ("wymiatanie", {"powrot": "nastepny_dzien", "cel": "zakres", "min_gl": 0, "min_sl": 0, "maks_gl": 5}),
    ("luka", {"powstanie": "sb"}),
    ("luka", {"powstanie": "sb_pierwsza"}),
    ("luka", {"rodzaj": "odwrocona", "wejscie": "przebicie", "korpus": 0.5}),
    ("luka", {"cel": "plynnosc", "min_rr": 1, "korpus": 0.5, "min_sl": 0}),
    ("luka", {"rodzaj": "odwrocona", "wejscie": "przebicie", "korpus": 0.5, "cel": "plynnosc", "min_rr": 1}),
]
