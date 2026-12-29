# Moduł: klocki

Jeden plik na nurt w `src/tester/klocki/`. Pierwsze jedenaście klocków definiuje specyfikacja (sekcja 6), a miejsca, o których milczy, rozstrzygają T18–T24. Pozostałe pochodzą z przeglądu literatury (`docs/przeglad.md`). Warunek, SL, TP i ustawienia każdego klocka są w `spis-klockow.md`.

## Klocki ze zlecenia: co unieważnia zdarzenie
| Klocek | Zdarzenie jest znane | Unieważnia je | SL | TP |
|---|---|---|---|---|
| Harmoniczna | minutę po dotknięciu bliższej krawędzi strefy D | zamknięcie za dalszą krawędzią | za X (Gartley, Bat) albo za strefą D | 38,2% i 61,8% ruchu A–D, po połowie |
| Fibo | na zamknięciu świecy reakcji | zamknięcie za strefą | za początkiem ruchu | koniec ruchu i 127,2%, po połowie |
| Wsparcie lub opór | po potwierdzeniu ostatniego odbicia | zamknięcie za strefą, 250 świec bez odbicia | – | – |
| Pin bar, objęcie | na zamknięciu świecy | zamknięcie za jej knotem | za knotem | najbliższy przeciwny poziom albo 2R |
| Trend | na zamknięciu świecy | gdy warunek przestaje być prawdziwy | – | – |
| Przecięcie średnich | na zamknięciu świecy | przeciwne przecięcie | 2 × ATR(14) | przeciwne przecięcie |
| RSI, dywergencja | na zamknięciu świecy; dywergencja po potwierdzeniu swingu | RSI znów za progiem; zamknięcie za ekstremum | za ekstremum ceny | RSI dochodzi do 50 |
| Donchian, zakres Asia | minutę po przebiciu na M1 | – | 2 × ATR(20) | kanał z 10 świec w drugą stronę |

„Za” oznacza zapas 0,1 × ATR(14). W Donchianie liczy się tylko początek wybicia: świeca przed nim nie mogła wyjść poza swój kanał.

## Klocki z przeglądu: ważne reguły
- **Kalendarz** (`kalendarz.py`, daty w `kalendarz_dane.py`): godzina jest na zegarze wybranego miasta. Dni Fed i EBC są wpisane do grudnia 2026, potem nie ma tych sygnałów (T41). Klocek `pora` jest samą godziną, więc jego losowe porównanie używa innych godzin (T37).
- **Zmienność** (`zmiennosc.py`): miary dobowe pomijają 16:45–18:00 NY, bo rozszerzony spread wygląda w cenach bid jak spadek. Doba z mniej niż 20/24 minut nie wchodzi do żadnej miary.
- **Powrót i okrągłe poziomy** (`odwrocenie.py`): poziomy liczone są w całych punktach, bo we float 1,1000 bywa raz nad, raz pod 1,1000. φ potrzebuje na D 634 świec, więc strategia 7.10 zaczyna w 2012 roku.
- **Popularne wskaźniki** (`wskazniki.py`): Supertrend, SAR, Heikin-Ashi i KAMA liczone są tylko do przodu. Chmura Ichimoku pochodzi z danych sprzed 26 świec. Heikin-Ashi daje tylko kierunek, a ceny wejścia są prawdziwe.
- **Korekty** (`korekty.py`): pełny opis reguł jest w `docs/runda-1.md`. Drugie wykonanie, napisane tylko z tego opisu, jest w `tests/drugie_klocki.py`; zmiana reguły to zmiana w trzech miejscach. Zysk do ryzyka liczy się od wejścia, nie od D.
- **Płynność** (`plynnosc.py`): poziom, luka i blok są znane dopiero po zamknięciu świecy, która je tworzy, a zlecenie oczekujące czeka na dotknięcie.
- **Modele ICT** (`ict_sesje.py`, `ict_strefy.py`, część `plynnosc.py`): pełny opis jest w `docs/moduly/ict.md`, a drugie wykonanie, napisane tylko z niego, w `tests/drugie_ict.py`. W OTE szczyt ruchu liczy się tylko z minut zamkniętych przed dotknięciem poziomu.
- **Porównanie par** (`pary.py`): siła walut i SMT patrzą na inne pary. Pełny opis jest w `docs/runda-2.md`, a drugie wykonanie, napisane tylko z niego, w `tests/drugie_pary.py`. Lista partnerów i koszyk są stałe, żeby nie dało się ich dobrać do wyniku.
- **Dane spoza wykresu** (`makro.py`): zmiana i poziom różnicy stóp, kurs, który za nią nie nadąża, i skrajne pozycje z COT. Pełny opis jest w `docs/runda-3.md`, a drugie wykonanie, napisane tylko z niego, w `tests/drugie_makro.py`.

