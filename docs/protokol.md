# Protokół badania

**Zamrożony 28.12.2026, przed pierwszym wynikiem na prawdziwych cenach.** Dowodem kolejności jest data commita. Skrót zasad: `6354a15a58b7711a`. Metoda: `97232de52d66`. Program odmawia badania, gdy zasady w `strategie/badanie.json` i w plikach strategii nie dają tego skrótu albo gdy kod, który może zmienić wynik, jest inny niż ta metoda.

Każda zmiana zasad albo metody to aneks na końcu tego pliku, z powodem. Po pierwszym wyniku aneks może tylko naprawić błąd, z testem, który na starym kodzie nie przechodzi. Nie zmienia strategii, wariantów, progów, par, dat ani kosztów, także po to, żeby dobić do 100 transakcji. Raport podaje wtedy oba wyniki, sprzed aneksu i po nim.

Badanie rusza dopiero, gdy kalibracja na tej samej metodzie nie zgłasza uwag.

## Pytanie
Czy którakolwiek z 27 strategii ma przewagę po kosztach i co wnosi każdy klocek.

## Dane
- Pary: EURUSD, AUDUSD, EURAUD, EURGBP, USDCHF. Świece M1 z EODHD, ceny bid. H1, H4 i D składane z M1, doba od 17:00 czasu nowojorskiego.
- Zakres badania: 2009-09-25 → 2021-01-08. Koniec jest tak wcześnie, bo między styczniem 2021 a lipcem 2024 ceny M1 są skażone (T4 w `decyzje.md`).
- Sejf: od 2023-12-24 do 2026-12-25. Wejścia dopiero od sierpnia 2024, z tego samego powodu.
- Zegar M1 sprzed 8.01.2021 jest poprawiony na UTC (T3). Od 2021 usuwane są fałszywe kwotowania, a dni ze sprzecznymi cenami i wcześniejsze dni ich tygodnia są bez wejść (T6, T7). Lista tych dni jest zamknięta przed badaniem. Dlatego wejścia w ostatnim oknie kończą się przed niedzielą 3.01.2021.
- Przed zamrożeniem prawdziwe ceny służyły tylko do kontroli danych, oceny detektorów na wykresach, policzenia, ile zleceń daje każdy wariant, i sprawdzenia, czy żadna wersja strategii nie czyta przyszłości (`tester badanie --straznik`, T55). Zysku nikt nie liczył.

## Podział dat
- Okna testu: 2013-01-01 → 2014-01-01; 2014-01-01 → 2015-01-01; 2015-01-01 → 2016-01-01; 2016-01-01 → 2017-01-01; 2017-01-01 → 2018-01-01; 2018-01-01 → 2019-01-01; 2019-01-01 → 2020-01-01; 2020-01-01 → 2021-01-07 (czas nowojorski).
- Wariant na każde okno wybierany jest z transakcji otwartych od początku danych do 7 dni przed oknem. Najdłuższa transakcja trwa 5 dni.
- Wygrywa wariant z najwyższym średnim R pomniejszonym o jego błąd standardowy, przy co najmniej 30 transakcjach. Jeśli żaden tylu nie ma, zostaje pierwszy.
- Wynik strategii to transakcje z samych okien testu. Lata 2009–2012 służą tylko do nauki.
- Werdykt dotyczy całej strategii z corocznym wyborem wariantu. Dodatni pojedynczy wariant, para, rok, godzina, sesja albo kierunek nie jest wynikiem badania.

## Realizacja
- Pełne reguły są w `docs/moduly/silnik.md` (wejście, wyjście, koszty) i `docs/moduly/strategia.md` (łączenie klocków), oba w wersji z tego commita. Najważniejsze poniżej.
- Każda wartość ma chwilę, w której była znana. Swing z pięciu świec jest znany po zamknięciu drugiej świecy po nim. Strategia widzi tylko to, co było już znane.
- Wejście najwcześniej na pierwszej M1 po ostatnim warunku. Zlecenie z limitem wypełnia się, gdy cena dojdzie do poziomu.
- Jedna pozycja na parę i strategię. Bez wejść przez 60 minut po luce w danych. Transakcje, w których trakcie była luka, są oznaczone.
- Wariant z własnym TP („TP 2 R”) zastępuje też wyjście na sygnał, na przykład wyjście przy RSI 50.

## Koszty
- Spread w pipsach: EURUSD 1,0, AUDUSD 1,4, EURAUD 2,5, EURGBP 1,6, USDCHF 1,6. Od 16:45 do 18:00 czasu nowojorskiego trzy razy większy i bez wejść.
- Poślizg 0,5 pipsa na wejściu rynkowym, SL i każdym wyjściu rynkowym. Swap 0,5 pipsa za noc, w środę potrójnie.
- SL i TP w jednej świecy M1 to strata. Otwarcie za SL zamyka po cenie otwarcia. W piątek o 16:00 pozycja jest zamykana.

## Miary
- Wynik transakcji w R, po kosztach. Średni R z 95% przedziałem z bootstrapu po całych tygodniach, wszystkie pary razem, 100 000 losowań (T45).
- Wartość p to podwojony odsetek losowań, w których średnia nie przekracza zera, więc strategia wyraźnie stratna ma p bliskie 1. Poprawka Holma obejmuje wszystkie 27 strategii. Strategia poniżej 100 transakcji liczy się jako p = 1.
- Przedział nie ma poprawki na liczbę strategii. Gdy leży nad 0R, a p po poprawce przekracza 5%, werdykt to „Brak przewagi”.
- Rozstrzyga ziarno 20261227. Innego nie próbujemy, także gdy p albo odsetek losowych leży tuż przy progu.
- Porównanie z 1000 losowych strategii: ta sama liczba transakcji, te same pary, kierunki, godziny, odległości SL i TP oraz koszty, inna minuta wejścia. Kontekst strategii nie jest przy tym sprawdzany. Transakcje z jednego tygodnia przesuwają się razem na wszystkich parach (T30). Strategia, która jest samą godziną, porównywana jest z tą samą regułą w innych tygodniach, o innych godzinach i z tym samym czasem trzymania, po podzieleniu średnich przez ich błąd (T37).
- Obok werdyktu, bez wpływu na niego:
  - liczba transakcji, trafność, największe obsunięcie w R, Deflated Sharpe Ratio z liczbą prób z licznika, wynik bez kosztów i spread, przy którym strategia przestaje zarabiać;
  - podział na lata, pary, godziny, dni, sesje i kierunek, dwie połowy okresu, wynik bez najlepszego roku, tygodnia i pięciu transakcji;
  - wynik przy wejściu 5, 15 i 60 minut później, wynik przy SL po najgorszej cenie minuty, mediana wariantów i obsunięcie możliwe przy innej kolejności tygodni (T36);
  - próg „kiedy przestać”, wynik na tle pozostałych strategii, przedział liczony seriami tygodni, szansa potwierdzenia w sejfie i najmniejsza przewaga, którą test mógł wykryć (T46).

