# Moduł: badanie, statystyka, kalibracja

Pliki: `badanie.py` (wybór wariantu, okna, komplet obliczeń), `pracownik.py` (jedna para w jednym procesie), `silnik/losowe.py`, `statystyka.py`, `ocena.py` (werdykty), `protokol.py` (zamrożone badanie, sejf, odtworzenie), `kalibracja.py` (sztuczne ceny ze znaną odpowiedzią). Zasady badania są w `docs/protokol.md`, tu jest tylko to, co trzeba wiedzieć przy zmianie kodu.

## Kolejność obliczeń
1. Wszystkie warianty wszystkich strategii na całym zakresie, każdy z wpisem w liczniku **przed** liczeniem.
2. Dla każdego okna testu wybór wariantu z transakcji otwartych wcześniej niż 7 dni przed oknem. Porównywana jest średnia pomniejszona o błąd standardowy, przy co najmniej 30 transakcjach. Bez takiego wariantu zostaje pierwszy.
3. Wynik strategii to sklejone okna testu. Inny wariant z nowego okna nie wchodzi w parę, w której trwa jeszcze transakcja z poprzedniego.
4. Tylko dla wybranych wariantów: koszty × 1,5, bez kosztów, cztery wielkości spreadu, 1000 losowych strategii i wersje bez kolejnych klocków. Kontrole sklejane są tym samym wyborem okien, więc różni się w nich tylko jedna rzecz.
5. Przedziały, poprawka Holma na wszystkie strategie naraz, werdykt.

Najpierw strażnik przyszłości sprawdza wszystkie warianty i wersje bez klocka, podzielony na części dla wszystkich procesów (`Kontrola`, T81, T82). Para jest liczona, gdy przeszły wszystkie jej części. Wpisy w liczniku powstają przed kontrolą, więc zatrzymana strategia też w nim zostaje. `tester badanie --straznik` puszcza samą kontrolę przed badaniem i zapisuje w `straznik.json`, co przeszło (T55).

Każda skończona para zapisuje wynik częściowy, więc przerwane badanie rusza od miejsca przerwania. Nazwa pliku zależy od zasad, wersji metody i odcisku cen, dlatego stary wynik nie może wejść do nowego badania. Plik bez wpisu w liczniku jest liczony od nowa.

## Losowe strategie
Każda transakcja dostaje inną minutę wejścia, a zostają: para, kierunek, godzina, odległość SL i TP, sposób zamykania i koszty.
- Transakcje z jednego tygodnia przesuwają się razem, o tyle samo tygodni na wszystkich parach. Inaczej jeden zakład na dwóch parach stałby się dwoma niezależnymi i porównanie byłoby za łatwe.
- Minuta pochodzi z całego okresu testu, a nie z okolic transakcji. Tuż przed sygnałem cena robi ruch, który ten sygnał wywołuje, więc bliskie losowania zarabiałyby na wiedzy z przyszłości.
- Gdy trafiona minuta jest niedozwolona (weekend, SL kroczący już za ceną, warunek wyjścia spełniony), brana jest pierwsza dozwolona minuta tej godziny **później**. Najbliższa wymagałaby wiedzy, kiedy warunek się skończy.
- Wyjście na sygnał działa na losowej transakcji tak samo jak na prawdziwej.
- Strategia, która jest samą godziną, dostaje losowe strategie o innych godzinach. Godzina jest wspólna dla wszystkich par i transakcji jednej losowej strategii. Pozycja bez godziny wyjścia może zacząć się o każdej porze doby. Zostaje ta sama doba rynku, więc przy wybranych dniach poniedziałek może zacząć się też w niedzielę wieczorem. Średnie porównywane są po podzieleniu przez swój błąd (T37).
- Porównanie do werdyktu nie patrzy na kontekst, tak jak mówi zlecenie. Dopiero przy liczeniu wkładu sygnału losowane są tylko minuty, w których kontekst był spełniony. Dla poziomów (wsparcie, opór, Fibo) kontekst oznacza „cena jest w strefie”, a wejście pada zwykle już po odbiciu, więc losowe wejścia stoją bliżej poziomu niż prawdziwe. Raport o tym mówi.

## Strategie, które trzymają pozycję przez weekend
- Przerwa przed oknem testu rośnie o tyle, o ile najdłuższa transakcja przekracza 5 dni (`badanie.przerwa`).
- Bootstrap losuje serie tygodni o średniej długości równej podwojonemu czasowi trzymania (`pracownik.tygodni_razem`), a losowe strategie przesuwają całe bloki tylu tygodni. Przy pojedynczych tygodniach przedział byłby za wąski, bo sąsiednie transakcje dzielą ten sam ruch. Drugi przedział powstaje z serii po 4 tygodnie i liczy się ostrożniejszy (T62).
- Gdy pozycję kończy kontekst, losowa transakcja trwa tyle, ile planowo trwałaby prawdziwa, i kontekstu nie czyta (`na_czas`).

## Kolejne rundy
`tester badanie --runda N` bierze zakres z `strategie/runda-N.json`, zasady z `docs/runda-N.md`, a wyniki zapisuje w `runda-N/`. `wczesniej` to liczba strategii z poprzednich badań; w poprawce Holma każda ma p = 1. Sejf jest dla rund zamknięty w kodzie.

