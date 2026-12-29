# Moduł: strategia, klocki, przebieg

Pliki: `strategia.py` (plik strategii i łączenie), `klocki/` (jeden moduł na nurt), `przyszlosc.py` (strażnik), `przebieg.py` (jeden test), `licznik.py` (licznik prób), `raport.py`.

## Zdarzenie: wspólny język klocków
Każdy klocek zamienia świece jednego interwału i ustawienia na zdarzenia (`klocki/baza.py`). Najważniejsze pola: `znane` (known_at), `kier`, strefa cenowa, `niewazne` (od kiedy unieważnione), SL, TP1, TP2, `limit` (poziom znany przed zdarzeniem), punkty do wykresu. Nowy klocek: nowa funkcja i wpis `zarejestruj(...)`. Silnik się nie zmienia.

## Łączenie
1. **Sygnał** tworzy najwyżej jedno zlecenie.
2. **Kontekst** musi być aktywny w chwili sygnału: `znane <= sygnał < niewazne`, ten sam kierunek, a strefa kontekstu i strefa sygnału mają część wspólną. Kontekst bez strefy (trend) pasuje do każdej ceny.
3. **Potwierdzenie** to pierwsze zdarzenie w tym samym kierunku ściśle po sygnale i najpóźniej na koniec ważności. Przy kilku potwierdzeniach muszą przyjść wszystkie, a zlecenie jest gotowe przy ostatnim.
4. **Ważność** liczymy w minutach otwartego rynku: 12 świec H1 od piątku 15:00 kończy się w poniedziałek o 3:00 NY. Obejmuje też czekanie na godziny i dni wejścia.
5. **Unieważnienie** sygnału albo użytego potwierdzenia przed wejściem kasuje zlecenie.
6. **Dotknięcie poziomu bez potwierdzeń:** zlecenie limit leży na poziomie od minuty dotknięcia, a kontekst musi być znany na początku tej minuty. Z potwierdzeniami: wejście rynkowe po ostatnim z nich.
7. **SL i TP** według nurtu sygnału albo własne: SL = k × ATR(14), TP = k × ryzyko. Własny TP zastępuje też wyjście z nurtu. TP „kontekst” znaczy: bez TP, pozycja kończy się, gdy przestaje trwać którykolwiek kontekst w jej kierunku (strefa kontekstu się tu nie liczy).
   Oba mogą mieć granice: `min`, `max` w pipsach od ceny wejścia i `poza` („pomin” = bez transakcji, brak = przesunięcie do granicy). Reguły są w `docs/moduly/silnik.md`. Zapis bez granic nie zmienia odcisku. Granice TP są błędem, gdy strategia nie ma TP; poznajemy to po opisie klocka, który zaczyna się od „brak”. „Najmniej” dla SL z przesunięciem jest błędem przy klocku z `kroczacy`: jego kroczący SL od pierwszej minuty stoi tam, gdzie SL z sygnału, więc zmieniłoby się tylko 1R, a nie transakcje. Czy klocek ma to pole, pilnuje `test_opis.py`, który patrzy na prawdziwe poziomy.
8. **Trzymanie** (`trzymanie`: dni, weekend) jest w pliku tylko wtedy, gdy różni się od domyślnego (5 dni, zamknięcie w piątek). Tak samo dni wejścia (`dni`: nd, pn, wt, sr, cz, pt; brak pola = wszystkie) i ustawienie klocka z `dodany=True`: gdy ma wartość domyślną, znika z pełnej definicji. Dzięki temu odciski dawnych strategii się nie zmieniły.

9. **Zarządzanie pozycją** (`zarzadzanie`) jest nieobowiązkowe, a puste nie trafia do pliku ani do odcisku. `{}`, `null` i brak pola znaczą to samo. Trzy części, każda osobno:
   - `czesc`: `po` (0,1–20 × ryzyko) i `procent` (całe 10–90, od otwartej części),
   - `na_zero`: `po` (0,1–20 × ryzyko) i `zapas` (0–100 pipsów, brak = 0, w pełnym zapisie zawsze jawny),
   - `kroczacy`: `{"typ": "r", "razy": 0,1–20}` albo `{"typ": "swing"}`.

   Wariant i oś Automatu zmieniają całe pole naraz (słownik albo `null`). „Za swingiem” to swing z 5 świec na interwale sygnału: poziom powstaje przy zamknięciu drugiej świecy po szczycie, 0,1 × ATR(14) z tej samej świecy za szczytem (short) albo dołkiem (long). Reguły w minucie są w `docs/moduly/silnik.md`.
   Błędem jest próg albo odległość nie mniejsza niż TP „× ryzyko” oraz `na_zero` bez zapasu razem z kroczącym × ryzyko, który dojdzie do ceny wejścia nie później. Tak samo, gdy klocek sygnału zawsze daje TP „× ryzyko” (wynika to z jego zdania o TP, a test porównuje to zdanie ze zdarzeniami). Przy TP z wykresu i przy „najmniej” dla TP nic nie odrzucamy, bo odległość nie jest znana z góry.

