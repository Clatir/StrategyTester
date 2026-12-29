# Spis klocków

Plik tworzy `scripts/spis_klockow.py`, nie poprawiaj go ręcznie. Ustawienia domyślne; pozostałe są w edytorze na ekranie „Strategie”.

## Dane spoza wykresu

**Zmiana różnicy stóp** (`zmiana_stop`; kontekst)
- Warunek: dwuletnia stopa pierwszej waluty pary rośnie wobec stopy drugiej (short, gdy spada); z okien 21, 63 i 252 świec więcej musi być za niż przeciw.
- Ustawienia: Krótkie okno: 21 świec; Średnie okno: 63 świec; Długie okno: 252 świec; Które okna decydują: więcej okien za niż przeciw.

**Wyższa stopa (carry)** (`poziom_stop`; kontekst)
- Warunek: pierwsza waluta pary ma dwuletnią stopę wyższą o co najmniej 0,5 punktu procentowego niż druga (short, gdy o tyle niższą).
- Ustawienia: Najmniejsza różnica stóp: 0,5 punktu proc..

**Kurs nie nadąża za stopami** (`stopy_kurs`; kontekst)
- Warunek: w ciągu 63 świec różnica stóp ruszyła o więcej niż 0,5 × zwykły ruch, a kurs nie poszedł w tę stronę (gram w stronę stóp).
- Ustawienia: Z ilu świec liczyć ruch: 63 świec; Ruch stóp: ile razy większy od zwykłego: 0,5.

**Pozycje dużych graczy (COT)** (`cot`; kontekst)
- Warunek: duzi gracze są ustawieni skrajnie: gram przeciw nim, gdy ich pozycja jest wśród 10% największych albo najmniejszych z 156 ostatnich raportów COT.
- Ustawienia: Z ilu ostatnich raportów: 156 tygodni; Które pozycje są skrajne: 10 %; W którą stronę grać: przeciw dużym graczom.

## Fibonacci

**Zniesienie Fibonacciego** (`fibo`; sygnał, potwierdzenie)
- Warunek: reakcja w zniesieniu Fibo 61,8–78,6% ruchu co najmniej 2 × ATR(14).
- SL: za początkiem ruchu (100%). TP: połowa na końcu ruchu (0%), reszta na 127,2%.
- Ustawienia: Strefa zniesienia od: 61,8 %; Strefa zniesienia do: 78,6 %; Najmniejszy ruch: 2 × ATR(14); Swing: 5 świec; Od czego liczyć, gdy potwierdza harmoniczną: od pierwszego odbicia ze strefy D.

## Geometria korekt

**Sekwencja szczytów i dołków** (`sekwencja`; kontekst)
- Warunek: dwa ostatnie szczyty i dwa ostatnie dołki rosną, a cena nie zamknęła się pod ostatnim dołkiem (swing 5 świec).
- Ustawienia: Swing: 5 świec.

**Koniec korekty w impulsie** (`korekta`; sygnał, potwierdzenie)
- Warunek: koniec korekty pędzącej 1:1: po nowym szczycie C cena cofa się o tyle, ile w poprzedniej korekcie AB (tolerancja 10% długości AB, a 50% albo 61,8% fali BC wypada najwyżej 8 pipsów od D); wejście po zamknięciu świecy, która dotknęła strefy i nie zamknęła się za nią.
- SL: 8 pipsów za strefą D. TP: szczyt C.
- Ustawienia: Układ: korekta pędząca 1:1 (C dalej niż A); Wejście: po zamknięciu świecy, która dotknęła strefy; Zniesienie 50% albo 61,8% przy D: wymagane; Poziomy najwyżej tak daleko od siebie: 8 pipsów; Tolerancja równości fal: 10 % AB; SL za strefą: 8 pipsów; Najmniejszy zysk do ryzyka: 2 × ryzyko; Połowę zamknij po takiej części drogi: 0 % drogi do celu; Swing: 5 świec; Najdłuższy impuls przed korektą: 288 świec; Najdłużej czekaj na D: 96 świec od C.

## Harmoniczne