## Co wnosi klocek
- Wkład to średni R z klockiem minus bez niego, z przedziałem, i zmiana liczby transakcji. Ocena wymaga co najmniej 30 transakcji po obu stronach.
- „Poprawia wynik”: przedział różnicy leży nad 0R, z kosztami i bez nich. „Pogarsza”: leży pod 0R, tak samo. Gdy znika bez kosztów, klocek działa tylko przez koszt w R. Gdy przedział obejmuje zero, a transakcji jest mniej niż 90% tego, co bez klocka: „tylko zmniejsza liczbę transakcji”.
- Sygnał zastępuje potwierdzenie z najwyższego interwału, a gdy go nie ma, losowe chwile, w których kontekst był spełniony (T27). W takich 25 z 56 ocen nie ma osobnego porównania bez kosztów, bo SL jest ten sam.
- Ocen jest 56, bez poprawki na ich liczbę, więc na samym przypadku wyjdzie ok. 1,4 „poprawia” i tyle samo „pogarsza”. Pojedyncza ocena to wskazówka, a nie wynik. Oceny z różnych strategii nie są niezależne, a klocek może poprawiać strategię, która nadal traci.
- Wersje bez klocka służą wyjaśnieniu i nie wolno z nich wybierać strategii.

## Werdykt
| Werdykt | Warunek |
|---|---|
| Za mało danych | mniej niż 100 transakcji w oknach testu |
| Brak przewagi | niespełniony choć jeden z warunków poniżej |
| Obiecująca | dolna granica przedziału powyżej 0R, p po poprawce Holma najwyżej 5%, lepsza od co najmniej 95% losowych, dodatni średni R przy kosztach większych o połowę, przy tym samym wyborze wariantów |
| Potwierdzona w sejfie | obiecująca, a w sejfie średni R po kosztach dodatni i w przedziale z testu, przy co najmniej 30 transakcjach |

## Co ten test potrafi wykryć
Strategii jest 27, więc pojedyncza musi wypaść wyraźnie lepiej, niż musiałaby sama. Najmniejsza przewaga, którą test wykryje w 80% przypadków, to ok. (3,11 + 0,84) × rozrzut wyniku transakcji ÷ √liczba transakcji. Przy rozrzucie 1,4R:

| Transakcji w oknach testu | Najmniejsza wykrywalna przewaga |
|---|---|
| 100 | 0,55R |
| 300 | 0,32R |
| 1000 | 0,18R |
| 3000 | 0,10R |

„Brak przewagi” przy małej liczbie transakcji nie znaczy więc, że przewagi nie ma. Jeśli jest, to najpewniej mniejsza niż ta liczba. Tabela zakłada niezależne transakcje i samą poprawkę Holma, więc w praktyce próg jest wyższy. Raport podaje go przy każdej strategii.

## Sejf
Otwierany jeden raz, dla wszystkich strategii „Obiecujących” naraz. Wersja do sejfu to wariant, który ta sama reguła wybrałaby na końcu badania. Przed otwarciem trafia do repozytorium, a potem nic się już nie zmienia. Średnia z sejfu jest porównywana z przedziałem ze wszystkich okien testu.

Strategia niepotwierdzona zostaje „Obiecująca” z dopiskiem, że sejf jej nie potwierdził, i nie jest odpowiedzią „tak”. Przy mniej niż 30 transakcjach sejf nie rozstrzyga, bez względu na znak wyniku, i nie otwiera się go ponownie. Jeśli żadna strategia nie jest „Obiecująca”, sejf zostaje zamknięty.

## Budżet
27 strategii i 160 wariantów łącznie, najwyżej 8 na strategię. Po policzeniu tego badanie się kończy. Każde uruchomienie trafia do licznika prób.

## Strategie
Strategie 5.x pochodzą ze zlecenia, 6.x są nasze, a 7.x z przeglądu literatury i popularnych metod (`docs/przeglad.md`), o który właściciel poprosił w trakcie prac (D17). Dlatego jest ich więcej niż 14 (T33). Ustawienia, których nie wymieniono, są domyślne z `docs/moduly/spis-klockow.md`.

### 5.1 Harmoniczna H4 + Fibo H1
**Dlaczego:** Formacja harmoniczna wskazuje miejsce zwrotu, a Fibo na niższym interwale ma pokazać, że zwrot już się zaczął.

**Reguły:** Sygnał daje H4: dotknięcie strefy D formacji Gartley, Bat, Butterfly, Crab (tolerancja 3 p.p.). Potem w ciągu 12 świec H1 musi przyjść H1: reakcja w zniesieniu Fibo 61,8–78,6% ruchu co najmniej 2 × ATR(14). Wchodzę w godzinach 02:00–04:40 i 07:00–10:00 czasu nowojorskiego. SL: za X (Gartley, Bat) albo za strefą D (Butterfly, Crab). TP: połowa na 38,2% i połowa na 61,8% ruchu od A do D. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Formacja harmoniczna H4: tolerancja proporcji 5 p.p.
3. ważność 24 świece H1
4. Zniesienie Fibonacciego H1: najmniejszy ruch 1 × ATR(14)
5. Zniesienie Fibonacciego H1: strefa zniesienia od 50%
6. Zniesienie Fibonacciego H1: od czego liczyć, gdy potwierdza harmoniczną „od ostatniego ruchu w stronę D (127,2% i 161,8%)”
7. cała doba
8. ważność 48 świec H1; cała doba

