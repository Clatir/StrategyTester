# Postęp

## Teraz
- **Runda 1 zamknięta** (`docs/runda-1.md`): policzona, odtworzona i sprawdzona przez niezależną kontrolę. Wynik w folderze prywatnym.
- **Trwa runda 2** (`docs/runda-2.md`, plan w `docs/plan.md`): klocki porównujące pary są gotowe i zgodne z drugim wykonaniem. Następne kroki: przegląd zasad, strażnik, kalibracja, zamrożenie. Żadnego wyniku na prawdziwych cenach jeszcze nie policzono.
- **Program: wersja 1.0.0.** Fazy 0–7 zamknięte. Jedyny niespełniony punkt to 1.2, z powodem po stronie EODHD (`docs/zadania.json`).
- Pierwsze badanie policzone według `docs/protokol.md` i odtworzone co do bitu. Przegląd świeżym okiem nie znalazł błędu zmieniającego werdykt (`docs/archiwum/faza-7.md`). Wyniki są w folderze prywatnym.
- Zostało właścicielowi: lista odbioru na jego komputerze (`docs/odbior.md`).
- Kod w tej gałęzi ma już inną metodę niż pierwsze badanie, więc odtworzyć je można tylko na wydaniu 1.0.0. Rundę 1 odtwarza commit `09742a9`.
- Zmiana silnika, klocków, statystyki albo `dane/magazyn.py` zmienia metodę. Wymaga nowej kalibracji, aneksu w protokole i nowych prób.
- Dane: pięć par M1 od 25.09.2009 do 25.12.2026 w `~/.local/share/tester-strategii/dane` (270 MB). Po utracie maszyny: `tester pobierz`, `tester pobierz --interwal H1 --od 2020-09-01`, `tester kontrola-danych`, razem ok. 2 minut i 1400 wywołań.

## Czas: szacunek i wykonanie
| Faza | Szacunek | Wykonanie |
|---|---|---|
| 0. Start | 0,5 h | 0,3 h |
| 1. Dane | 0,5–1 h | 0,5 h |
| 2. Silnik i test kontrolny | 1,5–2 h | 1,2 h |
| 3. Klocki | 1,5–2 h | 1,2 h, razem z początkiem fazy 4 |
| 4. Łączenie i statystyka | 1–1,5 h | 4,8 h, razem z D16–D19 i większością fazy 6 |
| 5. Badanie | 1–1,5 h | 1,0 h, z tego 50 min strażnik przyszłości |
| 6. Interfejs i wydanie | 1,5–2,5 h | 1,0 h, reszta w czasie fazy 4 |
| 7. Przegląd końcowy | 1–1,5 h | 0,7 h |

## Do przejrzenia
Decyzje, które zmieniają znaczenie wyników, zakres albo ekran. Od najważniejszej, najwyżej 15.

1. **T3, T4, T5:** EODHD ma trzy wady, o których dokumentacja milczy: zły zegar do 2021, skażone ceny od 2021 do lipca 2024 i ceny bid. Badanie używa więc lat 2009–2020, a sejf zaczyna wejścia od sierpnia 2024.
2. **T33:** strategii w badaniu jest więcej niż 14 ze zlecenia, bo kazałeś dodać brakujące. Każda dodana podnosi próg dla wszystkich, więc prawdziwą, ale małą przewagę będzie trudniej potwierdzić.
3. **T26, T30:** losowe strategie są przesuwane całymi tygodniami, razem na wszystkich parach. To ostrzejsze porównanie niż losowanie każdej transakcji osobno.
4. **T47:** reguła sejfu odrzuca także strategię, która zarobiła za dużo. Zostawiłem ją dosłownie, ale warto zdecydować, czy górna granica ma sens.
5. **T44:** osiem popularnych strategii (MACD, Supertrend, Ichimoku i inne) jest w programie, ale nie w badaniu.
6. **T40, T43, T48:** trzy strategie dostały szersze ustawienie domyślne tylko po to, żeby zebrać 100 transakcji. Zysku nikt wtedy nie liczył.
7. **T28:** strategia z mniej niż 100 transakcjami liczy się w poprawce Holma jako p = 1.
8. **T25:** wariant na następny rok wybiera średni R pomniejszony o jego błąd, a nie sam średni R.
9. **T31:** wkład klocka jest sprawdzany także bez kosztów, bo szerszy SL sam obniża koszt w R.
10. **T52:** spread w programie musi wynosić co najmniej 0,1 pipsa, a wynik wczytany z pliku nie otworzy sejfu.

## Uwagi na później
- Losowe poziomy jako porównanie dla Fibo i wsparć, wejście minutę później jako stała kontrola, podział wyników według zmienności (`docs/przeglad.md` 5.5).
