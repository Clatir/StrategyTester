# Moduł: strategia, klocki, przebieg

Pliki: `strategia.py` (plik strategii i łączenie), `klocki/` (jeden moduł na nurt), `przyszlosc.py` (strażnik), `przebieg.py` (jeden test), `licznik.py` (licznik prób), `raport.py`.

## Zdarzenie: wspólny język klocków
Każdy klocek zamienia świece jednego interwału i ustawienia na zdarzenia (`klocki/baza.py`). Najważniejsze pola: `znane` (known_at), `kier`, strefa cenowa, `niewazne` (od kiedy unieważnione), SL, TP1, TP2, `limit` (poziom znany przed zdarzeniem), punkty do wykresu. Nowy klocek: nowa funkcja i wpis `zarejestruj(...)`. Silnik się nie zmienia.

## Łączenie
1. **Sygnał** tworzy najwyżej jedno zlecenie.
2. **Kontekst** musi być aktywny w chwili sygnału: `znane <= sygnał < niewazne`, ten sam kierunek, a strefa kontekstu i strefa sygnału mają część wspólną. Kontekst bez strefy (trend) pasuje do każdej ceny.
3. **Potwierdzenie** to pierwsze zdarzenie w tym samym kierunku ściśle po sygnale i najpóźniej na koniec ważności. Przy kilku potwierdzeniach muszą przyjść wszystkie, a zlecenie jest gotowe przy ostatnim.
4. **Ważność** liczymy w minutach otwartego rynku: 12 świec H1 od piątku 15:00 kończy się w poniedziałek o 3:00 NY. Obejmuje też czekanie na godziny wejścia.
5. **Unieważnienie** sygnału albo użytego potwierdzenia przed wejściem kasuje zlecenie.
6. **Dotknięcie poziomu bez potwierdzeń:** zlecenie limit leży na poziomie od minuty dotknięcia, a kontekst musi być znany na początku tej minuty. Z potwierdzeniami: wejście rynkowe po ostatnim z nich.
7. **SL i TP** według nurtu sygnału albo własne: SL = k × ATR(14), TP = k × ryzyko. Własny TP zastępuje też wyjście z nurtu.

## Strażnik przyszłości
Przed każdym wynikiem strategia jest budowana jeszcze raz na danych uciętych w 24 chwilach. Wszystko, co miało być wtedy znane, musi wyjść identycznie, inaczej `CzytaPrzyszlosc` i nie ma wyniku. Dla zleceń na poziomie minuta dotknięcia jest zastępowana sztuczną, żeby sprawdzić, czy poziom był znany wcześniej.

## Licznik prób
Wpis „start” powstaje przed liczeniem, więc przerwane i błędne próby też są w nim. Wpisy łączy łańcuch skrótów, a drugi plik pamięta ich liczbę. Zmiana, skrócenie albo usunięcie pliku zatrzymuje program. Skasowania obu plików naraz program nie wykryje.
- **Przebiegi:** wszystkie uruchomienia. **Próby:** różne zestawy zasad i zakresów (warianty i wersje bez klocka). Do Deflated Sharpe Ratio idzie liczba prób.

## Pułapki
- Wskaźnik musi dawać tę samą wartość niezależnie od tego, gdzie kończą się dane. Sumy kroczące z odejmowaniem gromadzą błąd i strażnik je odrzuci.
- `Rynek` pamięta świece i zdarzenia jednej pary. Nie zmieniaj tablic, które zwraca.
