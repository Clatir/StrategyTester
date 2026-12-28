# Runda 1: nowe pomysły po pierwszym badaniu

**Zamrożony 28.12.2026, przed pierwszym wynikiem tych strategii na prawdziwych cenach.** Dowodem kolejności jest data commita. Skrót zasad: `84ea609d30116b51`. Metoda: `f097574469f1`. Program odmawia badania, gdy zasady albo kod metody są inne. Każda późniejsza zmiana to aneks na końcu tego pliku, na zasadach z `docs/protokol.md`.

Przed zamrożeniem przeszły dwie kontrole tej samej metody: strażnik przyszłości na prawdziwych cenach i kalibracja całej rundy na 100 zestawach sztucznych cen bez przewagi. Żadna strategia nie dostała na nich werdyktu „Obiecująca”.

**Runda zamknięta 28.12.2026.** Wynik jest w folderze prywatnym i odtworzył się co do bitu. Niezależna kontrola policzyła własnym kodem wszystkie transakcje i nie znalazła błędu, który zmienia werdykt. Poprawiony raport powstał z tego samego zapisanego wyniku. Kod po tej rundzie ma inną metodę, więc badanie odtwarza się na commicie, w którym zamrożono zasady (`09742a9`).

To osobne badanie. Pierwsze (27 strategii, `docs/protokol.md`) zostaje bez zmian i odtwarza się wydaniem 1.0.0. Wszystko, czego ten dokument nie zmienia, działa tak jak tam: dane, pary, koszty, okna testu, wybór wariantu, warunki werdyktu.

## Dlaczego te pomysły
Wnioski z pierwszego badania są w folderze prywatnym. Wynikają z nich trzy kierunki:
1. **Dłuższe trzymanie i szerszy SL.** Koszt jest stały w pipsach, więc przy SL 100 pipsów waży kilka razy mniej niż przy 12. Trendy na walutach opisane w literaturze trwają tygodnie, a pierwsza wersja zamykała wszystko w piątek.
2. **Pełniejszy model ICT.** Pierwsza wersja nie miała kierunku dnia ani celu na płynności po drugiej stronie.
3. **Geometria i Fibonacci** według notatek właściciela z 36 nagrań. Pierwsza wersja sprawdzała tylko układy na H4 z dalekim SL, a ta metoda to day trading z SL kilkunastu pipsów.

## Uczciwość wobec wcześniejszych prób
- Lata 2013–2020 na tych parach już widzieliśmy, dla innych strategii. Dodatni wynik jest więc tylko kandydatem.
- Poprawka Holma obejmuje też 27 strategii z pierwszego badania, każdą jako p = 1. To ostrzejsze niż liczenie tylko nowych.
- Kandydaci z rund są potem sprawdzani raz, na rynkach, których nikt jeszcze nie oglądał: USDJPY, USDCAD i złoto, w tych samych latach 2013–2020 (późniejsze ceny są skażone). GBPUSD odpada, bo to iloraz EURUSD i EURGBP, które już widzieliśmy. USDJPY i USDCAD dzielą z badanymi parami ruch dolara, więc to dowód słabszy niż z zupełnie innego rynku.
- Sejf zostaje zamknięty. Nowa strategia może do niego trafić tylko po osobnej zgodzie właściciela (spec. 2 zabrania tego dla strategii dodanych później).
- Wszystkich rund jest najwyżej trzy, po najwyżej 10 strategii.

## Co nowego w metodzie
### Trzymanie przez weekend
Strategia może mieć `trzymanie`: liczbę dni i zgodę na weekend. Wtedy pozycja nie jest zamykana w piątek o 16:00, a limit czasu to podana liczba dni. Swap liczy się jak dotąd: 0,5 pipsa za noc, w środę potrójnie, zawsze jako koszt.
- Wejścia kończą się na tyle przed końcem danych, żeby każda transakcja mogła się skończyć. Inaczej z wyniku wypadałyby te, które trwają najdłużej.
- Przerwa między nauką a testem jest dłuższa niż najdłuższa transakcja.
- Transakcje z sąsiednich tygodni nakładają się na siebie. Przedział i p liczone są więc z serii kolejnych tygodni, dłuższych niż transakcja, i drugi raz z serii po 4 tygodnie. Liczy się ostrożniejszy wynik: niższy początek, wyższy koniec i większe p. Same długie serie za często dawały za małe p, bo zostaje z nich tylko ok. 23 niezależnych kawałków. Losowe strategie przesuwają całe serie tygodni razem. Prawdziwa transakcja płaci w nich trochę więcej swapu niż losowa, a losowe bywają odrobinę lepsze nawet na cenach bez przewagi. To porównanie jest więc raczej za trudne niż za łatwe.

