# Rejestr decyzji

D = ustalenia właściciela (ze specyfikacji), T = decyzje podjęte w trakcie pracy. Starej decyzji nie kasujemy: nowa wskazuje, którą zastępuje.

## Ustalenia właściciela (27.12.2026)
| Nr | Ustalenie | Źródło |
|---|---|---|
| D1 | Pełna autonomia: bez pytań, bez akceptacji planu, bez przystanków między fazami | spec. 2 |
| D2 | Zasady z sekcji 3 są nienaruszalne | spec. 3 |
| D3 | Publiczne repozytorium bez cen, wykresów z prawdziwymi cenami, transakcji i liczb z wyników | spec. 4 |
| D4 | Klucz EODHD tylko w nagłówku; w adresie nigdy nie ma `api_token` | spec. 4 |
| D5 | Cztery strategie startowe 5.1–5.4 i do 10 własnych, razem najwyżej 14, do 20 wariantów na strategię | spec. 5, 7 |
| D6 | Definicje klocków według sekcji 6 | spec. 6 |
| D7 | Test kroczący, ostatnie 3 lata w sejfie, sejf otwierany raz | spec. 7 |
| D8 | Werdykt od 100 transakcji, 1000 losowych strategii, wkład każdego klocka, poprawka Holma, DSR | spec. 7 |
| D9 | EURUSD, AUDUSD, EURAUD, EURGBP, USDCHF od 2009, tylko z M1; H4 i D od 17:00 NY | spec. 8 |
| D10 | Koszty: spread 1 / 1,4 / 2,5 / 1,6 / 1,6 pipsa, poślizg 0,5, swap 0,5 za noc (środa ×3), spread ×3 wokół 17:00 NY | spec. 8 |
| D11 | Weekend: zamknięcie w piątek o 16:00 NY; transakcja do 5 dni | spec. 8 |
| D12 | Program .exe na Windows, pięć ekranów, eksport CSV i pliku strategii | spec. 9 |
| D14 | Co pół godziny krótki stan prac w rozmowie, z szacowanym końcem etapu i całości | wiadomość z 27.12.2026 |
| D13 | Robimy od razu wersję finalną, nie MVP: pełny zakres faz 0–7 | wiadomość z 27.12.2026 |
| D15 | Gdy program jest gotowy, najpierw instalator zbudowany lokalnie i wysłany w rozmowie, bez czekania na CI; wydanie z GitHub Actions dopiero potem | wiadomość z 27.12.2026 |
| D16 | Tester ma być wolny od problemów, które wracały w trzech wcześniejszych programach właściciela, i mieć usprawnienia w ich duchu | wiadomość z 27.12.2026 |
| D17 | Dokładny przegląd strategii ilościowych z internetu i prac naukowych; wnioski wdrożyć, a strategie, których nie ma w pierwotnym wyborze, dodać do programu i badania | wiadomość z 28.12.2026 |
| D18 | Artykuły naukowe tylko z arXiv albo z otwartego dostępu | wiadomość z 28.12.2026 |
| D19 | Przegląd obejmuje też źródła o algo tradingu, a wnioski mają wejść do programu | wiadomość z 28.12.2026 |
| D21 | Obok godzin wejścia ma być wybór dni tygodnia | wiadomość z 28.12.2026 |
| D22 | Zasady wspólne trzech wcześniejszych programów właściciela (praca z modelem, kontekst i pamięć, rozwój, wydania, aktualizacje) obowiązują też tutaj | wiadomość z 28.12.2026 |
| D23 | SL i TP mogą mieć najmniejszą i największą wartość liczbową, w najbliższym wydaniu (1.2.1) | wiadomość z 28.12.2026 |
| D24 | Kilka najpopularniejszych modeli ICT do testowania, w wydaniu po 1.2.1, żeby go nie opóźniać | wiadomość z 28.12.2026 |
| D25 | Automatyczne testowanie wielu konfiguracji przy jak najmniejszej liczbie kliknięć | wiadomość z 28.12.2026 |
| D26 | W tworzeniu programu wszystko, co może iść równolegle, idzie równolegle, bez żadnej utraty jakości | wiadomość z 28.12.2026 |
| D27 | Praca do ok. 7:00–8:00 rano. Po 1.3.0 od razu 1.4.0: zarządzanie pozycją i symulator konta | wiadomość z 28.12.2026, zakres z propozycji, bez sprzeciwu |
| D28 | Automat domyślnie nie zmienia godzin wpisanych w strategii. Potem jedno przeszukiwanie na prawdziwych cenach, mimo że każda konfiguracja zostaje w liczniku. Zmienia T56 tylko dla tego przeszukiwania | wiadomość z 29.12.2026, wybór z propozycji |
| D29 | Po próbnej kontroli wersji 1.7.1 naprawiamy: powtórki w Automacie, dwie karty, plik bez wariantów, „Tych zasad nie ma”, filtr „strata”, dni z wejściem (podpis i liczenie), brakujące opisy, komunikaty o błędach i odmianę przy liczbie 1 | odpowiedź na pytanie z listą, 31.12.2026 |

## Decyzje podjęte w trakcie
Format: numer, data, wybór | opcje | powód | jak cofnąć.

**T1** (27.12.2026) Wyniki trafiają do folderu ze zmiennej `TESTER_WYNIKI`, a do właściciela jako pliki w sesji. | `/mnt/project-files`, pliki w sesji | Folderu `/mnt/project-files` w tej sesji nie ma. | Ustawić zmienną na inny folder.

**T2** (27.12.2026) Python 3.12, NumPy i Numba w silniku, Polars tylko do Parquet i czasu, FastAPI z interfejsem w przeglądarce, bez bibliotek do backtestu. | Rust, pandas, gotowe biblioteki backtestowe | Zgodne z propozycją ze specyfikacji; każdą regułę realizacji widać w jednym pliku. | Wymiana modułu `silnik`.

**T3** (27.12.2026) Znaczniki M1 sprzed 8.01.2021 przeliczamy z czasu nowojorskiego na UTC. | zostawić; przesunąć o stałe 5 h | Trzy niezależne dowody (otwarcie tygodnia, NFP, korelacja z H1). Bez tego godziny wejść, H4 i D byłyby przesunięte o 4–5 h przez 11 lat. | `jakosc.popraw_zegar`.

**T4** (27.12.2026) Od 8.01.2021 do 31.07.2024 nie ma wejść; wskaźniki mogą z tych świec korzystać. | wyrzucić okres; „naprawić” dołki; ignorować problem | Dołki M1 pochodzą z drugiego, zaokrąglonego strumienia, więc SL i TP byłyby trafiane fałszywie. Naprawa byłaby zmyślaniem cen. Decyzja zapadła przed jakimkolwiek wynikiem. | Stałe `SKAZONE_OD`, `SKAZONE_DO`.

**T5** (27.12.2026) Ceny traktujemy jako bid: kupno po bid + spread, sprzedaż po bid. Poziomy SL i TP shortów sprawdzamy na ask. | mid z połową spreadu | Test trójkąta walut wskazuje bid w latach 2009–2025. Łączny koszt jest taki sam jak dla mid. | Parametr `udzial_bid` w kosztach.

**T6** (27.12.2026) Dni, w których M1 przeczy H1 z EODHD o ponad 5 pipsów albo trójkąt walut nie zgadza się o ponad 10 pipsów, są bez wejść. Tak samo dni z fałszywymi kwotowaniami (T7). Zakaz obejmuje też wcześniejsze dni tego samego tygodnia, żeby otwarta pozycja nie trafiła na złe ceny. | zostawić | Nie wiadomo, które źródło kłamie. Dotyczy tylko danych od sierpnia 2024, czyli sejfu. | `kontrola.py`, `jakosc.zakaz_wejsc`.

