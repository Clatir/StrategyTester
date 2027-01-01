# Zmiany

## 1.8.0 (2026-12-31)
- **Automat nie liczy dwa razy tego samego.** Gdy strategia ma własny stop loss, ustawienia stop lossu z sygnału niczego nie zmieniają. Automat mimo to je sprawdzał, a każda taka powtórka zajmowała miejsce w limicie i na stałe podnosiła licznik prób. Teraz ją pomija.
- **Ta sama strategia w dwóch kartach:** gdy druga karta zapisała zmiany, program pokazuje obie wersje i pyta, która ma zostać. Dotąd późniejszy zapis kasował wcześniejszy bez ostrzeżenia, a test mógł policzyć inne zasady niż te na ekranie.
- „Plik ustawień strategii” z ekranu „Wynik” ma też warianty, tak jak plik z edytora.
- Wynik da się powtórzyć i otworzyć w edytorze także po zmianie samej nazwy albo uzasadnienia strategii.
- Filtr „strata” pokazuje tylko wyniki poniżej zera. Transakcje zamknięte dokładnie na zero mają własną pozycję na liście.
- „Rozłożenie w czasie” liczy te same daty co lista transakcji, według Nowego Jorku. Wcześniejsze wyniki zostają przy dawnym liczeniu i mówią o tym.
- Program ostrzega, gdy w wybranych godzinach i dniach nie wejdzie ani razu, na przykład 16:45–18:00 w Nowym Jorku. Widać to, zanim test zużyje próby.
- Jaśniejsze komunikaty: przy pliku, który nie jest strategią, przy godzinach „od” i „do” takich samych oraz przy zbyt krótkim okresie dla wariantów.
- Ekran mówi, od której godziny liczy się dzień testu i jak dzielone są połowy wyniku. Zniknęły błędy w rodzaju „1 transakcji” i „po 1 dni”.
- Wejścia, koszty i warunki werdyktu się nie zmieniły. Kod oceny jest jednak inny, więc powtórzony test to nowa próba, a przed otwarciem sejfu trzeba go powtórzyć.

## 1.7.1 (2026-12-29)
- Wynik Automatu podaje najlepszą, środkową i najsłabszą konfigurację tylko spośród tych, które mają dość transakcji do oceny. Dotąd za najlepszą uchodziła czasem taka z jedną szczęśliwą transakcją.
- W tabeli konfiguracji te ze zbyt małą liczbą transakcji stoją na końcu, gdy sortujesz według średniego wyniku, przedziału albo trafności. Nadal widać je wszystkie.
- Zmienił się tylko ekran. Wyniki i werdykty są te same.

## 1.7.0 (2026-12-29)
- **Automat trzyma się godzin i dni wpisanych w strategii.** Dotąd szablon „Po trochu wszystkiego” sprawdzał też inne. Teraz przy takiej strategii lista wartości mówi „zostają godziny ze strategii”, a zaznaczenie pola włącza szukanie innych. Strategiom bez własnych godzin i dni Automat nadal je dobiera. Szablon „Dopasuj godziny i dni” działa jak dotąd, bo po to jest.
- Własny szablon i wybór wartości zapamiętany wcześniej z zaznaczonymi godzinami dalej je sprawdza. Wystarczy je odznaczyć.
- Metoda liczenia się nie zmieniła. Wyniki, werdykty i zlecenia już dodane do kolejki zostają takie same.

## 1.6.2 (2026-12-29)
- Gdy w teście grał wariant z innymi godzinami, dniami, granicami SL i TP albo zarządzaniem, panel „Założenia” pokazywał tylko zasady wersji podstawowej. Teraz podaje zasady wersji, które naprawdę grały, i w ilu oknach testu.
- Wykres transakcji zaznacza porę wejścia tej wersji, która zawarła transakcję. Zaznaczona jest też świeca, w której pora się zaczyna: przy zakresie od 02:15 wejście o 02:15 leżało na świecy godzinowej poza zaznaczeniem.
- Dni tygodnia pod słupkami mają zwykłe skróty.
- Zmienił się tylko ekran. Wyniki i werdykty są te same.

## 1.6.1 (2026-12-29)
- **Wynik nie pokazuje już godzin spoza ustawionego zakresu wejść.** Przy zakresie 02:15–04:45 wykres „Godzina wejścia” rysował całą dobę, a sesja nazywała się „Azja (17–3)”. Teraz wykres ma tylko godziny, w których były wejścia, a sesja nazywa się „Azja (02:15–03:00)”. Tak samo jest w filtrze listy transakcji i w raporcie. Wejścia, sumy i werdykty były policzone dobrze i się nie zmieniły.
- Dwa zlecenia Automatu albo dwa wyniki zapisane w tej samej sekundzie mogły bardzo rzadko dostać tę samą nazwę, a wtedy drugi zastąpił pierwszy. Teraz program sprawdza, czy nazwa jest wolna.