### 5.2 Odbicie od Fibo w trendzie
**Dlaczego:** W trendzie dziennym korekta do strefy Fibo daje wejście po lepszej cenie, a pin bar pokazuje odrzucenie tej ceny.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H4: reakcja w zniesieniu Fibo 61,8–78,6% ruchu co najmniej 2 × ATR(14). Potem w ciągu 12 świec H1 musi przyjść H1: pin bar w stronę transakcji (knot co najmniej 67% świecy). Wchodzę w godzinach 02:00–04:40 i 07:00–10:00 czasu nowojorskiego. SL: za początkiem ruchu (100%). TP: połowa na końcu ruchu (0%), reszta na 127,2%. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Zniesienie Fibonacciego H4: strefa zniesienia od 50%
3. Kierunek trendu ze średnich D: szybka średnia 20 świec, wolna średnia 100 świec
4. ważność 24 świece H1
5. Pin bar H1: knot co najmniej 60% świecy
6. cała doba
7. ważność 24 świece H1; cała doba
8. TP 2 R

### 5.3 RSI na wsparciu
**Dlaczego:** Wyprzedany rynek na poziomie, który już wcześniej zatrzymał cenę, ma większą szansę na odbicie.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: cena jest na wsparciu (co najmniej 2 odbicia, strefa ±0,25 × ATR(14)); dla short na oporze. Sygnał daje H1: RSI(14) zamyka się z powrotem nad 30 (dla short pod 70). Sygnał jest ważny przez 4 świece H1. Wchodzę w godzinach 02:00–04:40 i 07:00–10:00 czasu nowojorskiego. SL: za ostatnim ekstremum ceny. TP: brak, wychodzę, gdy RSI dojdzie do 50. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. RSI wraca z wyprzedania lub wykupienia H1: próg wyprzedania (wykupienie = 100 − próg) 35
3. RSI wraca z wyprzedania lub wykupienia H1: okres RSI 7 świec
4. Cena na wsparciu lub oporze H4: ile odbić tworzy poziom 3
5. Cena na wsparciu lub oporze H4: strefa wokół poziomu: ± 0,5 × ATR(14)
6. cała doba
7. TP 2 R

### 5.4 Przecięcie średnich
**Dlaczego:** Po przecięciu średnich w stronę trendu dziennego ruch ma trwać dalej.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: SMA 50 przecina SMA 200 w stronę transakcji. Sygnał jest ważny przez 4 świece H1. Wchodzę przez całą dobę. SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę przy przeciwnym przecięciu średnich. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Kierunek trendu ze średnich D: szybka średnia 20 świec, wolna średnia 100 świec
3. Przecięcie średnich H1: szybka średnia 20 świec, wolna średnia 100 świec
4. Przecięcie średnich H1: SL: ile razy ATR(14) od wejścia 4
5. godziny 02:00–04:40 i 07:00–10:00
6. TP 2 R
7. TP 4 R

### 6.1 Wybicie Donchiana w trendzie
**Dlaczego:** Wybicie z kanału w stronę trendu dziennego łapie początek kolejnego odcinka ruchu, a kroczący SL pozwala mu trwać.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: cena przebija kanał z 20 świec w stronę transakcji. Sygnał jest ważny przez 1 świecę H1. Wchodzę przez całą dobę. SL: 2 × ATR(20) od wejścia. TP: brak, wychodzę po przebiciu kanału z 10 świec w drugą stronę. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Wybicie z kanału Donchiana H1: długość kanału 40 świec
3. Wybicie z kanału Donchiana H1: długość kanału 80 świec
4. Wybicie z kanału Donchiana H1: SL: ile razy ATR(20) od wejścia 4
5. Kierunek trendu ze średnich D: szybka średnia 20 świec, wolna średnia 100 świec
6. godziny 02:00–04:40 i 07:00–10:00

### 6.2 Wybicie z zakresu Asia
**Dlaczego:** Spokojna sesja azjatycka zbiera zlecenia po obu stronach zakresu, a otwarcie Europy wybija go częściej w stronę trendu dziennego.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: cena przebija zakres z godzin 20:00–00:00 NY w stronę transakcji. Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 00:00–10:00 czasu nowojorskiego. SL: 2 × ATR(20) od wejścia. TP: brak, wychodzę po przebiciu kanału z 10 świec w drugą stronę. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Wybicie z zakresu Asia H1: zakres do godziny (NY) 2
3. Wybicie z zakresu Asia H1: SL: ile razy ATR(20) od wejścia 4
4. Kierunek trendu ze średnich D: szybka średnia 20 świec, wolna średnia 100 świec
5. godziny 02:00–10:00
6. TP 2 R

### 6.3 Powrót RSI w trendzie
**Dlaczego:** Wyprzedanie na H1 przy rosnącym trendzie dziennym to zwykle korekta, po której ruch wraca do trendu.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: RSI(14) zamyka się z powrotem nad 30 (dla short pod 70). Sygnał jest ważny przez 4 świece H1. Wchodzę przez całą dobę. SL: za ostatnim ekstremum ceny. TP: brak, wychodzę, gdy RSI dojdzie do 50. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. RSI wraca z wyprzedania lub wykupienia H1: próg wyprzedania (wykupienie = 100 − próg) 40
3. RSI wraca z wyprzedania lub wykupienia H1: okres RSI 7 świec
4. Kierunek trendu ze średnich D: szybka średnia 20 świec, wolna średnia 100 świec
5. godziny 02:00–04:40 i 07:00–10:00
6. TP 2 R