**T7** (27.12.2026) Pojedyncze fałszywe kwotowania (knot ponad 30 pipsów i 15 razy dłuższy niż typowa świeca, bez śladu u sąsiadów) usuwamy tylko z danych od 2021. | usuwać wszędzie; nie usuwać | W starszym źródle ich nie ma, a usuwanie prawdziwych szpilek zawyżałoby wyniki. | `jakosc.kolce`.

**T8** (27.12.2026) Sejf zaczyna się 24.12.2023 o 17:00 NY i trwa 3 lata, ale wejścia są w nim możliwe dopiero od 1.08.2024, czyli przez 29 miesięcy. | przesunąć sejf wcześniej | D7 każe zamknąć ostatnie 3 lata; skrót wynika z T4. | Stała `SEJF_OD`.

**T9** (27.12.2026) Realizacja, gdzie zlecenie milczy: TP dokładnie po poziomie, nawet przy korzystnej luce; poślizg na każdym wyjściu rynkowym; w minucie wejścia limitem liczy się SL, a TP nie; sygnał przepada, gdy cena dotknie SL albo TP1 przed wejściem; brak wejść 60 minut po luce od 30 minut; spread ×3 i zakaz wejść 16:45–18:00 NY; jedna pozycja na parę i strategię. | łagodniejsze warianty | Przy każdej wątpliwości liczymy na niekorzyść strategii. | `docs/moduly/silnik.md` i stałe w `silnik/`.

**T10** (27.12.2026) Kontekst jest sprawdzany w chwili sygnału, a jego strefa musi zachodzić na strefę sygnału. Potwierdzenie przychodzi ściśle po sygnale. Ważność liczymy w minutach otwartego rynku i obejmuje też czekanie na godziny wejścia. | sprawdzać kontekst w chwili wejścia; liczyć ważność kalendarzowo | Najbliższe dosłownemu brzmieniu spec. 5; weekend nie zjada ważności. | `strategia.zbuduj`.

**T11** (27.12.2026) Strażnik przyszłości przelicza każdą strategię na danych uciętych w 24 chwilach przed każdym wynikiem. | tylko testy; mniej kontroli | Przy 6 kontrolach oszust czytający otwartą świecę H4 czasem przechodził. | `przyszlosc.KONTROLE`.

**T12** (27.12.2026) Do poprawki na liczbę prób (DSR) liczą się różne zestawy zasad i zakresów, razem z wersjami bez klocka. Licznik pokazuje też wszystkie przebiegi. | same warianty | Ostrożniej: więcej prób to wyższy próg. | `licznik.PROBY`.

**T13** (27.12.2026) Limit wypełniony na otwarciu minuty poza poziomem płaci poślizg, ale cena wejścia nigdy nie jest gorsza niż limit. Uzupełnia T9. | wypełnienie bez poślizgu | To w praktyce wejście rynkowe; bez poślizgu wynik byłby zawyżony. | `realizacja.py`, `docs/moduly/silnik.md`.

**T14** (27.12.2026) Strażnik sprawdza po 24 chwile z każdego źródła, 48 kolejnych godzin i dwie wersje minuty dotknięcia. Zastępuje T11. | 24 chwile łącznie | Przegląd pokazał trzech oszustów, których stary strażnik przepuszczał. | `przyszlosc.KONTROLE`, `przyszlosc.GESTO`.

**T15** (27.12.2026) Silnik odmawia liczenia na prawdziwych cenach bez wpisu w liczniku. Zmiana kodu klocków lub silnika tworzy nową próbę. Historia sejfu jest chroniona tak samo jak licznik. Uzupełnia T12. | licznik tylko w `uruchom` | Bez tego dało się policzyć wynik albo otworzyć sejf po cichu. | `licznik.pilnuj`, `historia.py`.

**T16** (27.12.2026) Wpis w liczniku otwiera prawdziwe ceny tylko dla tych samych zasad, kosztów, par i zakresu, i tylko do końca przebiegu. Plik kontrolny ma dwie kopie: przy wynikach i przy danych. Wersja zasad obejmuje kod wspólny i użyte klocki, bez opisów i komentarzy. Uzupełnia T15. | sam numer próby | Druga runda przeglądu pokazała, że jeden wpis otwierał ceny dla dowolnych wariantów. | `licznik.pilnuj`, `wersja.WSPOLNE`.

**T17** (27.12.2026) Transakcja otwarta na końcu zakresu nie wchodzi do wyniku, a raport o niej mówi. | domykać po cenie końcowej; czytać dalej niż zakres | Zamknięcie wymyśloną ceną zniekształca wynik, a czytanie dalej łamie zakres i sejf. | `przebieg.uruchom`, `raport.py`.

**T18** (27.12.2026) Harmoniczne: z tych samych X, A, B, C zostaje formacja o najmniejszym odchyleniu. Przy równych odchyleniach i osobnych strefach zostają obie, a rozstrzyga cena (przykład Craba ze specyfikacji pasuje też do Gartleya). Przy wspólnym C i wspólnej strefie zostaje jedna. X, A, B i C nie muszą być sąsiednimi swingami, ale między nimi cena nie może wyjść poza żaden z nich. D to bliższa krawędź strefy. Od X do D najwyżej 200 świec. | wszystkie formacje; tylko sąsiednie swingi | Najbliższe dosłownej specyfikacji; drobny swing w środku nogi nie psuje dużej formacji. | `harmoniczne._szukaj`, `_najlepsze`.

**T19** (27.12.2026) Fibo: ruch biegnie między skrajnymi cenami, a kasuje go zamknięcie za strefą, nowe ekstremum w stronę ruchu albo knot za jego początkiem. Koniec bywa świecą tuż po początku, która nie jest swingiem. Liczy się pierwsza reakcja w ciągu 200 świec, licząc od świecy, która potwierdza koniec ruchu; wcześniejszej nikt nie mógł zobaczyć, bo ruch nie był jeszcze znany. Pomiar „od ostatniego ruchu w stronę D” bierze tylko ruch zaczęty nie wcześniej niż w C. | ruch między dowolnymi swingami; bez kasowania knotem | Za początkiem ruchu stoi SL, więc taki ruch i tak jest skończony. | `fibo._reakcje`, `narzedzia.ruchy`.

**T20** (27.12.2026) Wsparcie i opór: między odbiciami cena musi odejść o co najmniej 1 × ATR(14). Zamknięcie za strefą kończy poziom, a poziom nietestowany przez 250 świec przestaje się liczyć. Cel świecy sygnałowej to bliższa krawędź najbliższego przeciwnego poziomu, także bardzo bliskiego, a gdy poziomu nie ma: 2R. | poziomy bez terminu; pomijanie bliskich celów | Specyfikacja podaje tylko liczbę odbić i szerokość strefy. | `price_action.ODEJSCIE`, `OKNO`.

**T21** (27.12.2026) Objęcie: otwarcie może leżeć do 0,05 × ATR(14) wewnątrz poprzedniego korpusu. Poprzednia świeca musi mieć przeciwny kolor, a otwarcie nie może wyjść poza jej cały korpus. Korpusów poza tym nie porównujemy. | dosłowne objęcie | Na FX świeca otwiera się praktycznie na poprzednim zamknięciu, więc różnica ułamka pipsa odrzucałaby zwykłe objęcia. | `price_action.objecie`.

