# Postęp

## Teraz
- **Fazy 0–4** zamknięte (PR #1–#5). Kalibracja na końcowym kodzie spełnia punkty 4.1 i 4.2.
- **Faza 5** zamknięta: strażnik sprawdził 317 wersji strategii na pięciu parach, protokół wypchnięty przed wynikami, badanie policzone i odtworzone co do bitu. Wyniki w folderze prywatnym.
- **Faza 7:** przegląd świeżym okiem nie znalazł błędu zmieniającego werdykt (`docs/archiwum/faza-7.md`).
- **Faza 6:** instalator 1.0.0 zbudowany lokalnie i wysłany właścicielowi (D15). Zostało wydanie z GitHub Actions i raport końcowy.
- **D16:** wnioski z trzech wcześniejszych programów wdrożone, serwer i instalator przeszły dodatkowy przegląd.
- **D17–D19:** przegląd w `docs/przeglad.md`. Lista badania jest zamknięta: 27 strategii, 160 wariantów. Strategie 8.1–8.8 są tylko w programie (T44).
- Ryzyka: zmiana silnika, klocków, statystyki albo `dane/magazyn.py` unieważnia kalibrację i wyniki częściowe. Protokół musi być wypchnięty przed pierwszym wynikiem na prawdziwych cenach.
- Dane: pięć par M1 od 25.09.2009 do 25.12.2026 w `~/.local/share/tester-strategii/dane` (270 MB). Po utracie maszyny: `tester pobierz`, `tester pobierz --interwal H1 --od 2020-09-01`, `tester kontrola-danych`, razem ok. 2 minut i 1400 wywołań.
- Wyniki prywatne: folder z `TESTER_WYNIKI` (w tej sesji scratchpad `tester-strategii`).
- D14: co pół godziny stan prac w rozmowie, z szacowanym końcem etapu i całości.

## Czas: szacunek i wykonanie
| Faza | Szacunek | Wykonanie |
|---|---|---|
| 0. Start | 0,5 h | 0,3 h |
| 1. Dane | 0,5–1 h | 0,5 h |
| 2. Silnik i test kontrolny | 1,5–2 h | 1,2 h |
| 3. Klocki | 1,5–2 h | 1,2 h, razem z początkiem fazy 4 |
| 4. Łączenie i statystyka | 1–1,5 h | 4,8 h, razem z D16–D19 i większością fazy 6 |
| 5. Badanie | 1–1,5 h | 1,0 h, z tego 50 min strażnik przyszłości |
| 6. Interfejs i wydanie | 1,5–2,5 h | |
| 7. Przegląd końcowy | 1–1,5 h | |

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
- Licznik prób: podsumowanie sortować po parach (`badanie._krotko`), przy najbliższej zmianie metody, bo wymaga nowej kalibracji.
- Losowe poziomy jako porównanie dla Fibo i wsparć, wejście minutę później jako stała kontrola, podział wyników według zmienności (`docs/przeglad.md` 5.5).