### 6.4 Pin bar na poziomie dziennym
**Dlaczego:** Długi knot H4 na poziomie, który widzą wszyscy uczestnicy rynku, pokazuje odrzucenie ceny przez większych graczy.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: cena jest na wsparciu (co najmniej 2 odbicia, strefa ±0,25 × ATR(14)); dla short na oporze. Sygnał daje H4: pin bar w stronę transakcji (knot co najmniej 67% świecy). Sygnał jest ważny przez 4 świece H1. Wchodzę przez całą dobę. SL: za knotem świecy sygnału. TP: najbliższy przeciwny poziom, a gdy go nie ma, 2 × ryzyko. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Cena na wsparciu lub oporze D: strefa wokół poziomu: ± 0,5 × ATR(14)
3. Cena na wsparciu lub oporze D: ile odbić tworzy poziom 3
4. Pin bar H4: knot co najmniej 60% świecy
5. TP 1 R
6. TP 2 R

### 6.5 Objęcie na poziomie w trendzie
**Dlaczego:** Objęcie na H1 na wsparciu z H4 i w stronę trendu dziennego łączy trzy powody, dla których inni kupują w tym samym miejscu.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: cena jest na wsparciu (co najmniej 2 odbicia, strefa ±0,25 × ATR(14)); dla short na oporze oraz D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: objęcie w stronę transakcji (korpus obejmuje poprzedni korpus). Sygnał jest ważny przez 4 świece H1. Wchodzę w godzinach 02:00–04:40 i 07:00–10:00 czasu nowojorskiego. SL: za knotem świecy sygnału. TP: najbliższy przeciwny poziom, a gdy go nie ma, 2 × ryzyko. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Cena na wsparciu lub oporze H4: strefa wokół poziomu: ± 0,5 × ATR(14)
3. Cena na wsparciu lub oporze H4: ile odbić tworzy poziom 3
4. Kierunek trendu ze średnich D: szybka średnia 20 świec, wolna średnia 100 świec
5. cała doba
6. TP 1 R
7. TP 2 R

### 6.6 Dywergencja na poziomie
**Dlaczego:** Nowe ekstremum bez siły w RSI na poziomie H4 oznacza, że ruch traci paliwo tam, gdzie cena już wcześniej zawracała.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: cena jest na wsparciu (co najmniej 2 odbicia, strefa ±0,25 × ATR(14)); dla short na oporze. Sygnał daje H1: dywergencja RSI(14): nowy dołek ceny i wyższy dołek RSI (dla short odwrotnie). Sygnał jest ważny przez 4 świece H1. Wchodzę przez całą dobę. SL: za ostatnim ekstremum ceny. TP: brak, wychodzę, gdy RSI dojdzie do 50. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Dywergencja RSI H1: swing 3 świec
3. Dywergencja RSI H1: okres RSI 7 świec
4. Cena na wsparciu lub oporze H4: strefa wokół poziomu: ± 0,5 × ATR(14)
5. Cena na wsparciu lub oporze H4: ile odbić tworzy poziom 3
6. TP 2 R

### 7.1 Wymiatanie poprzedniego dnia
**Dlaczego:** Za szczytem i dołkiem poprzedniego dnia leży dużo cudzych SL. Gdy cena je zbierze i szybko wróci, przebicie było fałszywe, a rynek wraca do kierunku trendu dziennego.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje M15: cena schodzi pod dołek poprzedniego dnia o co najmniej 2 pipsy i najwyżej 0,5 × ATR(14) z D i najpóźniej w 4. świecy zamyka się z powrotem nad nim (dla short szczyt). Sygnał jest ważny przez 2 świece M15. Wchodzę w godzinach 02:00–11:00 czasu nowojorskiego. SL: za najdalszym punktem przebicia. TP: 2 × ryzyko. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Wymiatanie płynności z powrotem M15: poziom „zakres Asia, 20:00–00:00 NY”; godziny 02:00–05:00
3. Wymiatanie płynności z powrotem M15: poziom „poprzednia świeca”
4. Wymiatanie płynności z powrotem M15: poziom „ostatni swing”
5. Kierunek trendu ze średnich D: szybka średnia 8 świec, wolna średnia 33 świec

### 7.2 Powrót do luki w trendzie
**Dlaczego:** Silna świeca, po której zostaje luka między knotami, pokazuje pośpiech dużych zleceń. Powrót do tej luki daje wejście w stronę trendu po lepszej cenie.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: cena wraca do bliższej krawędzi luki z trzech świec (FVG; korpus środkowej co najmniej 1 × ATR(14), luka co najmniej 0,25 × ATR(14)), najpóźniej 24 świece po jej powstaniu w stronę transakcji. Sygnał jest ważny przez 2 świece H1. Wchodzę w godzinach 02:00–16:00 czasu nowojorskiego. SL: za świecami ruchu, który zostawił lukę. TP: 2 × ryzyko. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Powrót do luki (FVG) H1: wejście „zlecenie w połowie strefy”
3. Powrót do luki (FVG) H1: wejście „na zamknięciu świecy, która dotknęła luki i wróciła”
4. Powrót do luki (FVG) H1: SL „za dalszą krawędzią luki”
5. Powrót do luki (FVG) H1: rodzaj luki „odwrócona (iFVG): przebita zamknięciem działa w drugą stronę”

### 7.3 Wymiatanie, zmiana struktury i luka
**Dlaczego:** Po zebraniu SL za skrajnym punktem poprzedniego dnia zmiana struktury na M5 ma potwierdzać, że duzi gracze odwrócili kierunek, a luka pokazuje, gdzie cena może jeszcze wrócić przed ruchem.