**T22** (27.12.2026) RSI: ekstremum, za którym stoi SL, obejmuje cały pobyt RSI za progiem i co najmniej ostatnie 14 świec. Skok RSI z jednego skraju na drugi nie jest sygnałem. | tylko ostatni pobyt za progiem | RSI często wychodzi i wraca po jednej świecy, a dołek zostaje kilka świec wcześniej. | `oscylatory._powroty`.

**T23** (27.12.2026) Dywergencja: swing ceny i swing RSI muszą wypaść w tej samej świecy, a dwa swingi dzieli najwyżej 60 świec. Porównywane są dwa kolejne swingi wspólne dla ceny i RSI; swing samej ceny pomiędzy nimi nie przeszkadza, o ile nie sięga dalej niż drugi. Inaczej drugi nie byłby nowym szczytem ani dołkiem. | swing RSI o świecę obok | Dosłowne brzmienie specyfikacji; odrzuca większość dywergencji widocznych na oko, więc klocek jest rzadki. | `oscylatory.dywergencja`.

**T24** (27.12.2026) Wybicie to przejście ceny z wnętrza kanału na zewnątrz, liczone na M1. Zakres Asia wymaga co najmniej 120 minut danych i daje jeden sygnał w każdą stronę na dobę. | sygnał w każdej świecy poza kanałem | Bez tego jeden ruch dawałby kilkanaście sygnałów. | `wybicia.py`.

**T25** (27.12.2026) Wariant na okno testu wybiera średni R minus jego błąd standardowy, przy co najmniej 30 wcześniejszych transakcjach. | najwyższy średni R; najwyższa suma R | Sama średnia nagradza wariant z garścią szczęśliwych transakcji. | `badanie.wybierz`.

**T26** (27.12.2026) Losowe wejścia pochodzą z całego okresu testu, z tej samej godziny doby. | wejścia w promieniu 90 dni | Kalibracja pokazała, że bliskie losowania zarabiają na szumie, bo łapią ruch, który dopiero wywołał sygnał. | `silnik/losowe.py`.

**T27** (27.12.2026) Strategię bez klocka sygnału zastępuje wersja, w której sygnałem jest pierwsze potwierdzenie, a gdy go nie ma: losowe chwile w tym samym kontekście. | pominąć wkład sygnału | Specyfikacja każe sprawdzić każdy klocek, a strategia bez sygnału nie ma czego handlować. | `strategia.bez_klocka`, `badanie._wklad`.

**T28** (27.12.2026) Poprawka Holma obejmuje wszystkie strategie badania. Strategia z mniej niż 100 transakcjami liczy się w niej jako p = 1. Wartość p jest dwustronna. | Holm tylko dla strategii z werdyktem; p jednostronne | Ostrzejsze z możliwych i zgodne z przedziałem 95%. | `badanie.zbadaj`, `statystyka._przedzial`.

**T29** (27.12.2026) Deflated Sharpe Ratio liczony jest z tygodniowych sum R i stoi obok werdyktu, ale o nim nie decyduje. | próg DSR w werdykcie | Specyfikacja wymienia warunki werdyktu i DSR wśród nich nie ma. | `statystyka.dsr`.

**T30** (28.12.2026) Losowa strategia przesuwa wszystkie transakcje jednego tygodnia o tę samą liczbę tygodni, wspólną dla wszystkich par, i zamyka się na prawdziwy warunek wyjścia. Przy wkładzie sygnału, i tylko tam, minuta jest losowana z minut tej samej godziny, w których kontekst był spełniony. Uzupełnia T26. | losowanie każdej transakcji osobno; czas trwania skopiowany z prawdziwej | Ten sam pomysł otwarty na dwóch parach to jeden zakład, a osobne losowanie robiło z niego dwa i zwężało porównanie. | `silnik/losowe.py`.

**T31** (28.12.2026) Wkład klocka wymaga co najmniej 30 transakcji po obu stronach i jest sprawdzany także bez kosztów. Bez sygnału zaczyna potwierdzenie z najwyższego interwału, a przy remisie rozstrzyga treść warunku, nie kolejność. Uzupełnia T27. | sama różnica po kosztach | Klocek, który tylko odsuwa SL, płaci mniej w R za ten sam spread i wyglądałby na pomocny. | `ocena.wklad`, `strategia.bez_klocka`.

**T32** (28.12.2026) Wynik z sejfu z mniej niż 30 transakcjami nie potwierdza ani nie obala strategii. | brak progu | Kilka transakcji daje przedział, który niczego nie mówi. | `ocena.PROG_SEJFU`.

**T33** (28.12.2026) Na polecenie właściciela (D17) lista badanych strategii przekracza 14. Jest zamknięta przed pierwszym wynikiem na prawdziwych cenach. | zostać przy 14 | Każda strategia zaostrza poprawkę Holma, więc dokładanie po wynikach byłoby szukaniem szczęścia. | `strategie/badanie.json`, `docs/protokol.md`.

**T34** (28.12.2026) Wynik jest ważny, dopóki nie zmieni się metoda: silnik, klocki, statystyka i zasady. Zmiana ekranów, poleceń i raportu go nie unieważnia. | skrót całego kodu | Poprawka tekstu na ekranie zmuszała do liczenia badania od nowa. | `wersja.POZA_METODA`.

**T35** (28.12.2026) Gdy pozycja zamyka się na otwarciu minuty, następna może wejść w tej samej minucie. | czekać do następnej minuty | Sygnał wyjścia i sygnał odwrotny pochodzą z tej samej świecy, więc strategie odwracające pozycję traciły do 20% zleceń. | `silnik/realizacja._pozycje`, `docs/moduly/silnik.md`.

**T36** (28.12.2026) Obok werdyktu raport podaje: obsunięcie możliwe przy innej kolejności tygodni, wynik przy wejściu 5, 15 i 60 minut później, wynik przy SL po najgorszej cenie minuty, medianę wariantów i to, skąd pochodzi wynik. Żadna z tych liczb nie zmienia werdyktu. | dołożyć progi | Progi dla nich byłyby dowolne, a każdy dodatkowy warunek to kolejne miejsce na przypadek. | `ocena.py`, `statystyka.mozliwe_obsuniecie`.

**T37** (28.12.2026) Strategia, która jest samą godziną, jest porównywana z tą samą regułą o innych godzinach i takim samym czasie trzymania. | te same godziny, inne dni | Przy tych samych godzinach losowa strategia byłaby kopią badanej. Średnie są dzielone przez swój błąd, bo o ruchliwej godzinie sam przypadek daje większe liczby niż o spokojnej. | `silnik/losowe.py`, `badanie._losowe`, `Klocek.zegar`.

**T38** (28.12.2026) Próba z celowo zepsutą metodą ma tyle samo zestawów co próba na szumie (200). | 50 zestawów | Na 24 zestawach podglądanie przyszłości pozostało niezauważone, bo zawyża wynik tylko o ok. 0,01R. | `kalibracja.py`, `docs/moduly/badanie.md`.

**T39** (28.12.2026) Dodana przewaga w kalibracji to trend o sile 0,5 dziennej zmienności. | 0,35 | Przy 0,35 strategia trendowa zarabia ok. 0,12R i metoda znajduje ją w ok. 60% zestawów. To granica czułości testu tej długości, a zlecenie mówi o przewadze wyraźnej. Raport podaje przy każdej strategii najmniejszą przewagę, którą test mógł wykryć, z poprawką na liczbę strategii. | `syntetyczne.TREND`, `ocena.wykrywalna`.

**T40** (28.12.2026) Strategia 7.16 gra domyślnie EURUSD, EURGBP i EURAUD, a sam EURUSD jest wariantem. | tylko EURUSD | Decyzji EBC jest ok. 8 w roku, więc jedna para dałaby mniej niż 100 transakcji i werdykt „Za mało danych”. Zdecydowała liczba zleceń, zysku nikt nie liczył. | `strategie/7.16-po-decyzji-ebc.json`.