**Formacja harmoniczna** (`harmoniczne`; sygnał)
- Warunek: dotknięcie strefy D formacji Gartley, Bat, Butterfly, Crab (tolerancja 3 p.p.).
- SL: za X (Gartley, Bat) albo za strefą D (Butterfly, Crab). TP: połowa na 38,2% i połowa na 61,8% ruchu od A do D.
- Ustawienia: Formacje: Gartley, Bat, Butterfly, Crab; Tolerancja proporcji: 3 p.p.; Swing: 5 świec; Najdłuższa formacja: 200 świec.

## Kalendarz i godziny

**Dzień z kalendarza** (`dzien`; kontekst)
- Warunek: jest dzień roboczy w krajach euro (bez świąt TARGET).
- Ustawienia: Jaki dzień: dzień roboczy w krajach euro (bez świąt TARGET).

**Stała godzina** (`pora`; sygnał)
- Warunek: każdego dnia o 08:00 we Frankfurcie gram: euro w dół (tylko EURUSD).
- SL: 3 × ATR(20) od wejścia. TP: brak, wychodzę o 14:10 we Frankfurcie.
- Ustawienia: Co ma zrobić cena: euro w dół (tylko EURUSD); Zegar wejścia: Frankfurt; Wejście: godzina: 8; Wejście: minuta: 0; Kiedy wychodzę: o podanej godzinie; Zegar wyjścia: Frankfurt; Wyjście: godzina: 14; Wyjście: minuta: 10; SL: ile razy ATR(20) od wejścia: 3; Najbliższy dozwolony SL: 10 pipsów.

**Godzina po ruchu ceny** (`po_ruchu`; sygnał)
- Warunek: o 16:03 w Londynie gram przeciw ruchowi z ostatnich 18 minut (fixing w Londynie: do 13 lutego 2015 wejście 2 minuty wcześniej).
- SL: 2 × ATR(20) sprzed mierzonego ruchu, od wejścia. TP: brak, wychodzę o 16:15 w Londynie.
- Ustawienia: Kierunek: przeciw ruchowi; Zegar wejścia: Londyn; Wejście: godzina: 16; Wejście: minuta: 3; Ruch liczony od: ile minut przed wejściem: 18 minut; Ruch liczony do: ile minut przed wejściem: 0 minut; Najmniejszy ruch: ile razy typowy o tej porze: 0; Zmiany godzin w historii: fixing w Londynie: do 13 lutego 2015 wejście 2 minuty wcześniej; Pary: wszystkie pary; Kiedy wychodzę: o podanej godzinie; Zegar wyjścia: Londyn; Wyjście: godzina: 16; Wyjście: minuta: 15; SL: ile razy ATR(20) od wejścia: 2; Najbliższy dozwolony SL: 10 pipsów.

**Początek tygodnia** (`tydzien`; sygnał)
- Warunek: świeca zamyka się w poniedziałek o 05:00 w Nowym Jorku (kierunek wybiera kontekst, a gdy pasują oba, rzut monetą).
- SL: 5 × ATR(14) od wejścia. TP: brak, trzymam do piątku.
- Ustawienia: Dzień tygodnia: poniedziałek; Zamknięcie świecy o godzinie (NY): 5; SL: ile razy ATR(14) od wejścia: 5.

## Oscylatory

**RSI wraca z wyprzedania lub wykupienia** (`rsi`; sygnał, potwierdzenie)
- Warunek: RSI(14) zamyka się z powrotem nad 30 (dla short pod 70).
- SL: za ostatnim ekstremum ceny. TP: brak, wychodzę, gdy RSI dojdzie do 50.
- Ustawienia: Okres RSI: 14 świec; Próg wyprzedania (wykupienie = 100 − próg): 30.

**Dywergencja RSI** (`dywergencja`; sygnał, potwierdzenie)
- Warunek: dywergencja RSI(14): nowy dołek ceny i wyższy dołek RSI (dla short odwrotnie).
- SL: za ostatnim ekstremum ceny. TP: brak, wychodzę, gdy RSI dojdzie do 50.
- Ustawienia: Okres RSI: 14 świec; Swing: 5 świec; Największy odstęp swingów: 60 świec.

## Podążanie za trendem

**Kierunek ostatnich miesięcy** (`momentum`; kontekst)
- Warunek: większość zmian ceny z 21, 63 i 252 świec jest w stronę transakcji.
- Ustawienia: Krótkie okno: 21 świec; Średnie okno: 63 świec; Długie okno: 252 świec; Które okna decydują: więcej okien za niż przeciw.