### SL na zero po TP1
Zlecenie może mieć znacznik „po TP1 SL przechodzi na cenę wejścia”. Działa od następnej minuty po TP1.

### Wyjście, gdy kończy się kontekst
Zamiast TP strategia może wychodzić wtedy, gdy przestaje być spełniony jej kontekst, na przykład kierunek z ostatnich miesięcy. Losowe strategie trzymają wtedy pozycję tyle samo czasu, ile trzymałaby prawdziwa, bez patrzenia na kontekst. Inaczej wchodziłyby tylko w ten sam kierunek i porównanie sprawdzałoby samą chwilę wejścia.

### Znane ograniczenie
Na cenach bez przewagi błąd średniej wychodzi mniejszy od prawdziwego rozrzutu: o ok. 8% w 9.1 i o ok. 15% w 9.3. W 9.2 się zgadza. Przedział jest więc trochę za wąski. Zmierzyliśmy to przed wynikiem na 180 zestawach sztucznych cen.

Dlatego dla 9.1, 9.2 i 9.3 obowiązuje dodatkowy warunek. Jeśli któraś dostanie werdykt „Obiecująca”, zostaje kandydatem tylko wtedy, gdy warunki na przedział i p spełnia także z błędem średniej większym o 15%. Program tego nie liczy, więc sprawdzamy to osobno i podajemy oba wyniki. Warunek może tylko odebrać werdykt, nigdy go dać.

## Strategie
| Nr | Nazwa | Skąd | Co ją obali |
|---|---|---|---|
| 9.1 | Momentum do zmiany kierunku | Moskowitz, Ooi, Pedersen 2012; wersja tygodniowa była w 7.17 | kierunek z 1, 3 i 12 miesięcy nie mówi nic o następnych tygodniach |
| 9.2 | Wybicie z kilku tygodni | zasady „żółwi”, przegląd trendu 1880–2013 (Hurst i in.) | po wybiciu cena nie idzie dalej częściej niż po losowej chwili |
| 9.3 | Cofnięcie w długim trendzie | 6.3 z szerszym SL i trzymaniem przez tygodnie | tańsze wejście nie daje więcej niż samo momentum |
| 9.4 | Model ICT 2022 w ciągu dnia | 7.3 z kierunkiem dnia, godzinami i celem na płynności | dodane warunki niczego nie poprawiają |
| 9.5 | Model ICT na kilka dni | te same zasady na H4 i H1 | niższy udział kosztów nie wystarcza |
| 9.6 | Korekta pędząca 1:1 | notatki właściciela | równość fal nie wyznacza miejsca zwrotu |
| 9.7 | Korekta prosta AB=CD | notatki właściciela | j.w. |
| 9.8 | Złoty środek 61,8 i 161,8 | notatki właściciela | zbieg poziomów nie jest lepszy niż losowa cena |

Osiem strategii zamiast dziesięciu, bo każda następna podnosi próg pozostałym.

**Czego ta runda nie rozstrzygnie.** Werdykt „Brak przewagi” nie obala pomysłu, tylko mówi, że nie widać go w tych danych. Przy ośmiu latach i poprawce na 35 strategii trzeba rocznego Sharpe’a ok. 1,4, żeby test zauważył go w 8 przypadkach na 10. Trendy opisane w literaturze mają ok. 0,5, a wtedy zauważy je w 4 na 100. Dlatego przy każdej strategii podajemy też przedział i najmniejszą przewagę, którą ten test zwykle wykrywa.

## Nowe klocki
Wszystkie opisy są dla long. Short jest lustrzany.

### Sekwencja szczytów i dołków (`sekwencja`, kontekst)
Dwa ostatnie potwierdzone szczyty rosną (późniejszy jest wyższy) i dwa ostatnie potwierdzone dołki rosną. Swing ma 5 świec. Stan jest liczony na zamknięciu każdej świecy, już z tym swingiem, który ona potwierdza. Gdy świeca zamyka się pod ostatnim potwierdzonym dołkiem, stan się kończy i może wrócić najwcześniej na świecy, która potwierdza następny swing (szczyt albo dołek), o ile sama nie zamyka się pod ostatnim dołkiem.

### Kierunek dnia (`kierunek_dnia`, kontekst na D)
Zamknięta świeca D porównana z poprzednią:
- zamknięcie nad szczytem poprzedniej: long,
- wyszła pod dołek poprzedniej, ale zamknęła się nad nim, a szczytu nie przebiła: long (zebrała płynność i wróciła),
- zamknięcie pod dołkiem albo nieudane wyjście nad szczyt: short,
- świeca wewnątrz poprzedniej: kierunek zostaje,
- wyszła z obu stron i zamknęła się w środku: brak kierunku.

Zamknięcie dokładnie na szczycie albo dołku poprzedniej liczy się jako zamknięcie w środku.