**T41** (28.12.2026) Daty decyzji Fed i EBC są wpisane na stałe do końca 2026 roku. Do 2023 potwierdza je skok ceny w chwili ogłoszenia, późniejszych nie sprawdzono na cenach, bo leżą w sejfie. Stron banków środowisko nie przepuszcza. | pobierać kalendarz z sieci | Źródło w sieci może zmienić daty po badaniu, a wtedy wynik przestałby być powtarzalny. | `klocki/kalendarz_dane.py`.

**T42** (28.12.2026) Gdy sygnał pasuje w obie strony, a kontekst nie wskazuje kierunku, rozstrzyga rzut monetą zależny tylko od chwili sygnału. | zawsze long | Strategia 7.17 bez momentum kupowałaby w każdym tygodniu, więc wkład momentum byłby różnicą wobec „zawsze long”. | `Klocek.obie_strony`, `strategia._moneta`.

**T43** (28.12.2026) Strategia 7.8 gra domyślnie 10% najmniejszych i 10% największych luk, a 5% i 15% są wariantami. | 5% | Przy 5% zleceń jest tak mało, że w latach testu mogłoby zabraknąć 100 transakcji. Zdecydowała liczba zleceń, zysku nikt nie liczył. | `strategie/7.8-luka-weekendowa.json`.

**T44** (28.12.2026) Strategie 8.1–8.8 (MACD, Supertrend, Keltner, Ichimoku, Stochastic, SAR, RSI(2), seria świec) są w programie, ale nie w badaniu. | badać wszystkie | Każda strategia na liście podnosi próg dla pozostałych. Zasady tych ośmiu są bliskie strategiom, które już są na liście: trend, wybicie i powrót do średniej. | `strategie/badanie.json`, `docs/przeglad.md`.

**T45** (28.12.2026) Przedział i wartość p liczy 100 000 losowań tygodni, a nie 10 000. | 10 000 | Przy 27 strategiach o najlepszej decyduje ok. 0,1% losowań. Z 10 000 ten sam wynik dawał po poprawce p od 0,005 do 0,054, zależnie od ziarna. Raport oznacza wynik leżący na granicy 5%. | `statystyka.PROBKI`, `statystyka.blad_p`.

**T46** (28.12.2026) Obok werdyktu są jeszcze: próg „kiedy przestać” (spadek, który zdrowej strategii zdarza się w jednym roku na 20), wynik na tle pozostałych strategii, przedział liczony seriami tygodni i, przed otwarciem sejfu, szansa, że sejf potwierdzi przewagę. | zmienić warunki werdyktu | Warunki werdyktu podaje zlecenie. Te liczby mówią, ile werdykt jest wart. | `statystyka.py`, `ocena.py`, `docs/przeglad.md`.

**T47** (28.12.2026) Reguła sejfu zostaje dosłownie ze zlecenia: wynik ma się zmieścić w przedziale z testu. | usunąć górną granicę | Według naszych symulacji ta reguła odrzuca 5–18% prawdziwych przewag tylko dlatego, że w sejfie zarobiły za dużo. To jednak zmiana zdania właściciela, więc raport podaje szansę potwierdzenia, a sama reguła czeka na jego decyzję. | `ocena.werdykt_z_sejfu`, `ocena.szansa_w_sejfie`.

**T48** (28.12.2026) Strategia 7.3 gra domyślnie od 02:00 do 16:00 czasu nowojorskiego, a trzy okna „Silver Bullet” są wariantem. | same okna Silver Bullet | W tych trzech godzinach układ zdarza się tak rzadko, że groził werdykt „Za mało danych”. Zdecydowała liczba zleceń, zysku nikt nie liczył. | `strategie/7.3-wymiatanie-struktura-luka.json`.

**T49** (28.12.2026) Filtr KAMA (ruch średniej większy niż 10% jej zwykłej zmiany z 20 świec) i start SAR są nasze. | wierna kopia | Reguły filtra Kaufmana nie znaleźliśmy w otwartym źródle. Start SAR różni się od biblioteki TA-Lib, ale po ok. 30 świecach wartości są te same. Oba klocki są poza badaniem (T44). | `klocki/wskazniki.py`.

**T50** (28.12.2026) Gdy losowanie tygodni całymi seriami podnosi p po poprawce ponad 5%, raport ostrzega, ale werdykt zostaje. „Chodzą seriami” pisze tylko wtedy, gdy długość serii z danych wynosi co najmniej 2 tygodnie. | nic nie pisać | Sam przedział tego nie pokazywał: bywał nad zerem, choć p nie przechodziło już poprawki. | `badanie._seriami`, `raport_badania._strategia`.

**T51** (28.12.2026) Szansa, że sejf potwierdzi wynik, liczona jest z 29 miesięcy i z szansą na 30 transakcji. | z całych trzech lat | Do lipca 2024 ceny są skażone i strategie w nie nie wchodzą, więc sejf jest krótszy, niż wygląda. | `protokol.wykonaj`, `ocena.szansa_w_sejfie`.

**T52** (28.12.2026) Spread w programie wynosi co najmniej 0,1 pipsa, a sejf z ekranu otwiera się tylko dla testu policzonego w tym programie, tą samą metodą i na tych samych cenach. | zaufać użytkownikowi | Bez spreadu warunek „zarabia przy droższych kosztach” był pusty, a wynik z pliku mógł zużyć jedyny sejf. | `web/testy.py`, `web/api._powod_bez_sejfu`.

**T53** (28.12.2026) Tydzień losowych strategii zaczyna się w niedzielę o 17:00 NY, a kalibracja sprawdza też strategię na zleceniach z limitem. | tydzień od pierwszego dnia badania | Badanie zaczyna się we wtorek, więc poniedziałek i wtorek tego samego tygodnia trafiały do różnych tygodni. Losowe strategie różniły się przez to między sobą o najwyżej 3% za mało i próg 95% był odrobinę za łatwy. Znalazło to świeże oko, zanim policzono jakikolwiek wynik na prawdziwych cenach. | `silnik/losowe._inne_tygodnie`, `kalibracja.badane`.

**T54** (28.12.2026) Protokół podaje też odcisk metody, a badanie nie rusza, gdy kod liczący wynik jest inny. Wynik wcześniejszej metody zostaje obok nowego. | pilnować tylko zasad strategii | Bez tego po zobaczeniu wyników dałoby się poprawić klocek albo silnik, a dokument nadal by się zgadzał. | `cli.badanie`.

**T55** (28.12.2026) Strażnik przyszłości dla całego badania chodzi osobnym poleceniem `tester badanie --straznik`, przed badaniem. Badanie pomija go tylko wtedy, gdy ta sama metoda i te same ceny przeszły go dla każdego wariantu i każdej wersji bez klocka. | strażnik w środku każdego liczenia | Zajmował ok. 95% czasu badania i odtworzenia, a wyniku nie pokazuje, więc może pójść przed zamrożeniem protokołu. Warianty mają pełną kontrolę. Wersje bez klocka mają krótszą, bo wszystkie ich klocki przeszły już pełną, a łączy je ten sam kod. Sejf nadal sprawdza wszystko od nowa. | `cli._straznik`, `cli._sprawdzone`.

**D20** (28.12.2026) Właściciel polecił prowadzić dalsze szukanie samodzielnie, po wysłaniu notatek z 36 nagrań o geometrii i Fibonaccim. Notatki są w folderze prywatnym, a w repozytorium tylko same reguły. | – | – | `docs/runda-1.md`.

