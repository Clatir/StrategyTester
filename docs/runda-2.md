# Runda 2: co mówią inne pary

**Zamrożony 28.12.2026, przed pierwszym wynikiem tych strategii na prawdziwych cenach.** Dowodem kolejności jest data commita. Skrót zasad: `eb01c5de54d2063c`. Metoda: `17b186e1d9f7`. Program odmawia badania, gdy zasady albo kod metody są inne. Każda późniejsza zmiana to aneks na końcu tego pliku, na zasadach z `docs/protokol.md`.

Przed zamrożeniem przeszły dwie kontrole tej samej metody: strażnik przyszłości na prawdziwych cenach i kalibracja całej rundy na 100 zestawach sztucznych cen bez przewagi. Żadna strategia nie dostała na nich werdyktu „Obiecująca”.

**Runda zamknięta 28.12.2026.** Wynik jest w folderze prywatnym i odtworzył się co do bitu. Niezależna kontrola policzyła własnym kodem wszystkie transakcje, wybór wersji, przedziały i losowe strategie i nie znalazła błędu, który zmienia werdykt. Poprawiony raport powstał z tego samego zapisanego wyniku. Badanie odtwarza się na commicie, w którym zamrożono zasady (`2876785`), bo późniejszy kod ma inną metodę.

To osobne badanie. Wszystko, czego ten dokument nie zmienia, działa tak jak w `docs/runda-1.md` i `docs/protokol.md`: dane, pary, lata, koszty, okna testu, wybór wariantu, warunki werdyktu, nieoglądane rynki i zamknięty sejf. Dodatkowy warunek z T64 dotyczy tu wszystkich czterech strategii: werdykt „Obiecująca” musi się obronić także z błędem średniej większym o 15%. Miał dotyczyć tylko długiego trzymania, ale na sztucznych cenach średnia 10.3 wahała się o ok. 10% mocniej, niż mówi jej błąd.

## Dlaczego te pomysły
Dotąd każda strategia widziała tylko wykres swojej pary. Tymczasem EURUSD rośnie z dwóch różnych powodów: bo zyskuje euro albo bo traci dolar. Na jednym wykresie nie da się tego odróżnić, na kilku tak.

- Siła dolara i euro z kilku par była w planie, zanim powstał wynik rundy 1.
- Dywergencję między parami (SMT) dopisaliśmy po tym wyniku. To znany element metody ICT, a program nie umiał jej wcześniej policzyć.

**Oba pomysły raz już odrzuciliśmy** w `docs/przeglad.md`. Momentum dolara odpadło, bo z naszych par wyszłyby głównie trzy pary z dolarem. SMT odpadło, bo wymagało nowego mechanizmu, a testy praktyków pokazywały różnicę bliską przypadku (57% wobec 53%). Wracamy do nich, bo pomysły patrzące na jedną parę są w większości sprawdzone, a mechanizm już powstał. To nie jest powód, żeby oczekiwać po nich więcej.

## Uczciwość wobec wcześniejszych prób
Poprawka Holma obejmuje też 35 strategii z obu wcześniejszych badań, każdą jako p = 1. Lata 2013–2020 na tych parach oglądamy trzeci raz, więc dodatni wynik jest tylko kandydatem. Test ma nadal małą moc, tak jak w rundzie 1: pewnie wykryje tylko dużą przewagę.

**Wszystkie ustawienia wpisaliśmy, gdy wynik rundy 1 był już znany.** Żadnego nie sprawdzaliśmy pod kątem zysku. Trzeba jednak wiedzieć, jak blisko tamtych strategii leżą nowe:
- **10.1 to 9.1 z dodatkowym filtrem.** Gdy pierwsza waluta jest ponad resztą, a druga pod nią, sama para też ruszyła w tę stronę. W wersjach „63 dni” i „252 dni” każde zlecenie jest też zleceniem 9.1, a w podstawie prawie każde. Inne są wyjścia, bo pozycję kończy koniec zgody obu walut.
- **10.2 ma krótszy kanał, bliższy SL i krótsze trzymanie niż 9.2.** Te liczby pochodzą z naszego pierwszego zapisu tej strategii i nie zmieniały się.
- **10.4 powtarza ponad połowę zleceń 9.5,** bo ma ten sam sygnał, a zmienia się tylko kontekst. 10.3 i 9.4 mają mało wspólnych zleceń.

