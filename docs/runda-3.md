# Runda 3: stopy procentowe i pozycje dużych graczy

**Runda zamknięta 28.12.2026.** Wynik jest w folderze prywatnym i odtworzył się co do bitu. Niezależna kontrola policzyła własnym kodem wszystkie transakcje, wybór wersji, koszty, przedziały i losowe strategie i nie znalazła błędu, który zmienia werdykt. Badanie odtwarza się na commicie `b958ade`.

**Zamrożony 28.12.2026, przed pierwszym wynikiem tych strategii na prawdziwych cenach.** Dowodem kolejności jest data commita. Skrót zasad: `db30b0399463247b`. Metoda: `db0f86ce5be7`. Program odmawia badania, gdy zasady albo kod metody są inne. Każda późniejsza zmiana to aneks na końcu tego pliku, na zasadach z `docs/protokol.md`.

Przed zamrożeniem przeszły trzy kontrole: drugie wykonanie klocków, napisane tylko z tego dokumentu, daje na prawdziwych danych te same sygnały; strażnik przyszłości nie znalazł strategii, która czyta przyszłość; kalibracja całej rundy na 100 zestawach sztucznych cen, stóp i raportów bez przewagi nie dała żadnego fałszywego odkrycia.

To osobne badanie i ostatnia runda (T56). Wszystko, czego ten dokument nie zmienia, działa tak jak w `docs/runda-2.md`, `docs/runda-1.md` i `docs/protokol.md`: ceny, pary, lata, koszty, okna testu, wybór wariantu, warunki werdyktu i zamknięty sejf. Warunek z błędem średniej większym o 15% (T64) dotyczy wszystkich czterech strategii.

## Dlaczego te pomysły
Dotąd każda strategia czytała tylko ceny. Kurs waluty zależy jednak też od tego, ile płaci się za jej trzymanie i jak dużo inwestorów już ją kupiło. Oba źródła zapisaliśmy w planie przed wynikiem rundy 1: różnicę dwuletnich stóp i jej zmianę oraz skrajne pozycje z raportu COT.

**Czego oczekujemy.** Niewiele. Przegląd (`docs/przeglad.md`) znalazł słabe wyniki carry w ostatnich latach i test, w którym COT na wszystkich rynkach razem niczego nie przewidywał. Runda sprawdza, czy dane spoza wykresu dają cokolwiek, czego nie dawał wykres.

## Uczciwość wobec wcześniejszych prób
Poprawka Holma obejmuje też 39 strategii z trzech wcześniejszych badań, każdą jako p = 1. Lata 2013–2020 na tych parach oglądamy czwarty raz, więc dodatni wynik jest tylko kandydatem.

**Ustawienia wpisaliśmy, gdy wyniki rund 1 i 2 były znane.** Żadnego nie sprawdzaliśmy pod kątem zysku. Wejścia, SL i trzymanie są przepisane z 10.1 i 10.2, żeby nie dobierać ich do nowych danych. Nowy jest tylko kontekst.

## Dane i chwila, w której są znane
| Dane | Źródło | Znane |
|---|---|---|
| Rentowność dwuletnia USD | FRED, `DGS2` | patrz niżej |
| EUR | EBC, krzywa państw AAA, 2 lata (`YC…SR_2Y`) | jw. |
| GBP | Bank Anglii, krzywa nominalna, 2 lata | jw. |
| CHF | Bank Szwajcarii, obligacje Konfederacji, 2 lata (`rendoblid`) | jw. |
| AUD | Bank Australii, tabela F2, 2 lata | jw. |
| Pozycje EUR, GBP, CHF, AUD | CFTC, raport COT „legacy”, same kontrakty futures | w pierwszy poniedziałek po dacie raportu, o 17:00 NY |