**T56** (28.12.2026) Dalsze pomysły idą w rundach: najwyżej trzy, po najwyżej 10 strategii. Kandydat z rundy jest potem sprawdzany jeden raz na parach, których dotąd nie oglądaliśmy, a nie w sejfie. | dopisać strategie do pierwszego badania | Lata 2013–2020 na pięciu parach są już obejrzane, więc każda następna próba na nich jest słabszym dowodem. | `docs/runda-1.md`.

**T57** (28.12.2026) W poprawce Holma rundy liczy się też 27 strategii z pierwszego badania, każda z p = 1. | liczyć tylko nowe osiem | Szukamy dalej dlatego, że poprzednie zawiodły, więc one też są próbami. | `Ustawienia.wczesniej`.

**T58** (28.12.2026) Strategia może trzymać pozycję przez weekend, do 60 dni. Wejścia kończą się na tyle przed końcem danych, żeby każda transakcja zdążyła się skończyć. | zostawić zamykanie w piątek | Trendy opisane w literaturze trwają tygodnie, a koszt przy szerokim SL waży kilka razy mniej. Bez odcięcia z wyniku wypadałyby najdłuższe, czyli głównie zyskowne transakcje. | `silnik/realizacja.py`.

**T59** (28.12.2026) Dla takich strategii przedział i p liczone są z serii tygodni dwa razy dłuższych niż najdłuższa transakcja, a losowe strategie przesuwają całe takie bloki. | losować pojedyncze tygodnie | Transakcje z sąsiednich tygodni dzielą ten sam ruch ceny. Osobno udawałyby niezależne dowody. | `pracownik.tygodni_razem`.

**T60** (28.12.2026) W korektach zysk do ryzyka i połowa drogi liczą się od wejścia, a nie od punktu D. | liczyć od D, jak na rysunku układu | Po zamknięciu świecy cena bywa daleko od D. Pierwsza część zysku wypadała wtedy za wejściem i silnik odrzucał zlecenie. Zmiana sprzed pierwszego wyniku. | `klocki/korekty.py`.

**T61** (28.12.2026) Każda wersja z rundy musi mieć w latach testu co najmniej 100 zleceń. Dlatego 9.6–9.8 wchodzą zleceniem na D, 9.5 czeka na wymiatanie ostatniego swingu H4, w 9.8 poziomy mogą być 15 pipsów od siebie, a rzadsze wersje odpadły. | zostawić pierwszy zapis | Test kroczący może wybrać każdy wariant, więc jeden rzadki ściąga całą strategię do „Za mało danych”. Zdecydowała liczba zleceń, zysku nikt nie liczył. Notatki na M15 wprost opisują wejście na pierwszym dotknięciu. | `strategie/9.5-…` do `9.8-…`.

**T62** (28.12.2026) Dla strategii trzymających pozycję przez weekend liczy się ostrożniejszy z dwóch przedziałów i większe z dwóch p: z długiej serii tygodni i z serii po 4 tygodnie. | sama długa seria (T59) | Zostaje z niej tylko ok. 23 niezależnych kawałków i na cenach bez przewagi skrajnie małe p wychodziło trzy razy za często. Znalazł to niezależny przegląd zasad, przed pierwszym wynikiem. | `statystyka.bootstrap`.

**T63** (28.12.2026) Kandydatów z rund sprawdzamy na USDJPY, USDCAD i złocie, w latach 2013–2020. | także GBPUSD | GBPUSD to iloraz EURUSD i EURGBP, które są w badaniu, więc potwierdzenie byłoby pozorne. | `docs/runda-1.md`.

**T64** (28.12.2026) W 9.1–9.3 werdykt „Obiecująca” musi się obronić także z błędem średniej większym o 15%. | poprawka w kodzie | Kalibracja pokazała trochę za wąski przedział przy długim trzymaniu. Zasada zapisana przed wynikiem jest ostrzejsza i nie zmienia metody, więc kontrole zostają ważne. | `docs/runda-1.md`.

**T65** (28.12.2026) Siła walut liczona jest z czterech par, które mamy (EURUSD, AUDUSD, USDCHF, EURGBP), a nie z gotowego indeksu dolara. | indeks DXY | Indeks to osobne dane o innych godzinach, a w połowie składa się z EURUSD. | `klocki/pary.py`.

**T66** (28.12.2026) Partner do dywergencji (SMT) jest dla każdej pary jeden i stały. | wybierać parę o najwyższej korelacji | Wybór z danych byłby kolejnym ustawieniem dobranym do wyniku. | `klocki/pary.PARTNER`.

**T67** (28.12.2026) Raport i ekran wyniku mówią, które wersje strategii grały w teście. | sam opis wersji podstawowej i tabela okien | W rundzie 1 opisana wersja prawie nigdy nie była tą, która dała wynik. Znalazła to niezależna kontrola. | `raport_badania._grajace`.

**T68** (28.12.2026) Dywergencja między parami pomija szczyty i dołki z 16:45–18:00 NY. | zwykłe szczyty i dołki świec | Szeroki spread obniża wtedy bid na wszystkich parach naraz i na parach idących odwrotnie robił fałszywe sygnały long. Znalazł to niezależny przegląd zasad, przed pierwszym wynikiem. | `klocki/pary.smt`.

**T69** (28.12.2026) Dzień wejścia to dzień kalendarza nowojorskiego w chwili wejścia, a niedziela od 17:00 jest osobnym dniem. | doba rynku od 17:00; dzień sygnału; dzień w Polsce | Tak samo dzieli transakcje wynik, więc grupa z wykresu i wybór w edytorze znaczą to samo. | `strategia.DNI`.

**T70** (28.12.2026) Dni można zmieniać także w wariancie, a losowe strategie wchodzą w te same dni. | wybór dni tylko na ekranie testu, poza strategią | Dzień wybrany po obejrzeniu wyniku jest dopasowany do przeszłości. Jako wariant przechodzi przez test kroczący i trafia do licznika prób. | `losowe.losowe`.

**T71** (28.12.2026) „Więcej niż losowe wejścia” w warunku rundy 3 czytamy jak w całym badaniu: lepiej od co najmniej 95% losowych strategii. | wystarczy sama wyższa średnia | Połowa strategii bez przewagi ma średnią wyższą niż losowe. Warunek w planie nie podawał progu, a doprecyzowaliśmy go po wyniku rundy 2, więc wybraliśmy próg ostrzejszy, który był w protokole od początku. | `docs/plan.md`.

**T72** (28.12.2026) Stopa procentowa jest znana o 17:00 NY pierwszego dnia roboczego po następnym notowaniu szeregu, a raport COT w pierwszy poniedziałek po swojej dacie, o 17:00 NY. Raporty zaległe po zawieszeniach rządu USA są znane w dniu nadrobienia całej zaległości. | dokładna godzina publikacji każdego dnia i kraju; piątek 15:30 | Dawnych godzin publikacji nie da się odtworzyć dla każdego dnia. Zapas jednego dnia kosztuje mało przy sygnałach na tygodnie, a wartość znana za wcześnie dałaby fałszywą przewagę. | `dane/makro.py`

**T73** (28.12.2026) Stopy i COT dołączają do świec tylko wtedy, gdy strategia ich używa, i są cięte razem ze świecami. | osobne źródło pytane przez klocek | Klocek nie ma jak sięgnąć poza chwilę decyzji, strażnik przyszłości obejmuje też te dane, a skróty wyników wcześniejszych strategii się nie zmieniają. | `swiece.DaneM1.makro`