**Reguły:** Szukam transakcji tylko wtedy, gdy M15: cena schodzi pod dołek poprzedniego dnia o co najmniej 2 pipsy i najwyżej 0,5 × ATR(14) z D i najpóźniej w 4. świecy zamyka się z powrotem nad nim, nie dawniej niż 4 godziny temu (dla short szczyt). Sygnał daje M5: świeca z korpusem co najmniej 1 × ATR(14) zamyka się nad ostatnim szczytem sprzed dołka ruchu, najpóźniej 24 świece po dołku (zmiana struktury, MSS), a potem cena wraca do luki, którą zostawił ten ruch (luka co najmniej 0,25 × ATR(14), najdalej 2 świece po przełamaniu; powrót najpóźniej 24 świece po przełamaniu) (dla short odwrotnie). Sygnał jest ważny przez 12 świec M5. Wchodzę w godzinach 02:00–16:00 czasu nowojorskiego. SL: za początkiem ruchu, który przełamał strukturę. TP: 2 × ryzyko. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. godziny 03:00–04:00 i 10:00–11:00 i 14:00–15:00
3. Wymiatanie płynności z powrotem M15: poziom „zakres Asia, 20:00–00:00 NY”; godziny 02:00–05:00
4. Przełamanie struktury (MSS, BOS) M5: wejście „na powrocie do połowy luki”
5. Przełamanie struktury (MSS, BOS) M5: wejście „na zamknięciu świecy przełamania”

### 7.4 Blok zleceń po przełamaniu struktury
**Dlaczego:** Ostatnia przeciwna świeca przed ruchem, który przełamał strukturę, ma pokazywać, gdzie duzi gracze zbierali pozycje. Przy powrocie do niej mogą bronić tej ceny w stronę trendu dziennego.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: cena wraca do bloku zleceń, czyli ostatniej przeciwnej świecy przed ruchem (do 5 świec przed jego początkiem), który przełamał strukturę (korpus przełamania co najmniej 1, a wysokość bloku najwyżej 1 × ATR(14)), najpóźniej 120 świec później. Sygnał jest ważny przez 2 świece H1. Wchodzę w godzinach 02:00–16:00 czasu nowojorskiego. SL: za blokiem i początkiem ruchu. TP: 2 × ryzyko. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Blok zleceń H1: która świeca jest blokiem „ta z początkiem ruchu”
3. Blok zleceń H1: ruch musi zostawić lukę (FVG) „tak”
4. Blok zleceń H1: wejście „zlecenie w połowie strefy”
5. Blok zleceń H1: rodzaj bloku „przełamany (breaker): po zamknięciu za nim działa w drugą stronę”

### 7.5 Turtle Soup
**Dlaczego:** Wybicie z 20 dni przyciąga graczy podążających za trendem. Gdy trend dzienny jest słaby, wiele takich wybić zawodzi, a zamykanie ich pozycji pcha cenę z powrotem.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: nie ma wyraźnego trendu: ADX(14) jest niższy niż 30. Sygnał daje H1: cena schodzi pod dołek z 20 dni, sprzed co najmniej 4 sesji, o co najmniej 2 pipsy i najwyżej 5 × ATR(14) z D i tego samego dnia wraca ponad 5 pipsów nad niego (dla short szczyt). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–16:00 czasu nowojorskiego. SL: za najdalszym punktem przebicia. TP: 2 × ryzyko. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Wymiatanie płynności z powrotem H1: kiedy liczy się powrót „dzień zamyka się za poziomem, a następnego cena wraca o ponad 5 pipsów”
3. Wymiatanie płynności z powrotem H1: kiedy liczy się powrót „świeca zamyka się po właściwej stronie”
4. Wymiatanie płynności z powrotem H1: Z ilu dni szczyt i dołek 10 dni
5. Wymiatanie płynności z powrotem H1: Z ilu dni szczyt i dołek 55 dni
6. Siła trendu (ADX) D: próg ADX 20

### 7.6 Wybicie po ściśnięciu
**Dlaczego:** Po najwęższym dniu z tygodnia zlecenia zbierają się po obu stronach ceny, więc odejście od otwarcia doby o połowę tego zakresu może potrwać do końca dnia.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: poprzednia świeca była ściśnięta (najwęższa z 7 świec albo świeca wewnętrzna, zarazem najwęższa z 4). Sygnał daje H1: cena odchodzi od otwarcia doby (18:00 NY) w stronę transakcji o 0,5 × wczorajszy zakres. Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 18:00–12:00 czasu nowojorskiego. SL: na otwarciu doby. TP: brak, wychodzę o 16:00 NY tego samego dnia. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Ściśnięcie przed wybiciem D: układ „NR7: najwęższa z 7”
3. Ściśnięcie przed wybiciem D: układ „NR4: najwęższa z 4”
4. Ściśnięcie przed wybiciem D: układ „świeca wewnętrzna”
5. Wybicie od otwarcia doby H1: ile razy ta odległość 1
6. Wybicie od otwarcia doby H1: miara odległości „stretch Crabela z 10 dni”, ile razy ta odległość 1
7. Wybicie od otwarcia doby H1: miara odległości „zakres Dual Thrust z 4 dni”

### 7.7 Dzień nietypowy
**Dlaczego:** Dzień, w którym cena odeszła od otwarcia dużo dalej niż zwykle, częściej kończy się dalej w tę samą stronę. W spokojniejszym rynku taki ruch rzadziej jest zwykłym szumem.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: niedawna dzienna zmienność nie jest wysoka (poza najwyższymi 30% z ostatnich 250 dni, znana po zamknięciu doby). Sygnał daje H1: świeca zamyka się w stronę transakcji dalej od otwarcia doby niż średnia i 2 × odchylenie z 30 dni. Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–12:00 czasu nowojorskiego. SL: 50% drogi od otwarcia doby do progu. TP: brak, wychodzę o 16:00 NY tego samego dnia. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Dzień nietypowy H1: próg: ile odchyleń 1
3. Dzień nietypowy H1: próg: ile odchyleń 1,5
4. Dzień nietypowy H1: SL w trakcie dnia: część drogi do progu 0
5. Dzień nietypowy H1: kiedy i w którą stronę „następnego dnia, przeciw ruchowi”, zwykły ruch liczony z 20 dni, próg: ile odchyleń 1,5; godziny 19:00–12:00
6. Dzień nietypowy H1: kiedy i w którą stronę „następnego dnia, za ruchem”, zwykły ruch liczony z 20 dni, próg: ile odchyleń 1,5; godziny 19:00–12:00
7. Stan zmienności D: zmienność ma być „wysoka”

