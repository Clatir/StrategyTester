# Postęp

## Teraz
- **Fazy 0 i 1** zamknięte (PR #1, #2). **Faza 2** (silnik, strażnik przyszłości, licznik prób) w przeglądzie. Następna: faza 3, klocki.
- Faza 2, ryzyka: wiedza z przyszłości, konflikt SL i TP w minucie, spread i swap wokół 17:00, dwa silniki zgodne w tym samym błędzie reguł. Zabezpieczenia: strażnik, ręczne przykłady, drugi silnik, świeże oko.
- Dane: pięć par M1 od 25.09.2009 do 25.12.2026 w `~/.local/share/tester-strategii/dane` (270 MB). Po utracie maszyny: `tester pobierz`, `tester pobierz --interwal H1 --od 2020-09-01`, `tester kontrola-danych`, razem ok. 2 minut i 1400 wywołań.
- Wyniki prywatne: folder z `TESTER_WYNIKI` (w tej sesji scratchpad `tester-strategii`).
- Trwające obliczenia: brak.
- D14: co pół godziny stan prac w rozmowie, z szacowanym końcem etapu i całości.

## Czas: szacunek i wykonanie
| Faza | Szacunek | Wykonanie |
|---|---|---|
| 0. Start | 0,5 h | 0,3 h |
| 1. Dane | 0,5–1 h | 0,5 h |
| 2. Silnik i test kontrolny | 1,5–2 h | |
| 3. Klocki | 1,5–2 h | |
| 4. Łączenie i statystyka | 1–1,5 h | |
| 5. Badanie | 1–1,5 h | |
| 6. Interfejs i wydanie | 1,5–2,5 h | |
| 7. Przegląd końcowy | 1–1,5 h | |

## Do przejrzenia
Decyzje, które zmieniają znaczenie wyników, zakres albo ekran. Od najważniejszej, najwyżej 15.

1. **T3, T4, T5:** EODHD ma trzy wady, o których dokumentacja milczy: zły zegar do 2021, skażone ceny od 2021 do lipca 2024 i ceny bid. Badanie używa więc lat 2009–2020, a sejf zaczyna wejścia od sierpnia 2024.

## Uwagi na później
(jeszcze nic)