**T74** (28.12.2026) Stopy AUD i CHF są znane tak samo szybko jak inne, choć tabela Banku Australii wychodzi raz w tygodniu, a Banku Szwajcarii zapewne raz w miesiącu. | czekać na tabelę | Rentowność obligacji była każdego dnia widoczna na rynku. Tabela jest tylko archiwum. | `docs/runda-3.md`

**T75** (28.12.2026) Plik `.xls` Banku Australii i `.xlsx` Banku Anglii czyta biblioteka python-calamine (licencja MIT). | openpyxl i xlrd; ręczne przepisanie | Jedna mała biblioteka czyta oba formaty i ma gotowe koła dla Windows. | `pyproject.toml`

**T76** (28.12.2026) Kandydat z rundy 3 musi zdać test także ze swapem policzonym z różnicy stóp i powiększonym o 0,5 pipsa. | zostawić stałe 0,5 pipsa; policzyć tak wszystkie strategie | Stały swap zaniża koszt trzymania waluty o niższej stopie, a w tej rundzie pozycje trwają tygodniami. Zasada jest zapisana przed wynikiem i może tylko odebrać miano kandydata. | `docs/runda-3.md`

**T77** (28.12.2026) Z trzech programów weszło tylko to, co jest w każdym z nich, a decyzje właściciela dla tego projektu mają pierwszeństwo. | przepisać wszystkie zasady; zastąpić nimi D1, D14 i D15 | Właściciel prosił o część wspólną. Zasady jednego programu dotyczą jego dziedziny, a pauza po etapie kłóciłaby się z pracą bez pytań. | `docs/zasady-pracy.md`

**T78** (28.12.2026) Program sprawdza wydania na GitHubie, pobiera nową wersję w tle i instaluje ją przy zamknięciu albo na kliknięcie. Wersja w jednym pliku tylko daje link. | samo powiadomienie z linkiem; instalacja bez pytania w trakcie pracy | Tak działają wszystkie trzy wcześniejsze programy (D22). Trwającego testu nic nie przerywa, a sprawdzanie da się wyłączyć. | `web/aktualizacja.py`

**T79** (28.12.2026) Instalator rozpakowuje nową wersję obok starej i podmienia je dopiero na końcu, a gdy się nie uda, przywraca starą. | kasować starą wersję i rozpakowywać w jej miejsce, jak do 1.1.0 | Przy aktualizacji w tle nikt nie widzi, że trwa instalacja, i może wyłączyć komputer. Kosztem jest chwilowo dwa razy więcej miejsca na dysku. Zostaje ułamek sekundy między zmianami nazwy: po zaniku prądu właśnie wtedy program trzeba zainstalować jeszcze raz, a dane są całe. | `wydanie/instalator.nsi`

**T80** (28.12.2026) Strażnik przyszłości przycina gotowe świece, zegar i szczyty bez minut szerokiego spreadu, zamiast liczyć je od nowa przy każdym ucięciu. Trzy ucięcia i trzy dotknięcia każdej wersji nadal powstają z surowych minut. | wszystko z surowych minut, jak do 1.2.0; zapamiętywanie, co już przeszło kontrolę | Składanie świec zajmowało większość czasu testu, a zamknięta świeca nie zależy od późniejszych minut. Zapamiętywanie właściciel odłożył: wybrał usprawnienia od 1 do 3. Wyniki wszystkich wersji strategii na sztucznych cenach są identyczne co do bitu. | `swiece.Gotowe`, `tests/klocki/test_wiedza.py`

**T81** (28.12.2026) Wszystkie wersje strategii przechodzą kontrolę razem, także wersje bez klocka. Każda ma dokładnie te chwile, które miałaby sama: chwile mają stałą kolejność losową, a wersja bierze ze swoich pierwsze 24. Zastępuje krótszą kontrolę wersji bez klocka z T55. | osobna kontrola każdej wersji; najpierw chwile wylosowane już przez inne wersje | Wersje składają się z tych samych klocków, więc klocek liczy się w danej chwili raz. Wersje bez klocka są sprawdzane przed pierwszym wynikiem, a nie po nim, więc strategia z wiedzą z przyszłości nie pokaże żadnej liczby. Branie najpierw cudzych chwil odrzucił niezależny przegląd: zlecenia, które dokłada tylko jeden wariant, mogły nie być sprawdzone ani razu. | `przyszlosc.sprawdz`

**T82** (28.12.2026) Kontrola dzieli się na części dla wszystkich rdzeni, a para jest liczona dopiero wtedy, gdy przeszły wszystkie jej części. Liczba procesów zależy też od pamięci komputera. | podział tylko na pary, jak do 1.2.0 | Przy jednej parze pracował jeden rdzeń. Zestaw sprawdzanych chwil nie zależy od liczby części, więc wynik jest ten sam na każdym komputerze. | `badanie.Liczenie`, `rownolegle.na_ile_czesci`

**T83** (28.12.2026) Granice SL i TP są w pipsach i liczą się w chwili wejścia od prawdziwej ceny wejścia. Poziom spoza granic domyślnie przesuwa się na granicę, a na życzenie transakcji nie ma. Ryzyko 1R liczy się od przesuniętego SL. | granice liczone od poziomu z sygnału; samo pomijanie transakcji, jak w ustawieniu „Najbliższy dozwolony SL” klocków | Tylko od ceny wejścia granica jest prawdziwa: zlecenie, które czeka, ma inny SL niż w chwili sygnału. Sygnał, którego SL cena już przebiła, nie wraca do gry dzięki szerszemu SL. Przy kroczącym SL z klocka „najmniej” z przesuwaniem jest zabronione, bo zmieniłoby samo 1R. | `silnik/realizacja._wejscie`, `strategia._granice`

**T84** (28.12.2026) Modele ICT (12.1–12.9) są szablonami do własnych testów, a nie nową rundą badania. Sporne miejsca w źródłach są wariantami ustalonymi przed jakimkolwiek wynikiem. Istniejące klocki `wymiatanie` i `luka` dostały nowe ustawienia zamiast kopii. | runda 4 na tych samych latach; osobne kopie klocków dla nowych modeli | Więcej rund na tych samych latach nie będzie (T56). Kopie podwoiłyby kod. Cena: klocki ICT mają nową wersję kodu, więc powtórzony test dawnej strategii ICT jest nową próbą. | `docs/moduly/ict.md`, `docs/przeglad.md` 4.9

**T85** (28.12.2026) Automat wybiera konfiguracje na wcześniejszych latach, a najwyżej kilka najlepszych sprawdza zwykłym testem na późniejszych. Granicę lat ustala reguła: Nowy Rok najbliższy połowie zakresu. Kolejność konfiguracji jest stała, bez szukania adaptacyjnego i genetycznego. | jeden test wszystkich konfiguracji z poprawką na ich liczbę; podział lat wybierany przez użytkownika; losowy podział | Poprawka na 2000 konfiguracji zabiłaby każdą prawdziwą, ale małą przewagę. Podział do wyboru pozwalałby szukać szczęśliwego. Przy szukaniu adaptacyjnym wynik zależałby od chwili przerwania, a szczęścia wyboru nie dałoby się uczciwie policzyć. | `szukanie/umowa.podziel_lata`, `docs/moduly/szukanie.md`

**T86** (28.12.2026) W Automacie pełną kontrolę przyszłości przed przesiewem przechodzą przedstawiciele: tyle wersji, żeby każda wartość każdej osi i każdy klocek wystąpiły choć raz. Finaliści przechodzą ją jeszcze raz, na wszystkich parach. Gdy finalista jej nie przejdzie, całe przeszukiwanie kończy się błędem. | pełna kontrola każdej z 2000 konfiguracji; kontrola samych finalistów | Konfiguracje składają się z tych samych klocków i ustawień, a pełna kontrola każdej trwałaby godziny. Bez kontroli przed przesiewem program pokazałby liczby, których nie wolno pokazać. | T92