**Siła trendu (ADX)** (`sila_trendu`; kontekst)
- Warunek: ADX(14) jest wyższy niż 25 i trend idzie w stronę transakcji (+DI nad −DI, dla short odwrotnie).
- Ustawienia: Rynek: silny trend w stronę transakcji; Próg ADX: 25; Okres ADX: 14 świec.

**Pierwsze cofnięcie do średniej** (`cofniecie`; sygnał, potwierdzenie)
- Warunek: w silnym trendzie wzrostowym (na szczycie ruchu ADX(14) jest powyżej 30 i rośnie) cena pierwszy raz od co najmniej 10 świec wraca do średniej EMA 20 i w ciągu 3 świec przebija jej szczyt (dla short odwrotnie).
- SL: za dołkiem cofnięcia (dla short za szczytem). TP: szczyt sprzed cofnięcia, a gdy jest bliżej niż SL: 2 × ryzyko.
- Ustawienia: Najmniejszy ADX(14): 30; ADX oceniany: na szczycie ruchu; Średnia EMA: 20 świec; Ile świec bez dotknięcia średniej: 10 świec; Ile świec czekać na wejście: 3 świec; Wejście: po przebiciu szczytu świecy cofnięcia; TP, gdy szczyt jest za blisko: 2 × ryzyko; Najmniejszy SL: 10 pipsów; Kroczący SL za dołkiem z ostatnich: 0 świec.

**Kierunek trendu ze średnich** (`trend`; kontekst)
- Warunek: trend ze średnich SMA 50 i 200 (szybka nad wolną i zamknięcie nad szybką; dla short odwrotnie).
- Ustawienia: Szybka średnia: 50 świec; Wolna średnia: 200 świec.

**Przecięcie średnich** (`przeciecie`; sygnał, potwierdzenie)
- Warunek: SMA 50 przecina SMA 200 w stronę transakcji.
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę przy przeciwnym przecięciu średnich.
- Ustawienia: Szybka średnia: 50 świec; Wolna średnia: 200 świec; SL: ile razy ATR(14) od wejścia: 2.

## Popularne wskaźniki

**MACD przecina linię sygnału** (`macd`; sygnał, potwierdzenie)
- Warunek: MACD(12, 26, 9) przecina linię sygnału w górę (dla short odwrotnie).
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę przy przeciwnym przecięciu MACD.
- Ustawienia: Szybka średnia EMA: 12 świec; Wolna średnia EMA: 26 świec; Linia sygnału EMA: 9 świec; Położenie względem zera: po obu stronach zera; SL: ile razy ATR(14) od wejścia: 2.

**Supertrend zmienia kierunek** (`supertrend`; sygnał, potwierdzenie)
- Warunek: świeca zamyka się nad linią Supertrend(10, 3) i zmienia jej kierunek na wzrostowy (dla short odwrotnie).
- SL: na linii Supertrend. TP: brak, SL idzie za wskaźnikiem, a gdy wskaźnik zmieni kierunek, wychodzę.
- Ustawienia: Okres ATR: 10 świec; Odległość linii: ile razy ATR: 3; Najmniejszy SL: 10 pipsów.

**Kierunek Supertrend** (`supertrend_kierunek`; kontekst)
- Warunek: Supertrend(10, 3) jest wzrostowy (dla short spadkowy).
- Ustawienia: Okres ATR: 10 świec; Odległość linii: ile razy ATR: 3.

**Kanał Keltnera** (`keltner`; sygnał, potwierdzenie)
- Warunek: świeca zamyka się nad górną linią kanału Keltnera (EMA 20 ± 2 × ATR(10)), a dla short pod dolną.
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę, gdy świeca zamknie się po drugiej stronie środka kanału.
- Ustawienia: Sygnał: zamknięcie poza kanałem; Środek: średnia EMA: 20 świec; Okres ATR: 10 świec; Szerokość: ile razy ATR: 2; SL: ile razy ATR(14) od wejścia: 2.

**Ichimoku: Tenkan przecina Kijun** (`ichimoku`; sygnał, potwierdzenie)
- Warunek: Ichimoku(9, 26, 52, 26): Tenkan przecina Kijun w górę nad chmurą (dla short odwrotnie).
- SL: za dalszą krawędzią chmury. TP: brak, wychodzę przy przeciwnym przecięciu Tenkan i Kijun.
- Ustawienia: Tenkan: 9 świec; Kijun: 26 świec; Senkou B, wolna krawędź chmury: 52 świec; Przesunięcie chmury w przód: 26 świec; Potwierdzenie linią Chikou: nie; Najmniejszy SL: 10 pipsów.