1. **Stopa** z dnia d jest znana o 17:00 NY pierwszego dnia roboczego (poniedziałek–piątek) po następnym notowaniu tego szeregu. Zwykle to dwa dni robocze później. Banki centralne publikują ją najpóźniej następnego dnia roboczego, a zapas jest na święta. Wyjątkiem są tabele Banku Australii (raz w tygodniu) i Banku Szwajcarii (zapewne raz w miesiącu). Sama rentowność była jednak każdego dnia widoczna na rynku, więc liczymy ją tak samo.
2. **Stopa starsza niż 12 dni** nie liczy się wcale. Wiek biegnie od północy UTC dnia, którego stopa dotyczy, do zamknięcia świecy. Bank Australii nie podawał dwuletniej od 17.05 do 2.09.2013, a warunek patrzy też wstecz. Dlatego AUDUSD w 11.1 nie ma sygnałów od 28.05 do 2.12.2013 i, przez okno 252 dni, znów od 27.05 do 3.09.2014. Podobnie jest w EURAUD i w 11.2, a w 11.3 przerwa trwa tyle co brak danych. Otwarta pozycja w 11.1 i 11.3 zamyka się, gdy dane się kończą.
3. **COT** pokazuje stan z wtorku, a wychodzi w piątek o 15:30 NY. W tygodniach ze świętem w poniedziałek, więc zawsze czekamy do poniedziałku 17:00.
4. **Zawieszenia publikacji.** Raporty z 1.10–5.11.2013 uznajemy za znane 12.11.2013, z 24.12.2018–5.03.2019 za znane 11.03.2019, z 31.01–14.03.2023 za znane 27.03.2023, a z 30.09.2025–13.01.2026 za znane 26.01.2026. To dzień, w którym CFTC nadrobiła już całą zaległość, więc nic nie jest znane za wcześnie. Zwykły raport wychodzi trzeciego dnia roboczego po wtorku. Gdy w tygodniu były dwa dni wolne albo Waszyngton stał przez śnieg, wypada to później niż poniedziałek. Raporty z 9.02.2010, 11.02.2014, 23.12.2014, 22.12.2015, 28.12.2021, 4.01.2022, 31.12.2024 i 11.02.2025 są więc znane 17.02.2010, 18.02.2014, 30.12.2014, 29.12.2015, 4.01.2022, 11.01.2022, 7.01.2025 i 18.02.2025. Raport z 27.11.2012 wyszedł drugi raz, poprawiony, i jest znany 5.12.2012.
5. **Raport starszy niż 21 dni** nie liczy się wcale. Dotyczy to raportu, który ma pokazać obecną pozycję, a nie tych, z którymi go porównujemy.
6. **Rentowności nie są jednego rodzaju.** USD i AUD to obligacje z kuponem, a EUR, GBP i CHF stopy zerokuponowe z krzywej. Przy zmianach to bez znaczenia, przy poziomie różnica jest mała wobec progu.
7. Szereg CHF kończy się 31.07.2025. Lat badania to nie dotyczy, sejfu tak.
8. Wszystkie szeregi to dzisiejsze wersje archiwów. Późniejsze poprawki są w nich możliwe, ale dla notowań rynkowych rzadkie.

## Strategie
| Nr | Nazwa | Pomysł | Co ją obali |
|---|---|---|---|
| 11.1 | Zmiana różnicy stóp przez tygodnie | gdy stopy jednego kraju rosną wobec drugiego, jego waluta ma dalej zyskiwać | kierunek zmiany stóp nie mówi nic o następnych tygodniach |
| 11.2 | Kurs nie nadąża za stopami | stopy wyraźnie ruszyły, a kurs jeszcze nie, więc ma je dogonić | kurs po takiej rozbieżności nie idzie w stronę stóp |
| 11.3 | Wyższa stopa zgodna z trendem | waluta z wyższą stopą ma zyskiwać, dopóki trend temu nie przeczy | jw. dla poziomu stóp i trendu razem |
| 11.4 | Tłum w COT i wybicie w drugą stronę | gdy prawie wszyscy duzi gracze już kupili, brakuje następnych kupujących | wybicia przeciw tłumowi nie idą dalej niż losowe wejścia |