**T87** (28.12.2026) Każda konfiguracja Automatu trafia do licznika prób przed liczeniem, całą transzą naraz. Do poprawki Holma wchodzą finaliści, i zostają w niej na zawsze. | wpisywanie samych finalistów; wszystkie konfiguracje w poprawce Holma | Licznik ma mówić, ile razy szukano. Pozostałe konfiguracje oceniono na innych latach niż te, z których pochodzi p, więc go nie psują. | `licznik.rozpocznij_wiele`, `web/wyniki.rodzina`

**T88** (29.12.2026) „Jak często tak dobra konfiguracja trafia się przez przypadek” liczy test maksimum na wspólnych tygodniach (Romano, Wolf 2005, algorytm 4.1), z błędem liczonym od nowa w każdym losowaniu. Przy długim trzymaniu losowane są stałe bloki tygodni. | stały błąd z historii; serie tygodni losowej długości | Na samym szumie stały błąd dawał 37% fałszywych alarmów u konfiguracji wygrywających często i mało, a liczony od nowa 5%. Przy zależnych tygodniach serie dawały 10–18%, bloki 5–9%. | `szukanie/wybor.przypadek`, `tests/test_szukanie_wybor.py`

**T89** (29.12.2026) Strażnik przyszłości ma czwartą sztuczną minutę dotyku: cena najpierw robi nowy szczyt (dla short dołek), a potem dotyka poziomu. | trzy dotychczasowe | Bez niej przechodziła strategia, która liczyła TP albo poziom razem ze szczytem z minuty wejścia. Żadna z dotychczasowych strategii tego nie robiła. | `przyszlosc.DOTYKI`, `tests/test_przyszlosc.py`

**T90** (29.12.2026) Automat zapisuje konfiguracje do licznika setkami naraz, jednym zapisem pliku, zawsze przed ich policzeniem. Strażnik sprawdza na początku po jednym przedstawicielu każdej wartości ustawień, a nie każde połączenie. | wpis po wpisie; kontrola każdej konfiguracji | Wyniki i plik licznika są identyczne co do bajtu, a kontrola każdego połączenia trwałaby dłużej niż samo liczenie. Godziny, dni i trzymanie czyta tylko silnik, więc klocek nie może przez nie zajrzeć w przyszłość. | `licznik.rozpocznij_wiele`, `szukanie/prowadz.py`, T92

**T91** (29.12.2026) W strategiach 12.x wypadły warianty, które w latach testu nie zbierają 100 zleceń: OTE na 79% i po szczycie poprzedniego dnia, SL za breakerem oraz One Shot One Kill z OTE na H1 i z celem na płynności. Samo One Shot One Kill (12.8) zostaje według źródeł z dopiskiem, że zwykle będzie za mało danych. | luzować 12.8 dalej; usunąć je | Decydowała tylko liczba zleceń, zysku nikt nie liczył (jak T48, T61). Kolejność luzowania była zapisana wcześniej i nie doprowadziła 12.8 do progu, a właściciel prosił o popularne modele, więc strategia jest i mówi o tym wprost. | `strategie/12.*.json`

**T92** (29.12.2026) Zastępuje w T86 i T90 kontrolę przedstawicieli. Automat sprawdza każdy klocek z kompletem ustawień osobno, bez kontekstów i potwierdzeń, a w całości tylko podstawę każdej strategii i po jednej konfiguracji na każdy sposób łączenia. Robi to przed każdą transzą. | przedstawiciel każdej wartości; każda konfiguracja | Oszustwo w jednej wartości przechodziło, gdy jedyny przedstawiciel miał kontekst, który zabrał mu wszystkie zlecenia na poziomie. Klocki nie widzą się nawzajem, więc uczciwy osobno jest uczciwy w każdym połączeniu. Przy wielu strategiach kontroli jest też trzy razy mniej, a limit czasu obejmuje je tak jak liczenie. | `szukanie/pracownik.do_kontroli`

**T93** (29.12.2026) Zlecenie w strefie D formacji harmonicznej przepada, gdy cena przebiła C we wcześniejszej minucie. Gdy ta sama minuta dotyka D i wychodzi za C, zlecenie się realizuje. | dotychczas: taka minuta kasowała zlecenie | „Zanim dojdzie do strefy D” (spec. 5) znamy tylko z wcześniejszych minut. Czekające zlecenie nie wie, dokąd dojdzie minuta dotyku, a korekty liczyły to tak od początku. Strażnik zatrzymywał przez to uczciwą formację jako zaglądanie w przyszłość. | `klocki/harmoniczne.py`, `tests/klocki/test_harmoniczne.py`

**T94** (29.12.2026) Zarządzanie pozycją to trzy niezależne części: zamknięcie części, SL na cenę wejścia i SL kroczący (w × ryzyko albo za swingiem z interwału sygnału). Przesunięty SL działa od następnej minuty. Domyślny zapas przy cenie wejścia to 1 pips, a SL za swingiem działa od razu, także po stronie straty. Gdy jedna minuta dotyka części i TP1, pierwszy liczy się bliższy poziom. | SL przesuwany w tej samej minucie; kilka zamknięć części; progi w pipsach | W środku minuty nie wiadomo, co było pierwsze, a przesunięcie od razu zawyżałoby wynik. Każda dodatkowa możliwość to kolejne próby w liczniku.

**T95** (29.12.2026) Zmiana silnika w 1.4.0 dostaje aneks do protokołu z dowodem, że bez zarządzania wyniki są takie same co do bitu, zamiast nowej kalibracji. | pełna kalibracja od nowa | Kalibracja liczy strategie bez zarządzania, więc przy tych samych bitach dałaby te same liczby.

**T96** (29.12.2026) Symulator konta losuje kolejne tygodnie z zamkniętych transakcji wyniku, a obok szansy zawsze podaje szansę gry bez przewagi. Z transakcji zamkniętych w tej samej minucie strata idzie pierwsza. Nie jest próbą i nie ma rankingu strategii według tej szansy. Na ekranie nie ma nazw firm. | losowanie pojedynczych transakcji; sama szansa strategii | Pojedyncze transakcje gubią serie strat i zaniżają ryzyko. Bez porównania z przypadkiem 40 na 100 wygląda jak zasługa strategii. Ranking byłby kolejnym wyborem na tych samych danych.

**T97** (29.12.2026) W Automacie przy jednej strategii można dopisać własne liczby do każdego ustawienia, które jest liczbą, oraz do odległości SL i TP. Każda trafia do planu tak samo jak wartości programu i liczy się w liczniku. | własne zakresy dla wielu strategii naraz | To samo ustawienie w innej strategii znaczy co innego. Własny szablon wstawia liczby tam, gdzie takie ustawienie jest i gdzie się mieszczą.

**T98** (29.12.2026) „Skąd pochodzi wynik” podaje też wejście minutę później oraz średni R w dni spokojne, zwykłe i nerwowe. O spokoju decyduje ATR(14) z ostatniej świecy D znanej przy wejściu, na tle poprzednich 250 dni tej samej pary. Werdyktu to nie zmienia. | podział transakcji strategii na trzy równe części; losowe poziomy dla Fibo i wsparć w tym samym wydaniu | Próg wzięty z transakcji strategii zależałby od wyniku i od przyszłości. Losowe poziomy zmieniają metodę porównania, więc potrzebują osobnego projektu przed liczeniem.