### 7.8 Luka weekendowa
**Dlaczego:** Wyjątkowo duża luka po weekendzie bywa przesadą i cofa się w ciągu tygodnia. W najbardziej burzliwych dniach luka częściej jest nową informacją niż przesadą, więc wtedy nie gram.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: niedawna dzienna zmienność nie jest wysoka (poza najwyższymi 10% z ostatnich 250 dni, znana po zamknięciu doby). Sygnał daje M15: luka weekendowa przeciw transakcji (wśród 10% największych w tę stronę ze wszystkich wcześniejszych weekendów), mierzona od piątku 16:45 do niedzieli 18:15 NY. Sygnał jest ważny przez 2 świece H1. Wchodzę przez całą dobę. SL: 1,5 × ATR(14) z D od wejścia. TP: brak, a najpóźniej wychodzę o 16:00 NY w piątek. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Luka weekendowa M15: największe luki w każdą stronę 5%
3. Luka weekendowa M15: największe luki w każdą stronę 15%
4. Luka weekendowa M15: wyjście o 16:00 NY w „środę”
5. Luka weekendowa M15: wyjście o 16:00 NY w „poniedziałek”
6. Luka weekendowa M15: duża luka według „ATR(14) z D”, TP „cena z piątku 16:45”

### 7.9 Bollinger w konsolidacji
**Dlaczego:** Gdy cena od dwóch tygodni krąży w miejscu, wyjście za wstęgę to częściej chwilowe wychylenie niż początek trendu, więc cena wraca do średniej.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: cena krąży w miejscu: po 10 świecach odeszła o mniej niż 30% drogi, którą przeszła. Sygnał daje H4: cena zamyka się z powrotem nad dolną wstęgą Bollingera (20 świec, 2 × odchylenie), ale jeszcze pod średnią (dla short pod górną i nad średnią). Sygnał jest ważny przez 1 świecę H4. Wchodzę przez całą dobę. SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę, gdy świeca zamknie się po drugiej stronie średniej. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Wstęga Bollingera H4: długość średniej 5 świec, szerokość wstęgi 1 × odchylenie
3. Wstęga Bollingera H4: długość średniej 25 świec, szerokość wstęgi 2,5 × odchylenie
4. Wstęga Bollingera H4: długość średniej 50 świec, szerokość wstęgi 2,5 × odchylenie
5. Wstęga Bollingera H4: sygnał „od razu po wyjściu za wstęgę”

### 7.10 Powrót po przesadzie
**Dlaczego:** Umiarkowany trend zwykle trwa, a zbyt gwałtowny ruch się cofa. Gramy cofnięcie dwudniowej przesady w stronę spokojnego trendu z kilku miesięcy.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: trend jest wzrostowy, ale bez przesady: siła ruchu φ z horyzontu 64 świec jest dodatnia i nie większa niż 1,9 (dla short odwrotnie). Sygnał daje H4: zbyt silny spadek: siła ruchu φ z horyzontu 12 świec schodzi poniżej −1,9 (dla short zbyt silny wzrost: φ przekracza 1,9). Sygnał jest ważny przez 1 świecę H4. Wchodzę przez całą dobę. SL: 2,5 × ATR(14) od wejścia. TP: brak, wychodzę, gdy φ wróci do zera. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Powrót po zbyt silnym ruchu (φ) H4: próg przesady 1,5
3. Powrót po zbyt silnym ruchu (φ) H4: próg przesady 2,2
4. Powrót po zbyt silnym ruchu (φ) H4: horyzont φ 24 świec
5. Trend bez przesady (φ) D: kierunek „w obie strony”
6. Trend bez przesady (φ) D: granica przesady 2,5

### 7.11 Okrągłe poziomy
**Dlaczego:** Tuż za okrągłymi cenami zbierają się zlecenia SL. Gdy cena przez nie przejdzie, ich realizacja popycha ją dalej w tę samą stronę.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje M15: cena zamyka się 5–20 pipsów nad okrągłym poziomem (co 100 pipsów), pod którym była od co najmniej 24 świec H1 (dla short pod poziomem). Sygnał jest ważny przez 2 świece M15. Wchodzę w godzinach 02:00–12:00 czasu nowojorskiego. SL: za poziomem: 10 pipsów albo 0,5 × ATR(14) z H1, zależnie co dalej. TP: 1,5 × ryzyko, a najpóźniej o 16:00 NY zamykam pozycję. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Okrągłe poziomy M15: gra „odbicie od poziomu”, SL: najmniej za poziomem 15 pipsów
3. Okrągłe poziomy M15: odstęp poziomów 50 pipsów
4. Okrągłe poziomy M15: zamknięcie pozycji „bez stałej godziny”
5. Okrągłe poziomy M15: poziom nieprzebity zamknięciem od 48 świec H1
6. Okrągłe poziomy M15: odstęp poziomów 50 pipsów, TP „2 pipsy przed następnym poziomem”

### 7.12 Pierwsze cofnięcie
**Dlaczego:** W silnym trendzie pierwszy powrót do średniej to miejsce, w którym dołączają spóźnieni, a przebicie szczytu świecy cofnięcia pokazuje, że ruch wraca.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie). Sygnał daje H1: w silnym trendzie wzrostowym (na szczycie ruchu ADX(14) jest powyżej 30 i rośnie) cena pierwszy raz od co najmniej 10 świec wraca do średniej EMA 20 i w ciągu 3 świec przebija jej szczyt (dla short odwrotnie). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–12:00 czasu nowojorskiego. SL: za dołkiem cofnięcia (dla short za szczytem). TP: szczyt sprzed cofnięcia, a gdy jest bliżej niż SL: 2 × ryzyko. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Pierwsze cofnięcie do średniej H1: najmniejszy ADX(14) 25
3. Pierwsze cofnięcie do średniej H1: ADX oceniany „w świecy cofnięcia”
4. Pierwsze cofnięcie do średniej H1: wejście „po zamknięciu z powrotem nad średnią”
5. TP 2 R
6. Pierwsze cofnięcie do średniej H1: kroczący SL za dołkiem z ostatnich 10 świec