**Swap jest uproszczony.** W programie to zawsze 0,5 pipsa kosztu za noc. Kto trzyma walutę z wyższą stopą, zwykle dostaje część różnicy, więc 11.3 może wypaść gorzej niż na rachunku, średnio nawet o ok. 1 pips za noc. Kto trzyma walutę z niższą, płaci czasem więcej niż 0,5 pipsa: dotyczy to ok. 18% zleceń 11.1, 27% zleceń 11.2 i 11% zleceń 11.4 (szacunek z różnicy stóp, do ok. 1,2 pipsa). Kosztów nie zmieniamy, bo wszystkie strategie mają mieć te same. Zanim jednak nazwiemy którąś kandydatem, przeliczymy ją ze swapem z różnicy stóp powiększonym o 0,5 pipsa. Jeśli wtedy nie spełni warunków, nie jest kandydatem.

**To nie są całkiem nowe zakłady.** Policzyliśmy, ile zleceń podstawowych wersji z lat 2013–2020 pokrywa się z wcześniejszymi strategiami:
- Każde zlecenie 11.3 jest też zleceniem 9.1 z trendem 63 dni. 11.3 tylko wybiera z nich te zgodne ze stopą.
- Każde zlecenie 11.2 jest dokładnie odwrotnością zlecenia 9.1 z trendem 63 dni, bo gra przeciw niedawnemu ruchowi kursu. Wynik 9.1 był już znany.
- 11.1 ma wspólne 60% zleceń z 9.1 i 39% z 10.1, a 11.4 ma 21% z 10.2.

**11.3 to prawie jeden zakład.** Stopy przez całe lata testu układały się podobnie, więc EURUSD, EURAUD i EURGBP są tam zawsze short, a USDCHF zawsze long. Losowe wejścia mają tę samą parę i kierunek, więc porównanie ocenia moment wejścia, a nie samo carry.

**11.2 porównuje przesunięte okna.** Stopa jest znana ok. dwa dni po cenie, więc ruch stóp i ruch kursu obejmują okna przesunięte o te dwa dni.

## Reguły
### Wspólne
- **Różnica stóp** pary to stopa pierwszej waluty minus stopa drugiej, w punktach procentowych, z ostatnich wartości znanych na zamknięciu świecy handlowanej pary.
- Warunek jest sprawdzany na każdym zamknięciu świecy. Kontekst trwa od zamknięcia świecy, na której zaczął być spełniony, do zamknięcia pierwszej, na której przestał. Gdy którejś wartości brakuje, warunek nie jest spełniony.
- Waluta bez danych nie daje żadnych sygnałów.
- Liczby różniące się o mniej niż 1e-9 są równe.

### Zmiana różnicy stóp (`zmiana_stop`)
Głos okna N to znak różnicy między różnicą stóp teraz a N świec wcześniej: plus to long, minus to short, bez zmiany 0. Różnica sprzed N świec to ta, którą było wtedy widać. Trzy okna łączą się tak samo jak w klocku `momentum`: większość znaczy, że więcej głosów jest za niż przeciw. Gdy brakuje wartości do któregoś z okien, które się liczą, nie ma żadnego kierunku.

### Poziom różnicy stóp (`poziom_stop`)
Long, gdy różnica stóp wynosi co najmniej próg. Short, gdy wynosi najwyżej minus próg. Przy progu 0 wystarczy różnica inna niż zero.

### Kurs nie nadąża za stopami (`stopy_kurs`)
1. **Zwykły ruch stóp** to odchylenie standardowe (dzielone przez liczbę zmian) ostatnich 252 zmian różnicy stóp ze świecy na świecę, z obecną włącznie, razy pierwiastek z N. Zmiany, przy których brakuje wartości, pomijamy. Potrzeba co najmniej 126 zmian.
2. **Long:** przez ostatnie N świec różnica stóp wzrosła o więcej niż próg razy zwykły ruch, a zamknięcie nie jest wyżej niż N świec wcześniej. **Short** odwrotnie: stopy spadły o więcej, a zamknięcie nie jest niżej.