**Cena nad chmurą Ichimoku** (`chmura`; kontekst)
- Warunek: zamknięcie jest nad chmurą Ichimoku(9, 26, 52, 26) (dla short pod nią).
- Ustawienia: Tenkan: 9 świec; Kijun: 26 świec; Senkou B, wolna krawędź chmury: 52 świec; Przesunięcie chmury w przód: 26 świec.

**Stochastic zawraca ze strefy skrajnej** (`stochastic`; sygnał, potwierdzenie)
- Warunek: Stochastic(14, 3, 3): %K przecina %D w górę, gdy %D jest pod 20 (dla short w dół nad 80).
- SL: za ostatnim ekstremum ceny. TP: brak, wychodzę, gdy %K dojdzie do przeciwnej strefy.
- Ustawienia: Okres %K: 14 świec; Wygładzenie %K: 3 świec; Linia %D: 3 świec; Próg wyprzedania (wykupienie = 100 − próg): 20; Najmniejszy SL: 10 pipsów.

**CCI przechodzi przez próg** (`cci`; sygnał, potwierdzenie)
- Warunek: CCI(20) zamyka się z powrotem nad −100 (dla short pod 100).
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę, gdy CCI dojdzie do zera.
- Ustawienia: Sygnał: powrót zza progu; Okres CCI: 20 świec; Próg: 100; SL: ile razy ATR(14) od wejścia: 2.

**Parabolic SAR zmienia stronę** (`sar`; sygnał, potwierdzenie)
- Warunek: punkty Parabolic SAR(0,02, 0,2) przechodzą pod cenę (dla short nad nią).
- SL: na punkcie SAR. TP: brak, SL idzie za wskaźnikiem, a gdy wskaźnik zmieni kierunek, wychodzę.
- Ustawienia: Krok przyspieszenia: 0,02; Największe przyspieszenie: 0,2; Najmniejszy SL: 10 pipsów.

**Kolor świec Heikin-Ashi** (`heikin`; kontekst)
- Warunek: kolejne świece Heikin-Ashi są wzrostowe, co najmniej 3 z rzędu (dla short spadkowe).
- Ustawienia: Świece jednego koloru z rzędu: 3.

**Kierunek średniej Kaufmana** (`kama`; kontekst)
- Warunek: średnia Kaufmana KAMA(10) rośnie (dla short spada), bez zmian mniejszych niż 0,1 zwykłej.
- Ustawienia: Okres sprawności ruchu: 10 świec; Filtr: część zwykłej zmiany średniej: 0,1.

**RSI(2) Connorsa** (`rsi2`; sygnał, potwierdzenie)
- Warunek: RSI(2) zamyka się pod 10 (dla short nad 90).
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę po zamknięciu nad SMA 5 (dla short pod nią).
- Ustawienia: Okres RSI: 2 świec; Próg wyprzedania (wykupienie = 100 − próg): 10; Wyjście: średnia z ilu świec: 5 świec; SL: ile razy ATR(14) od wejścia: 2.

**IBS: zamknięcie na skraju świecy** (`ibs`; sygnał, potwierdzenie)
- Warunek: świeca zamyka się w dolnych 20% swojego zakresu (dla short w górnych).
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę, gdy świeca zamknie się na przeciwnym skraju swojego zakresu.
- Ustawienia: Skrajna część zakresu świecy: 20 %; SL: ile razy ATR(14) od wejścia: 2.

**Kilka zamknięć z rzędu** (`serie`; sygnał, potwierdzenie)
- Warunek: 3 zamknięcia z rzędu w dół (dla short w górę).
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę, gdy świeca zamknie się po drugiej stronie SMA 5.
- Ustawienia: Kierunek: przeciw serii; Zamknięcia z rzędu: 3; Wyjście: średnia z ilu świec: 5 świec; SL: ile razy ATR(14) od wejścia: 2.

## Porównanie par

**Siła obu walut** (`sila_walut`; kontekst)
- Warunek: pierwsza waluta pary zyskuje do reszty koszyka (EUR, USD, AUD, CHF, GBP), a druga traci; z okien 21, 63 i 252 świec więcej musi być za niż przeciw.
- Ustawienia: Krótkie okno: 21 świec; Średnie okno: 63 świec; Długie okno: 252 świec; Które okna decydują: więcej okien za niż przeciw.