## Ceny innych par
Klocek, który porównuje pary, ma w rejestrze `obok` z listą par. Świece sąsiadów niesie `DaneM1.obok`, a dokłada je `obok.z_obok(zrodlo, strategie)`, i to tylko wtedy, gdy którakolwiek strategia ich potrzebuje. Dzięki temu wyniki pozostałych strategii i ich odciski się nie zmieniły.
- `DaneM1.do()` ucina także sąsiadów, więc strażnik przyszłości widzi ucięte wszystkie pary naraz.
- Odcisk danych obejmuje sąsiadów. Bez tego zmiana cen partnera zostawiłaby stary wynik częściowy.
- Zlecenia i koszty dotyczą tylko handlowanej pary. Brak cen którejś z pozostałych zatrzymuje test z komunikatem, które pary pobrać.

## Strażnik przyszłości
Przed każdym wynikiem strategia jest budowana jeszcze raz na danych uciętych w wielu chwilach: po 24 z każdego źródła (zlecenia, poznanie i unieważnienie zdarzeń, zmiany wyjść, losowe minuty) i po 48 kolejnych zamknięć świec każdego użytego interwału (dla H4 i D także co godzinę), żeby złapać sygnały kasowane wstecz. Wszystko, co miało być wtedy znane, musi wyjść identycznie, inaczej `CzytaPrzyszlosc` i nie ma wyniku. Dla zleceń na poziomie minuta dotknięcia jest zastępowana trzema sztucznymi (wraca nad poziom, zamyka się za nim, przebija go o 2%): zlecenie musi istnieć w każdej.

Wersje jednej strategii idą przez strażnika razem (`Wersja`, `wersje`), bo dzielą klocki (T81). Zestaw chwil wersji nie może zależeć od innych wersji. Dlatego każda chwila ma stałą kolejność losową (`_kolejnosc`), a wersja bierze ze swoich 24 pierwsze; wspólne zdarzenia trafiają się wtedy razem. Gdy wersja brała najpierw chwile innych, zlecenia, które dokładał tylko wariant, nie były sprawdzane ani razu. `czesc=(i, n)` robi co n-te sprawdzenie; zestaw chwil jest zawsze ten sam.

Ucięcia nie składają świec od nowa (T80). `Rynek.do()` podpina do uciętych minut `DaneM1.skrot`, a `zloz`, `po_minutach` i `po_swiecach` biorą z niego początek gotowych tablic. Wolno tam trzymać tylko to, czego późniejsze minuty nie zmienią: zamkniętą świecę, godzinę minuty, szczyt jednej świecy. Średnia, ATR ani swing tam nie trafiają. Sztuczną minutę dotknięcia skrót dolicza z surowych danych. `DaneM1.do()` skrótu nie ma i tak powstają trzy ucięcia i trzy dotknięcia każdej wersji. Zgodność obu dróg sprawdza `tests/klocki/test_wiedza.py` dla każdego klocka.

Strażnik jest próbką, więc każdy klocek ma też test na każdym zamknięciu świecy: `tests/klocki/test_wiedza.py`. Klocki nie mogą trzymać pamięci między wywołaniami (test w `test_droga.py`), bo strażnik by tego nie zobaczył.

## Licznik prób
Wpis „start” powstaje przed liczeniem, więc przerwane i błędne próby też są w nim. Wpisy łączy łańcuch skrótów, a drugi plik pamięta ich liczbę. Zmiana, skrócenie albo usunięcie pliku zatrzymuje program. Drugi plik ma dwie kopie: przy wynikach i przy danych rynkowych, więc utrata jednego folderu niczego nie zeruje ani nie blokuje. Skasowanie wszystkiego wykryje porównanie z kopią w repozytorium (`sprawdz_z_kopia`).
- **Przebiegi:** wszystkie uruchomienia. **Próby:** różne zestawy zasad, zakresów i wersji kodu klocków (warianty i wersje bez klocka). Koszty i losowe porównanie wymagają próby z tymi samymi zasadami, kodem i zakresem, a sejf z tymi samymi zasadami i kodem, i tylko dla okresu zamkniętego w sejfie. Silnik liczy na prawdziwych cenach tylko to, co opisuje trwający wpis. Do Deflated Sharpe Ratio idzie liczba prób.

## Sejf
Historia sejfu ma taką samą ochronę jak licznik (`historia.py`). Zamrożenie, otwarcie i powtórka zapisują wersję kodu. Kolejność warunków, opis i zapis godzin nie tworzą nowej strategii.

## Pułapki
- Wskaźnik musi dawać tę samą wartość niezależnie od tego, gdzie kończą się dane. Sumy kroczące z odejmowaniem gromadzą błąd i strażnik je odrzuci.
- `Rynek` pamięta świece i zdarzenia jednej pary. Nie zmieniaj tablic, które zwraca: przy strażniku są to początki tablic wspólnych dla wszystkich ucięć.