### Pozycje dużych graczy (`cot`)
1. **Pozycja waluty** to kontrakty kupione minus sprzedane przez dużych graczy („non-commercial”), podzielone przez wszystkie otwarte kontrakty. Dla dolara to 0.
2. **Pozycja pary** to pozycja pierwszej waluty minus pozycja drugiej, z raportów o tej samej dacie. Znana jest wtedy, gdy znane są oba.
3. **Tłum kupił,** gdy wśród ostatnich 156 raportów (ok. 3 lat), z obecnym włącznie, mniej niż 10% ma pozycję wyższą niż obecny. **Tłum sprzedał,** gdy mniej niż 10% ma niższą. Gdy oba warunki są spełnione naraz, nie ma kierunku. Potrzeba pełnych 156 raportów.
4. Przy ustawieniu „przeciw tłumowi” kontekst jest short, gdy tłum kupił, i long, gdy sprzedał. Przy „za tłumem” odwrotnie.
5. Raport datowany mniej niż 4 dni po ostatnim, który się liczył, pomijamy: od grudnia 2026 COT wychodzi dwa razy w tygodniu.

## Warianty
| Nr | Podstawa | Zmiany w wariantach |
|---|---|---|
| 11.1 | zmiana stóp z 21, 63 i 252 dni (większość), wejście w poniedziałek o 05:00 NY, SL 8 × ATR(14) z H4, wyjście z końcem kontekstu, najdłużej 60 dni | tylko 63 dni; tylko 252 dni |
| 11.2 | ruch stóp z 63 dni większy niż 0,5 × zwykły, wejście i SL jak w 11.1, bez TP, wyjście po 20 dniach | 21 dni; 126 dni; wyjście po 10 dniach |
| 11.3 | różnica stóp od 0,5 punktu, a zamknięcie wyżej niż 63 dni temu przy long i niżej przy short; wejście, SL i wyjście jak w 11.1 | próg 1 punkt; trend z 252 dni |
| 11.4 | przeciw tłumowi z ostatnich 156 raportów i skrajnych 10%, wybicie z 30 świec H4, SL 3 × ATR(20) z H4, wyjście kanałem 30, najdłużej 20 dni | skrajne 20%; ostatnie 52 raporty; kanał 60 |

**Jak wybrano wersje.** Tak jak w poprzednich rundach zdecydowała tylko liczba zleceń na prawdziwych cenach (T61), zysku nikt nie liczył. Zmieniła się 11.2. Pierwszy zapis miał próg 1 × zwykły ruch i warianty z progiem 1,5 oraz trzymaniem 60 dni. Pozycja jest jedna naraz, więc osobnych okazji wychodziło 40–75, a potrzeba 100. Z progiem 0,5 jest ich od 160. Osobnych okazji w latach testu jest teraz od 133 (11.4 z kanałem 60) do 575 (11.1).

**Nieoglądane rynki.** Kandydata ze stóp sprawdzimy na USDJPY i USDCAD, bo złoto nie ma stopy procentowej. Kandydata z COT na wszystkich trzech. Źródła są wybrane już teraz, a program pobierze je dopiero, gdy będzie kandydat:
- JPY: japońskie Ministerstwo Finansów, `jgbcme_all.csv`, kolumna 2Y; CAD: Bank Kanady, szereg `BD.CDN.2YR.DQ.YLD`. Chwila, w której są znane, liczona jak dla pozostałych stóp.
- COT: jen `097741`, dolar kanadyjski `090741`, złoto `088691`. Pozycja złota działa jak pozycja pierwszej waluty pary.

## Aneksy
Zasad ani kodu nic nie zmieniło. Niezależna kontrola zauważyła, że dokument nie mówił wprost o jednej regule wybicia z 11.4: liczy się tylko jego początek, czyli świeca przed nim nie wyszła poza swój kanał. Tak samo działa to w każdej strategii z kanałem Donchiana od pierwszego badania. Gdyby liczyć każdą przebijającą świecę, werdykt byłby ten sam.