## Wkład klocka
Różnica średnich: z klockiem minus bez niego, z przedziałem liczonym na tych samych wylosowanych tygodniach, osobno z kosztami i bez nich.
- „Poprawia wynik, ale bez kosztów różnica nie jest pewna” znaczy, że część poprawy może pochodzić z samego kosztu: klocek odsuwa SL, więc ten sam spread jest mniejszą częścią ryzyka.
- Bez sygnału jego rolę przejmuje potwierdzenie z najwyższego interwału. Gdy potwierdzeń nie ma, sygnał zastępują losowe chwile, w których kontekst był spełniony.
- Klocek, który bez sygnału traci punkt odniesienia, podaje w `Klocek.bez_sygnalu`, czym go zastąpić (Fibo mierzone od harmonicznej wraca do zwykłego odbicia).

## Kalibracja
`tester kalibracja` puszcza całe badanie na szumie, z `--przewaga` na szumie z dodanymi trendami, a z `--zepsuta` psuje badanie celowo: wybór wariantu widzi okno, na którym jest oceniany. Sprawdza trzy rzeczy: jak często werdykt „Obiecująca” pojawia się bez powodu, czy dodana przewaga zostaje znaleziona i czy sama kontrola potrafi nie przejść. Próba z `--zepsuta` musi mieć tyle samo zestawów co próba na szumie: to podglądanie zawyża średni wynik tylko o ok. 0,01R i na 24 zestawach pozostaje niezauważone. Przeciek mniejszy niż ok. 0,005R nie zostanie wykryty także na 200 zestawach. `--runda N` puszcza zamiast tego całe badanie rundy: jej strategie, pary i lata. Każda strategia ma wtedy też osobny próg, bo zbyt łatwe porównanie w jednej ginęłoby w średniej wszystkich. Jedna ze strategii zwykłej kalibracji jest samą godziną, bo jej porównanie z losowymi liczy się inaczej. `--wklad` sprawdza dodatkowo, jak często klocek na szumie „poprawia” albo „pogarsza” wynik. Zmiana w tych plikach wymaga powtórzenia kalibracji.

## Liczby obok werdyktu
`seriami` (przedział, p i p po poprawce przy losowaniu serii tygodni, `dlugosc` serii), `na_granicy` (inne losowanie mogłoby zmienić werdykt i nic innego nie stoi na przeszkodzie), `sciagniete`, `wykrywalna`, `prog_przerwania` (spadek w ciągu roku liczony od początku roku), `szansa_w_sejfie`. Żadna nie zmienia werdyktu (T36, T46, T50, T51).

`odpornosc.dni_ny` to liczba różnych dat wejścia w Nowym Jorku, jak na liście transakcji (T105). Wyniki sprzed 1.8.0 mają w tym miejscu `dni`: dni rynku od 17:00. `polowy` dzielą czas między pierwszą a ostatnią transakcją, nie okres testu.

`zmiennosc` dzieli wynik na spokojne, zwykłe i nerwowe dni: ATR(14) z ostatniej świecy D zamkniętej przed wejściem jest porównywany z poprzednimi 250 dniami tej pary (T98). Progów nie wolno brać z samych transakcji, bo zależałyby od dni, które dopiero przyjdą. Przedział 95% jest dopiero od 30 transakcji z co najmniej 10 tygodni, bo losowane są całe tygodnie.

Raport opisuje wersję podstawową strategii, a w teście grają wersje wybrane rok po roku. Dlatego pod opisem jest zdanie, które wersje dały wynik. „Kiedy przestać” jest tylko przy strategii z przewagą.

## Losowe poziomy
`Praca("poziomy")` liczy `ILE_POZIOMOW` wersji strategii po `Strategia.z_losowymi(nr)` i skleja je z tych samych okien i wariantów co wynik (`badanie._poziomy`). Reguły losowania są w T99.
- Klocek bierze w tym udział, gdy ma `Klocek.losowy`. Fibo mierzone od harmonicznej nie bierze, bo jego poziom zależy od innego klocka (`Warunek.ma_poziom`).
- Losuj tylko przez `ulamki` od chwili i strony zdarzenia. Strażnik losowych wersji nie widzi, więc każdy taki klocek musi mieć test, że nie zna przyszłości.
- Pierwsza z wersji (`NA_MIEJSCU`) to sama strategia, ale tylko z poziomami, które dało się wylosować. Z nią porównujemy, a nie z pełnym wynikiem. Ekran i raport piszą, ile transakcji przez to odpadło.
- Liczą się tylko okna, w których wybrany wariant ma taki klocek (5.1 ma też wersje bez niego). W pozostałych wszystkie wersje miałyby te same transakcje.
- W liczniku jest to jeden wpis „losowe” na wariant, nie próba. Liczba transakcji w tym wpisie to suma wszystkich wersji.

## Pułapki
- Moneta z T42 rozstrzyga przed potwierdzeniami. Po nich wiedziałaby, która strona zostanie potwierdzona.
- Gdy strategia zegarowa trzyma pozycję przez większość doby, losowe godziny pochodzą z całej doby. W wąskim pasku losowe strategie byłyby jej kopiami.
- Sztuczna cena musi być ciągła wewnątrz minuty (szczyt i dołek z mostu Browna). Gdy skacze, SL wypełnia się lepiej niż cena, która naprawdę była na rynku, i szum zaczyna zarabiać.
- Tygodnie bez transakcji też są losowane. Bez nich przedział byłby za wąski.
- `badanie.OPOZNIENIA` (5, 15, 60) wchodzi do skrótu zamrożonych protokołów. Nowe opóźnienie dopisuj do `WSZYSTKIE_OPOZNIENIA`, inaczej program odmówi badania i rund.
- `Praca` i `Zadanie` są kluczem wyniku częściowego. Nowe pole, które zmienia wynik, musi się w nich znaleźć.