### 7.13 Euro przed fixingiem EBC
**Dlaczego:** Klienci banków w Europie zamawiają dolara po kursie fixingu EBC, a banki kupują go wcześniej, więc euro ma słabnąć od rana do około 14:10 we Frankfurcie.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień roboczy w krajach euro (bez świąt TARGET). Sygnał daje H1: każdego dnia o 08:00 we Frankfurcie gram: euro w dół (tylko EURUSD). Sygnał jest ważny przez 1 świecę M15. Wchodzę przez całą dobę. SL: 3 × ATR(20) od wejścia. TP: brak, wychodzę o 14:10 we Frankfurcie. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję.

**Warianty:**
1. bez zmian
2. Stała godzina H1: wejście: godzina 12, wyjście: godzina 14, wyjście: minuta 0
3. Stała godzina H1: zegar wejścia „UTC, bez czasu letniego”, wejście: godzina 7, zegar wyjścia „UTC, bez czasu letniego”, wyjście: godzina 13, wyjście: minuta 0
4. Stała godzina H1: zegar wejścia „Nowy Jork”, wejście: godzina 3, zegar wyjścia „Nowy Jork”, wyjście: godzina 11, wyjście: minuta 0
5. Stała godzina H1: SL: ile razy ATR(20) od wejścia 6
6. Stała godzina H1: co ma zrobić cena „dolar w górę (EURUSD i AUDUSD short, USDCHF long)”
7. Stała godzina H1: co ma zrobić cena „euro w górę (tylko EURUSD)”, zegar wejścia „Londyn”, wejście: godzina 16, wejście: minuta 5, zegar wyjścia „Nowy Jork”, wyjście: godzina 16, wyjście: minuta 0

### 7.14 Koniec miesiąca po fixingu
**Dlaczego:** W ostatnim dniu miesiąca fundusze wyrównują zabezpieczenia po kursie z 16:00 w Londynie. Ich zlecenia przesuwają cenę przed fixingiem, a potem część ruchu ma wrócić.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest ostatni dzień roboczy miesiąca w Londynie. Sygnał daje H1: o 16:03 w Londynie gram przeciw ruchowi z ostatnich 18 minut (fixing w Londynie: do 13 lutego 2015 wejście 2 minuty wcześniej). Sygnał jest ważny przez 1 świecę M5. Wchodzę przez całą dobę. SL: 2 × ATR(20) sprzed mierzonego ruchu, od wejścia. TP: brak, wychodzę o 16:15 w Londynie. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Godzina po ruchu ceny H1: wyjście: godzina 17, wyjście: minuta 0
3. Godzina po ruchu ceny H1: ruch liczony od: ile minut przed wejściem 63 minut
4. Godzina po ruchu ceny H1: zmiany godzin w historii „te same godziny przez cały okres”, wejście: godzina 17, wejście: minuta 0, ruch liczony od: ile minut przed wejściem 120 minut, ruch liczony do: ile minut przed wejściem 60 minut, wyjście: godzina 12, wyjście: minuta 0
5. Godzina po ruchu ceny H1: najmniejszy ruch: ile razy typowy o tej porze 1

### 7.15 Przed decyzją Fed
**Dlaczego:** Kto trzyma obce waluty przed decyzją Fed, bierze na siebie niepewność i ma dostawać za to zapłatę: dolar słabnie od rana do ogłoszenia.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień planowej decyzji Fed. Sygnał daje H1: każdego dnia o 08:00 w Londynie gram: dolar w dół (EURUSD i AUDUSD long, USDCHF short). Sygnał jest ważny przez 1 świecę M15. Wchodzę przez całą dobę. SL: 5 × ATR(20) od wejścia. TP: brak, wychodzę 5 minut przed ogłoszeniem decyzji Fed. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję.

**Warianty:**
1. bez zmian
2. Stała godzina H1: kiedy wychodzę „o podanej godzinie”
3. Stała godzina H1: zegar wejścia „Nowy Jork”, wejście: godzina 18, wejście: minuta 5
4. Stała godzina H1: SL: ile razy ATR(20) od wejścia 8

### 7.16 Po decyzji EBC
**Dlaczego:** Decyzja EBC i konferencja niosą więcej treści, niż rynek wycenia od razu, więc ruch z pierwszej godziny ma trwać do końca dnia w Nowym Jorku.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień planowej decyzji EBC. Sygnał daje H1: o 14:45 we Frankfurcie gram za ruchem z ostatnich 60 minut (decyzje EBC: od 21 lipca 2022 wejście 30 minut później, wyjście bez zmian); EURUSD, EURGBP i EURAUD. Sygnał jest ważny przez 1 świecę M5. Wchodzę przez całą dobę. SL: 1 × ATR(20) sprzed mierzonego ruchu, od wejścia. TP: brak, wychodzę o 16:00 w Nowym Jorku. Gdy SL z sygnału wypada bliżej niż 10 pipsów, nie ma transakcji. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Godzina po ruchu ceny H1: SL: ile razy ATR(20) od wejścia 2
3. Godzina po ruchu ceny H1: kiedy wychodzę „w piątek o 16:00 w Nowym Jorku”
4. Godzina po ruchu ceny H1: pary „tylko EURUSD”