## Losowe poziomy
`Klocek.losowy(s, m1, p, los)` daje te same zdarzenia z poziomem w przypadkowym miejscu (T99, `docs/moduly/badanie.md`).
- Z numerem `NA_MIEJSCU` oddaje zwykłe zdarzenia co do bitu, bez tych, których losowanie nie potrafi przesunąć.
- Używa tego samego kodu co zwykłe zdarzenia: unieważnienie, SL i TP liczą się od nowego poziomu, a nie przesuwają po fakcie.
- Losuj przez `ulamki` (chwila i strona zdarzenia) albo `wczesniejsze` (zdarzenie znane ściśle wcześniej). Losowanie po kolei zależałoby od długości danych.
- Luka, blok i breaker losują spośród wszystkich wcześniejszych stref, także niedotkniętych, bez tych, które odrzuca `min_sl`. Luka z wejściem na przebiciu przesuwa się, zanim cena ją przebije.
- Punkty wsparć i Fibo pokazują prawdziwe miejsce. Losowych wersji nikt nie ogląda, więc to nie przeszkadza.
- Nowy klocek z poziomem dostaje `losowy`, wpis w `Z_POZIOMAMI` w `tests/test_losowe_poziomy.py` i test, że losowanie nie zna przyszłości.

## Pułapki
- Wyjście o godzinie nie zależy od cen, więc siatka wyjść sięga 31 dni za ostatnią świecę. Inaczej strażnik przyszłości zgłasza różnicę.
- Klocek nie może niczego pamiętać między wywołaniami (`lru_cache`, zmienne modułu). Taka pamięć mogłaby trzymać późniejsze świece, a strażnik by tego nie zobaczył.
- Równe wartości muszą zostać równe: średnie i RSI są zaokrąglane do 9 miejsc (`narzedzia.MIEJSCA`).
- Z równych szczytów liczy się ostatni. Świeca, która jest szczytem i dołkiem naraz, jest czytana w kolejności minut (`Swiece.h_t`, `l_t`).
- Przed dotknięciem strefy D cena musi znać potwierdzone C. Dotknięcie wcześniejsze, nawet w świecy C, trafia do statystyki pominiętych.
- Ceny co do 1e-9 są w klockach porównujących pary równe. Na prawdziwych cenach z 5 miejscami nic to nie zmienia, na nieokrągłych sztucznych może przesunąć pojedynczy swing.
- Pips złota to w programie 0,0001, więc zapas SL w `smt` jest na złocie pomijalnie mały. Zanim SMT z własnym SL trafi na złoto, trzeba to zmienić.
- Klocek nie może czytać świecy, która się nie zamknęła. Sprawdza to `tests/klocki/test_wiedza.py` na każdym zamknięciu.

## Ograniczenia
- Między 16:45 a 18:00 NY ceny bid odsuwają się od środka. Zwykłe świece H1 i H4 z tej pory (także te w badaniu) mogą mieć sztuczny knot, więc sygnał z nich bywa fałszywy. Miary zmienności pomijają tę porę, klocki świecowe nie.
- `sciesnienie` ma sens tylko na D, a `dzien_nietypowy` tylko poniżej D: na D nie daje żadnego zdarzenia.
- Długi rozruch: pierwsze możliwe sygnały ma 7.10 w 2012 roku, 7.8 pod koniec 2011, 7.7 pod koniec 2010, a 7.17 we wrześniu 2010. Okna testu zaczynają się w 2013, więc brakuje im tylko części nauki.

## Ocena na prawdziwych cenach
`tester przyklady` rysuje po 20 losowych przykładów każdego klocka i po dwa całe okna do szukania pominiętych. Obrazy, oceny i liczby są w folderze prywatnym (`przyklady/`). Żaden wynik transakcji nie jest tam liczony.