**Dywergencja między parami (SMT)** (`smt`; kontekst, sygnał)
- Warunek: jedna z par robi niższy dołek niż poprzedni (najdalej 60 świec wcześniej), a druga, zwykle idąca razem z nią, nie.
- SL: 2 pipsy za dalszym z dwóch swingów. TP: 2 × ryzyko.
- Ustawienia: Swing: 5 świec; Najdalej do poprzedniego swingu: 60 świec; Która para robi nowy szczyt lub dołek: dowolna z dwóch; Jak długo działa jako kontekst: 24 świec; Najbliższy dozwolony SL: 10 pipsów.

## Powrót do średniej

**Wstęga Bollingera** (`bollinger`; sygnał, potwierdzenie)
- Warunek: cena zamyka się z powrotem nad dolną wstęgą Bollingera (20 świec, 2 × odchylenie), ale jeszcze pod średnią (dla short pod górną i nad średnią).
- SL: 2 × ATR(14) od wejścia. TP: brak, wychodzę, gdy świeca zamknie się po drugiej stronie średniej.
- Ustawienia: Długość średniej: 20 świec; Szerokość wstęgi: 2 × odchylenie; Sygnał: po powrocie do wstęgi; SL: ile razy ATR(14) od wejścia: 2.

**Konsolidacja (cena krąży w miejscu)** (`konsolidacja`; kontekst)
- Warunek: cena krąży w miejscu: po 10 świecach odeszła o mniej niż 30% drogi, którą przeszła.
- Ustawienia: Z ilu świec: 10 świec; Największa sprawność ruchu: 0,3.

**Powrót po zbyt silnym ruchu (φ)** (`przesada`; sygnał, potwierdzenie)
- Warunek: zbyt silny spadek: siła ruchu φ z horyzontu 12 świec schodzi poniżej −1,9 (dla short zbyt silny wzrost: φ przekracza 1,9).
- SL: 2,5 × ATR(14) od wejścia. TP: brak, wychodzę, gdy φ wróci do zera.
- Ustawienia: Horyzont φ: 12 świec; Próg przesady: 1,9; SL: ile razy ATR(14) od wejścia: 2,5.

**Trend bez przesady (φ)** (`trend_phi`; kontekst)
- Warunek: trend jest wzrostowy, ale bez przesady: siła ruchu φ z horyzontu 64 świec jest dodatnia i nie większa niż 1,9 (dla short odwrotnie).
- Ustawienia: Horyzont φ: 64 świec; Granica przesady: 1,9; Kierunek: tylko w stronę trendu.

## Poziomy

**Okrągłe poziomy** (`okragle`; sygnał, potwierdzenie)
- Warunek: cena zamyka się 5–20 pipsów nad okrągłym poziomem (co 100 pipsów), pod którym była od co najmniej 24 świec H1 (dla short pod poziomem).
- SL: za poziomem: 10 pipsów albo 0,5 × ATR(14) z H1, zależnie co dalej. TP: 1,5 × ryzyko, a najpóźniej o 16:00 NY zamykam pozycję.
- Ustawienia: Gra: za ruchem, gdy cena minie poziom; Odstęp poziomów: 100 pipsów; Poziom nieprzebity zamknięciem od: 24 świec H1; Zamknięcie za poziomem od: 5 pipsów; Zamknięcie za poziomem do: 20 pipsów; SL: najmniej za poziomem: 10 pipsów; SL: ile razy ATR(14) z H1 za poziomem: 0,5; TP: wielokrotność ryzyka; TP: ile razy ryzyko: 1,5; Zamknięcie pozycji: o 16:00 NY.

## Price action

**Cena na wsparciu lub oporze** (`poziom`; kontekst)
- Warunek: cena jest na wsparciu (co najmniej 2 odbicia, strefa ±0,25 × ATR(14)); dla short na oporze.
- Ustawienia: Ile odbić tworzy poziom: 2; Strefa wokół poziomu: ±: 0,25 × ATR(14); Swing: 5 świec.