### 7.17 Momentum tygodniowe
**Dlaczego:** Kierunek ceny z ostatnich miesięcy ma się utrzymywać w następnych dniach. To wzorzec dla innych strategii trendowych: powinny dać więcej niż on.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: większość zmian ceny z 21, 63 i 252 świec jest w stronę transakcji. Sygnał daje H4: świeca zamyka się w poniedziałek o 05:00 w Nowym Jorku (kierunek wybiera kontekst, a gdy pasują oba, rzut monetą). Sygnał jest ważny przez 1 świecę H1. Wchodzę przez całą dobę. SL: 5 × ATR(14) od wejścia. TP: brak, trzymam do piątku. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Kierunek ostatnich miesięcy D: które okna decydują „tylko długie”
3. Kierunek ostatnich miesięcy D: które okna decydują „tylko średnie”
4. Kierunek ostatnich miesięcy D: które okna decydują „wszystkie trzy zgodnie”

## Co wiedzieliśmy przed badaniem
Wybór strategii 7.x opiera się na pracach i publicznych testach, z których część obejmuje lata badania, a kilka także lata sejfu. Dodatni wynik takiej strategii nie jest więc w pełni niezależnym potwierdzeniem. Literatura mówi, że reguły techniczne na głównych parach po 2009 roku zarabiają przed kosztami blisko zera, więc wynik „brak przewagi” jest najbardziej prawdopodobny. Wyraźnie dodatni wynik najpierw sprawdzamy jako możliwy błąd.

## Znane ograniczenia
- Ceny są bid. Między 16:45 a 18:00 czasu nowojorskiego spread rośnie i bid odsuwa się od środka, więc świece H1 i H4 z tej pory mogą mieć sztuczny knot. Wejść wtedy nie ma, ale sygnał z takiej świecy może powstać.
- Część strategii potrzebuje długiej historii i zaczyna później niż dane: 7.10 w 2012 roku, 7.8 pod koniec 2011, 7.7 pod koniec 2010, 7.17 we wrześniu 2010. Skraca to naukę, a nie okna testu.
- Prawdziwa historia spreadu nie jest znana. Zastępują ją stałe spready z tabeli kosztów, wynik przy kosztach większych o połowę i próg spreadu.
- Losowe minuty wejścia przesuwają transakcje, ale nie sprawdzają, czy ważny jest sam poziom cenowy: Fibo i wsparcia nie mają porównania z poziomami losowymi.
- Daty decyzji Fed i EBC są wpisane ręcznie (T41).
- Kalibracja puszcza przez całą metodę siedem prostych strategii na sztucznych cenach. Nie ma wśród nich potwierdzeń ani strategii z przewagą zależną od godziny. Dodana przewaga to 15-dniowe trendy o sile 0,5 dziennej zmienności. Trendy o sile 0,35 metoda znajdowała w ok. 60% zestawów, więc „Brak przewagi” nie wyklucza przewagi małej.

## Aneksy
**Aneks 1 (29.12.2026, wersja 1.4.0): silnik zna zarządzanie pozycją.** Reguły badania, strategie, okna, koszty i statystyka zostają bez zmian. Żadna strategia z badania nie ma zarządzania.
- Dowód, że bez zarządzania nic się nie zmieniło: silnik 1.3.0 i 1.4.0 dostały te same 1500 losowych światów (`swiat` z `tests/test_drugi_silnik.py`, oba tryby konfliktu, 82 898 transakcji) i dały wszystkie kolumny wyniku takie same co do bitu. Skróty dwóch części: `95c94359247cd7bef91fd156` i `4c406e24afa119aead98ad76`.
- Dlatego kalibracji nie powtarzamy: liczy strategie bez zarządzania, więc dałaby te same liczby (T95).
- Kod ma inny odcisk. Test powtórzony w 1.4.0 jest nową próbą, a rundy 1–3 odtwarza się na ich własnych commitach.
- Obok werdyktu, bez wpływu na niego, doszły dwie liczby: wejście minutę później i średni R w spokojne, zwykłe i nerwowe dni (T98).
- Strategii z zarządzaniem to badanie nie oceniało. Są do własnych testów, z tym samym licznikiem prób i werdyktem.

**Aneks 2 (29.12.2026, wersja 1.5.0): losowe poziomy obok werdyktu.** Strategia z klockiem, który mówi „cena jest na tym poziomie”, dostaje porównanie ze stu wersjami o poziomach w przypadkowych miejscach (T99). Reguły losowania zapisaliśmy przed pierwszym liczeniem. Silnik, okna, koszty, statystyka i werdykt zostają bez zmian, a zwykłe klocki dają te same zdarzenia co do bitu. Losowe wersje nie są próbami, bo żadnej nie da się wybrać.

**Aneks 3 (31.12.2026, wersja 1.8.0): dni z wejściem i odmiana słów.** Zmieniły się `ocena.py` i `strategia.py`. Reguły badania, strategie, okna, koszty, statystyka i warunki werdyktu zostają bez zmian.
- „Rozłożenie w czasie” liczy daty wejścia w Nowym Jorku zamiast dni rynku od 17:00 (T105). Ta liczba stoi obok werdyktu i nie bierze w nim udziału.
- Powody werdyktu i opis strategii odmieniają liczby („1 transakcja”, „po 1 dniu”), a dla równych godzin „od” i „do” jest osobny komunikat.
- Porównanie: pięć strategii z wariantami na tych samych sztucznych cenach, wersja 1.7.1 i 1.8.0. Wszystkie 419 transakcji, przedziały i werdykty są takie same. Różnią się tylko odcisk kodu, liczba dni i odmiana słów.
- Kalibracja od nowa, na kodzie wersji 1.8.0, tylko sztuczne ceny:

| Próba | Zestawy | „Obiecująca” | Kontrola |
|---|---|---|---|
| szum bez kosztów | 200 | 1,5% | przeszła |
| szum z kosztami | 200 | 0% | przeszła |
| dodana przewaga | 50 | 100% | przeszła |
| metoda zepsuta celowo | 200 | 4% | nie przeszła, tak jak powinna |

- Kod ma inny odcisk. Test powtórzony w 1.8.0 jest nową próbą, a badanie i rundy 1–3 odtwarza się na ich własnych commitach. Odcisku nowej metody celowo tu nie ma: jego wpisanie pozwoliłoby policzyć zamknięte badanie od nowa (`cli.badanie`).
