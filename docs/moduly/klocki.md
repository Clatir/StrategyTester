# Moduł: klocki

Jeden plik na nurt w `src/tester/klocki/`. Definicje daje specyfikacja (sekcja 6), a miejsca, o których milczy, rozstrzygają T18–T24.

## Reguły zapisane w kodzie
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

„Za” oznacza zapas 0,1 × ATR(14).

## Pułapki
- Równe wartości muszą zostać równe: średnie i RSI są zaokrąglane do 9 miejsc (`narzedzia.MIEJSCA`).
- Z równych szczytów liczy się ostatni. Świeca, która jest szczytem i dołkiem naraz, jest czytana w kolejności minut (`Swiece.h_t`, `l_t`).
- Przed dotknięciem strefy D cena musi znać potwierdzone C. Dotknięcie wcześniejsze, nawet w świecy C, trafia do statystyki pominiętych.
- Klocek nie może czytać świecy, która się nie zamknęła. Sprawdza to `tests/klocki/test_wiedza.py` na każdym zamknięciu.

## Ocena na prawdziwych cenach
`tester przyklady` rysuje po 20 losowych przykładów każdego klocka i po dwa całe okna do szukania pominiętych. Obrazy, oceny i liczby są w folderze prywatnym (`przyklady/`). Żaden wynik transakcji nie jest tam liczony.
