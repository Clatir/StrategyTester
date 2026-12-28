# Runda 2: co mówią inne pary

**Stan: projekt zasad, jeszcze niezamrożony.** Zamrożenie nastąpi przed pierwszym wynikiem i wpisze tu skrót zasad i metody.

To osobne badanie. Wszystko, czego ten dokument nie zmienia, działa tak jak w `docs/runda-1.md` i `docs/protokol.md`: dane, pary, lata, koszty, okna testu, wybór wariantu, warunki werdyktu, nieoglądane rynki i zamknięty sejf. Dodatkowy warunek dla długiego trzymania (T64) dotyczy tu 10.1, 10.2 i 10.4.

## Dlaczego te pomysły
Dotąd każda strategia widziała tylko wykres swojej pary. Tymczasem EURUSD rośnie z dwóch różnych powodów: bo zyskuje euro albo bo traci dolar. Na jednym wykresie nie da się tego odróżnić, na kilku tak.

- Siła dolara i euro z kilku par była w planie, zanim powstał wynik rundy 1.
- Dywergencję między parami (SMT) dopisaliśmy po tym wyniku. To znany element metody ICT, a program nie umiał jej wcześniej policzyć. Jej ustawienia nie wynikają z żadnego wyniku.

## Uczciwość wobec wcześniejszych prób
Poprawka Holma obejmuje też 35 strategii z obu wcześniejszych badań, każdą jako p = 1. Lata 2013–2020 na tych parach oglądamy trzeci raz, więc dodatni wynik jest tylko kandydatem.

## Strategie
| Nr | Nazwa | Skąd | Co ją obali |
|---|---|---|---|
| 10.1 | Siła obu walut przez tygodnie | momentum dolara (Zhang 2022), trend wspólny dla wielu rynków (Hurst i in.) | zgoda obu walut nie mówi nic o następnych tygodniach |
| 10.2 | Wybicie, gdy ciągną obie waluty | jw., połączone z wybiciem z kanału | takie wybicie nie idzie dalej częściej niż losowe wejście |
| 10.3 | Dywergencja par i zmiana struktury na M5 | ICT (SMT, MSS, powrót do luki) | brak zgody między parami nie poprzedza odwrócenia |
| 10.4 | Dywergencja par na H4 i zmiana struktury na H1 | jw. na wyższych interwałach, z SL od 20 pipsów | jw. |

## Reguły
### Siła obu walut (`sila_walut`)
1. **Koszyk:** EURUSD, AUDUSD, USDCHF i EURGBP. Z ich zamknięć wychodzi cena każdej z pięciu walut w dolarach: EUR = EURUSD, AUD = AUDUSD, CHF = 1 / USDCHF, GBP = EURUSD / EURGBP, USD = 1. Liczymy na logarytmach. Waluta spoza koszyka (np. jen) bierze cenę z własnej pary.
2. **Zmiana** waluty to różnica logarytmów między zamknięciem świecy i zamknięciem N świec wcześniej, w chwilach świec handlowanej pary. Z innej pary bierzemy ostatnią świecę tego interwału zamkniętą do tej chwili.
3. **Reszta** to średnia zmiana walut koszyka, których nie ma w handlowanej parze.
4. **Long:** pierwsza waluta pary zmieniła się o więcej niż reszta, a druga o mniej. **Short** odwrotnie. W innych przypadkach głos okna to 0.
5. Głosy trzech okien łączą się tak samo jak w klocku `momentum`. Przy ustawieniu „większość” wystarczy więcej głosów za niż przeciw, więc jeden głos za i dwa puste też dają kierunek. Zgodność wszystkich to trzy głosy za. Dopóki brakuje historii do najdłuższego z tych okien, nie ma żadnego głosu.
6. Kontekst trwa od zamknięcia świecy, na której warunek zaczął być spełniony, do zamknięcia pierwszej, na której przestał. Dopóki którejś pary jeszcze nie ma, nie ma głosu. Gdy para przestaje mieć nowe ceny, liczy się ostatnia znana.

### Dywergencja między parami (`smt`)
1. **Partner** (na liście drugi) ma wspólną walutę i zwykle idzie w tę samą (+) albo w przeciwną (−) stronę. Lista jest stała: AUDUSD–EURUSD (+), EURAUD–AUDUSD (−), EURGBP–EURUSD (+), EURUSD–USDCHF (−), USDCHF–EURUSD (−), a na nieoglądane rynki USDCAD–AUDUSD (−), USDJPY–USDCHF (+), złoto–EURUSD (+).
2. **Szczyt** to swing z 5 świec handlowanej pary. Porównujemy go z poprzednim szczytem tej pary, najdalej 60 świec wcześniej, licząc od szczytu do szczytu. Z równych cen szczytem jest ostatnia.
3. **Szczyt partnera** to najwyższa cena z jego świec między otwarciem pierwszej i zamknięciem ostatniej z tych pięciu świec. Wystarczy jedna taka świeca, bez żadnej nie ma sygnału. Dla partnera z minusem to najniższa cena, a „wyżej” znaczy wtedy „niżej”.
4. **Sygnał short:** jedna z dwóch par zrobiła wyższy szczyt, a druga nie. W wariancie „tylko handlowana” nowy szczyt musi zrobić para, którą gramy. Long to lustrzane odbicie na dołkach.
5. **Znany** na zamknięciu drugiej świecy po szczycie. **Ważny** przez podaną liczbę świec po tej chwili albo do pierwszego późniejszego zamknięcia za dalszym z dwóch szczytów. Nowszy sygnał nie kończy starszego.
6. Równe ceny to nie nowy szczyt.
7. **SL** samego klocka leży 2 pipsy za dalszym z dwóch szczytów. W 10.3 i 10.4 dywergencja jest kontekstem, więc SL i cel daje zmiana struktury.

## Warianty
| Nr | Podstawa | Zmiany w wariantach |
|---|---|---|
| 10.1 | siła z 21, 63 i 252 dni (większość), wejście w poniedziałek o 05:00, SL 8 × ATR(14) z H4, wyjście z końcem kontekstu, najdłużej 60 dni | tylko 63 dni; tylko 252 dni |
| 10.2 | siła z 21 dni, wybicie z 30 świec H4, SL 3 × ATR z H4, wyjście kanałem 30, najdłużej 20 dni | trzy okna (5, 21, 63) zgodnie; kanał 60; TP 3R |
| 10.3 | dywergencja na M15 (ważna 16 świec), zmiana struktury na M5 z powrotem do luki, cel na płynności od 2R, godziny 02:00–05:00 i 08:30–11:30 NY | nowy szczyt tylko na handlowanej parze; połowa luki; cel od 3R |
| 10.4 | dywergencja na H4 (ważna 18 świec), zmiana struktury na H1 z powrotem do luki, cel od 2R, SL od 20 pipsów, najdłużej 20 dni | nowy szczyt tylko na handlowanej parze; połowa luki; wejście po zamknięciu przełamania |

**Jak wybrano wersje.** Tak jak w rundzie 1 zdecydowała tylko liczba zleceń na prawdziwych cenach, zysku nikt nie liczył. Odpadła zgodność trzech okien w 10.1, bo daje za mało tygodni z wejściem.

## Aneksy
Brak.