## 1.6.0 (2026-12-29)
- **Gdyby grać je razem:** ekran „Porównanie” pokazuje, co przeszłoby jedno konto grające wszystkie zaznaczone strategie, każdą za równą część ryzyka. Jest największe obsunięcie obok średniego obsunięcia pojedynczej strategii, najgorszy tydzień, wspólna krzywa oraz najwięcej pozycji otwartych naraz, także na jednej parze w tę samą stronę.
- Edytor strategii mieści się na telefonie bez przewijania w bok.
- Metoda liczenia jest ta sama co w 1.5.0, więc wyniki i werdykty też.

## 1.5.0 (2026-12-29)
- **Czy akurat te poziomy coś dają:** przy strategiach ze wsparciem i oporem, Fibo, OTE, okrągłymi poziomami, luką, blokiem zleceń albo breakerem program liczy sto wersji z poziomami w przypadkowych miejscach. Wynik mówi, ile z nich wypadło gorzej od Twojej. Jest pod „Co daje każdy klocek” i w raporcie.
- **Czy to różne strategie:** ekran „Porównanie” pokazuje, które strategie mają lepsze i gorsze tygodnie razem i jak bardzo taki zestaw rozkłada ryzyko.
- Test strategii z takimi poziomami trwa dłużej, a szacunek czasu to uwzględnia.
- Serwer programu nie zamyka już połączenia w tej samej chwili, w której strona pyta o stan.
- Wyniki i werdykty strategii są takie same jak w 1.4.0. Kod jest inny, więc powtórzony test to nowa próba, a przed otwarciem sejfu trzeba go powtórzyć.

## 1.4.0 (2026-12-29)
- **Zarządzanie pozycją** w strategii i w wariancie: SL na cenę wejścia po wybranym zysku, zamknięcie części pozycji, SL podążający za ceną albo za kolejnymi swingami. Przesunięty SL działa od następnej minuty, bo kolejności ruchów w środku minuty nikt nie zna. Losowe wejścia mają to samo zarządzanie, więc porównanie zostaje uczciwe.
- Lista transakcji i wykres pokazują zamkniętą część i każde przesunięcie SL.
- **Symulator konta** przy wyniku: jak często ta strategia doszłaby do celu, zanim złamie limit straty dziennej albo całkowitej. Obok zawsze stoi to samo dla gry bez żadnej przewagi. Do wyboru są cztery zestawy zasad albo własne.
- **Automat** sprawdza też zarządzanie pozycją, a przy jednej strategii możesz wpisać własne wartości ustawień.
- **Ekran „Test” podaje przed startem, ile potrwa test.** Po dłuższych testach program poprawia ten szacunek do szybkości Twojego komputera.
- „Skąd pochodzi wynik” podaje też, co byłoby przy wejściu minutę później oraz w spokojne, zwykłe i nerwowe dni.
- W Automacie ukryte przeszukiwania da się pokazać i przywrócić.
- Równe granice SL albo TP opis nazywa wprost: „dokładnie 50 pipsów”.
- Wyniki strategii bez zarządzania są takie same jak w 1.3.0. Kod jest inny, więc powtórzony test to nowa próba, a przed otwarciem sejfu trzeba go powtórzyć.

## 1.3.0 (2026-12-29)
- **Automat**, nowy ekran: program sam układa konfiguracje strategii, sprawdza je wszystkie na wcześniejszych latach, a najlepsze testuje na późniejszych. Dwa kliknięcia wystarczą na jedną strategię albo na wszystkie na całą noc. Przeszukiwania można ustawić w kolejce, wstrzymać i wznowić, także po zamknięciu programu.
- Każda konfiguracja trafia do licznika prób. Wynik mówi, jak często tak dobra konfiguracja trafia się przez przypadek, i pokazuje też słabe.
- Dziewięć strategii ICT: Silver Bullet, Judas swing, Power of 3 i CRT, OTE, Unicorn i breaker, Inversion FVG, CISD, One Shot One Kill oraz Turtle Soup w wersji ICT. To szablony do sprawdzenia, program niczego o nich nie obiecuje.
- Nowe klocki: fałszywy ruch od otwarcia, CISD, breaker i OTE. Wymiatanie zna też zakres Londynu, poprzedni tydzień i cel po drugiej stronie zakresu, a luka godzinę powstania, wejście na odwróceniu i cel na płynności.
- Kontrola, czy strategia nie zna przyszłości, wykrywa też zaglądanie do szczytu z minuty wejścia. Żadna z dotychczasowych strategii tego nie robiła.
- Wariant może zmieniać listę formacji harmonicznych. Dotąd kończyło się to mylącym komunikatem.
- Formacja harmoniczna nie przepada już, gdy ta sama minuta dotknęła strefy D i wyszła za C. Czekające zlecenie realizuje się wcześniej, niż wiadomo, dokąd ta minuta dojdzie.
- Dotychczasowe strategie dają takie same wyniki jak w 1.2.1. Powtórzony test liczy się jako nowa próba tylko przy strategiach ICT i SMT (7.1–7.5, 9.4, 9.5, 10.1–10.4) oraz przy 5.1, bo zmieniły się ich klocki.

