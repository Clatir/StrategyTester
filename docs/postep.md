# Postęp

## Teraz
- **Fazy 0, 1 i 2** zamknięte (PR #1–#3). **Faza 3** (klocki) w przeglądzie. Równolegle trwa **faza 4**: statystyka, werdykt i kalibracja na szumie.
- Faza 3, ryzyka: detektor niezgodny z definicją, zdarzenie znane za wcześnie. Zabezpieczenia: testy z przykładami ze specyfikacji, test każdego zamknięcia świecy, trzech recenzentów z własnymi skryptami i 260 obejrzanych przykładów.
- Faza 4, ryzyka: wybór wariantu z wiedzą z okna testu, losowe porównanie łatwiejsze niż strategia, werdykt „Obiecująca” na szumie. Zabezpieczenia: testy okien, te same godziny i odległości SL i TP, kalibracja na 200 zestawach.
- Dane: pięć par M1 od 25.09.2009 do 25.12.2026 w `~/.local/share/tester-strategii/dane` (270 MB). Po utracie maszyny: `tester pobierz`, `tester pobierz --interwal H1 --od 2020-09-01`, `tester kontrola-danych`, razem ok. 2 minut i 1400 wywołań.
- Wyniki prywatne: folder z `TESTER_WYNIKI` (w tej sesji scratchpad `tester-strategii`).
- Trwające obliczenia: brak.
- D14: co pół godziny stan prac w rozmowie, z szacowanym końcem etapu i całości.

## Czas: szacunek i wykonanie
| Faza | Szacunek | Wykonanie |
|---|---|---|
| 0. Start | 0,5 h | 0,3 h |
| 1. Dane | 0,5–1 h | 0,5 h |
| 2. Silnik i test kontrolny | 1,5–2 h | 1,2 h |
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
