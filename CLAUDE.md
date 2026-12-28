# Tester strategii: indeks

Sesja zaczyna się od `docs/postep.md` („Teraz”), ostatnich commitów i `scripts/start.sh`. Potem pierwszy niezamknięty punkt z `docs/zadania.json`.

## Polecenia
- `scripts/start.sh`: zależności, hook, krótki test całości
- `scripts/sprawdz.sh`: format, lint, typy, wszystkie testy, limity
- `.venv/bin/tester --help`: dane, badanie, raport, serwer
- pojedynczy test: `.venv/bin/pytest tests/plik.py -k nazwa`

## Gdzie co jest
- `docs/specyfikacja.md`: zlecenie; szukaj nagłówka, nie czytaj całości
- `docs/plan.md`: co zostało; `docs/decyzje.md`: D (właściciel), T (nasze)
- `docs/protokol.md`: zamrożone zasady badania; zmiana tylko jako aneks
- `docs/zasady-pracy.md`: współpraca, decyzje, testy, przegląd, pamięć, wydania i aktualizacje; czytaj przed nowym zadaniem i przed wydaniem
- `docs/moduly/*.md`: reguły i pułapki modułu; czytaj, gdy go zmieniasz
- `docs/odbior.md`: czego nie da się sprawdzić w chmurze

## Zasady nie do złamania (spec. 3)
1. Każda wartość ma `known_at`; decyzja widzi tylko `known_at` <= teraz.
2. Swing z 5 świec jest znany po zamknięciu drugiej świecy po nim.
3. Świece tylko z M1; H4 i D od 17:00 NY; dane w UTC, godziny w `America/New_York`.
4. Wejście najwcześniej na pierwszej M1 po ostatnim warunku. SL i TP na M1. Konflikt = strata. Otwarcie za SL = cena otwarcia.
5. Koszty zawsze włączone; wynik bez kosztów tylko obok.
6. Każdy uruchomiony wariant trafia do licznika prób, którego nie da się wyzerować.
7. Te same dane, ustawienia i ziarno = identyczny wynik.
8. Klucz, ceny, transakcje i liczby z wyników nie trafiają do repozytorium, także w commitach i dowodach.

## Praca
- Komentarze w kodzie po angielsku, tylko powody. Interfejs i dokumenty po polsku.
- Test przed kodem; poprawka ma test, który na starym kodzie nie przechodzi.
- Bez force-push i bez omijania hooka. Pull requesty przez REST (`gh api`), scala sesja główna po zielonym CI.
- Bez danych osobistych właściciela.