**Pin bar** (`pin_bar`; sygnał, potwierdzenie)
- Warunek: pin bar w stronę transakcji (knot co najmniej 67% świecy).
- SL: za knotem świecy sygnału. TP: najbliższy przeciwny poziom, a gdy go nie ma, 2 × ryzyko.
- Ustawienia: Knot co najmniej: 66,6667 % świecy.

**Objęcie** (`objecie`; sygnał, potwierdzenie)
- Warunek: objęcie w stronę transakcji (korpus obejmuje poprzedni korpus).
- SL: za knotem świecy sygnału. TP: najbliższy przeciwny poziom, a gdy go nie ma, 2 × ryzyko.
- Ustawienia: .

## Płynność i struktura (ICT)

**Wymiatanie płynności z powrotem** (`wymiatanie`; kontekst, sygnał, potwierdzenie)
- Warunek: cena schodzi pod dołek poprzedniego dnia o co najmniej 2 pipsy i najwyżej 0,5 × ATR(14) z D i najpóźniej w 4. świecy zamyka się z powrotem nad nim (dla short szczyt).
- SL: za najdalszym punktem przebicia. TP: 2 × ryzyko.
- Ustawienia: Poziom: szczyt i dołek poprzedniego dnia; Interwał swingu i świecy: H4; Z ilu dni szczyt i dołek: 20 dni; Kiedy liczy się powrót: świeca zamyka się po właściwej stronie; Zamknięcie z powrotem najpóźniej w świecy nr: 4; Najpłytsze przebicie: 2 pipsów; Najgłębsze przebicie: 0,5 × ATR(14) z D; Poprzedni dzień: dowolny; Jak długo działa jako kontekst: 24 godzin; Najbliższy dozwolony SL: 10 pipsów; Cel (TP): 2 × ryzyko; Cel przesunięty za drugą stronę o: 0 × wysokość zakresu; Cel w zakresie co najmniej: 1 × ryzyko.

**Powrót do luki (FVG)** (`luka`; kontekst, sygnał, potwierdzenie)
- Warunek: cena wraca do bliższej krawędzi luki z trzech świec (FVG; korpus środkowej co najmniej 1 × ATR(14), luka co najmniej 0,25 × ATR(14)), najpóźniej 24 świece po jej powstaniu w stronę transakcji.
- SL: za świecami ruchu, który zostawił lukę. TP: 2 × ryzyko.
- Ustawienia: Rodzaj luki: zwykła; Korpus silnej świecy co najmniej: 1 × ATR(14); Wysokość luki co najmniej: 0,25 × ATR(14); Wejście: zlecenie na bliższej krawędzi; SL: za świecami ruchu; Luka działa przez: 24 świec; Najbliższy dozwolony SL: 10 pipsów; Kiedy powstała luka: o dowolnej porze; Cel (TP): 2 × ryzyko; Cel na płynności co najmniej: 2 × ryzyko.

**Przełamanie struktury (MSS, BOS)** (`struktura`; sygnał, potwierdzenie, kontekst)
- Warunek: świeca z korpusem co najmniej 1 × ATR(14) zamyka się nad ostatnim szczytem sprzed dołka ruchu, najpóźniej 24 świece po dołku (zmiana struktury, MSS) (dla short odwrotnie).
- SL: za początkiem ruchu, który przełamał strukturę. TP: 2 × ryzyko.
- Ustawienia: Rodzaj: zmiana struktury (MSS): szczyt sprzed dołka ruchu; MSS najpóźniej po dołku: 24 świec; Korpus silnej świecy co najmniej: 1 × ATR(14); Swing: 5 świec; Wejście: na zamknięciu świecy przełamania; Najbliższy dozwolony SL: 10 pipsów; Cel (TP): 2 × ryzyko; Cel na płynności co najmniej: 2 × ryzyko.

**Blok zleceń** (`blok`; sygnał, kontekst)
- Warunek: cena wraca do bloku zleceń, czyli ostatniej przeciwnej świecy przed ruchem (do 5 świec przed jego początkiem), który przełamał strukturę (korpus przełamania co najmniej 1, a wysokość bloku najwyżej 1 × ATR(14)), najpóźniej 120 świec później.
- SL: za blokiem i początkiem ruchu. TP: 2 × ryzyko.
- Ustawienia: Rodzaj bloku: zwykły; Która świeca jest blokiem: ostatnia przeciwna przed ruchem; Ruch musi zostawić lukę (FVG): nie; Korpus silnej świecy co najmniej: 1 × ATR(14); Swing: 5 świec; Wejście: zlecenie na bliższej krawędzi; Blok działa przez: 120 świec; Najbliższy dozwolony SL: 10 pipsów.

