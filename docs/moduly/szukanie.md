# Moduł: szukanie (ekran „Automat”)

Pliki: `src/tester/szukanie/` (plan, przesiew, wybór), `web/szukania.py` i `web/szukanie_api.py` (kolejka i API), `static/js/ekrany/automat*.js`. Wspólne typy: `szukanie/umowa.py`.

## Zasada
Program sam układa konfiguracje i liczy wszystkie na wcześniejszych latach (**przesiew**). Najwyżej kilka najlepszych (**finaliści**) przechodzi zwykły pełny test na późniejszych latach (**sprawdzian**). Werdykt wydaje ten sam kod, który ocenia każdy test. Podział lat ustala reguła (`umowa.podziel_lata`), a nie użytkownik. Sejf nie jest otwierany.

## Słowa
`MIARA` = `{"n": int, "srednia": R, "dol": R, "gora": R, "trafnosc": 0–1}`. Przedział jest jak wszędzie w programie (`statystyka.UFNOSC`). Trafność nigdy nie stoi sama.

## Umowa między Pythonem a ekranem
Pola `strategie`, `pary`, `od`, `do`, `koszty`, `ziarno` mają ten sam zapis i tę samą kontrolę co w zwykłym teście (`web/testy.przygotuj`). Czas: sekundy UTC albo dni ISO, tak jak tam.

`ZLECENIE` (POST): `{"strategie": [id] | "wszystkie", "szablon": id, "osie": {klucz osi: [numery wartości]} | null, "limit": {"konfiguracje": int, "minuty": int | null}, "pary": [...] | null, "pary_osobno": bool, "od", "do", "koszty", "ziarno", "finalistow": 1–5}`. Brak pola = domyślne z `GET /api/szukanie`.

| Zapytanie | Odpowiedź |
|---|---|
| `GET /api/szukanie` | `{"szablony": [{"id", "nazwa", "opis", "wlasny": bool}], "domyslne": ZLECENIE, "limity": {"konfiguracje": [500, 2000], "maks": 5000}, "pozycje": [POZYCJA]}`, najnowsze na końcu |
| `POST /api/szukanie/podglad` | `{"konfiguracji", "mozliwych", "nowych_prob", "sekund", "lata": {"przesiew": [od, do], "sprawdzian": [od, do]}, "ostrzezenia": [str], "osie": [{"klucz", "nazwa", "grupa", "wartosci": [str]}]}`; `osie` tylko dla jednej strategii, inaczej `[]` |
| `POST /api/szukanie` | `{"id": str}` |
| `POST /api/szukanie/{id}/wstrzymaj`, `/wznow`, `/ukryj` | `{"ok": true}` |
| `DELETE /api/szukanie/{id}` | tylko pozycja, która jeszcze nie ruszyła |
| `GET /api/szukanie/{id}` | WYNIK, a przed końcem `{"pozycja": POZYCJA}` |
| `GET /api/szukanie/{id}/konfiguracje.csv` | plik |
| `POST /api/szukanie/{id}/zapisz-strategie` z `{"nr"}` | `{"id": id strategii}` |
| `POST /api/szukanie/szablony` z `{"nazwa", "zlecenie": ZLECENIE}`, `DELETE /api/szukanie/szablony/{id}` | `{"id"}` |

`POZYCJA` = `{"id", "nazwa", "stan": "czeka" | "trwa" | "wstrzymane" | "gotowe" | "blad", "etap": str, "policzone": int, "wszystkich": int, "zostalo_s": int | null, "komunikat": str | null, "naglowek": str | null, "kiedy": s}`.

`WYNIK` = `{"format": 1, "id", "nazwa", "kiedy", "dane": "syntetyczne" | "prawdziwe" (jak w wyniku testu), "zlecenie": ZLECENIE, "lata": {...}, "podstawy": [{"id", "nazwa"}], "planowano": int, "policzono": int, "werdykt": {"naglowek": str, "notatka": str | null}, "przypadek": {"p": 0–1, "na_100": int} | null, "finalisci": [FINALISTA], "konfiguracje": {kolumna: [...]}, "kod_zasad", "skroty_danych": {para: str}}`.
`FINALISTA` = `{"nr", "opis", "wynik_id", "wynik_nr", "przesiew": MIARA, "sprawdzian": MIARA, "werdykt": str, "sciagnieta": R, "sasiedzi": {"na_plusie", "wszystkich"}, "lata": {"na_plusie", "wszystkich"}}`.
Kolumny `konfiguracje`: `nr`, `podstawa` (numer w `podstawy`), `opis`, `pary`, `n`, `srednia`, `dol`, `gora`, `trafnosc`, `powod` (null = finalista). Gdy `n` = 0, miary są null.

## Umowa w Pythonie
- `zakresy.SZABLONY: dict[str, Szablon]`, `zakresy.osie(d, szablon, *, dostepne) -> tuple[Os, ...]`; `dostepne`: identyfikatory klocków, które mają dane.
- `siatka.uloz(podstawy, osie, pary, *, pary_osobno, limit, ziarno) -> tuple[Konfiguracja, ...]`, `siatka.ile_mozliwych(osie, *, pary) -> int`. `podstawy`: definicje, `osie`: krotka osi dla każdej podstawy. Kolejność jest stała: plan z limitem n to początek planu z limitem 2n.
- `prowadz.przesiej(plan, lata, koszty, zrodlo, *, licznik, dane, pula, folder, postep, przerwij, do_kiedy=None) -> Przesiew`; argumenty jak w `badanie.Liczenie`, `do_kiedy` (sekundy zegara) zatrzymuje między transzami.
- `wybor.podsumuj(x, plan, lata, *, ziarno, ile) -> dict` z polami `przypadek`, `konfiguracje` i `finalisci` (bez `wynik_id`, `wynik_nr`, `sprawdzian`, `werdykt`), `wybor.werdykt(werdykty, *, planowano, policzono, lata) -> str`.
