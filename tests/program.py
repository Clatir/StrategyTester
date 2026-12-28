"""The local program for tests: a client, waiting for a job, and small results made by hand."""

import json
import time
from copy import deepcopy

from fastapi.testclient import TestClient

from tester.strategia import wczytaj
from tester.web.api import utworz

PROSTA = {
    "nazwa": "Zażółć: średnie 1", "uzasadnienie": "Test programu.",
    "kontekst": [{"klocek": "trend", "interwal": "H4", "ustawienia": {"szybka": 5, "wolna": 20}}],
    "sygnal": {"klocek": "przeciecie", "interwal": "H1", "ustawienia": {"szybka": 5, "wolna": 20}},
    "potwierdzenie": [], "waznosc": {"swiece": 1, "interwal": "H1"}, "warianty": [{"sygnal.ustawienia.wolna": 40}],
}  # fmt: skip


def klient(probny=False, **k) -> TestClient:
    return TestClient(
        utworz(probny=probny, **k),
        "http://127.0.0.1",
        headers={"X-Tester": "1"},
        raise_server_exceptions=False,
    )


def czekaj(k, sekundy=400):  # a busy machine counts slowly
    koniec = time.monotonic() + sekundy
    while time.monotonic() < koniec:
        s = k.get("/api/stan").json()["praca"]
        if s["stan"] != "trwa":
            return s
        time.sleep(0.1)
    raise TimeoutError


def ustaw_foldery(m, f) -> None:
    for co in ("WYNIKI", "DANE", "STRATEGIE"):
        m.setenv(f"TESTER_{co}", str(f / co.lower()))


def zasady(wolna=20, nazwa=PROSTA["nazwa"]) -> dict:
    d = deepcopy(PROSTA) | {"nazwa": nazwa, "warianty": []}
    d["sygnal"]["ustawienia"]["wolna"] = wolna
    return wczytaj(d).slownik()


def maly_wynik(*pary_p, dane="syntetyczne", n=120, od=1325462400, **reszta) -> dict:
    """A complete result with one made-up trade per count. `pary_p`: (slow average, p) of each strategy."""
    t = {
        "para": "EURUSD", "kier": 1, "sygnal_t": od + 3600, "wejscie_t": od + 7200, "wejscie": 1.1, "sl": 1.09, "tp1": None, "tp2": 1.12,
        "wyjscie1_t": 0, "wyjscie_t": od + 10800, "wyjscie": 1.12, "powod": "TP", "r": 2.0, "koszt_spread": 0.1, "koszt_poslizg": 0.0,
        "koszt_swap": 0.0, "wariant": 0,
        "warunki": [{"rola": "sygnal", "klocek": "przeciecie", "interwal": "H1", "znane": od + 3600, "punkty": [["x", od, 1.1]], "strefa": None}],
    }  # fmt: skip
    strategie = []
    for wolna, p in pary_p:
        d = zasady(wolna, f"Strategia {wolna}")
        strategie.append({
            "nazwa": d["nazwa"], "definicja": d, "opis": "opis", "n": n, "srednia": 0.1, "suma": 12.0, "trafne": 0.5, "obsuniecie": 3.0,
            "przedzial": {"srednia": 0.1, "od": 0.0, "do": 0.2, "p": p}, "dsr": 0.5, "p_holm": p, "werdykt": "Brak przewagi", "powody": ["powód"],
            "losowe": {"lepsza_od": 0.7, "srednia": 0.0}, "koszty": {"razy_1_5": 0.0, "srednio_w_r": None},
            "okna": [{"od": od, "do": od + 86400 * 400, "wariant": 0, "opis": "bez zmian", "n": n, "srednia": 0.1}],
            "warianty": [{"opis": "bez zmian", "definicja": d, "n": n, "srednia": 0.1, "odrzucone": {}, "lejek": {}, "otwarte": 0}],
            "podzial": {}, "wklad": [], "koncowy": 0, "transakcje": [t] * n,
        })  # fmt: skip
    return json.loads(json.dumps({
        "strategie": strategie, "zakres": {"pary": ["EURUSD"], "od": od, "do": od + 86400 * 400}, "okna": [[od, od + 86400 * 400]],
        "dane": dane, "proby": 1, "kod": "k", "metoda": "m", "ile_losowych": 50, "ziarno": 1, "rodzina": 1,
        "koszty": {"spread": {"EURUSD": 1.0}, "poslizg": 0.2, "swap": 0.5, "mnoznik_1700": 3.0, "wykres": "bid"},
        **reszta,
    }))  # fmt: skip