## 1.2.1 (2026-12-28)
- SL i TP mogą mieć najmniejszą i największą wartość w pipsach, w strategii i w wariancie. Gdy poziom wypada poza nią, program przesuwa go do granicy albo nie wchodzi w transakcję, zależnie od Twojego wyboru.
- Gdy zapis strategii się nie uda, powód stoi przy właściwym wariancie i znika, kiedy go poprawisz.
- Test strategii trwa dużo krócej, najbardziej przy strategiach ICT i SMT. Najdłużej trwała kontrola, czy strategia nie zna przyszłości. Teraz sprawdza wszystkie wersje strategii naraz i używa całego procesora, także przy jednej parze.
- W trakcie testu widać, ile kontroli już przeszło.
- Wersje bez jednego klocka przechodzą kontrolę przed pierwszym wynikiem, a nie po nim.
- Założenia przy wyniku podają prawdziwy koniec pozycji. Dotąd zawsze pisały o piątku, także przy trzymaniu przez weekend.
- Wariant z innym czasem trzymania zachowuje go po otwarciu wyniku w edytorze.
- Wyniki są takie same jak w 1.2.0. Test powtórzony w nowej wersji liczy się w liczniku jako nowa próba, tak jak po każdej zmianie w obliczeniach.

## 1.2.0 (2026-12-28)
- Program sam sprawdza, czy wyszła nowa wersja, pobiera ją w tle i instaluje, gdy go zamkniesz. Możesz też kliknąć „Zainstaluj teraz”. Trwającego testu nie przerywa. Wyłącznik jest pod numerem wersji na dole strony.
- Przerwana albo nieudana instalacja nie psuje już programu. Poprzednia wersja działa, dopóki nowa nie jest gotowa w całości.
- Strategia może czytać dane spoza wykresu: dwuletnie stopy procentowe pięciu walut i raporty COT o pozycjach dużych graczy. Pobierasz je na ekranie „Dane”, bez klucza.
- Nowe klocki: zmiana różnicy stóp, wyższa stopa, kurs, który nie nadąża za stopami, i skrajne pozycje z COT. Każda liczba działa dopiero od chwili, w której była opublikowana.
- Cztery nowe strategie, od 11.1 do 11.4.
- Wariant może zmieniać także to, jak długo trzymać pozycję.

## 1.1.0 (2026-12-28)
- Obok godzin wejścia można wybrać dni tygodnia, w strategii i w wariancie.
- Pozycję można trzymać przez weekend, do 60 dni, a po pierwszej części zysku przenieść SL na cenę wejścia.
- Zamiast TP strategia może wychodzić wtedy, gdy kończy się jej kontekst.
- Nowe klocki: korekty mierzone falami (1:1, AB=CD, złoty środek), sekwencja szczytów i dołków, kierunek dnia oraz cel na nietkniętym szczycie albo dołku.
- Strategia może porównywać pary: siła obu walut pary i dywergencja między parami (SMT).
- Dwanaście nowych strategii, od 9.1 do 10.4.
- Wynik mówi, które wersje strategii grały w teście. Dotąd był przy nim tylko opis wersji podstawowej.
- „Kiedy przestać” pokazuje się tylko przy strategii, która wykazała przewagę.
- Najwyższy i najniższy punkt krzywej w raporcie liczą się ze wszystkich transakcji, a nie z punktów wykresu.
- Strategie na liście idą po numerach, więc 10.1 jest po 9.8.

## 1.0.0 (2026-12-28)
- Ceny M1 z EODHD dla pięciu par od 2009 roku, pobierane Twoim kluczem, który zostaje na tym komputerze. Świece H1, H4 i D powstają z M1, a doba zaczyna się o 17:00 czasu nowojorskiego.
- 35 gotowych strategii: harmoniczne i Fibonacci, RSI, średnie, świece, wybicia, ICT, godziny i kalendarz, momentum oraz popularne wskaźniki. Własną składasz z tych samych klocków.
- Wejścia i wyjścia liczone na M1, zawsze ze spreadem, poślizgiem i swapem. Program odmawia wyniku strategii, która korzysta z wiedzy z przyszłości.
- Werdykt po teście kroczącym rok po roku i po porównaniu z 1000 losowych strategii. Wynik ma przedział, poprawkę na liczbę strategii i wkład każdego klocka.
- Wynik mówi też, kiedy przestać grać strategię, czego rozsądnie się po niej spodziewać i jaka przewaga mogła pozostać niezauważona.
- Licznik prób, którego nie da się wyzerować, i sejf z ostatnimi trzema latami, otwierany raz.
- Instalator bez praw administratora. Aktualizacja zachowuje ceny, wyniki i strategie i nie przerywa trwającego testu.
