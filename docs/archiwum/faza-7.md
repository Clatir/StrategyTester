# Faza 7: przegląd wyników świeżym okiem

Zadanie: znaleźć powód, żeby nie wierzyć wynikom badania. Wykonał je subagent, który nie pisał kodu projektu i miał repozytorium tylko do odczytu. Liczby są w folderze prywatnym.

**Wniosek: żaden znaleziony błąd nie zmienia werdyktu.** Badania nie trzeba było powtarzać.

## Sprawdzone niezależnym kodem
- **Realizacja:** wszystkie transakcje badania odtworzone z surowych świec M1: wejście, wyjście, powód, spread, poślizg, swap i R.
- **Wiedza z przyszłości:** 25 z 27 strategii zbudowanych od zera na własnych świecach i wskaźnikach dało te same transakcje. W 5.1 i 5.2 sprawdzone punkty formacji, kolejność, SL i TP.
- **Strefy czasowe:** żadnego wejścia poza godzinami strategii, między 16:45 a 18:00 ani w piątek od 16:00, także w tygodniach z inną różnicą czasu między USA a Europą.
- **Koszty:** wynik bez kosztów i przy kosztach większych o połowę policzony od nowa dla 16 strategii, zgodny.
- **Statystyka:** przedziały, p, poprawka Holma, obsunięcia, werdykty i wybór wariantu we wszystkich oknach zgodne.
- **Licznik prób:** zgadza się z listą wariantów i wersji bez klocka, łańcuch skrótów jest cały, a pierwszy wpis jest późniejszy niż protokół.

## Ograniczenia, które trzeba znać
- Część pozycji przetrwała weekend albo święta, bo w danych EODHD brakuje świec (`docs/moduly/dane.md`) albo rynek stał. Bez nich średnie prawie się nie zmieniają.
- 15.01.2015 na USDCHF brakuje świec z najgwałtowniejszych minut. Prawdziwy SL mógł wtedy wypełnić się dużo gorzej niż w teście.
- Spread jest stały także w minutach ważnych danych i na fixingu. To zawyża wyniki, więc werdyktom „Brak przewagi” nie szkodzi.
- Strategie z małą liczbą transakcji mogły mieć przewagę, której ten test nie był w stanie zauważyć. Raport podaje przy każdej, od jakiej wielkości ją widać.
- Skok ceny w chwili ogłoszenia potwierdza prawie wszystkie daty Fed i większość dat EBC. Pozostałe są tylko z pamięci (T41).

## Zostawione na później
- Podsumowanie w liczniku prób dodaje pary w kolejności, w jakiej skończyły się liczyć, więc między przebiegami różni się na trzynastym miejscu po przecinku. Wynik badania jest identyczny. Poprawka zmienia kod metody, więc wymagałaby nowej kalibracji i nowych prób. Wejdzie przy najbliższej zmianie metody.

## Nie sprawdzono
- Czy detektory 5.1 i 5.2 nie pominęły jakiegoś sygnału, porównania z losowymi dla 21 strategii, wkładu klocków i Deflated Sharpe Ratio. Te części opierają się na testach i kalibracji.
- Prawdziwych spreadów z lat badania.
- Przegląd korzystał z opisów i kodu projektu tam, gdzie reguła była niejasna. Błąd w samym rozumieniu reguły mógł więc przejść.