**Kierunek dnia** (`kierunek_dnia`; kontekst)
- Warunek: ostatnia świeca zamknęła się nad szczytem poprzedniej albo zeszła pod jej dołek i wróciła (po świecy wewnątrz poprzedniej kierunek zostaje).
- Ustawienia: .

**Fałszywy ruch od otwarcia (Judas swing)** (`otwarcie`; kontekst, sygnał, potwierdzenie)
- Warunek: po 00:00 NY cena najpierw schodzi pod cenę otwarcia o co najmniej 0,15 i najwyżej 0,5 × ATR(14) z D i najpóźniej 5 godzin po otwarciu świeca zamyka się z powrotem nad nim (dla short odwrotnie).
- SL: za najdalszym punktem fałszywego ruchu. TP: 2 × ryzyko.
- Ustawienia: Od którego otwarcia: 00:00 NY (północ); Najmniejszy fałszywy ruch: 0,15 × ATR(14) z D; Największy fałszywy ruch: 0,5 × ATR(14) z D; Powrót najpóźniej po: 5 godzinach; Musi zebrać SL za poprzednią sesją: nie; Najbliższy dozwolony SL: 10 pipsów.

**Zmiana stanu dostawy ceny (CISD)** (`cisd`; sygnał, potwierdzenie, kontekst)
- Warunek: świeca zamyka się nad otwarciem pierwszej świecy z ostatniej serii spadkowych świec, która doszła do najniższego dołka z 24 świec, najpóźniej 24 świece po tym dołku (dla short odwrotnie).
- SL: za dołkiem, od którego odbiła się cena. TP: 2 × ryzyko.
- Ustawienia: Poziom: otwarcie pierwszej świecy serii; Świec w serii co najmniej: 1; Najpóźniej po dołku: 24 świec; Korpus świecy sygnału co najmniej: 0 × ATR(14); Wejście: na zamknięciu świecy sygnału; Zlecenie na poziomie czeka: 24 świec; Najbliższy dozwolony SL: 10 pipsów; Cel (TP): 2 × ryzyko; Cel na płynności co najmniej: 2 × ryzyko.

**Breaker po wymieceniu, z luką (Unicorn)** (`breaker`; sygnał, kontekst)
- Warunek: cena wraca do części breakera, na którą zachodzi luka z trzech świec (FVG; korpus środkowej co najmniej 1 × ATR(14), luka co najmniej 0,25 × ATR(14)), pierwsza taka w ruchu od nowego dołka i znana najpóźniej świecę po przełamaniu; breaker to ostatnia wzrostowa świeca przed szczytem (świeca szczytu albo do 5 świec wcześniej, wysokość najwyżej 1 × ATR(14)), po którym cena zeszła pod poprzedni dołek, a świeca z korpusem co najmniej 1 × ATR(14) zamknęła się nad tym szczytem najpóźniej 24 świece po nowym dołku; powrót najpóźniej 48 świec później (dla short odwrotnie).
- SL: za nowym dołkiem. TP: 2 × ryzyko.
- Ustawienia: Luka (FVG) musi zachodzić na blok: tak (Unicorn); Która świeca jest breakerem: ostatnia wzrostowa przed szczytem (dla short spadkowa przed dołkiem); Przełamanie najpóźniej po dołku: 24 świec; Korpus silnej świecy co najmniej: 1 × ATR(14); Swing: 5 świec; Wejście: zlecenie na bliższej krawędzi; SL: za nowym dołkiem (dla short szczytem); Strefa działa przez: 48 świec; Najbliższy dozwolony SL: 10 pipsów; Cel (TP): 2 × ryzyko; Cel na płynności co najmniej: 2 × ryzyko.

