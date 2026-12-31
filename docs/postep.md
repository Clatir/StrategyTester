# Postęp

## Teraz
- **Wszystkie trzy rundy zamknięte** (`docs/runda-1.md`, `docs/runda-2.md`, `docs/runda-3.md`): policzone, odtworzone i sprawdzone przez niezależną kontrolę. Wyniki w folderze prywatnym. Co dalej: `docs/plan.md`.
- **Program: wersja 1.8.0, gotowa na gałęzi, jeszcze niewydana.** Naprawia to, co właściciel wybrał po próbnej kontroli wersji 1.7.1 (D29): powtórki w Automacie (T103), dwie karty z tą samą strategią (T104), dni z wejściem (T105), godziny bez wejść (T106) oraz filtr strat, pliki i komunikaty. Metoda ma nowy odcisk. Kalibracja jest w toku, a przed wydaniem brakuje jeszcze Aneksu 3 w protokole.
- **Wersja 1.7.1 (wydana).** Automat trzyma się godzin i dni wpisanych w strategii (D28, T102), a jego wynik nie nazywa najlepszą konfiguracji z jedną transakcją. Wersja 1.6.0 dodała zestaw strategii na jednym koncie na ekranie „Porównanie” (T101), a 1.6.1 i 1.6.2 wynik bez godzin spoza ustawionego zakresu. Wersja 1.5.0 dodała porównanie z losowymi poziomami (T99) i podobieństwo strategii (T100). Wersja 1.4.0 dodała zarządzanie pozycją (T94, T95), symulator konta (T96), własne wartości w Automacie (T97), szacowany czas testu oraz podział na spokojne i nerwowe dni (T98). Wersja 1.3.0 dodała Automat (D25, T84–T90, T92, T93) i dziewięć strategii ICT (D24). Wcześniej doszły stopy, COT, automatyczna aktualizacja (D22, T78), szybsza kontrola przyszłości (T80–T82) oraz granice SL i TP (D23, T83). Fazy 0–7 zamknięte. Jedyny niespełniony punkt to 1.2, z powodem po stronie EODHD (`docs/zadania.json`).
- Pierwsze badanie policzone według `docs/protokol.md` i odtworzone co do bitu. Przegląd świeżym okiem nie znalazł błędu zmieniającego werdykt (`docs/archiwum/faza-7.md`). Wyniki są w folderze prywatnym.
- **Przeszukiwanie 1 (D28) zamknięte:** Automat na prawdziwych cenach, zasady w `docs/automat-1.md`, zapisane przed liczeniem. Wynik w folderze prywatnym (`szukania/`). Drugiego przeszukiwania na tych latach nie będzie.
- **Następne wydanie:** zakres wybiera właściciel (`docs/plan.md`).
- Zostało właścicielowi: lista odbioru na jego komputerze (`docs/odbior.md`).
- Każde badanie odtwarza się na swoim kodzie: pierwsze na wydaniu 1.0.0, runda 1 na commicie `09742a9`, runda 2 na `2876785`, runda 3 na `b958ade`.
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
Decyzje, które zmieniają znaczenie wyników, zakres albo ekran. Od najważniejszej, najwyżej 15. Bez odpowiedzi do następnej wersji zostają, jak są (`docs/zasady-pracy.md` 3).

1. **T3, T4, T5:** EODHD ma trzy wady, o których dokumentacja milczy: zły zegar do 2021, skażone ceny od 2021 do lipca 2024 i ceny bid. Badanie używa więc lat 2009–2020, a sejf zaczyna wejścia od sierpnia 2024.
2. **T33:** strategii w badaniu jest więcej niż 14 ze zlecenia, bo kazałeś dodać brakujące. Każda dodana podnosi próg dla wszystkich, więc prawdziwą, ale małą przewagę będzie trudniej potwierdzić.
3. **T26, T30:** losowe strategie są przesuwane całymi tygodniami, razem na wszystkich parach. To ostrzejsze porównanie niż losowanie każdej transakcji osobno.
4. **T47:** reguła sejfu odrzuca także strategię, która zarobiła za dużo. Zostawiłem ją dosłownie, ale warto zdecydować, czy górna granica ma sens.
5. **T44:** osiem popularnych strategii (MACD, Supertrend, Ichimoku i inne) jest w programie, ale nie w badaniu.
6. **T40, T43, T48:** trzy strategie dostały szersze ustawienie domyślne tylko po to, żeby zebrać 100 transakcji. Zysku nikt wtedy nie liczył.
7. **T28:** strategia z mniej niż 100 transakcjami liczy się w poprawce Holma jako p = 1.
8. **T25:** wariant na następny rok wybiera średni R pomniejszony o jego błąd, a nie sam średni R.
9. **T78:** program sam pobiera nowe wersje z GitHuba i instaluje je przy zamknięciu. Wyłącznik jest pod numerem wersji na dole strony.
10. **T52:** spread w programie musi wynosić co najmniej 0,1 pipsa, a wynik wczytany z pliku nie otworzy sejfu.
11. **T80:** wersja 1.2.1 liczy to samo co 1.2.0, ale innym kodem. Test powtórzony po aktualizacji jest więc nową próbą, a przed otwarciem sejfu trzeba go powtórzyć. Tak samo było przy 1.1.0 i 1.2.0, a teraz jest przy 1.8.0, gdzie zmieniło się liczenie dni z wejściem i odmiana słów.
12. **T84–T86, T102, T103:** Automat sam dzieli lata: na wcześniejszych wybiera, na późniejszych sprawdza najwyżej pięciu finalistów. Podziału nie da się zmienić, a słabe konfiguracje zostają widoczne. Od 1.7.0 nie zmienia też dni wpisanych w strategii, nie tylko godzin (T102). Od 1.8.0 pomija konfiguracje, które dałyby te same zlecenia (T103).
13. **T99, T100, T101:** porównanie z losowymi poziomami, podobieństwo strategii i ich zestaw na jednym koncie to opis obok werdyktu, nie jego część. Progi słów („prawie to samo” od 0,7, „podobne” od 0,3) i zdanie „raz na 10–20 strategii” są nasze.
14. **T94:** zarządzanie pozycją ma nasze ustawienia domyślne: zapas 1 pips przy cenie wejścia i swing z interwału sygnału. SL za swingiem działa od razu, także po stronie straty.
15. **T91:** One Shot One Kill (12.8) zdarza się tak rzadko, że zwykle dostanie ocenę „Za mało danych”. Zostawiłem reguły ze źródeł, bo ich luzowanie i tak nie wystarczało.

## Uwagi na później
- Najmniejszy SL (`min_sl`) liczy się od poziomu zlecenia. Gdy zlecenie czeka na godziny wejścia, prawdziwy SL bywa bliższy i jedna transakcja waży wtedy wiele R (kontrola rundy 2). Od 1.2.1 własna strategia może użyć granicy SL, która liczy się od ceny wejścia (T83). Strategie z badania zostają, jak były.
