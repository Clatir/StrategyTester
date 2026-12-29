"""Settings of the ICT blocks for `test_wiedza.py`: every value of every option at least once."""

WARIANTY: list[tuple[str, dict]] = [
    ("otwarcie", {"min_odejscie": 0.05, "maks_odejscie": 1, "min_sl": 0}),
    ("otwarcie", {"sesja": "tak", "maks_odejscie": 2, "min_sl": 0}),
    ("otwarcie", {"od": "0830", "godzin": 3, "min_sl": 0}),
    ("otwarcie", {"od": "0830", "godzin": 12, "sesja": "tak", "maks_odejscie": 2, "min_sl": 0}),
    ("cisd", {"min_sl": 0}), ("cisd", {"poziom": "ostatnia", "min_sl": 0}), ("cisd", {"min_serii": 2, "okno": 60, "korpus": 0.5}),
    ("cisd", {"wejscie": "poziom", "min_sl": 0}), ("cisd", {"wejscie": "poziom", "poziom": "ostatnia", "waznosc": 100, "okno": 5}),
    ("cisd", {"cel": "plynnosc", "min_rr": 1, "min_sl": 0}), ("cisd", {"cel": "plynnosc", "wejscie": "poziom", "min_rr": 1, "min_sl": 0}),
]  # fmt: skip