Szczyty i dołki bez minut 16:45–18:00 NY, jak w pozostałych klockach ICT. Doba bez żadnej innej minuty jest pomijana, a następna porównywana z ostatnią pełną. Kierunek trwa, dopóki następna świeca go nie zmieni.

### Cel na płynności (`struktura`, ustawienie `cel`)
TP to najbliższy nietknięty szczyt, który leży co najmniej `min_rr` × ryzyko od wejścia. Szczyty: każdego zamkniętego dnia i każdego potwierdzonego swingu H4 (5 świec), nie starsze niż 28 dni. Swingi H4 liczone są z tych samych oczyszczonych szczytów. Nietknięty znaczy, że od chwili poznania do chwili sygnału żadna zamknięta minuta poza 16:45–18:00 NY nie wyszła ponad niego. Wiek liczy się od chwili poznania. Bez takiego szczytu nie ma transakcji. Ryzyko to odległość od spodziewanego wejścia (poziom zlecenia albo zamknięcie świecy) do SL. Dla zlecenia na poziomie liczy się to, co było znane na początku minuty dotknięcia.

### Korekta w impulsie (`korekta`, sygnał)
**Punkty.** Potwierdzone swingi z 5 świec czytamy w kolejności powstania (świeca, która jest szczytem i dołkiem naraz: w kolejności minut, a gdy to ta sama minuta, pomijamy ją). Mają układać się na zmianę. Kolejny szczyt po szczycie zastępuje poprzedni, gdy jest wyższy albo równy, a niższy jest pomijany. Z dołkami odwrotnie. Gdy ostatnim punktem staje się nowy szczyt C, dwa poprzednie to B (dołek) i A (szczyt). Musi być A > B i C > B.
**Impuls.** Idziemy od A wstecz, najdalej `impuls` świec, do pierwszej świecy ze szczytem wyższym niż A (jej nie liczymy). X to najniższa cena tych świec, bez świecy A. AB musi być krótsze niż XA.

| Układ | Warunek | Punkt D | Poziomy Fibo |
|---|---|---|---|
| `pedzaca` 1:1 | C wyżej niż A | C − AB | 50% albo 61,8% ruchu B–C |
| `prosta` AB=CD | C niżej niż A | C − AB | 50% albo 61,8% ruchu X–A |
| `zloty_srodek` | C niżej niż A | wyższy z dwóch poziomów: A − 0,618 × XA i C − 1,618 × BC | te dwa poziomy |

- Warunek Fibo w `pedzaca` jest łagodny: na cenach bez przewagi spełnia go ponad połowa układów (w `prosta` ok. jedna czwarta). Wynik 9.6 mówi więc głównie o równości fal, a mało o Fibo.
- `pedzaca` i `prosta`: strefa D to D ± `tolerancja` % długości AB. Gdy `poziomy` = tak, jeden z dwóch poziomów Fibo musi leżeć najwyżej `klaster` pipsów od D.
- `zloty_srodek`: strefa leży między dwoma poziomami. Muszą być oddalone najwyżej o `klaster` pipsów i oba leżeć pod B.

**SL:** `sl` pipsów za dalszą krawędzią strefy. **TP:** C, a w złotym środku A. Droga od wejścia do TP musi mieć co najmniej `min_rr` × odległość od wejścia do SL. Gdy `polowa` > 0, połowa pozycji zamyka się po tylu procentach drogi od wejścia do TP, a SL reszty przechodzi wtedy na zero. Wejście w tych dwóch regułach to D przy `dotyk`, a zamknięcie świecy wejścia przy `zamkniecie`.
**Wejście** (`wejscie`):
- `zamkniecie`: pierwsza świeca otwarta po potwierdzeniu C, która dotknęła bliższej krawędzi strefy. Wejście po jej zamknięciu.
- `dotyk`: zlecenie na D, od potwierdzenia C. Świece są w cenach bid, więc long wypełnia się dopiero, gdy cena zejdzie pod D jeszcze o spread. Jeśli nie wypełni się do końca ważności (15 minut od dotknięcia), zlecenie znika: gramy tylko pierwsze dotknięcie. Shorta to nie dotyczy.

**Układ przepada bez transakcji,** gdy zdarzy się którakolwiek z tych rzeczy:
- cena dotknęła poziomu wejścia (bliższej krawędzi albo D) po minucie szczytu C (przy równych szczytach ostatniej), a przed potwierdzeniem C,
- cena wyszła ponad C przed wejściem; przy `zamkniecie` liczy się też świeca wejścia, przy `dotyk` tylko minuty przed minutą dotknięcia, bo czekające zlecenie nie zna jej końca,
- przy `zamkniecie`: świeca wejścia doszła do SL albo zamknęła się za dalszą krawędzią strefy,
- do końca `czekaj`-tej świecy po C nie było dotknięcia,
- zysk do ryzyka na wejściu jest mniejszy niż `min_rr`.