**Czego ta runda nie rozstrzygnie.** Tabela „wkład klocka” porównuje 10.1 z rzutem monetą, a nie z samym trendem pary. Dlatego 10.1 zestawimy opisowo z 9.1, w wersjach „63 dni” i „252 dni”. W 10.2 program nie oddziela zgody obu walut od zwykłego ruchu pary.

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
2. **Szczyt** to swing z 5 świec handlowanej pary. Szczyty i dołki obu par liczymy bez minut 16:45–18:00 NY, jak w pozostałych klockach ICT. Szerszy spread obniża wtedy cenę bid na każdej parze i tworzy dołki, których nie ma na szczytach pary idącej odwrotnie. Świeca bez żadnej innej minuty nie wchodzi do swingu, ale liczy się w odległościach. Porównujemy go z poprzednim szczytem tej pary, najdalej 60 świec wcześniej, licząc od szczytu do szczytu. Z równych cen szczytem jest ostatnia.
3. **Szczyt partnera** to najwyższa cena z jego świec między otwarciem pierwszej i zamknięciem ostatniej z tych pięciu świec. Wystarczy jedna taka świeca, bez żadnej nie ma sygnału. Dla partnera z minusem to najniższa cena, a „wyżej” znaczy wtedy „niżej”.
4. **Sygnał short:** jedna z dwóch par zrobiła wyższy szczyt, a druga nie. W wariancie „tylko handlowana” nowy szczyt musi zrobić para, którą gramy. Long to lustrzane odbicie na dołkach.
5. **Znany** na zamknięciu drugiej świecy po szczycie. **Ważny** przez podaną liczbę świec po tej chwili albo do pierwszego późniejszego zamknięcia za dalszym z dwóch szczytów. Nowszy sygnał nie kończy starszego. Gdy już przy potwierdzeniu cena jest za SL z punktu 7, sygnału nie ma.
6. Równe ceny to nie nowy szczyt.
7. **SL** samego klocka leży 2 pipsy za dalszym z dwóch szczytów. W 10.3 i 10.4 dywergencja jest kontekstem, więc SL i cel daje zmiana struktury.

**Co trzeba wiedzieć o tych dywergencjach:**
- **Przełamanie nie musi wychodzić ze szczytu dywergencji.** Reguła mówi tylko, że oba zdarzenia mają ten sam kierunek, a dywergencja jest jeszcze ważna. W około połowie zleceń 10.3 i w większości zleceń 10.4 ruch zaczyna się gdzie indziej.
- **Na M15 różnica bywa mniejsza niż pips.** Tak jest w około co trzecim zleceniu 10.3, więc o sygnale decyduje tam mniej niż spread. Progu nie dodajemy, bo byłby kolejnym ustawieniem do dobrania.
- **EURGBP i EURUSD od 2016 roku prawie nie idą razem.** Brak zgody jest tam zwykłym stanem. Odwrotnie jest z EURUSD i USDCHF w latach 2012–2014, gdy bank Szwajcarii trzymał kurs: różnice są wtedy głównie szumem. Partnerów nie zmieniamy (T66).

## Warianty
| Nr | Podstawa | Zmiany w wariantach |
|---|---|---|
| 10.1 | siła z 21, 63 i 252 dni (większość), wejście w poniedziałek o 05:00 NY (w Polsce zwykle 11:00), SL 8 × ATR(14) z H4, wyjście z końcem kontekstu, najdłużej 60 dni | tylko 63 dni; tylko 252 dni |
| 10.2 | siła z 21 dni, wybicie z 30 świec H4, SL 3 × ATR(20) z H4, wyjście kanałem 30, najdłużej 20 dni | trzy okna (5, 21, 63) zgodnie; kanał 60; TP 3R |
| 10.3 | dywergencja na M15 (ważna 16 świec), zmiana struktury na M5 z powrotem do luki, cel na płynności od 2R, SL od 10 pipsów, godziny 02:00–05:00 i 08:30–11:30 NY | nowy szczyt tylko na handlowanej parze; połowa luki; cel od 3R |
| 10.4 | dywergencja na H4 (ważna 18 świec), zmiana struktury na H1 z powrotem do luki, cel od 2R, SL od 20 pipsów, najdłużej 20 dni | nowy szczyt tylko na handlowanej parze; połowa luki; wejście po zamknięciu przełamania |

Zlecenie jest ważne przez 1 świecę H1 w 10.1 i 10.2, 12 świec M5 w 10.3 i 12 świec H1 w 10.4. „21, 63 i 252 dni” w sile walut to dni handlowe, czyli ok. 1, 3 i 12 miesięcy. „Najdłużej 60 dni” to dni z kalendarza.

**Jak wybrano wersje.** Tak jak w rundzie 1 zdecydowała tylko liczba zleceń na prawdziwych cenach, zysku nikt nie liczył. Odpadła zgodność trzech okien w 10.1. Zleceń miała ponad 100, czyli tyle, ile wymaga T61, ale osobnych okresów zgody było ledwie 100. Pozycja jest jedna naraz, więc transakcji wyszłoby mniej niż próg.

## Aneksy
Brak.