**T99** (29.12.2026) „Co daje każdy klocek” porównuje strategię z nią samą na losowych poziomach, gdy klocek mówi „cena jest na tym poziomie”: wsparcie i opór, Fibo, OTE, okrągłe poziomy, luka, blok zleceń, breaker. Poziom staje się znany w tej samej chwili, po tej samej stronie i ma tę samą szerokość. Cena dochodzi do niego kiedy indziej albo wcale. Zmienia się tylko cena poziomu:
- wsparcie, luka, blok i breaker dostają odległość od ceny (w ATR) wylosowaną spośród wcześniejszych zdarzeń tego samego klocka i strony na tej parze;
- Fibo i OTE dostają strefę tej samej szerokości w innym miejscu tego samego ruchu;
- okrągłe poziomy przesuwają całą siatkę o losową część jej kroku.

Wersji jest 100 i losują wszystkie takie klocki strategii naraz. Reszta strategii, wybór wariantów rok po roku, koszty i zarządzanie się nie zmieniają. Pierwsze 20 poziomów każdej strony nie ma z czego losować, więc losowe wersje ich nie grają, a strategia liczy się w tym porównaniu też bez nich. Inaczej przy poziomach z H4 i D stałyby obok siebie różne lata. Okna, w których wybrany wariant nie ma takiego klocka, odpadają. Porównujemy średni R, nie liczbę transakcji: losowe wsparcia rozchodzą się po wykresie i dają ich więcej. Średnia z większej liczby transakcji mniej zależy od przypadku, więc odległość każdej wersji od środka mnożymy przez pierwiastek z liczby jej transakcji. Na sztucznych cenach, gdzie poziomy nic nie znaczą, wniosek „prawie wszystkie gorsze” albo „prawie wszystkie lepsze” pada po każdej stronie w 2–10% testów, najczęściej przy wsparciach i oporach. Dlatego ekran mówi „raz na 10–20 strategii”, a nie „raz na 20”. Wniosek jest dopiero od 10 transakcji po obu stronach, gdy różnią się najwyżej dwa razy, a transakcje ma co najmniej 90 wersji. W Fibo i OTE inne miejsce strefy to też inna odległość do SL i inny koszt w R. Losowe OTE bierze tylko ruchy dość duże dla zwykłego poziomu, a luka, blok i breaker przesuwają SL razem ze strefą, żeby ryzyko zostało to samo. To opis obok werdyktu, nie próba: żadnej losowej wersji nie da się wybrać ani zapisać. | losowe godziny wejścia jako jedyne porównanie; poziomy losowane równo z całego zakresu cen; zmiana werdyktu | Od przypadkowego poziomu cena też często się odbija, więc losowa godzina to za słaba próba (`docs/przeglad.md` 5.5). Poziom z zupełnie innej odległości byłby dotykany w innych chwilach i porównanie mówiłoby o odległości, a nie o poziomie. Werdykt z protokołu zostaje, jaki był.

**T100** (29.12.2026) Ekran „Porównanie” mówi, czy zaznaczone strategie są różne: korelacja tygodniowych sum R, od 0,7 „prawie to samo”, od 0,3 „podobne”, od −0,3 w dół „odwrotne”. Potrzeba 30 tygodni, w których grały obie. Obok jest liczba niezależnych strategii: n² przez sumę macierzy korelacji, z ujemnymi jako 0. To nie próba, werdyktu nie zmienia. | korelacja dzienna; kolorowa siatka par; poprawka na przypadek w krótkim teście | Podobne strategie grane naraz to jeden większy zakład, a kilka ich dodatnich wyników to jedno potwierdzenie. Tydzień jest jednostką w całej statystyce badania. Przy krótkim teście przypadek zaniża liczbę niezależnych, czyli błąd idzie w ostrożną stronę.

**T101** (29.12.2026) Ekran „Porównanie” pokazuje zaznaczone strategie na jednym koncie, każdą za równą część ryzyka: największe obsunięcie obok średniego obsunięcia pojedynczej, najgorszy tydzień, krzywą i najwięcej pozycji naraz. To nie próba i nie „łączenie strategii” z planu: niczego nie wybiera i nie ma werdyktu. | każda za całe ryzyko; wagi dobrane do wyniku; ranking najlepszych zestawów | Przy całym ryzyku na każdą obsunięcie rośnie z samą liczbą strategii. Dobrane wagi i ranking zestawów to wybór na tych samych danych, więc wyglądałyby lepiej, niż wypadną. | `src/tester/web/razem.py`

**T102** (29.12.2026) Automat nie rusza ani godzin, ani dni wejścia, jeśli strategia ma własne. Włącza je użytkownik przy jednej strategii albo szablon „Dopasuj godziny i dni”. Przy wielu strategiach zostają zawsze. | tylko godziny; osobny przełącznik na ekranie; godziny tylko węższe niż wpisane | Kto wpisał godziny albo dni, ten je wybrał, a oba pola stoją w edytorze obok siebie. Szablon od godzin wybiera się właśnie po to, żeby szukać innych. Przełącznik powtarzałby pole, które już jest na liście wartości. | `zakresy._w_szablonie`

**T103** (31.12.2026) Automat nie układa konfiguracji z ustawieniem, które w niej niczego nie zmienia, na przykład „SL: ile razy ATR” sygnału przy własnym SL strategii. Dwie konfiguracje o tych samych zleceniach liczą się raz. | samo odrzucanie identycznych definicji, jak dotąd; porównanie zleceń przed liczeniem | Taka powtórka zajmowała miejsce w limicie i na stałe podnosiła licznik prób, a wynik był dokładnie ten sam. Definicje się różniły, więc stary warunek jej nie widział. Porównanie zleceń wymagałoby policzenia każdej konfiguracji. Tablice martwych ustawień pilnuje test na prawdziwych planach zleceń. | `szukanie/bez_skutku.py`

**T104** (31.12.2026) Zapis strategii podaje ślad wersji, od której zaczęła karta. Gdy plik zmienił się w tym czasie, program niczego nie nadpisuje, pokazuje obie wersje i pyta, która zostaje. „Przetestuj” sprawdza to samo, bo test liczy plik, a nie ekran. | ostatni zapis wygrywa; blokada strategii otwartej w drugiej karcie; samo łączenie zmian | Ostatni zapis kasował cudzą pracę bez słowa. Blokada zostaje po zamkniętej karcie. Połączone zasady z dwóch wersji to strategia, której nikt nie napisał. | `web/strategie.py`

**T105** (31.12.2026) „Rozłożenie w czasie” liczy daty wejścia w Nowym Jorku, te same co na liście transakcji. Wynik ma nowe pole `dni_ny`, a starsze wyniki zostają przy `dni` i mówią, że to dni rynku od 17:00. | przeliczanie starych wyników przy otwarciu; to samo pole z nowym znaczeniem | Liczby z dwóch miejsc ekranu się nie zgadzały. Zapisany wynik się nie zmienia, a jedno pole o dwóch znaczeniach pomyliłoby raport i porównanie. Zmiana dotyka metody, więc wymaga kalibracji i Aneksu 3. | `ocena.odpornosc`

**T106** (31.12.2026) Godziny i dni, w których program nigdy nie wejdzie (16:45–18:00, piątek od 16:00, sobota), dają uwagę w edytorze, przed startem testu i przy pustym wyniku. Zapis i test działają. | odmowa zapisu; cisza, jak dotąd | Test takiej strategii zużywa próby i zawsze daje zero transakcji. Odmowa zepsułaby zapisane strategie, a zasada mówi „ostrzega, nie blokuje”. | `web/strategie.py` (`uwagi`)
