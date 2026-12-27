# Postęp

## Teraz
- **Fazy 0–3** zamknięte (PR #1–#4). **Faza 4** (statystyka, badanie, kalibracja) po pierwszej rundzie przeglądu: poprawki są w kodzie, została runda 2 i pełna kalibracja.
- **D16:** wnioski z trzech wcześniejszych programów wdrażają dwaj wykonawcy: serwer, pliki i instalator oraz ekrany.
- **D17–D19:** przegląd strategii i źródeł o algo tradingu. Pięciu wykonawców pisze nowe klocki (`plynnosc`, `zmiennosc`, `odwrocenie`, `kalendarz`, `wskazniki`) i strategie 7.1–7.17 do badania oraz 8.1–8.8 poza badaniem. Lista badania zamyka się przed zamrożeniem protokołu.
- Ryzyka: zdarzenie nowego klocka znane za wcześnie, strategia dodana po wyniku, wiedza z prac obejmujących lata sejfu. Zabezpieczenia: strażnik przyszłości na każdym zamknięciu świecy, oglądanie przykładów bez liczenia zysku, protokół wypchnięty przed pierwszym wynikiem.
- Potem: kalibracja na ostatecznym kodzie, protokół, badanie, instalator zbudowany lokalnie (D15), wydanie.
- Dane: pięć par M1 od 25.09.2009 do 25.12.2026 w `~/.local/share/tester-strategii/dane` (270 MB). Po utracie maszyny: `tester pobierz`, `tester pobierz --interwal H1 --od 2020-09-01`, `tester kontrola-danych`, razem ok. 2 minut i 1400 wywołań.
- Wyniki prywatne: folder z `TESTER_WYNIKI` (w tej sesji scratchpad `tester-strategii`).
- Trwające obliczenia: próbna kalibracja.
- D14: co pół godziny stan prac w rozmowie, z szacowanym końcem etapu i całości.

## Czas: szacunek i wykonanie
| Faza | Szacunek | Wykonanie |
|---|---|---|
| 0. Start | 0,5 h | 0,3 h |
| 1. Dane | 0,5–1 h | 0,5 h |
| 2. Silnik i test kontrolny | 1,5–2 h | 1,2 h |
| 3. Klocki | 1,5–2 h | 1,2 h, razem z początkiem fazy 4 |
| 4. Łączenie i statystyka | 1–1,5 h | |
| 5. Badanie | 1–1,5 h | |
| 6. Interfejs i wydanie | 1,5–2,5 h | |
| 7. Przegląd końcowy | 1–1,5 h | |

## Do przejrzenia
Decyzje, które zmieniają znaczenie wyników, zakres albo ekran. Od najważniejszej, najwyżej 15.

1. **T3, T4, T5:** EODHD ma trzy wady, o których dokumentacja milczy: zły zegar do 2021, skażone ceny od 2021 do lipca 2024 i ceny bid. Badanie używa więc lat 2009–2020, a sejf zaczyna wejścia od sierpnia 2024.
2. **T33:** strategii w badaniu jest więcej niż 14 ze zlecenia, bo kazałeś dodać brakujące. Każda dodana podnosi próg dla wszystkich, więc prawdziwą, ale małą przewagę będzie trudniej potwierdzić.
3. **T26, T30:** losowe strategie są przesuwane całymi tygodniami, razem na wszystkich parach. To ostrzejsze porównanie niż losowanie każdej transakcji osobno.
4. **T28:** strategia z mniej niż 100 transakcjami liczy się w poprawce Holma jako p = 1.
5. **T25:** wariant na następny rok wybiera średni R pomniejszony o jego błąd, a nie sam średni R.
6. **T31:** wkład klocka jest sprawdzany także bez kosztów, bo szerszy SL sam obniża koszt w R.

## Uwagi na później
(jeszcze nic)