**Po sygnale** układ traci ważność, gdy świeca zamknie się za dalszą krawędzią strefy. Liczy się pierwsza świeca zamknięta po sygnale (przy `dotyk` ta, w której był dotyk) i każda następna.

## Warianty
Pełne definicje są w plikach `strategie/9.*.json`, a zakres badania w `strategie/runda-1.json`. Pierwsza wersja to podstawa. Każda następna zmienia tylko to, co wymieniono.

| Nr | Podstawa | Zmiany w wariantach |
|---|---|---|
| 9.1 | kierunek z 21, 63 i 252 dni (większość), wejście w poniedziałek o 05:00, SL 8 × ATR(14) z H4, najdłużej 60 dni | wszystkie trzy okna; tylko 63 dni; tylko 252 dni |
| 9.2 | średnie 50/200 na D, kanał 120 świec H4 (20 dni), wyjście kanałem 60, SL 5 × ATR(20) z H4, najdłużej 60 dni | kanał 330 i wyjście 120; średnie 20/100; wyjście 120 |
| 9.3 | kierunek jak w 9.1, RSI(14) na H4 wraca nad 35, SL 3 × ATR(14) z H4, TP 3R, najdłużej 20 dni | tylko 252 dni; próg 40; RSI(7); TP 2R; wyjście z końcem kontekstu |
| 9.4 | kierunek dnia, wymiatanie zakresu Asia (ważne 4 godziny), zmiana struktury na M5 z powrotem do luki, cel na płynności od 2R, SL od 10 pipsów | swing H1; połowa luki; cel od 3R |
| 9.5 | wymiatanie ostatniego swingu H4 (nie głębsze niż ATR(14) z D, ważne 72 godziny), zmiana struktury na H1 z powrotem do luki, cel od 2R, SL od 20 pipsów, najdłużej 20 dni | połowa luki; wejście po zamknięciu przełamania; cel od 3R |
| 9.6, 9.7 | sekwencja na H1, układ na M15, zlecenie na D | bez poziomów Fibo; połowa po 1/3 drogi i SL na zero; całość na H4 i H1 |
| 9.8 | sekwencja na H4, układ na M15, poziomy do 15 pipsów od siebie, zlecenie na D | poziomy do 8 pipsów; połowa po 1/3 drogi i SL na zero; układ na H1 |

Na H1 impuls ma najdalej 72 świece, a na D czekamy 24. Razem 34 wersje.

**Jak wybrano wersje.** Zdecydowała liczba zleceń na prawdziwych cenach, zysku nikt wtedy nie liczył (T61). Każda wersja musi mieć w latach testu co najmniej 100 zleceń. Test kroczący może wybrać dowolny wariant, więc jeden rzadki ściągnąłby całą strategię do werdyktu „Za mało danych”. Z tego powodu odpadły: wejście po zamknięciu świecy i dalszy SL w korektach, poziom z poprzedniego dnia w 9.4 oraz skrajny punkt z 10 i 20 dni w 9.5. W 9.8 poziomy mogą być 15 pipsów od siebie zamiast 8.

W 9.1 i 9.2 odpadł też SL dwa razy szerszy. Zmieniał prawie tylko jednostkę: te same transakcje liczone w większym R, z dwa razy mniejszym kosztem, więc na stratnej strategii wygrywałby sam z siebie.

## Założenia, których w notatkach nie było
Źródło nie podaje tych wartości. Przyjęliśmy je przed wynikiem i nie będziemy ich dobierać.

| Sprawa | Przyjęte | Powód |
|---|---|---|
| Ile świec wyznacza szczyt | 5 | tak samo w całym programie |
| Trend | dwa rosnące szczyty i dwa rosnące dołki | najmniejsza liczba, która jest „sekwencją” |
| Od kiedy liczyć impuls | najdalej 3 dni | jedyna liczba w źródle: „2–3 dni lub sesje” |
| Odległość poziomu Fibo od D | 8 pipsów, w złotym środku 15 | górna granica „strefy 5–8 pipsów”; w złotym środku 8 daje za mało transakcji |
| Równość fal | 10% długości AB | przykład „37–43 przy 40” |
| SL | 8 pipsów za strefą, czyli zwykle 12–20 od D | „najwyżej 8–10”, „10–12, na H1 do 15”, „zawsze poza poziomem” |
| Zysk do ryzyka | co najmniej 2 | najczęściej podawane minimum |
| Godziny | 02:00–05:00 i 08:30–11:30 NY | 8–11 i 14:30–17:30 w Polsce |
| Wolumen | pominięty | nie mamy wolumenu z giełdy, a próg w źródle nie pada |

## Aneksy
Brak.