**Głębokie cofnięcie po zmianie struktury (OTE)** (`ote`; sygnał, kontekst)
- Warunek: świeca z korpusem co najmniej 1 × ATR(14) zamyka się nad szczytem sprzed dołka ruchu, najpóźniej 24 świece po dołku (zmiana struktury, MSS), a potem cena cofa się o 70,5% całego ruchu od dołka do najwyższej ceny, najpóźniej 24 świece po przełamaniu (dla short odwrotnie).
- SL: za początkiem ruchu. TP: koniec ruchu przed cofnięciem.
- Ustawienia: Zlecenie na zniesieniu: 70,5 %; Zmiana struktury najpóźniej po dołku: 24 świec; Korpus silnej świecy co najmniej: 1 × ATR(14); Swing: 5 świec; Zlecenie czeka przez: 24 świec; Najbliższy dozwolony SL: 10 pipsów; Cel (TP): koniec ruchu przed cofnięciem; Cel za końcem ruchu o: 0 × ruch; Cel na płynności co najmniej: 2 × ryzyko.

## Wybicia

**Wybicie z kanału Donchiana** (`donchian`; sygnał, potwierdzenie)
- Warunek: cena przebija kanał z 20 świec w stronę transakcji.
- SL: 2 × ATR(20) od wejścia. TP: brak, wychodzę po przebiciu kanału z 10 świec w drugą stronę.
- Ustawienia: Długość kanału: 20 świec; SL: ile razy ATR(20) od wejścia: 2; Kanał, po którego przebiciu wychodzę: 10 świec.

**Wybicie z zakresu Asia** (`zakres`; sygnał, potwierdzenie)
- Warunek: cena przebija zakres z godzin 20:00–00:00 NY w stronę transakcji.
- SL: 2 × ATR(20) od wejścia. TP: brak, wychodzę po przebiciu kanału z 10 świec w drugą stronę.
- Ustawienia: Zakres od godziny (NY): 20; Zakres do godziny (NY): 0; SL: ile razy ATR(20) od wejścia: 2.

## Zmienność

**Stan zmienności** (`zmiennosc`; kontekst)
- Warunek: niedawna dzienna zmienność jest wysoka (w najwyższych 30% z ostatnich 250 dni, znana po zamknięciu doby).
- Ustawienia: Zmienność ma być: wysoka; Próg wysokiej: 70 % dni; Porównanie z ostatnimi: 250 dni; Miara zmienności: ruchy M5 z dnia, tygodnia i miesiąca.

**Ściśnięcie przed wybiciem** (`sciesnienie`; kontekst)
- Warunek: poprzednia świeca była ściśnięta (najwęższa z 7 świec albo świeca wewnętrzna, zarazem najwęższa z 4).
- Ustawienia: Układ: NR7 albo świeca wewnętrzna z NR4; Ważne przez następne: 1 świec.

**Wybicie od otwarcia doby** (`od_otwarcia`; sygnał)
- Warunek: cena odchodzi od otwarcia doby (18:00 NY) w stronę transakcji o 0,5 × wczorajszy zakres.
- SL: na otwarciu doby. TP: brak, wychodzę o 16:00 NY tego samego dnia.
- Ustawienia: Miara odległości: wczorajszy zakres; Ile razy ta odległość: 0,5; Najbliższy dozwolony SL: 10 pipsów.

**Dzień nietypowy** (`dzien_nietypowy`; sygnał)
- Warunek: świeca zamyka się w stronę transakcji dalej od otwarcia doby niż średnia i 2 × odchylenie z 30 dni.
- SL: 50% drogi od otwarcia doby do progu. TP: brak, wychodzę o 16:00 NY tego samego dnia.
- Ustawienia: Kiedy i w którą stronę: tego samego dnia, za ruchem; Zwykły ruch liczony z: 30 dni; Próg: ile odchyleń: 2; SL w trakcie dnia: część drogi do progu: 0,5; SL następnego dnia: ile razy ATR(14) z D: 1; Najbliższy dozwolony SL: 10 pipsów.

**Luka weekendowa** (`luka_weekendowa`; sygnał)
- Warunek: luka weekendowa przeciw transakcji (wśród 5% największych w tę stronę ze wszystkich wcześniejszych weekendów), mierzona od piątku 16:45 do niedzieli 18:15 NY.
- SL: 1,5 × ATR(14) z D od wejścia. TP: brak, a najpóźniej wychodzę o 16:00 NY w piątek.
- Ustawienia: Duża luka według: wcześniejszych weekendów; Największe luki w każdą stronę: 5 %; Najmniej wcześniejszych weekendów: 104; Próg z ATR: ile razy: 0,25; SL: ile razy ATR(14) z D: 1,5; TP: brak; Wyjście o 16:00 NY w: piątek.
