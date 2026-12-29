# Przegląd strategii i metod testowania

Stan na 28.12.2026. Ten plik mówi, co znaleźliśmy w pracach, katalogach i otwartym kodzie, co z tego weszło do programu i czego świadomie nie ma. Decyzje, które z niego wynikają, są w `docs/decyzje.md` (T33–T48).

## 1. W skrócie

- **Nie znaleźliśmy strategii, którą można przyjąć bez własnego testu.** Dodatnie wyniki pochodzą głównie sprzed 2010 r., z testów bez pełnych kosztów albo z małej liczby transakcji.
- **Rozsądny punkt wyjścia to przewaga bliska zera.** Na głównych parach po 2009 r. reguły techniczne zarabiają mniej więcej tyle, co nic, i to jeszcze przed kosztami. Werdykt „Brak przewagi” przy większości strategii będzie więc zgodny z tym, co podają prace.
- **Przejrzeliśmy 367 źródeł:** trend i momentum, carry i value, powrót do średniej, wybicia i zmienność, pora dnia i fixingi, poziomy i formacje, ICT, arbitraż i siatki, a do tego algo trading i statystykę testów.
- **Do badania dodaliśmy 17 strategii (7.1–7.17).** Z dziesięcioma ze zlecenia daje to 27. Osiem kolejnych (8.1–8.8) jest w programie, ale poza badaniem.
- **Odrzuciliśmy kilkadziesiąt pomysłów.** Najczęstsze powody: brak danych, potrzeba kilku par naraz, brak SL, ruch mniejszy od kosztu albo reguła, której nie da się zapisać.
- **Do raportu doszły liczby, które mówią, ile wart jest wynik,** na przykład: ile zostanie z najlepszego wyniku, co się stanie przy wejściu kilka minut później i po jakim spadku przestać. Warunki werdyktu się nie zmieniły.
- **Większości liczb z prac nie sprawdziliśmy u źródła.** Otworzyliśmy 26 źródeł z 367. Resztę znamy z urywków i streszczeń. Status jest przy każdej pozycji.

## 2. Jak czytać źródła

Sieć, w której powstawał program, nie przepuszcza stron z pracami: arXiv, NBER, SSRN, banków centralnych, uczelni ani blogów. Przepuszcza GitHub i pakiety Pythona. Dlatego **z prac naukowych otworzyliśmy tylko jedną (Sepp i Lucic)**. Liczby z pozostałych pochodzą z wyników wyszukiwarki. Zanim ktoś je zacytuje, trzeba je sprawdzić.

| Status | Co znaczy | Ile źródeł |
|---|---|---|
| **otwarte** | Sprawdzone u źródła: tekst albo kod otwarty i przeczytany | 26 |
| **fragment** | Pod linkiem jest prawdopodobnie pełny tekst, ale go nie otworzyliśmy. Znamy urywki z wyszukiwarki | 302 |
| **streszczenie** | Otwartej wersji nie znaleźliśmy. Znamy tylko publiczne streszczenie | 25 |
| **omówienie** | Wiemy z drugiej ręki, z tekstu o tej pracy | 14 |

**Prace tylko z otwartego dostępu.** Zgodnie z zasadą D18 opieramy się na arXiv i otwartych wersjach. Prace bez otwartej wersji mają status „streszczenie” i służą tylko jako tło.

**Dopisek „praktyk”** (151 źródeł) oznacza blog, sprzedawcę narzędzi albo kod jednej osoby, bez recenzji. Ich wyniki ujemne są bardziej wiarygodne niż dodatnie, bo nie pomagają niczego sprzedać.

**Najczęściej cytowana powtórka** to repozytorium [macro-dashboard](https://github.com/vazxanana/macro-dashboard). Autor zapisuje zasady przed liczeniem, dolicza koszty i publikuje porażki. Jest jednak anonimowy, pracuje sam i częściowo z pomocą AI, a recenzji nie było. Jego koszty są niższe niż nasze: spread na EURUSD to 0,3 pipsa plus prowizja, u nas 1 pips. U nas te same reguły wypadłyby gorzej.

**Skróty w tabelach:**
- **brutto, netto**: przed kosztami, po kosztach.
- **Sharpe**: roczny zysk podzielony przez jego roczne wahania. 0 to brak zysku, 1 to zysk równy wahaniom.
- **t**: średnia podzielona przez jej błąd. Poniżej 2 to może być przypadek. Przy 27 strategiach naraz potrzeba ok. 3,1.
- **n**: liczba transakcji.
- **pb** (punkt bazowy): 0,01% ceny, na EURUSD ok. 1,2 pipsa.
- **momentum**: założenie, że ruch z ostatnich tygodni lub miesięcy będzie trwał.
- **carry**: zarabianie na różnicy stóp procentowych.
- **value**: kupowanie walut tanich wobec cen w ich krajach.
- **mediana**: wartość środkowa, połowa wyników jest niższa.

**Skąd punkt wyjścia „blisko zera”:**

| Co zmierzono | Wynik | Źródło i status |
|---|---|---|
| Reguły techniczne na walutach, przed kosztami | Sharpe 0,66 w latach, na których je wymyślono, i 0,06 później (1999–2020) | [Hutchinson i in. 2022](https://pure.qub.ac.uk/en/publications/technical-trading-rule-profitability-in-currencies-its-all-about-/), streszczenie |
| Carry, momentum i value na walutach | Sharpe z +0,39 na −0,32 | [Hutchinson i in. 2022b](https://pure.qub.ac.uk/en/publications/are-carry-momentum-and-value-still-there-in-currencies-2), streszczenie |
| Krótki trend, m.in. na walutach | przestał zarabiać ok. 2009 r. | [Kurth i in. 2026](https://arxiv.org/abs/2607.01550), fragment |
| 72 opublikowane strategie | po publikacji Sharpe spada o ok. połowę | [Falck, Rej, Thesmar](https://arxiv.org/abs/2105.01380), fragment |
| 4843 odtworzone prace z różnych rynków | mediana Sharpe 0,37, a t powyżej 1,96 tylko w 48% | [awesome-systematic-trading](https://github.com/paperswithbacktest/awesome-systematic-trading), otwarte |
| 41 wejść z książki Daveya i inne proste reguły, 28 par, 2016–2024, po kosztach | na walutach nic nie zadziałało | [forex-entry-exit-research](https://github.com/hypotheses/forex-entry-exit-research), otwarte, praktyk |

Dwie pierwsze liczby są najważniejsze, a znamy je tylko ze streszczeń. Ten sam kierunek pokazują jednak dwa źródła, które otworzyliśmy.

## 3. Co dodaliśmy

### 3.1 W badaniu: 7.1–7.17

„Pomysł” to nasza wersja reguły, a „Co mówią źródła” dotyczy zwykle wersji podobnej, nie identycznej. Różnice są w punkcie 3.4.

**ICT, Smart Money i fałszywe wybicia**

Prac naukowych o tych układach nie znaleźliśmy. Są testy praktyków z grupą kontrolną i prawie wszystkie mówią to samo: przed kosztami wynik jest bliski zera, a prawdziwe strefy działają jak losowe. Te strategie są w badaniu, żeby sprawdzić to na Twoich parach.

| Strategia | Pomysł | Co mówią źródła | Status |
|---|---|---|---|
| **7.1 Wymiatanie poprzedniego dnia** | Cena wybija szczyt lub dołek poprzedniego dnia, zbiera SL i na M15 szybko wraca. Gram powrót w stronę trendu D | Złoto M5, [1860 powrotów](https://www.mql5.com/en/blogs/post/784374): 47% poszło w stronę odwrócenia, 49% dalej. [CRT, 39 840 układów](https://www.forexcracked.com/education/candle-range-theory/): cel trafiony w 27,2% z wymiataniem i w 27,2% bez niego. [macro-dashboard](https://github.com/vazxanana/macro-dashboard), 5 rynków, 2015–2026: brutto +0,020R, netto −0,121R (n 12 313) | dwa pierwsze: fragment; trzecie: otwarte; praktycy |
| **7.2 Powrót do luki w trendzie** | Silna świeca H1 zostawia FVG. Gram powrót do luki w stronę trendu H4 | [Forex Tester, 264 541 luk](https://forextester.com/blog/fair-value-gap-backtest/) (lat nie podano): na EURUSD H1 33,9% trafień przy TP 2R, a przypadek daje 33,3%. [28 par H1](https://www.mql5.com/en/blogs/post/783344): ok. −0,16R netto. macro-dashboard, 5 rynków, 2010–2019: brutto −0,021R (n 28 522), tyle co strefy losowe | dwa pierwsze: fragment; trzecie: otwarte; praktycy |
| **7.3 Wymiatanie, zmiana struktury i luka** | Model ICT 2022: wymiatanie poprzedniego dnia, MSS na M5, wejście w luce. Same okna Silver Bullet są wariantem | [EURUSD, rok, 125 transakcji](https://offbeatforex.com/is-ict-strategy-profitable/): 29,6% trafień, PF 0,81. [33 rynki, 644 transakcje](https://traderssecondbrain.com/strategies/smc-five-rules-killzones-asia-sweep): strata. [Statystyka godzin](https://www.tradingview.com/script/teL2dDvS-Silver-Bullet-GBB/): okna Silver Bullet niczym się nie wyróżniają. macro-dashboard, 5 rynków, 2010–2019: brutto +0,021R, netto −0,062R (n 3161) | trzy pierwsze: fragment; czwarte: otwarte; praktycy |
| **7.4 Blok zleceń** | Ostatnia przeciwna świeca przed przełamaniem struktury na H1. Gram powrót do niej w stronę trendu D | [28 par H1, 2016–2026](https://www.mql5.com/en/blogs/post/783344): żadna z 11 definicji nie wygrała z losowymi strefami. macro-dashboard, 5 rynków, 2010–2019: brutto +0,018R, netto −0,037R (n 7672), tyle co strefy losowe. Jedyny [dodatni przykład](https://dev.to/isabelle_dubuis_d858453d7/ict-order-block-fvg-strategy-in-pine-script-v5-backtest-results-full-code-l5c) (PF 1,18, n 184) nie ma okresu kontrolnego | macro-dashboard: otwarte; reszta: fragment; praktycy |
| **7.5 Turtle Soup** | Fałszywe wybicie z 20 dni, gdy dzienny trend jest słaby | [28 par D, 2016–2025](https://www.asiaforexmentor.com/turtle-soup-trading-tested/): z 10 000 USD zostało 1571 (n 2851). [ES, 16 lat](https://ripbacktest.com/): 0 z 4 wariantów. macro-dashboard, złoto D, 2017–2026: −0,181R netto (n 156) | dwa pierwsze: fragment; trzecie: otwarte; praktycy |

**Wybicia, dni nietypowe i powrót do średniej**

| Strategia | Pomysł | Co mówią źródła | Status |
|---|---|---|---|
| **7.6 Wybicie po ściśnięciu** | Po najwęższym dniu z siedmiu gram odejście od otwarcia doby o połowę wczorajszego zakresu (Crabel, Williams) | macro-dashboard: samo wybicie na 6 parach od 2016 r. brutto +0,012R, netto −0,022R (n 12 664). W latach 2005–2015 było lepiej: EURUSD +0,032R, USDCHF +0,051R, AUDUSD −0,005R netto. NR7 na 6 rynkach od 2016 r.: +0,013R netto, t 0,38 | otwarte, praktyk. Książki Crabela nie czytaliśmy |
| **7.7 Dzień nietypowy** | Cena odeszła od otwarcia doby znacznie dalej niż zwykle. Gram w tę samą stronę do końca dnia | [Caporale i Plastun 2021](https://bura.brunel.ac.uk/handle/2438/20567), EURUSD, AUDUSD i trzy inne pary, 2008–2018: w takim dniu ruch trwa, a następnego się cofa. Ok. 2% miesięcznie, ale nie wiemy, czy po kosztach | fragment |
| **7.8 Luka weekendowa** | Gram przeciw największym lukom po weekendzie, do piątku | [Dao i in. 2016](https://irep.ntu.ac.uk/id/eprint/35555/1/13113_Dao.pdf), 16 par, 2002–2014: do ponad 10% rocznie po kosztach. macro-dashboard, wejście zaraz po otwarciu, cel w cenie z piątku: 2010–2015 +0,003R, 2016–2019 +0,034R, od 2020 +0,194R, z czego dwie trzecie w samym 2026. Wejście godzinę później: −0,126R (n 1203) | praca: fragment; powtórka: otwarte, praktyk |
| **7.9 Bollinger w konsolidacji** | Gdy cena krąży w miejscu, gram powrót do środka wstęg na H4 | [Coakley i in.](https://repository.essex.ac.uk/16362/), 22 waluty D, 1996–2015: średnio 20,6% rocznie, ale kosztów i kierunku reguły nie potwierdziliśmy. Praktycy odwrotnie: [28 par D](https://www.asiaforexmentor.com/mean-reversion-strategy/) z 10 000 na 2643 USD (n 2205), [EURUSD H4](https://strat-forge.com/blog/bollinger-bands-backtest-results) 9 z 9 ustawień odpada | fragment |
| **7.10 Powrót po przesadzie** | Umiarkowany trend trwa, a zbyt gwałtowny się cofa. Gram cofnięcie dwudniowej przesady w stronę spokojnego trendu | [Schmidhuber 2021](https://arxiv.org/abs/2006.07847) i [2025](https://arxiv.org/abs/2501.16772), 24 kontrakty, w tym 6 walut, 1990–2019: efekt jest, wyniku strategii po kosztach nie podano. [Inna praca](https://arxiv.org/abs/2504.10914): dodanie powrotu nie poprawia istotnie Sharpe | fragment |
| **7.11 Okrągłe poziomy** | Tuż za poziomem 00 leżą SL. Po przebiciu gram dalej w stronę trendu H4 | Osler [2003](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr125.pdf) i [2005](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf), zlecenia jednego banku 1999–2000 i kursy 1996–1998: SL skupiają się za okrągłymi cenami, a ruch po ich przebiciu przyspiesza. Zysku po kosztach nie liczono. macro-dashboard, 4 pary, od 2016: −0,112R netto, a przebicia poziomów przesuniętych o losową liczbę pipsów wypadły lepiej | prace: fragment; powtórka: otwarte, praktyk |
| **7.12 Pierwsze cofnięcie** | Holy Grail (Raschke i Connors): w silnym trendzie pierwszy powrót do EMA 20 na H1 | [Opis zasad](https://www.mql5.com/en/articles/24280). Wiarygodnego wyniku nie znaleźliśmy | fragment, praktyk |

**Godziny, fixingi, banki centralne i momentum**

Fixing to kurs, po którym banki rozliczają zlecenia klientów z danej godziny. Te efekty mają najlepsze prace i najmniejszy zapas nad kosztem.

| Strategia | Pomysł | Co mówią źródła | Status |
|---|---|---|---|
| **7.13 Euro przed fixingiem EBC** | Short EURUSD od 8:00 do 14:10 we Frankfurcie. Jeden z wariantów gra drugą część tego wzorca: long po fixingu w Londynie | [Krohn i in. 2024](https://wrap.warwick.ac.uk/id/eprint/177333/), 9 walut, 1999–2019: euro traci ok. 3,4 pb dziennie. Przy połowie zwykłego spreadu to zarabia, przy pełnym nie. [marketwatch-ai](https://github.com/invest-ai-info/marketwatch-ai), krótsze okno: +1,69 pb brutto w 2012–2026. [fx-bizday](https://github.com/quantrocket-codeload/fx-bizday), 2005–2024: +5,1% rocznie przy koszcie 0,3 pb na stronę, −4,3% przy 1 pb | praca: fragment; powtórki: otwarte, praktycy |
| **7.14 Koniec miesiąca po fixingu** | W ostatni dzień miesiąca gram przeciw ruchowi sprzed 16:00 w Londynie, przez 12 minut | [Evans 2018](https://mpra.ub.uni-muenchen.de/81583/1/MPRA_paper_81583.pdf), 21 par, 2004–2013: ruch ok. 15 pb, zwrot ok. 5 pb do 16:15. [Ito i Yamada](https://www.nber.org/system/files/working_papers/w23327/w23327.pdf): po reformie z 2015 r. słabiej. [open-familyoffice](https://github.com/8W9aG/open-familyoffice/pull/3908), inna wersja, 283 miesiące: +1,1 pb netto, t 0,5 | prace: fragment; powtórka: otwarte, praktyk |
| **7.15 Przed decyzją Fed** | W dzień decyzji gram dolara w dół od 8:00 w Londynie do 5 minut przed ogłoszeniem | [Mueller i in. 2017](https://eprints.lse.ac.uk/118998/1/dp_54.pdf): koszyk walut zyskuje do dolara 10,8 pb, t 2,27, większość przed ogłoszeniem (lat nie znamy). marketwatch-ai, wyjście o 16:00 NY: +5,6 pb brutto w 2012–2026 (n 117) i +19,4 pb w 2004–2011 (n 64). Oba przedziały obejmują zero | praca: fragment; powtórka: otwarte, praktyk |
| **7.16 Po decyzji EBC** | Gram za ruchem pierwszej godziny po decyzji, do 16:00 NY | Pracy o walutach nie ma. macro-dashboard, sam EURUSD: +0,471R netto w 2010–2017 (n 84, t 1,41) i +0,631R w 2018–2026 (n 71, t 1,51). **Autor uznał test za niezdany**, bo t jest za małe | otwarte, praktyk |
| **7.17 Momentum tygodniowe** | Kierunek z 1, 3 i 12 miesięcy, od poniedziałku do piątku. To wzorzec dla innych strategii trendowych | [Moskowitz i in. 2012](https://papers.ssrn.com/abstract=2089463), 58 kontraktów, 1985–2009: ruch trwa od 1 do 12 miesięcy. [Hurst i in. 2017](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing), 67 rynków od 1880 r.: podobnie. [Huang i in. 2020](https://ink.library.smu.edu.sg/lkcsb_research/6550): na pojedynczych rynkach efektu prawie nie widać. Liczb dla samych walut nie znaleźliśmy | fragment |

Największy ruch w stosunku do kosztu mają zdarzenia rzadkie: 7.14, 7.15 i 7.16. Dają jednak mało transakcji, więc przy nich najłatwiej o werdykt „Brak przewagi” albo „Za mało danych”, nawet gdy coś w nich jest.

### 3.2 Tylko w programie: 8.1–8.8

To znane strategie, których możesz użyć sam. Nie ma ich w badaniu, bo ich zasady są bliskie temu, co już się bada, a każda dodatkowa strategia podnosi próg dla wszystkich (T44).

| Strategia | Pomysł | Co mówią źródła | Status |
|---|---|---|---|
| **8.1 MACD w trendzie** | Przecięcie MACD w stronę trendu D | [Uniwersytet w Porto](https://repositorio-aberto.up.pt/bitstream/10216/141147/2/230666.pdf), H1, 2001–2010: EURUSD +182 pipsy przez 10 lat, trzy inne pary na minusie. Jedna strona podaje w dwóch testach [59 z 76](https://traderssecondbrain.com/strategies/macd-200-ema-eurusd-1-hour-1-to-5) i [2 z 75](https://traderssecondbrain.com/strategies/macd-200-ema-tested-100-times) wersji na plusie | fragment |
| **8.2 Supertrend** | Zmiana Supertrendu H1 zgodna z dziennym | [Złoto](https://hackernoon.com/the-truth-about-tradingviews-supertrend-strategy-after-67-years-of-backtesting): prawie cały zysk z hossy 2024–2026, wcześniej PF ok. 1,05. Pracy o walutach nie ma | fragment, praktyk |
| **8.3 Ichimoku** | Tenkan i Kijun na H4 po właściwej stronie chmury | [Deng i in. 2021](https://ideas.repec.org/a/wly/ijfiec/v26y2021i4p5321-5336.html), 4 pary, 2003–2018: żadne ustawienie nie zarabia na walutach | streszczenie |
| **8.4 Kanał Keltnera** | Wybicie z kanału w stronę trendu D | [Złoto H1, 1525 sygnałów](https://www.mql5.com/en/blogs/post/785861): każda wersja mieści się w wynikach losowych | fragment, praktyk |
| **8.5 Stochastic w trendzie** | Koniec cofnięcia w trendzie D | Rzetelnego testu na walutach nie znaleźliśmy, jest tylko [kod](https://github.com/EA31337/EA31337-strategies) | otwarte (sam kod), praktyk |
| **8.6 Parabolic SAR** | Odwrócenie SAR w stronę średniej Kaufmana D | [4 pary, 2001–2010](https://c.mql5.com/forextsd/forum/221/Technical%20analysis%20of%20Forex%20by%20Parabolic%20SAR%20Indicator.pdf): na dłuższą metę strata | fragment, praktyk |
| **8.7 RSI(2) w trendzie** | Kupno krótkiego, gwałtownego cofnięcia (Connors) | [EURUSD D, 2016–2026](https://backtrex.com/en/backtests/connors-rsi-2-eur-usd): PF 0,78, n 75. Na akcjach zarabiało, z czasem słabiej | fragment, praktyk |
| **8.8 Seria spadków** | Kupno po kilku spadkach w trendzie wzrostowym | Dowody dotyczą [akcji i surowców](https://quantpedia.com/testing-an-ai-assisted-research-workflow-for-multi-asset-pullback-strategy-discovery/). Na EURUSD praktycy podają sprzeczne 43%, 59% i 85% trafień | fragment, praktyk |

Do składania własnych strategii doszły też klocki bez gotowego przykładu: CCI, Heikin-Ashi, średnia Kaufmana (KAMA), położenie zamknięcia w zakresie dnia (IBS), siła trendu, stan zmienności i konsolidacja. Ich obecność nie oznacza, że działają.

### 3.3 Co źródła mówią o dziesięciu strategiach ze zlecenia

| Strategia | Co mówią źródła | Status |
|---|---|---|
| **5.1 Harmoniczna, 5.2 Fibo** | Nie znaleźliśmy badania, które pokazuje zysk. Poziomy Fibo zatrzymują cenę tak samo jak inne strefy tej samej szerokości ([Batchelor i Ramyar](https://openaccess.city.ac.uk/id/eprint/16276/1/magic%20numbers%20in%20the%20dow.pdf), [Tsinaslanidis i in.](https://www.researchgate.net/publication/354702159_Automatic_identification_and_evaluation_of_Fibonacci_retracements_Empirical_evidence_from_three_equity_markets)). Z formacji harmonicznych tylko [jedna](https://ojs.latinamericanpublicacoes.com.br/ojs/index.php/jdev/article/view/409) pojawia się na walutach częściej, niż wynika z przypadku | fragment, streszczenie |
| **5.3 RSI na wsparciu, 6.3 RSI w trendzie** | [Coakley i in.](https://repository.essex.ac.uk/16362/) piszą o trwałym zysku reguł RSI w 2006–2015, kosztów nie potwierdziliśmy | fragment |
| **5.4 Przecięcie średnich** | Portfel 18 walut zarabiał ponad 3% rocznie, a w latach 90. ok. zera ([Park i Irwin](https://ageconsearch.umn.edu/record/37487/files/AgMAS04_04.pdf)) | fragment |
| **6.1 Donchian w trendzie** | Łatwe zyski z trendu na głównych walutach skończyły się przed 2007 r. ([Pukthuanthong-Le i in.](https://archive.nyu.edu/handle/2451/26386)). [Żółwie na EURUSD](https://backtrex.com/en/backtests/turtle-trading-eur-usd), 2016–2026: −2,7% | fragment |
| **6.2 Wybicie zakresu Azji** | macro-dashboard, 10 rynków, 2005–2026: 0 z 44 wersji. [EURUSD, 10 lat](https://backtrex.com/en/backtests/london-breakout-eur-usd): PF 0,87 | otwarte, fragment |
| **6.4 Pin bar, 6.5 Objęcie** | [Praca z 2020 r.](https://www.mdpi.com/2227-7390/8/5/802): na EURUSD po kosztach żadna formacja świec nie daje dodatniej średniej. macro-dashboard, 28 rynków D: −0,048R (n 3231) | fragment, otwarte |
| **6.6 Dywergencja na poziomie** | Testu dywergencji nie mamy. Wsparcia i opory działają słabo: cena odbija się od nich w 60,8% przypadków, a od poziomów losowych w 56,2% ([Osler 2000](https://www.newyorkfed.org/medialibrary/media/research/epr/00v06n2/0007osle.pdf)) | fragment |

### 3.4 Gdzie odeszliśmy od źródeł

- **SL jest nasz.** Wiele prac trzyma pozycję bez SL. Program go wymaga, a to zmienia wynik. Przy powrocie do średniej SL zwykle szkodzi, pomaga dopiero w trendzie ([Kaminski i Lo](https://dspace.mit.edu/handle/1721.1/114876), fragment).
- **Liczby w regułach ICT są nasze.** ICT mówi o „silnym ruchu” bez progu. Przyjęliśmy korpus świecy co najmniej 1 × ATR(14).
- **7.3 gra od 02:00 do 16:00 NY.** W samych oknach Silver Bullet układ zdarza się zbyt rzadko, więc okna są wariantem (T48).
- **7.8 gra 10% największych luk w każdą stronę, a nie 5% jak praca.** Przy 5% byłoby za mało transakcji (T43).
- **7.8 wchodzi dopiero po 18:15 NY w niedzielę.** Program nie otwiera pozycji zaraz po starcie tygodnia, bo spread jest wtedy bardzo szeroki. Według powtórki ruch powrotny dzieje się głównie w pierwszej godzinie, więc ta różnica działa przeciw strategii.
- **7.16 gra trzy pary z euro.** Źródło sprawdzało tylko EURUSD, a dla jednej pary brakłoby transakcji (T40).
- **Wejście jest najwcześniej w następnej minucie po sygnale.** Część powtórek wchodzi szybciej.

O każdej z tych zmian decydowała liczba zleceń albo zasada programu. Zysku na prawdziwych cenach nikt przy tym nie liczył.

### 3.5 Gdzie źródła sobie przeczą

- **Dzień nietypowy (7.7).** Praca z 2021 r. widzi odwrócenie następnego dnia. [Wcześniejsza praca](https://www.ifo.de/DocDL/cesifo1_wp5066.pdf) tych samych autorów pisze, że gra przeciw na walutach nie zarabia. Dlatego domyślnie gramy z ruchem, a oba kierunki dzień później są wariantami.
- **Bollinger (7.9).** Tę samą pracę z 20,6% rocznie [późniejsza praca jednego z autorów](https://repository.essex.ac.uk/18805/) streszcza jako „mało lub brak zysku po kosztach”.
- **Luka FVG (7.2).** W jednym teście macro-dashboard luka nic nie daje. W drugim (10 rynków, 2015–2026) duże luki H1 dają +0,035R brutto, a losowe strefy +0,004R. Po kosztach zostaje jednak −0,113R.
- **Euro przed fixingiem (7.13).** Powtórki potwierdzają kierunek do 2026 r., ale [jedna](https://github.com/talalmalikllc-debug/market-anomaly-replications) dla lat 2021–2026 pokazuje −0,43 pipsa brutto.
- **Do kiedy działały reguły techniczne.** [Hsu, Taylor i Wang](https://hub.hku.hk/bitstream/10722/229640/1/Content.pdf?accept=1) piszą o zysku także na walutach krajów rozwiniętych, a [omówienie tej samej pracy](https://www.cxoadvisory.com/technical-trading/updated-comprehensive-long-term-test-of-technical-currency-trading/) o jego końcu ok. 1996 r.

## 4. Czego nie dodaliśmy i dlaczego

Status każdego źródła jest w punkcie 6. Liczby z macro-dashboard sprawdziliśmy u źródła, większość pozostałych znamy z urywków albo streszczeń.

### 4.1 Brakuje danych

Program ma świece M1 pięciu par, a od rundy 3 także dwuletnie stopy procentowe i raporty COT. Nie ma wolumenu ani kalendarza danych makro.

| Pomysł | Dlaczego nie |
|---|---|
| **[Carry](https://quantpedia.com/strategies/fx-carry-trade)**: kupno walut o wysokiej stopie | Prawdziwe carry wymaga koszyka wielu walut. Prostszą wersję, wyższą stopę zgodną z trendem, bada 11.3. |
| **[Dollar carry](https://www.nber.org/system/files/working_papers/w16427/revisions/w16427.rev2.pdf)**: dolar według różnicy stóp USA i świata | Potrzebne są stopy procentowe wielu krajów. |
| **[Value i PPP](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2282480)**: kupno walut tanich wobec cen w ich krajach | Potrzebne są wskaźniki cen, a powrót do „uczciwego” kursu trwa lata. |
| **[Portfel carry, momentum i value](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2041460)** | Brakuje stóp i cen, a późniejsza praca podaje dla tej trójki Sharpe −0,32. |
| **COT**: pozycje dużych graczy z raportu CFTC | Bada to 11.4. W teście macro-dashboard na wszystkich rynkach razem nie przewidywały ruchu, a z pojedynczych przeszły tylko AUDUSD i GBPUSD. |
| **Wolumen, OBV, MFI, profil rynku** | Na forexie nie ma jednego wolumenu, a zlecenie zabrania go używać. |
| **[VWAP](https://github.com/The-Pranay-Pandey/vwap-mean-reversion)** | Wymaga wolumenu, a jeden test powrotu do VWAP na EURUSD M5 dał −0,33R netto. |
| **Order flow, footprint, głębokość rynku** | Nie mamy arkusza zleceń. |
| **Handel na danych makro**, np. zlecenia po obu stronach ceny | Nie mamy kalendarza ani ticków, a [spread rośnie](https://www.fca.org.uk/publication/occasional-papers/op63.pdf) właśnie w minucie ogłoszenia, więc test byłby zmyślony. |
| **Dolar na dwa dni przed zmianą stóp Fed** | Potrzebne są kontrakty na stopy, a w [powtórce](https://github.com/8W9aG/open-familyoffice/pull/3908) było tylko 14 transakcji. |
| **[Zabezpieczenia funduszy](https://ideas.repec.org/a/eee/finmar/v22y2015icp50-72.html)** na koniec miesiąca według giełd | Potrzebne są indeksy giełdowe, a w dwóch powtórkach efekt był bliski zera. Prostszą wersję bada 7.14. |
| **Opcje i godzina 10:00 NY** | Nie mamy danych o opcjach, a zastępczy test macro-dashboard na 7 parach dał −0,054R netto. |
| **Gotobi**: powrót jena po fixingu w Tokio w dni rozliczeń (5., 10., 15. dzień miesiąca itd.) | Nie mamy pary z jenem. Autor macro-dashboard powtórzył ten efekt na czterech innych parach z jenem (2010–2026, +0,099R netto, n 4784), więc to pierwszy kandydat, gdyby jen doszedł do programu. |

### 4.2 Potrzeba wielu par albo kilku pozycji naraz

Program prowadzi jedną pozycję na parę, a każda para liczy się osobno.

| Pomysł | Dlaczego nie |
|---|---|
| **[Momentum przekrojowe](https://www.bis.org/publ/work366.pdf)**: kupno najsilniejszych walut, sprzedaż najsłabszych | Pięć par to za mało, żeby układać ranking, a w macro-dashboard na 7 walutach w latach 2016–2026 traciło. |
| **[Momentum tygodniowe na 63 walutach](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2258253)** i **[ranking średnimi](https://econpapers.repec.org/article/cupjfinqa/v_3a38_3ay_3a2003_3ai_3a02_3ap_3a425-447_5f00.htm)** | Ten sam powód. Wersję dla pojedynczej pary bada 7.17. |
| **[Momentum czynnika dolara](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3759017)** | Czynnik liczy się z szerokiego koszyka, a z naszych par wyszłyby głównie trzy pary z dolarem. Zmienione 28.12.2026: siła obu walut pary jest w rundzie 2, powód w `docs/runda-2.md`. |
| **[Momentum z powrotem do średniej](https://ideas.repec.org/a/eee/jbfina/v34y2010i11p2720-2727.html)** (Serban) | Wymaga koszyka i stóp, a powtórka na walutach była na minusie. |
| **[Skośność](https://qoppac.blogspot.com/2020/01/skew-and-kurtosis-as-trading-rules.html)** i względna siła Carvera | To powolne rankingi wielu rynków. |
| **[Handel parami i kointegracja](http://arno.uvt.nl/show.cgi?fid=158611)** | Wymaga dwóch pozycji naraz, a w tej samej pracy jedna wersja zarabia dużo, a druga traci więcej niż kapitał. |
| **[EURUSD wobec USDCHF](https://mechanicalforex.com/2014/11/cointegration-in-the-forex-market.html)** | Związek wynikał głównie z podłogi 1,20 banku Szwajcarii i skończył się 15.01.2015. |
| **[Wyprzedzanie między parami](https://arxiv.org/abs/1906.10388)** | Na danych minutowych większość par rusza się bez opóźnienia. |
| **[SMT](https://www.tradingview.com/script/Rsj5z8b1/)**: jedna para robi nowy szczyt, druga nie | Klocek musiałby czytać drugą parę, a testy praktyków pokazują różnicę bliską przypadku (57% wobec 53%). Zmienione 28.12.2026: SMT jest w rundzie 2, powód w `docs/runda-2.md`. |

### 4.3 Brak SL albo zarządzanie pozycją udające strategię

| Pomysł | Dlaczego nie |
|---|---|
| **[Siatka](https://mdpi-res.com/d_attachment/algorithms/algorithms-19-00442/article_deploy/algorithms-19-00442.pdf)** | Nie ma SL, więc nie ma R. W tej pracy spadek salda na EURUSD wyniósł 13,98%, a z otwartymi stratami 65,77%. |
| **[Martyngał](https://research.usq.edu.au/item/q5x02/gambler-s-ruin-problem-and-bi-directional-grid-constrained-trading-and-investment-strategies)** i uśrednianie strat | Przy długim graniu prawie zawsze kończy się utratą konta. |
| **„Wyjście na pierwszym zysku”** | Daje 100% trafień i ukrywa straty. W otwartym [kodzie](https://github.com/zeta-zetra/docs-forex-strategies-python) ta sama tabela pokazuje obsunięcia ponad 70%. |
| **Dokładanie do zysków** | Zmienia znaczenie 1R, a dowodów dla walut nie znaleźliśmy. |

### 4.4 Za szybkie albo za drogie

| Pomysł | Dlaczego nie |
|---|---|
| **Scalping na M1** | Przy SL 5 pipsów spread i poślizg to ok. 0,4R na transakcję, a [Neely i Weller](https://fraser.stlouisfed.org/files/docs/publications/frbsl_wp/1999-016.pdf) nie znaleźli zysku śróddziennego po kosztach. |
| **[Arbitraż opóźnień](https://www.bis.org/publ/work955.pdf)** | Wyścig trwa 5–10 milionowych części sekundy i wygrywa go kilka firm. |
| **[Arbitraż trójkątny](https://arxiv.org/pdf/0812.0913)** | Okazje znikają w ułamku sekundy, a do gry potrzeba trzech pozycji naraz. |
| **[Market making](https://arxiv.org/pdf/2407.16527)**: zarabianie na spreadzie | Wynik zależy od miejsca w kolejce zleceń, którego na świecach nie widać. |
| **[Odwrócenie na M15](https://arxiv.org/abs/2608.21888) i krócej** | Ruch istnieje, ale jest mniejszy od kosztu. |
| **Gra przeciw dużej świecy M15** | macro-dashboard, 2015–2026: brutto +0,193R, netto −0,246R. |
| **[Momentum ostatniej półgodziny](https://academicweb.nd.edu/~zda/intramom.pdf)** | Na głównych walutach prawie go nie widać, a wypada tuż przed najszerszym spreadem dnia. |
| **[Gra przeciw ruchowi o 17:00 NY](https://github.com/jatinpruthvi/forex/pull/14)** | Na świecach +1,0R, na prawdziwych kwotowaniach −1,5R. To złudzenie z szerokiego spreadu. |

### 4.5 Godziny i dni bez wystarczających dowodów

| Pomysł | Dlaczego nie |
|---|---|
| **Fixing w Tokio** | Ruch jest mniejszy od kosztu: marketwatch-ai, 2012–2026, EURUSD −1,19 pb i AUDUSD −2,07 pb netto. |
| **Codzienny zwrot po fixingu w Londynie** | macro-dashboard, od 2016: brutto +0,041R, netto −0,083R. Zostawiliśmy tylko koniec miesiąca (7.14). |
| **Jazda z ruchem do fixingu** | macro-dashboard, 6 par, 2016–2026: brutto ok. zera, netto ok. −0,16R. |
| **[Dolar po decyzji Fed](https://www.researchgate.net/publication/392575747_Jumps_and_Post-FOMC_Announcement_Returns_in_Currency_Markets)** | Znamy tylko streszczenia dwóch prac i żadnej powtórki. |
| **Decyzje innych banków centralnych** | W macro-dashboard pięć banków razem nie przeszło testu, a na bank wypada kilka zdarzeń w roku. |
| **Dzień tygodnia, miesiąc roku, święta** | W powtórkach macro-dashboard różnice nie wychodzą poza przypadek. |
| **Pierwsza godzina Londynu lub Tokio** | macro-dashboard: wybicia po kosztach na minusie, Londyn od 2020 r. −0,050R (n 9875), Tokio od −0,05R do −0,09R. |
| **Wybicie otwarcia giełdy (ORB) i „strefa szumu”** | Forex nie ma otwarcia giełdy, a na [pięciu indeksach](https://www.mql5.com/en/blogs/post/776235) wynik po kosztach jest bliski zera. |
| **Odwrócenie ruchu z Azji o otwarciu Londynu** | macro-dashboard, 7 par: od −0,031R do −0,048R netto. |

### 4.6 To samo, co już jest

Trend mierzony innym wskaźnikiem to nadal ten sam zakład. Podobny pomysł nic nie sprawdza, a podnosi próg wszystkim.

| Pomysł | Do czego jest podobny |
|---|---|
| **EWMAC, znormalizowany MACD, trzy średnie, 3 Ducks, Vegas Tunnel, Cowabunga, HLHB** | Przecięcie średnich i filtr trendu (5.4). Babypips sam podaje dla HLHB 3.0 wynik −3,86%. |
| **Reguły filtrów**: kupno po wzroście o x% od dołka | Donchian (6.1). Na walutach zarabiały w latach 70. i 80., a w latach 90. [zysk zniknął](https://files.stlouisfed.org/files/htdocs/wp/2006/2006-046.pdf). |
| **UT Bot, HalfTrend, Chandelier** | Supertrend (8.2). |
| **Potrójny ekran Eldera** | RSI w trendzie (6.3). |
| **Williams %R, DeMarker, WaveTrend** | RSI i Stochastic: mierzą prawie to samo. |
| **TTM Squeeze, Dual Thrust, „stretch” Crabela** | Wybicie po ściśnięciu (7.6). |
| **80-20, Judas swing, Power of Three, CRT, breaker, odwrócona luka** | Wymiatanie, luka i blok (7.1–7.4). Część jest tam wariantem. Od 1.3.0 są też osobno (4.9). |
| **OTE** | Fibo (5.2). Od 1.3.0 jest też osobno (4.9). |
| **Luka otwarcia tygodnia (NWOG)** | Luka weekendowa (7.8). |
| **Odchylenie w jednostkach zmienności (z-score), wyczerpany zakres dnia (ADR)** | Bollinger i dzień nietypowy (7.9, 7.7). |
| **Pivoty** | Poziomy dnia. macro-dashboard, 10 rynków: gra na odbicie −0,144R netto (n 11 294). |
| **[Głowa z ramionami](https://www.newyorkfed.org/research/staff_reports/sr4.html), podwójny szczyt** | Swingi i poziomy z odbić. Na walutach głowa z ramionami przegrywała z prostymi średnimi. |

### 4.7 Nie da się zapisać jako reguły

| Pomysł | Dlaczego nie |
|---|---|
| **Daily bias, narracja tygodnia, „smart money chce…”** | Dwie osoby z tego samego wykresu wyczytają dwa kierunki. |
| **Fale Elliotta** | Naraz pasuje kilka oznaczeń fal i zmieniają się one wstecz, a same proporcje fal w teście macro-dashboard na złocie działały jak przypadek. |
| **Wyckoff, Market Maker Model, Quarterly Theory** | Fazę widać dopiero po jej zakończeniu. |
| **Ręczne linie trendu, trójkąty, flagi, kliny** | Kształt zależy od tego, które punkty połączysz. |
| **ZigZag, Nadaraya-Watson, [filtr HP](https://ore.exeter.ac.uk/repository/handle/10036/3463)** | Przerysowują się, czyli korzystają z przyszłych świec. |
| **Oops! i smash day Williamsa** | Oops! wymaga luki między dniami, a na forexie prawie jej nie ma. Smash day da się zapisać, ale dowodów nie ma żadnych. |
| **Momentum Pinball i Anti (Raschke)** | Opis Pinball nie mówi jasno, kiedy wyjść, a obu nikt rzetelnie nie sprawdził. |
| **[DeMark](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2696155)** | Badano go na towarach, na walutach nie. |
| **Euro Day i Euro Night Daveya** | Pełne zasady są tylko w książce. |

### 4.8 Filtry stanu rynku, uczenie maszynowe i zmienianie strategii w locie

| Pomysł | Dlaczego nie |
|---|---|
| **[Wykładnik Hursta](https://arxiv.org/pdf/1906.07834)** i podobne testy „trend czy powrót” | Dla EURUSD wychodzi prawie 0,5, czyli przypadek, a w krótkim oknie [wynik jest zawyżony](https://library.utia.cas.cz/separaty/2010/E/kristoufek-rescaled%20range%20analysis%20and%20detrended%20fluctuation%20analysis%20finite%20sample%20properties%20and%20confidence%20intervals.pdf). |
| **[Czas powrotu do średniej](https://www.imf.org/external/pubs/ft/wp/2004/wp04128.pdf) jako filtr** | Z krótkiej historii wychodzi za krótki, więc filtr mierzyłby szum. |
| **[Przełączanie stanów rynku](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=648227) (model Markowa)** | Model trzeba uczyć na danych, a zysk z pracy i tak później osłabł. |
| **Uczenie maszynowe** | Zabrania go zlecenie. Przy kilku tysiącach transakcji łatwo też dopasowuje się do przypadku. |
| **[Przełączanie na ostatnio najlepszą strategię](https://link.springer.com/content/pdf/10.1007/s11408-023-00433-2.pdf)** | Na 41 rynkach reguły najlepsze ostatnio były potem gorsze niż zwykłe trzymanie rynku. |
| **[Wielkość pozycji zależna od zmienności](https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf)** | Na walutach prawie nic nie zmienia, a SL w ATR i wynik w R już to robią. |
| **Portfel kilku strategii** | Do rozważenia później. Wybór zestawu po wynikach byłby kolejną, bardzo dużą próbą. |

### 4.9 Modele ICT dodane na prośbę właściciela (D24, wersja 1.3.0)

Do badania te modele były za podobne do 7.1–7.4 i 5.2 (4.6). Do własnych testów brakowało im jednak konkretnych elementów: celu po drugiej stronie wymiecionego zakresu, otwarcia o północy, breakera po wymieceniu, CISD i zlecenia w głębokim cofnięciu zaraz po zmianie struktury. Reguły są w `docs/moduly/ict.md`. To szablony do sprawdzenia, a nie nowa runda badania (T56).

**Skąd wybór.** Rzetelnego rankingu nie ma, więc 28.12.2026 zmierzyliśmy dwa zastępcze wskaźniki: polubienia skryptów TradingView z modelem w nazwie i wyświetlenia pięciu najchętniej oglądanych filmów na YouTube. Mierzą zainteresowanie, a nie skuteczność.

| Model | Polubienia (skrypty) | Wyświetlenia | Gdzie w programie |
|---|---|---|---|
| Killzones | 171 036 (74) | 3,8 mln | godziny wejścia w każdej strategii |
| Power of 3 (AMD) | 124 051 (73) | 1,9 mln | 12.3, wariant z zakresem Asia |
| CRT | 112 500 (69) | 3,7 mln | 12.3 |
| Inversion FVG | 79 316 (61) | 1,96 mln | 12.6 |
| CISD | 77 571 (49) | 1,6 mln | 12.7 |
| Breaker | 70 571 (67) | 2,3 mln | 12.5, wariant bez luki |
| SMT | 59 480 (62) | 1,8 mln | 10.3, 10.4 |
| OTE | 55 003 (53) | 2,0 mln | 12.4 |
| Turtle Soup | 41 774 (32) | 0,7 mln | 7.5; wersja ICT: 12.9 |
| Silver Bullet | 22 809 (51) | 3,8 mln | 12.1 |
| Judas swing | 15 372 (14) | 1,4 mln | 12.2 |
| Model 2022 | 14 021 (10) | 16,6 mln | 7.3, 9.4 |
| Unicorn | 11 514 (18) | brak pomiaru | 12.5 |
| One Shot One Kill | 7 226 (1) | 0,9 mln | 12.8 |

**Czego nie dodaliśmy.** Market Maker Model: fazę cyklu widać dopiero po jej zakończeniu. NDOG: na kasowym forexie luka 17:00–18:00 to głównie szeroki spread. NWOG: najbliżej jest 7.8. Okna po 20 minut (Macros): za mało zleceń, a da się je ustawić w godzinach.

**Co mówią cudze testy.** Przeważnie strata albo wynik bliski zera, prawie zawsze na innych rynkach niż forex. [Silver Bullet na czterech kontraktach, 2011–2026](https://www.tradingview.com/script/teL2dDvS-Silver-Bullet-GBB/): strata po kosztach w 92 z 92 kombinacji. [Pierwsza luka po 10:00, 34 rynki](https://traderssecondbrain.com/strategies/ict-silver-bullet-first-fvg-after-10am): na plusie dwa. [Judas i PO3 na złocie](https://www.mql5.com/en/blogs/post/778873): trafność 48,9–50,0%, bez podanego średniego wyniku w R.

**Progi są nasze.** Źródła mówią „silny ruch” bez liczby. 1 × ATR, 0,15 × ATR i 24 świece wybraliśmy przed jakimkolwiek wynikiem, a sporne miejsca są wariantami.

## 5. Wnioski o testowaniu

### 5.1 Co przegląd potwierdził

Główna droga od testu do werdyktu zgadza się z literaturą, więc została bez zmian:

- **Test kroczący:** ustawienia wybiera się tylko na wcześniejszych latach, a wynik liczy na następnych.
- **Losowanie całych tygodni** (bootstrap): z tygodni testu losuje się wiele nowych okresów i sprawdza, jak bardzo zmienia się średnia. Stąd bierze się przedział i wartość p, czyli to, jak często taki wynik dałby sam przypadek, gdyby przewagi nie było. Pary, które ruszają się razem, zostają razem.
- **Poprawka Holma:** im więcej strategii w badaniu, tym ostrzejszy próg. Pilnuje, żeby szansa choć jednej fałszywej „Obiecującej” nie przekraczała 5%.
- **1000 losowych strategii** o tych samych parach, kierunkach, godzinach, SL i TP.
- **Licznik prób i sejf** z latami, których nikt nie ogląda przed końcem badania.

### 5.2 Co dodaliśmy

Żadna z tych liczb nie zmienia warunków werdyktu. Mówią, ile werdykt jest wart.

| Co | Na jakie pytanie odpowiada | Skąd |
|---|---|---|
| **100 000 losowań zamiast 10 000** | Czy werdykt nie zależy od przypadku w samym liczeniu? Przy 27 strategiach ten sam wynik dawał p od 0,005 do 0,054. Wynik blisko progu raport oznacza jako „na granicy” | T45, własna symulacja |
| **Serie tygodni** | Czy dobre i złe tygodnie chodzą seriami? Wtedy zwykły przedział jest za wąski, a raport podaje szerszy | T46, [Patton i in.](https://public.econ.duke.edu/~ap172/Patton_Politis_White_2009.pdf) |
| **Wynik na tle pozostałych** | Ile zostanie z najlepszego wyniku? Najlepszy z wielu jest prawie zawsze przeceniony, więc program przysuwa go do średniej wszystkich. Działa od pięciu strategii po co najmniej 100 transakcji | T46, [Efron i Morris](https://www.gwern.net/doc/statistics/bayes/1977-efron.pdf) |
| **„Kiedy przestać”** | Jaki spadek to już nie zwykła zła passa? Większy zdarza się w ciągu roku raz na 20 lat. Próg jest raczej za ciasny, bo zakłada wynik z testu, a na żywo bywa gorzej | T46, [porównanie z CUSUM](https://arxiv.org/pdf/2611.27988) |
| **Obsunięcie przy innej kolejności tygodni** | Na jaki spadek być gotowym? Historia pokazuje jedną kolejność z wielu | T36, [Magdon-Ismail i Atiya](https://papers.ssrn.com/abstract=874069) |
| **Wejście 1, 5, 15 i 60 minut później** | Czy zdążysz wejść ręcznie? | T36, T98 |
| **Spokojne, zwykłe i nerwowe dni** | Czy wynik pochodzi tylko z jednego stanu rynku? O grupie decyduje zmienność znana przy wejściu na tle poprzednich 250 dni tej pary | T98 |
| **SL po najgorszej cenie minuty** | Ile kosztowałby najgorszy możliwy poślizg na SL? To górna granica kosztu, nie prognoza | T36, pomysł z LEAN i Zipline |
| **Mediana wariantów** oraz wynik w nauce i w teście | Czy zysk wisi na jednym szczęśliwym ustawieniu? | T36, [Walton](https://www.naaim.org/wp-content/uploads/2014/04/00A_Dave_walton_Know_your_system_topost.pdf) |
| **Porównanie z innymi godzinami** | Czy w strategii godzinowej liczy się akurat ta godzina? Zwykłe losowe strategie miałyby tę samą godzinę, więc niczego by nie wykryły | T37 |
| **Najmniejsza wykrywalna przewaga** | Jaką przewagę ten test w ogóle mógł zauważyć? | T39 |
| **Szansa potwierdzenia w sejfie** | Ile warta będzie odpowiedź sejfu? Podajemy ją przed jego otwarciem | T46, [Cumming i Maillardet](https://www.scilit.net/publications/f5c9061e3853c09adae90f24599cf0aa) |
| **Przy jakim spreadzie przestaje zarabiać** | Ile zapasu nad kosztem ma strategia u Twojego brokera? | Neely i Weller, StrategyQuant |

Z algo tradingu weszły jeszcze trzy rzeczy:

- **Odwrócenie pozycji działa w tej samej minucie.** Wcześniej strategie, które z longa przechodzą od razu w shorta, traciły do 20% zleceń (T35). Ten sam błąd zgłaszano w popularnym programie [freqtrade](https://github.com/freqtrade/freqtrade/issues/9183).
- **Prowizję brokera trzeba doliczyć do spreadu.** Program przypomina o tym przy kosztach.
- **Raport podaje, ile pozycji bywa otwartych naraz.** Przy pięciu parach to mówi więcej o ryzyku niż sam SL.

### 5.3 Ile transakcji trzeba

To własny rachunek: 80% szans na wykrycie przewagi, transakcje niezależne od siebie. Gdy pary ruszają się razem, trzeba więcej.

| Prawdziwa przewaga na transakcję | TP | Jedna strategia | 10 strategii | 27 strategii |
|---|---|---|---|---|
| 0,05R | 2R | 6279 | 10 650 | 12 511 |
| 0,1R | 2R | 1570 | 2663 | 3128 |
| 0,2R | 2R | 392 | 666 | 782 |
| 0,1R | 1R | 785 | 1331 | 1564 |

| Transakcji w teście (TP 2R) | Najmniejsza wykrywalna: jedna strategia | 10 strategii | 27 strategii |
|---|---|---|---|
| 100 | 0,40R | 0,52R | 0,56R |
| 300 | 0,23R | 0,30R | 0,32R |
| 1000 | 0,13R | 0,16R | 0,18R |
| 5000 | 0,06R | 0,07R | 0,08R |

Wnioski:
- **„Brak przewagi” przy 100–300 transakcjach znaczy „nie widać”, a nie „nie ma”.** Raport podaje wtedy, jaką przewagę mógł zauważyć.
- **Dodanie 17 strategii kosztuje.** Przy 27 zamiast 10 potrzeba o ok. 17% więcej transakcji, żeby wykryć to samo.
- **Dlatego lista jest zamknięta przed pierwszym wynikiem** (T33).

### 5.4 Czego nie wdrożyliśmy

| Metoda | Co robi | Dlaczego nie |
|---|---|---|
| **[PBO](https://escholarship.org/uc/item/4w1110bb)** | Szansa, że wybrane ustawienie jest dopasowane do przeszłości | Na samym szumie wychodzi od 0,21 do 0,91, a 0,5 łatwo wziąć za „nie działa”. |
| **[Reality Check](https://users.ssc.wisc.edu/~bhansen/718/White2000.pdf), [SPA](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=264569), [StepM](https://econ-papers.upf.edu/papers/712.pdf)** | Inne poprawki na wiele strategii | W naszej symulacji zwiększają szansę wykrycia najwyżej o 6 punktów procentowych, a zlecenie każe użyć Holma. |
| **CPCV** | Wiele podziałów historii na naukę i test | Uczy się także na latach po teście, czego na żywo nie da się zrobić. |
| **[FDR](https://archive-ouverte.unige.ch/unige:79889)** | Pilnuje odsetka fałszywych odkryć | Z góry godzi się na część fałszywych „Obiecujących”. Przy 27 strategiach nie warto. |
| **[Kelly](https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf)** | Wylicza wielkość ryzyka z przewagi | Przewaga z testu jest zwykle przeceniona, więc Kelly każe ryzykować za dużo. |
| **[Próg WFE 50%](https://help.tradestation.com/09_01/tswfo/topics/walk-forward_summary_out-of-sample.htm)** | Wynik testu ma być co najmniej połową wyniku nauki | To umowa bez uzasadnienia. Program pokazuje obie liczby bez progu. |
| **Breakeven** | Przesuwa SL na cenę wejścia | W jednym pomiarze praktyka uratował 264,6R i odciął 260,9R. Podnosi odsetek transakcji bez straty, a nie zysk. |
| **Wyłączanie po krzywej wyniku** | Przerwa, gdy krzywa spada pod średnią | W naszej symulacji średnia na transakcję prawie się nie zmieniła, a suma spadła z 30R do 17R. |
| **Spread zależny od godziny** | Droższe wejścia w nocy | Nie znamy spreadu Twojego brokera o każdej porze, więc mnożniki byłyby zgadywane. Zamiast nich program podaje, przy jakiej wielokrotności spreadu strategia przestaje zarabiać. Wokół 17:00 NY spread jest już potrojony. |
| **Tasowanie transakcji jako dowód przewagi** | Miesza kolejność wyników | Średnia się od tego nie zmienia. Nadaje się tylko do obsunięcia. |
| **[Szum dodany do świec](https://buildalpha.blogspot.com/2019/09/noise-test.html) i mieszanie świec** | Sprawdza, czy strategia przeżyje zmienione ceny | Niszczy swingi i poziomy, a próg zaliczenia jest dowolny. Zamiast tego całe badanie przechodzi próbę na sztucznych cenach bez przewagi. |
| **[Efektywna liczba prób](https://ideas.repec.org/a/taf/quantf/v19y2019i9p1555-1565.html)** | Liczy podobne warianty jako jeden | Zależy od sposobu grupowania. Poprawiłaby tylko wskaźnik Deflated Sharpe Ratio, a on nie decyduje o werdykcie. |

W sprawie spreadu zależnego od godziny nasze własne notatki się różniły: przegląd metodyki radził go dodać, a przegląd algo tradingu zostawić. Wybraliśmy próg, bo nie wymaga zgadywania.

### 5.5 Co warto zrobić, a jeszcze nie jest zrobione

- **Porównanie z losowymi poziomami** dla Fibo, wsparć i oporów (5.1–5.3, 6.4–6.6): zrobione w 1.5.0 (T99), poza formacjami harmonicznymi. Od zmyślonych poziomów cena też odbija się w ponad połowie przypadków, więc losowe godziny wejścia to za słaba próba.
- **Wynik przed publikacją pomysłu i po niej.** Większość efektów po publikacji słabnie.
- **Podobieństwo strategii „Obiecujących”**: zrobione w 1.5.0 na ekranie „Porównanie”. Trzy dodatnie strategie trendowe to jedno potwierdzenie, nie trzy.
- **Reguła sejfu.** Wynik w sejfie ma się zmieścić w przedziale z testu, więc 5–18% prawdziwych przewag odpadnie tylko dlatego, że zarobiły za dużo. To reguła ze zlecenia, więc zmienić ją może tylko właściciel (T47).

### 5.6 Jak czytać wyniki badania

- **Badanie nie jest w pełni niezależne od tego przeglądu.** Otwarte powtórki obejmują lata 2005–2026, czyli także lata badania i sejfu. Wybraliśmy 7.8 i 7.13–7.16, znając te wyniki. Dodatni werdykt przy nich znaczy mniej niż przy innych.
- **Duży dodatni wynik najpierw sprawdź jako błąd.** Testy macro-dashboard na walutach dają po kosztach zwykle od −0,02R do −0,15R na transakcję. Sprawdź kolejno: godziny wokół 17:00 NY, dzień 15.01.2015 na USDCHF i wynik bez pięciu najlepszych transakcji.
- **Stratnej strategii nie odwracaj.** Gdy brutto jest ok. zera, traci i ona, i jej odwrotność. Obie płacą koszt.
- **Pięć par to nie pięć dowodów.** EURAUD wynika z EURUSD i AUDUSD, a USDCHF przez ponad trzy lata był prawie odbiciem EURUSD.
- **Po teście spodziewaj się mniej.** Spośród 215 strategii banków typowa straciła na żywo 73% swojego Sharpe z testu, a złożone wypadały gorzej ([omówienie](https://alphaarchitect.com/?p=36892)).
- **Większość klientów detalicznych traci.** [KNF](https://www.knf.gov.pl/knf/pl/komponenty/img/Wyniki_Forex_%202025%20_97618.pdf) podaje 72,2% klientów ze stratą w 2025 r., a [ESMA](https://eur-lex.europa.eu/eli/dec/2018/796/oj/eng) 74–89% rachunków CFD (oba: fragment).

## 6. Źródła

Każda praca jest na liście raz. Gdy ma kilka adresów, podany jest jeden. Statusy są wyjaśnione w punkcie 2: **otwarte** sprawdziliśmy u źródła, pozostałych nie.

### 6.1 Reguły techniczne, trend i momentum

| Źródło | Status |
|---|---|
| [Hutchinson i in. 2022, reguły techniczne na walutach](https://pure.qub.ac.uk/en/publications/technical-trading-rule-profitability-in-currencies-its-all-about-/) | streszczenie |
| [Hutchinson i in. 2022, carry, momentum i value na walutach](https://pure.qub.ac.uk/en/publications/are-carry-momentum-and-value-still-there-in-currencies-2) | streszczenie |
| [Kurth, Eisler, Rej, Bouchaud 2026, koniec krótkiego trendu](https://arxiv.org/abs/2607.01550) | fragment |
| [Hsu, Taylor, Wang 2016, ponad 21 000 reguł na 30 walutach](https://hub.hku.hk/bitstream/10722/229640/1/Content.pdf?accept=1) | fragment |
| [CXO Advisory, omówienie pracy Hsu, Taylora i Wanga](https://www.cxoadvisory.com/technical-trading/updated-comprehensive-long-term-test-of-technical-currency-trading/) | omówienie |
| [Coakley, Marzano, Nankervis, 113 148 reguł na 22 walutach](https://repository.essex.ac.uk/16362/) | fragment |
| [Zarrabi, Snaith, Coakley 2017, reguły zarabiają tylko chwilami](https://repository.essex.ac.uk/18805/) | fragment |
| [Neely, Weller, Ulrich 2009, zanik zysku reguł na walutach](https://files.stlouisfed.org/files/htdocs/wp/2006/2006-046.pdf) | fragment |
| [Qi, Wu 2006, reguły na walutach](https://muse.jhu.edu/article/209043/summary) | streszczenie |
| [Marshall, Cahan, Cahan 2008, 7846 reguł na krótkich interwałach](https://ideas.repec.org/a/eee/empfin/v15y2008i2p199-210.html) | streszczenie |
| [Park, Irwin, przegląd prac o analizie technicznej](https://ageconsearch.umn.edu/record/37487/files/AgMAS04_04.pdf) | fragment |
| [LeBaron 1999, średnie kroczące na walutach](https://people.brandeis.edu/~blebaron/wps/ifinal.pdf) | fragment |
| [Pukthuanthong-Le, Levich, Thomas 2007, trend na głównych walutach](https://archive.nyu.edu/handle/2451/26386) | fragment |
| [Moskowitz, Ooi, Pedersen 2012, momentum szeregów czasowych](https://papers.ssrn.com/abstract=2089463) | fragment |
| [Huang i in. 2020, krytyka tego momentum](https://ink.library.smu.edu.sg/lkcsb_research/6550) | fragment |
| [Hurst, Ooi, Pedersen 2017 (AQR), trend na 67 rynkach](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) | fragment |
| [Lempérière i in. 2014, trend od 1800 roku](https://arxiv.org/abs/1404.3274) | fragment |
| [Baz i in. 2015, momentum, carry i value](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2695101) | fragment |
| [Lim i in., momentum z siecią neuronową](https://arxiv.org/abs/1904.04912) | fragment |
| [Kod do prac o momentum z siecią neuronową](https://github.com/kieranjwood/trading-momentum-transformer) | otwarte |
| [Sepp, Lucic 2026, systemy trendowe na 84 kontraktach (tekst i kod)](https://github.com/ArturSepp/TrendFollowingSystems) | otwarte |
| [Carver, pysystemtrade: kod reguł trendowych i powrotu](https://github.com/robcarver17/pysystemtrade) | otwarte, praktyk |
| [Carver, jak szybko handlować](https://qoppac.blogspot.com/2020/04/how-fast-should-we-trade.html) | fragment, praktyk |
| [Carver, dawne i nowsze wyniki reguł](https://qoppac.blogspot.com/2022/05/historic-and-recent-performance-by.html) | fragment, praktyk |
| [Man AHL, tempo trendu a wynik i koszt](https://www.man.com/insights/need-for-speed-trend-following) | fragment, praktyk |
| [Raza, Marshall, Visaltanachoti 2014, momentum tygodniowe na 63 walutach](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2258253) | fragment |
| [Dudler, Gmür, Malamud, momentum ważone ryzykiem](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2457647) | fragment |
| [Zhang 2022, momentum czynnika dolara i carry](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3759017) | fragment |
| [Levine, Pedersen, średnie i momentum to jedna rodzina](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2603731) | fragment |
| [Schulmeister, jak długo trwają pozycje zyskowne i stratne](https://www.wifo.ac.at/en/publication/111820/) | fragment |
| [Dao i in., trend a skala czasu filtra](https://arxiv.org/abs/1607.02410) | fragment |
| [Momentum składowej wolnozmiennej kursu (filtr HP), Exeter](https://ore.exeter.ac.uk/repository/handle/10036/3463) | fragment |
| [KAMA na walutach, Cogent 2024](https://www.tandfonline.com/doi/full/10.1080/23311975.2024.2428781) | fragment |
| [MACD na czterech parach 2001–2010, Uniwersytet w Porto](https://repositorio-aberto.up.pt/bitstream/10216/141147/2/230666.pdf) | fragment |
| [Gurrib 2018, ADX i Parabolic SAR na walutach](https://businessperspectives.org/images/pdf/applications/publishing/templates/article/assets/10757/BBS_2018_03_Gurrib.pdf) | fragment |
| [Deng i in. 2021, Ichimoku na indeksach i walutach](https://ideas.repec.org/a/wly/ijfiec/v26y2021i4p5321-5336.html) | streszczenie |
| [Barclay Currency Traders Index, wyniki zawodowych programów walutowych](https://portal.barclayhedge.com/cgi-bin/indices/displayCtaIndex.cgi?indexCat=Barclay-CTA-Indices&indexName=Currency-Traders-Index) | fragment |
| [41 wejść z książki Daveya i inne reguły na 28 parach, 2016–2024](https://github.com/hypotheses/forex-entry-exit-research) | otwarte, praktyk |
| [Parabolic SAR na czterech parach](https://c.mql5.com/forextsd/forum/221/Technical%20analysis%20of%20Forex%20by%20Parabolic%20SAR%20Indicator.pdf) | fragment, praktyk |
| [System Żółwi, zasady](https://www.turtletrader.com/rules) | fragment, praktyk |
| [System Żółwi na EURUSD, 2016–2026](https://backtrex.com/en/backtests/turtle-trading-eur-usd) | fragment, praktyk |
| [MACD z RSI na EURUSD](https://backtrex.com/en/backtests/macd-rsi-eur-usd) | fragment, praktyk |
| [MACD z EMA(200), EURUSD H1, 76 wersji](https://traderssecondbrain.com/strategies/macd-200-ema-eurusd-1-hour-1-to-5) | fragment, praktyk |
| [MACD z EMA(200), drugi zestaw 75 wersji](https://traderssecondbrain.com/strategies/macd-200-ema-tested-100-times) | fragment, praktyk |
| [Supertrend, 67 lat danych](https://hackernoon.com/the-truth-about-tradingviews-supertrend-strategy-after-67-years-of-backtesting) | fragment, praktyk |
| [Ichimoku na złocie z grupą losową](https://www.mql5.com/en/blogs/post/786476) | fragment, praktyk |
| [Kanał Keltnera na złocie H1](https://www.mql5.com/en/blogs/post/785861) | fragment, praktyk |
| [Kanał Keltnera na EURUSD](https://www.backtestingmax.com/backtests/keltner-channel-breakout) | fragment, praktyk |
| [Kanał Keltnera, opis](https://forexop.com/strategy/keltner-channel-breakout/) | fragment, praktyk |
| [ADX, test na kontraktach](https://oxfordstrat.com/trading-strategies/average-directional-index/) | fragment, praktyk |
| [KAMA, test na kontraktach](https://oxfordstrat.com/?p=5200) | fragment, praktyk |
| [KAMA, skrypt TradingView](https://www.tradingview.com/script/eAcgh1QK/) | fragment, praktyk |
| [Holy Grail i Anti, opis Raschke i Connorsa](https://www.mql5.com/en/articles/24280) | fragment, praktyk |
| [Holy Grail, skrypt TradingView](https://www.tradingview.com/script/1HQtlUIa/) | fragment, praktyk |
| [Vegas Tunnel, zasady](https://c.mql5.com/forextsd/forum/7/1hrtunnelmethod.htm) | fragment, praktyk |
| [Vegas Tunnel, opis FTMO](https://ftmo.com/en/vegas-tunnel-trading/) | fragment, praktyk |
| [3 Ducks, Babypips](https://www.babypips.com/trading/trading-systems/108) | fragment, praktyk |
| [Cowabunga, Babypips](https://www.babypips.com/trading/cowabunga-system) | fragment, praktyk |
| [HLHB 3.0, Babypips](https://www.babypips.com/trading/hlhb-version-30-still-no-good) | fragment, praktyk |
| [Amazing Crossover, Babypips](https://www.babypips.com/trading/trading-systems/95) | fragment, praktyk |
| [Potrójny ekran Eldera na EURUSD, ForexFactory](https://www.forexfactory.com/thread/279547-the-triple-screen-trading-system-for-eurusd) | fragment, praktyk |

### 6.2 Carry, value i ranking walut

| Źródło | Status |
|---|---|
| [Menkhoff i in. 2012, momentum przekrojowe na walutach](https://www.bis.org/publ/work366.pdf) | fragment |
| [Okunev, White 2003, ranking walut średnimi](https://econpapers.repec.org/article/cupjfinqa/v_3a38_3ay_3a2003_3ai_3a02_3ap_3a425-447_5f00.htm) | streszczenie |
| [Lustig, Roussanov, Verdelhan, dollar carry](https://www.nber.org/system/files/working_papers/w16427/revisions/w16427.rev2.pdf) | fragment |
| [Menkhoff i in. 2017, value na walutach](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2282480) | fragment |
| [Barroso, Santa-Clara 2015, portfel carry, momentum i value](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2041460) | fragment |
| [Serban 2010, momentum z powrotem do średniej](https://ideas.repec.org/a/eee/jbfina/v34y2010i11p2720-2727.html) | streszczenie |
| [QuantConnect, powtórka pomysłu Serban](https://www.quantconnect.com/research/15255/combining-mean-reversion-and-momentum-in-forex-market/) | fragment, praktyk |
| [Quantpedia, carry](https://quantpedia.com/strategies/fx-carry-trade) | omówienie |
| [Quantpedia, dollar carry](https://quantpedia.com/strategies/dollar-carry-trade) | omówienie |
| [Quantpedia, momentum walut](https://quantpedia.com/strategies/currency-momentum-factor) | omówienie |
| [Quantpedia, value i PPP](https://quantpedia.com/strategies/currency-value-factor-ppp-strategy) | omówienie |
| [Carver, skośność jako reguła](https://qoppac.blogspot.com/2020/01/skew-and-kurtosis-as-trading-rules.html) | fragment, praktyk |

### 6.3 Powrót do średniej

| Źródło | Status |
|---|---|
| [Schmidhuber 2021, trend, powrót i siła φ](https://arxiv.org/abs/2006.07847) | fragment |
| [Safari, Schmidhuber 2025, trend i powrót od minut do dekad](https://arxiv.org/abs/2501.16772) | fragment |
| [Breaking the Trend 2025, czy powrót poprawia trend](https://arxiv.org/abs/2504.10914) | fragment |
| [Caporale, Plastun 2021, dni nietypowe na walutach](https://bura.brunel.ac.uk/handle/2438/20567) | fragment |
| [Caporale, Gil-Alana, Plastun, krótkie przesadne reakcje](https://www.ifo.de/DocDL/cesifo1_wp5066.pdf) | fragment |
| [Dao, McGroarty, Urquhart 2016, luki weekendowe](https://irep.ntu.ac.uk/id/eprint/35555/1/13113_Dao.pdf) | fragment |
| [Luki cenowe na różnych rynkach, Brunel](https://bura.brunel.ac.uk/handle/2438/14372) | fragment |
| [Fang, Jacobsen, Qin, wstęgi Bollingera na giełdach](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2484322) | fragment |
| [CXO Advisory, omówienie tej pracy](https://www.cxoadvisory.com/big-ideas/when-bollinger-bands-snapped/) | omówienie |
| [Sokolovski 2011, reguła przeciw trendowi na godzinach, UCT](https://open.uct.ac.za/server/api/core/bitstreams/1ca4b008-7ebc-4b87-8804-c8674358c228/content) | fragment |
| [Kitron, Wengrowicz, powrót na krótkich interwałach](https://arxiv.org/abs/2608.21888) | fragment |
| [Pagonidis, IBS na funduszach akcji](https://www.naaim.org/wp-content/uploads/2014/04/00V_Alexander_Pagonidis_The-IBS-Effect-Mean-Reversion-in-Equity-ETFs-1.pdf) | fragment, praktyk |
| [Quantpedia, IBS w latach 2013–2026](https://quantpedia.com/buy-the-panic-skip-the-euphoria-the-internal-bar-strength-effect-thirteen-years-later-2013-2026/) | fragment, praktyk |
| [Quantpedia, kupno po kilku spadkach](https://quantpedia.com/testing-an-ai-assisted-research-workflow-for-multi-asset-pullback-strategy-discovery/) | fragment, praktyk |
| [Bollinger, 28 par dziennie, 2205 transakcji](https://www.asiaforexmentor.com/mean-reversion-strategy/) | fragment, praktyk |
| [Bollinger, EURUSD H4](https://strat-forge.com/blog/bollinger-bands-backtest-results) | fragment, praktyk |
| [Bollinger z ADX](https://www.fxglory.com/learn/forex-strategies/forex-mean-reversion-strategy/) | fragment, praktyk |
| [Unger Academy, Bollinger na kontrakcie euro](https://ungeracademy.com/blog/strategies-on-eurofx-reversal-with-bollinger-bands-stop-loss-and-take-profit) | fragment, praktyk |
| [RSI(2) na SPY](https://empiricalab.substack.com/p/connors-rsi2-spy) | fragment, praktyk |
| [RSI(2) na Nasdaq](https://edgelabtrading.com/blog/connors-rsi2-still-work-nasdaq/) | fragment, praktyk |
| [RSI(2) na EURUSD, 2016–2026](https://backtrex.com/en/backtests/connors-rsi-2-eur-usd) | fragment, praktyk |
| [RSI(7) z ADX](https://stratproof.com/research/rsi-7-below-25-adx-filter-rescued-regime-fit) | fragment, praktyk |
| [49 000 wariantów prostych reguł](https://www.mql5.com/en/blogs/post/779464) | fragment, praktyk |
| [tastyfx, serie dni na EURUSD](https://www.tastyfx.com/news/fading-multi-day-dollar-moves-a-quantitative-case-for-mean-reversion) | fragment, praktyk |
| [SmartFinanceData, serie spadków na EURUSD](https://www.smartfinancedata.com/eur-usd-data-hub/bearish-streak-probabilities-daily/) | fragment, praktyk |
| [Powrót do VWAP, EURUSD M5](https://github.com/The-Pranay-Pandey/vwap-mean-reversion) | fragment, praktyk |
| [Średni zakres dnia EURUSD, opis](https://steadypips.net/guides/eurusd-average-daily-range-pips/) | fragment, praktyk |
| [Wyczerpany zakres dnia, skrypt TradingView](https://id.tradingview.com/script/rH2pZylf) | fragment, praktyk |
| [WaveTrend, skrypty TradingView](https://www.tradingview.com/scripts/search/WaveTrend/page-3) | fragment, praktyk |
| [500 niedzielnych otwarć i domykanie luk](https://fxnx.com/en/blog/forex-weekend-gap-size-500-sunday-opens-their-fill-rates) | fragment, praktyk |
| [Unger Academy, Oops!](https://ungeracademy.com/?p=7737) | fragment, praktyk |

### 6.4 Zmienność, wybicia i stan rynku

| Źródło | Status |
|---|---|
| [Holmberg, Lönnbark, Lundström, wybicie z otwarcia na ropie](http://www.econ.umu.se/ueslpnr/ues845.pdf) | fragment |
| [Lundström, wybicie z otwarcia a stan zmienności](https://www.diva-portal.org/smash/get/diva2:732318/FULLTEXT02) | fragment |
| [Zhang, sprawdzenie założeń popularnych skryptów](https://arxiv.org/abs/2612.02302) | fragment |
| [„Strefa szumu” od otwarcia na SPY, St. Gallen](https://www.alexandria.unisg.ch/server/api/core/bitstreams/3c2989c4-688d-4d78-8a71-f02690990d51/content) | fragment |
| [Dunis, Miao, filtry zmienności (pierwsza praca)](https://www.tandfonline.com/doi/abs/10.1080/17446540600706783) | streszczenie |
| [Dunis, Miao, filtry zmienności (druga praca)](https://link.springer.com/article/10.1057/palgrave.jam.2240212) | streszczenie |
| [Harvey i in. 2018, skalowanie pozycji zmiennością](https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf) | fragment |
| [Kim, Tse, Wald 2016, momentum a skalowanie zmiennością](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2786955) | fragment |
| [Cederburg i in. 2020, portfele skalowane zmiennością](https://www.lehigh.edu/~xuy219/research/COWY.pdf) | fragment |
| [LeBaron 1991, reguły a zmienność](http://sfi-edu.s3.amazonaws.com/sfi-edu/production/uploads/sfi-com/dev/uploads/filer/f9/98/f998f86a-e20e-4ed1-bc9e-904972e94545/91-10-044.pdf) | fragment |
| [Risstad, Holand, prognoza zmienności walut](https://www.aimspress.com/article/doi/10.3934/DSFE.2024021?viewType=HTML) | fragment |
| [Zmienność walut z danych dziennych](https://pmc.ncbi.nlm.nih.gov/articles/PMC7526631/) | fragment |
| [Wykładnik Hursta na EURUSD](https://arxiv.org/pdf/1906.07834) | fragment |
| [Kristoufek 2010, błąd wykładnika Hursta w krótkim oknie](https://library.utia.cas.cz/separaty/2010/E/kristoufek-rescaled%20range%20analysis%20and%20detrended%20fluctuation%20analysis%20finite%20sample%20properties%20and%20confidence%20intervals.pdf) | fragment |
| [Charles, Darné, Kim 2012, przewidywalność kursów](https://ideas.repec.org/a/eee/jimfin/v31y2012i6p1607-1626.html) | streszczenie |
| [Portnaya, odbicie bez kierunku](https://arxiv.org/abs/2606.29591) | fragment |
| [Dueker, Neely, przełączanie stanów rynku](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=648227) | fragment |
| [NR7 na złocie](https://www.mql5.com/en/blogs/post/786004) | fragment, praktyk |
| [NR4, NR7 i świeca wewnętrzna](https://www.mql5.com/en/blogs/post/785451) | fragment, praktyk |
| [Wąski zakres, test na kontraktach](https://oxfordstrat.com/trading-strategies/narrow-range/) | fragment, praktyk |
| [Szeroka świeca, test na kontraktach](https://oxfordstrat.com/trading-strategies/wide-range-pattern/) | fragment, praktyk |
| [Otwarcie poza zakresem dnia, test na kontraktach](https://oxfordstrat.com/trading-strategies/pattern-hook/) | fragment, praktyk |
| [Crabel i NR7 na SPY](https://candlesview.com/traders/toby-crabel) | fragment, praktyk |
| [„Stretch” Crabela, definicja](https://www.mypivots.com/dictionary/definition/206/stretch) | fragment, praktyk |
| [Świeca wewnętrzna, 28 par](https://www.asiaforexmentor.com/inside-bar-breakout-tested/) | fragment, praktyk |
| [Świeca wewnętrzna na EURUSD](https://www.mql5.com/en/blogs/post/771362) | fragment, praktyk |
| [Inside Bar Momentum 2.0, Babypips](https://www.babypips.com/trading/trading-systems/66) | fragment, praktyk |
| [Ściśnięcie z grupą kontrolną](https://www.mql5.com/en/blogs/post/783312) | fragment, praktyk |
| [TTM Squeeze, skrypt TradingView](https://it.tradingview.com/script/9pbRIoJQ-NA-GPT-TTM-Squeeze-Strategy) | fragment, praktyk |
| [QuantConnect, Dual Thrust](https://www.quantconnect.com/research/15258/dual-thrust-trading-algorithm/p1) | fragment, praktyk |
| [Wybicie zmienności Williamsa](https://www.mql5.com/en/articles/21063) | fragment, praktyk |
| [Smash day Williamsa](https://mql5.com/en/articles/21228) | fragment, praktyk |
| [Smash day na walutach, forum Babypips](https://forums.babypips.com/t/smash-days-in-forex/1278532) | fragment, praktyk |
| [Unger Academy, wybicie wczorajszego szczytu na euro](https://ungeracademy.com/blog/euro-fx-strategy-analysis-does-it-work-in-and-out-of-sample) | fragment, praktyk |

### 6.5 Pora dnia, fixingi i banki centralne

| Źródło | Status |
|---|---|
| [Krohn, Mueller, Whelan 2024, fixingi i zwroty w ciągu doby](https://wrap.warwick.ac.uk/id/eprint/177333/) | fragment |
| [Krohn, Mueller, Whelan 2018, premie walutowe w ciągu doby](https://acfr.aut.ac.nz/__data/assets/pdf_file/0007/190753/Krohn_Mueller_Whelan_Jun2018_FXPremiaAroundTheClock.pdf) | fragment |
| [Breedon, Ranaldo 2013, waluta słabnie w swoich godzinach](https://www.snb.ch/en/publications/research/working-papers/2011/working_paper_2011_04) | fragment |
| [Ranaldo 2009, wzorce pory dnia](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=960209) | fragment |
| [Cornett, Schwarz, Szakmary 1995, wzorce na kontraktach](https://ideas.repec.org/a/eee/jbfina/v19y1995i5p843-869.html) | streszczenie |
| [Andersen, Bollerslev 1998, zmienność w ciągu doby](https://www.nber.org/papers/w5783) | fragment |
| [Evans 2018, fixing WM/Reuters](https://mpra.ub.uni-muenchen.de/81583/1/MPRA_paper_81583.pdf) | fragment |
| [Marsh, Panagiotou, Payne, wpływ fixingu](https://www.norges-bank.no/contentassets/619c8b75e1ed4ba691e8ad6a006855e6/39-panagiotou---the-wmr-fix-and-its-impact-on-currency-markets-.pdf) | fragment |
| [Ito, Yamada 2017, fixing po reformie](https://www.nber.org/system/files/working_papers/w23327/w23327.pdf) | fragment |
| [Melvin, Prins 2015, zabezpieczenia funduszy a fixing](https://ideas.repec.org/a/eee/finmar/v22y2015icp50-72.html) | fragment |
| [Mueller, Tahbaz-Salehi, Vedolin 2017, dolar w dni Fed](https://eprints.lse.ac.uk/118998/1/dp_54.pdf) | fragment |
| Karnaukh, dolar przed zmianą stóp Fed (SSRN 3221318) | fragment |
| Lee, Wang 2025, dolar po decyzji Fed (adresu brak) | streszczenie |
| [Skoki ceny i zwroty walut po Fed](https://www.researchgate.net/publication/392575747_Jumps_and_Post-FOMC_Announcement_Returns_in_Currency_Markets) | streszczenie |
| [Zanik dryfu przed Fed na akcjach](https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html) | streszczenie |
| Valentin, dryf akcji po decyzji EBC (adresu brak) | fragment |
| [EBC, zmiana godzin ogłoszeń od lipca 2022](https://www.ecb.europa.eu/press/pr/date/2022/html/ecb.pr220627~73acedf868.en.html) | fragment |
| Girardin, efekty miesięcy na euro i marce (adresu brak) | fragment |
| Khademalomoom, Narayan, wzorce w ciągu dnia (adresu brak) | streszczenie |
| [Elaut, Frömmel, Lampaert 2018, momentum śróddzienne na rublu](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2694985) | fragment |
| Gao, Han, Li, Zhou 2018, momentum śróddzienne na akcjach (adresu brak) | streszczenie |
| [Baltussen i in. 2021, momentum ostatniej półgodziny](https://academicweb.nd.edu/~zda/intramom.pdf) | fragment |
| [Neely, Weller 2003, reguły śróddzienne na walutach](https://fraser.stlouisfed.org/files/docs/publications/frbsl_wp/1999-016.pdf) | fragment |
| [Gençay i in. 2002, modele śróddzienne Olsena](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=155048) | fragment |
| Zarattini, Aziz, wybicie otwarcia na QQQ (SSRN 4416622) | fragment |
| [Fetna, wybicie otwarcia po kosztach (przy drugim szukaniu nie odnaleziono)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7428398) | fragment |
| [Wybicie otwarcia na pięciu indeksach](https://www.mql5.com/en/blogs/post/776235) | fragment, praktyk |
| [Wybicie Londynu na EURUSD](https://backtrex.com/en/backtests/london-breakout-eur-usd) | fragment, praktyk |
| [Wybicie Londynu na GBPUSD](https://forexsignals.io/blog/london-breakout-strategy-tested) | fragment, praktyk |
| [Wybicie Londynu na sześciu parach](https://www.mql5.com/en/blogs/post/785120) | fragment, praktyk |
| [Wybicie Londynu, wątek na forum MQL5](https://www.mql5.com/en/forum/194202) | fragment, praktyk |
| [Koniec miesiąca i fixing](https://www.mql5.com/en/blogs/post/785045) | fragment, praktyk |
| [FXEmpire, sezonowość na walutach](https://www.fxempire.com/education/article/fx-seasonality-what-still-works-and-what-doesnt-in-2025-1545003) | fragment, praktyk |
| [fx-bizday: godziny pracy na EURUSD, 2005–2024](https://github.com/quantrocket-codeload/fx-bizday) | otwarte, praktyk |
| [marketwatch-ai: fixingi i dni Fed, od 2004](https://github.com/invest-ai-info/marketwatch-ai) | otwarte, praktyk |
| [macro-dashboard: kilkaset testów z zasadami zapisanymi przed liczeniem](https://github.com/vazxanana/macro-dashboard) | otwarte, praktyk |
| [DataScienceAndTrading: liczby przepisane z pracy o fixingach](https://github.com/DougOscar/DataScienceAndTrading/issues/26) | otwarte, praktyk |
| [quant-lab: 34 okna czasu londyńskiego, 2016–2025](https://github.com/paize-k/quant-lab/pull/52) | otwarte, praktyk |
| [open-familyoffice: odrzucone próby, pull request 3908, 1850 i 2324](https://github.com/8W9aG/open-familyoffice/pull/3908) | otwarte, praktyk |
| [market-anomaly-replications: powtórzenia z lat 2021–2026](https://github.com/talalmalikllc-debug/market-anomaly-replications) | otwarte, praktyk |
| [forex: 210 prób na EURUSD i złudzenie o 17:00 NY](https://github.com/jatinpruthvi/forex/pull/14) | otwarte, praktyk |

### 6.6 Poziomy, formacje i świece

| Źródło | Status |
|---|---|
| [Osler 2000, wsparcie i opór na walutach](https://www.newyorkfed.org/medialibrary/media/research/epr/00v06n2/0007osle.pdf) | fragment |
| [Osler 2003, zlecenia SL i TP przy okrągłych cenach](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr125.pdf) | fragment |
| [Osler 2005, kaskady SL](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf) | fragment |
| [Zlecenia na okrągłych cenach EURUSD, 2010–2012](https://arxiv.org/abs/1307.5440) | fragment |
| [Chang, Osler 1999, głowa z ramionami na walutach](https://www.newyorkfed.org/research/staff_reports/sr4.html) | fragment |
| [Ben Omrane, Van Oppens, formacje na EURUSD M5](https://webdoc.sub.gwdg.de/ebook/serien/e/CORE/dp2004_35.pdf) | fragment |
| [Lo, Mamaysky, Wang 2000, formacje na akcjach](https://www.nber.org/papers/w7613) | fragment |
| [Marshall, Young, Rose 2006, świece na akcjach](https://scispace.com/pdf/candlestick-technical-trading-strategies-can-they-create-2whgphf6vm.pdf) | streszczenie |
| [Świece na siedmiu parach, BUiD](https://bspace.buid.ac.ae/items/552d625f-fa69-4539-bee2-e347a2f7aa94/full) | fragment |
| [Świece na EURUSD po kosztach, Mathematics 2020](https://www.mdpi.com/2227-7390/8/5/802) | fragment |
| [de Souza, Ribeiro, Suarez 2021, harmoniczne na walutach](https://ojs.latinamericanpublicacoes.com.br/ojs/index.php/jdev/article/view/409) | fragment |
| [Batchelor, Ramyar, liczby Fibonacciego na Dow](https://openaccess.city.ac.uk/id/eprint/16276/1/magic%20numbers%20in%20the%20dow.pdf) | fragment |
| [Tsinaslanidis, Guijarro, Voukelatos, strefy Fibo na indeksach](https://www.researchgate.net/publication/354702159_Automatic_identification_and_evaluation_of_Fibonacci_retracements_Empirical_evidence_from_three_equity_markets) | streszczenie |
| [Lissandrin, Daly, Sornette, DeMark na towarach](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2696155) | streszczenie |
| [Pivoty, opis](https://www.mql5.com/en/blogs/post/677332) | fragment, praktyk |
| [Podwójny szczyt i dno z trendem](https://traderssecondbrain.com/strategies/double-top-bottom-higher-timeframe-trend) | fragment, praktyk |

### 6.7 ICT, Smart Money i fałszywe wybicia

Prac naukowych o tych układach nie znaleziono. Wszystko poniżej to praktycy.

| Źródło | Status |
|---|---|
| [Forex Tester, 264 541 luk FVG](https://forextester.com/blog/fair-value-gap-backtest/) | fragment, praktyk |
| [FVG z grupą placebo, TradingView](https://www.tradingview.com/script/Kbq3WncE-Fair-Value-Gap-FVG-Statistics-with-Placebo-Control/) | fragment, praktyk |
| [28 par H1, luki i bloki zleceń z losowymi strefami](https://www.mql5.com/en/blogs/post/783344) | fragment, praktyk |
| [Bloki zleceń wobec losowych poziomów, TradingView](https://www.tradingview.com/script/yFmy3VBi-Order-Block-OB-Statistics-Real-Win-Rate-vs-Random-Levels/) | fragment, praktyk |
| [Blok zleceń z FVG, kod i wynik na EURUSD H1](https://dev.to/isabelle_dubuis_d858453d7/ict-order-block-fvg-strategy-in-pine-script-v5-backtest-results-full-code-l5c) | fragment, praktyk |
| [Wymiatanie na złocie M5, 1860 powrotów](https://www.mql5.com/en/blogs/post/784374) | fragment, praktyk |
| [Judas swing na złocie, 2008–2026](https://www.mql5.com/en/blogs/post/778873) | fragment, praktyk |
| [Judas swing, wątek na ForexFactory](https://www.forexfactory.com/thread/post/15301239) | fragment, praktyk |
| [Judas swing, test Backtrex](https://backtrex.com/en/blog/ict-judas-swing-strategy-backtest-results) | fragment, praktyk |
| [CRT, 39 840 układów](https://www.forexcracked.com/education/candle-range-theory/) | fragment, praktyk |
| [Silver Bullet, statystyka godzin, TradingView](https://www.tradingview.com/script/teL2dDvS-Silver-Bullet-GBB/) | fragment, praktyk |
| [Pierwsza luka po 10:00 NY, 34 rynki](https://traderssecondbrain.com/strategies/ict-silver-bullet-first-fvg-after-10am) | fragment, praktyk |
| [Model ICT na EURUSD, 125 transakcji](https://offbeatforex.com/is-ict-strategy-profitable/) | fragment, praktyk |
| [Wymiatanie i limit w środku luki, 33 rynki](https://traderssecondbrain.com/strategies/liquidity-sweep-fvg-midpoint-limit) | fragment, praktyk |
| [Pięć reguł SMC z sesjami, 33 rynki](https://traderssecondbrain.com/strategies/smc-five-rules-killzones-asia-sweep) | fragment, praktyk |
| [Fałszywe wybicie Londynu, 12 rynków](https://traderssecondbrain.com/strategies/london-breakout-false-break-reversal) | fragment, praktyk |
| [Fałszywe wybicie pierwszych czterech godzin, TradingView](https://www.tradingview.com/script/6AWDwmgT/) | fragment, praktyk |
| [Fałszywe wybicie, test na kontraktach](https://oxfordstrat.com/?p=5912) | fragment, praktyk |
| [Turtle Soup, 28 par dziennie](https://www.asiaforexmentor.com/turtle-soup-trading-tested/) | fragment, praktyk |
| [Turtle Soup na ES](https://ripbacktest.com/) | fragment, praktyk |
| [Turtle Soup, zasady i kod](https://www.mql5.com/en/articles/2717) | fragment, praktyk |
| [Turtle Soup, opis](https://therighttrader.com/learn/trading-strategies/turtle-soup) | fragment, praktyk |
| [80-20, opis](https://therighttrader.com/learn/trading-strategies/eighty-twenty-setup) | fragment, praktyk |
| [80-20, zasady i kod](https://mql5.com/en/articles/2785) | fragment, praktyk |
| [Momentum Pinball, zasady i kod](https://www.mql5.com/en/articles/2825) | fragment, praktyk |
| [Odwrócona luka, skrypt TradingView](https://www.tradingview.com/script/GNoodBCF-Inversion-FVG-Tracker-forexobroker/) | fragment, praktyk |
| [Breaker i odwrócona luka, skrypt TradingView](https://www.tradingview.com/script/YmhCPN4r-IFVG-OB-Backtesting-Assistance/) | fragment, praktyk |
| [OTE, opis](https://takeprofitapp.com/en/learn/ict-optimal-trade-entry-ote) | fragment, praktyk |
| [SMT, statystyka na EURUSD, TradingView](https://www.tradingview.com/script/Rsj5z8b1/) | fragment, praktyk |
| [SMT, 216 testów](https://www.mql5.com/en/blogs/post/780472) | fragment, praktyk |
| [Luka otwarcia tygodnia (NWOG), LuxAlgo](https://www.luxalgo.com/library/concept/new-week-opening-gap.md) | fragment, praktyk |
| [Miara silnej świecy, LuxAlgo](https://www.luxalgo.com/library/indicator/displacement.md) | fragment, praktyk |
| [smart-money-concepts: kod wykrywania luk, bloków i swingów](https://github.com/joshyattridge/smart-money-concepts) | otwarte, praktyk |
| Opisy modeli w [LuxAlgo Library](https://www.luxalgo.com/library/concept/silver-bullet/) i na [innercircletrader.net](https://innercircletrader.net/tutorials/ict-silver-bullet-strategy/): Silver Bullet, Judas swing, PO3, CRT, OTE, Unicorn, breaker, iFVG, CISD, One Shot One Kill | otwarte, sprzedawcy wskaźników i kursów |
| [CRT 1AM i 5AM](https://www.tradingview.com/script/kXR0vkG2/), [CISD](https://www.tradingview.com/script/1SytPYEb/), [Unicorn](https://www.tradingview.com/script/9uGRHvXH/), skrypty TradingView | opis, praktyk |
| [liquidity-sweep-freqtrade: kod wymiatania i OTE](https://github.com/yeboster/liquidity-sweep-freqtrade) | otwarte, praktyk |
| [Euro Day, skrypt TradingView](https://www.tradingview.com/script/apaascNo-Euro-Day-Strategy) | fragment, praktyk |
| [Streszczenie książki Daveya](https://www.financialwisdomtv.com/post/building-winning-algorithmic-trading-systems-kevin-davey-s-complete-framework-for-trading-success) | omówienie, praktyk |

### 6.8 Arbitraż, szybki handel, siatka i market making

| Źródło | Status |
|---|---|
| [Hoang, handel parami na walutach, Tilburg](http://arno.uvt.nl/show.cgi?fid=158611) | fragment |
| [Kointegracja na walutach, WU Wien](https://www.wu.ac.at/fileadmin/wu/d/i/ifr/coint-fx-sfb.pdf) | fragment |
| [Leung, Li, progi powrotu do średniej z kosztem i SL](https://arxiv.org/abs/1411.5062) | fragment |
| [MFW, czas powrotu kursów realnych do średniej](https://www.imf.org/external/pubs/ft/wp/2004/wp04128.pdf) | fragment |
| [Czas powrotu do średniej, rozdział książki](https://5dlibrary.com/books/liquidation-cascades-cointegration-arbitrage/ou/) | fragment, praktyk |
| [EURUSD i USDCHF, 12 lat danych, FXStreet](https://www.fxstreet.com/education/does-a-cross-pair-hedge-protect-you-when-it-matters-twelve-years-of-eur-usd-data-202612271648) | fragment, praktyk |
| [Kointegracja na forexie, blog](https://mechanicalforex.com/2014/11/cointegration-in-the-forex-market.html) | fragment, praktyk |
| [Wyprzedzanie między parami walut](https://arxiv.org/abs/1906.10388) | fragment |
| [Zlecenia w trójkącie walut](https://arxiv.org/abs/2004.12011) | fragment |
| [Arbitraż trójkątny, czas trwania okazji](https://arxiv.org/pdf/0812.0913) | fragment |
| [BIS 955, wyścig w arbitrażu opóźnień](https://www.bis.org/publ/work955.pdf) | fragment |
| [Chaboud i in., handel algorytmiczny na walutach](https://www.federalreserve.gov/pubs/ifdp/2009/980/ifdp980.pdf) | fragment |
| [Market making: kolejność zleceń (pierwsza praca)](https://arxiv.org/pdf/2407.16527) | fragment |
| [Market making: złe wypełnienia (druga praca)](https://arxiv.org/html/2409.12721v2) | fragment |
| [Market making (trzecia praca)](https://arxiv.org/pdf/2502.18625) | fragment |
| [Taranto, Khan, siatka a ruina gracza](https://research.usq.edu.au/item/q5x02/gambler-s-ruin-problem-and-bi-directional-grid-constrained-trading-and-investment-strategies) | fragment |
| [Taranto, Khan, siatka jako proces z barierą](https://research.usq.edu.au/item/q5x8w/bi-directional-grid-absorption-barrier-constrained-stochastic-processes-with-applications-in-finance-and-investment) | fragment |
| [Siatka na EURUSD, Algorithms 2026](https://mdpi-res.com/d_attachment/algorithms/algorithms-19-00442/article_deploy/algorithms-19-00442.pdf) | fragment |
| [FCA, rynek wokół danych makro](https://www.fca.org.uk/publication/occasional-papers/op63.pdf) | fragment |
| [Fed, kursy wokół danych makro](https://www.federalreserve.gov/pubs/ifdp/2004/823/ifdp823.htm) | fragment |

### 6.9 Metodyka i statystyka

| Źródło | Status |
|---|---|
| [White 2000, Reality Check](https://users.ssc.wisc.edu/~bhansen/718/White2000.pdf) | fragment |
| [Hansen 2005, SPA](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=264569) | fragment |
| [Romano, Wolf 2005, StepM](https://econ-papers.upf.edu/papers/712.pdf) | fragment |
| [Romano, Wolf 2016, skorygowane p](https://ideas.repec.org/p/zur/econwp/219.html) | fragment |
| [Hsu, Hsu, Kuan 2010, Step-SPA](https://hub.hku.hk/bitstream/10722/141768/1/content.pdf?accept=1) | fragment |
| [Harvey, Liu, Zhu, próg t powyżej 3](https://www.nber.org/papers/w20592) | fragment |
| Harvey, Liu, Backtesting (SSRN 2345489) | fragment |
| [Harvey, Liu 2021, Lucky Factors](https://ideas.repec.org/a/eee/jfinec/v141y2021i2p413-435.html) | streszczenie |
| [Harvey, Liu 2018, wynik ściągnięty do reszty](https://ideas.repec.org/a/oup/rfinst/v31y2018i7p2499-2552..html) | streszczenie |
| [Efron, Morris 1977, dlaczego najlepszy jest przeceniony](https://www.gwern.net/doc/statistics/bayes/1977-efron.pdf) | fragment |
| [Chen, Zimmermann, ile zostaje z opublikowanych wyników](https://www.federalreserve.gov/econres/feds/files/2018033pap.pdf) | fragment |
| [DerSimonian–Laird, efekty losowe](https://link.springer.com/doi/10.1186/1471-2288-11-41) | fragment |
| [Bajgrowicz, Scaillet, FDR na regułach technicznych](https://archive-ouverte.unige.ch/unige:79889) | fragment |
| [Bailey i in., PBO](https://escholarship.org/uc/item/4w1110bb) | fragment |
| [Bailey i in., MinBTL](https://carmamaths.org/jon/backtest.pdf) | fragment |
| [Bailey, López de Prado, Deflated Sharpe Ratio](https://papers.ssrn.com/abstract=2460551) | fragment |
| [Bailey, López de Prado, MinTRL](https://www.davidhbailey.com/dhbpapers/sharpe-frontier.pdf) | fragment |
| [Bailey, López de Prado, triple penance](https://escholarship.org/uc/item/758637dr) | fragment |
| [Efektywna liczba prób 2019](https://ideas.repec.org/a/taf/quantf/v19y2019i9p1555-1565.html) | streszczenie |
| CPCV wobec testu kroczącego (SSRN 4686376) | fragment |
| [Arnott, Harvey, Markowitz, protokół badania](https://people.duke.edu/~charvey/Research/Published_Papers/SSRN-id3275654.pdf) | fragment |
| [Falck, Rej, Thesmar, spadek Sharpe po publikacji](https://arxiv.org/abs/2105.01380) | fragment |
| [McLean, Pontiff, wynik po publikacji (rewizja liczb)](https://arxiv.org/pdf/2605.23905) | fragment |
| [Suhonen, Lennkh, Perez 2017, 215 strategii bankowych, omówienie](https://alphaarchitect.com/?p=36892) | omówienie |
| [888 algorytmów z Quantopian, omówienie](https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/) | omówienie |
| [Alpha Architect, złożoność i ładne testy](https://alphaarchitect.com/2018/08/20/looking-at-alternatives-avoid-complexity-and-magical-backtests/) | omówienie |
| [Cumming, Maillardet 2006, przedział a powtórzenie](https://www.scilit.net/publications/f5c9061e3853c09adae90f24599cf0aa) | streszczenie |
| [Patil, Peng, Leek, kiedy wynik się powtórzył](https://pmc.ncbi.nlm.nih.gov/articles/PMC4968573) | fragment |
| [Spence, Stanley, przedział dla powtórzenia](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5028066/) | fragment |
| [Gelman, Carlin, przecenienie po selekcji](https://sites.stat.columbia.edu/gelman/research/published/PPS551642_REV2.pdf) | fragment |
| [Percentylowy bootstrap i t-bootstrap](https://arxiv.org/abs/1411.5279) | fragment |
| [Davidson, MacKinnon, ile losowań](https://www.econ.queensu.ca/sites/econ.queensu.ca/files/qed_wp_1036.pdf) | fragment |
| [Patton, Politis, White 2009, długość bloku](https://public.econ.duke.edu/~ap172/Patton_Politis_White_2009.pdf) | fragment |
| [Bootstrap reguł technicznych](https://arxiv.org/pdf/1504.06397) | fragment |
| [Zależność transakcji w skupieniach](https://arxiv.org/pdf/2505.01640) | fragment |
| [Losowe wejścia jako porównanie](https://arxiv.org/html/2509.01393v2) | fragment |
| [Test przesunięcia w czasie](https://arxiv.org/pdf/2012.06862) | fragment |
| [Masters, permutacja świec, strona autora](https://www.timothymasters.info/market-trading) | omówienie |
| [Płaskowyż parametrów](https://www.sciencedirect.com/science/article/abs/pii/S095070512400265X) | streszczenie |
| [Rozkład największego obsunięcia, Caltech](https://authors.library.caltech.edu/records/nx99z-mnz54) | fragment |
| [Opóźnienie wejścia](https://arxiv.org/pdf/2605.04004) | fragment |
| [Ito, Hashimoto, spread i zmienność w ciągu doby](https://www.nber.org/system/files/working_papers/w12413/w12413.pdf) | fragment |
| [CUSUM wobec prostego stopu na obsunięciu](https://arxiv.org/pdf/2611.27988) | fragment |
| [Testy ważne w każdej chwili](https://arxiv.org/abs/2611.03384) | fragment |
| [Kelly, dobre i złe strony](https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf) | fragment |
| [Próg WFE, instrukcja biblioteki](https://quantammsim.readthedocs.io/en/latest/tutorials/walk_forward_analysis.html) | omówienie |
| arch 9.0.0, kod Reality Check, SPA i StepM (PyPI) | otwarte |
| skfolio 1.18.8, kod CPCV i Deflated Sharpe Ratio (PyPI) | otwarte |

### 6.10 Algo trading: silniki, wykonanie, odporność i prowadzenie

| Źródło | Status |
|---|---|
| freqtrade 2026.11, kod (PyPI) | otwarte |
| backtesting.py 0.6.6, kod (PyPI) | otwarte |
| vectorbt 1.2.3, kod (PyPI) | otwarte |
| NautilusTrader 1.231.0, kod (PyPI) | otwarte |
| Zipline Reloaded 3.2.1, kod (PyPI) | otwarte |
| [MetaTrader 5, tworzenie ticków](https://www.metatrader5.com/en/terminal/help/algotrading/tick_generation) | fragment |
| [MetaTrader 5, optymalizacja i test forward](https://www.metatrader5.com/en/terminal/help/algotrading/strategy_optimization) | fragment |
| [MQL5, testowanie strategii](https://mql5.com/en/docs/runtime/testing) | fragment |
| [QuantConnect LEAN, wypełnienia](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/trade-fills/supported-models/immediate-model) | fragment |
| [QuantConnect LEAN, zlecenia stop](https://www.quantconnect.com/docs/v2/writing-algorithms/trading-and-orders/order-types/stop-market-orders) | fragment |
| [QuantConnect, porównanie testu z rachunkiem](https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/reconciliation) | fragment |
| [NautilusTrader, wykonanie na świecach](https://nautilustrader.io/docs/latest/concepts/backtesting/bar-execution/) | fragment |
| [Backtrader, poślizg](https://www.backtrader.com/docu/slippage/slippage) | fragment |
| [Backtrader, broker](https://www.backtrader.com/docu/broker) | fragment |
| [freqtrade, zgłoszenie o zleceniu odwrotnym](https://github.com/freqtrade/freqtrade/issues/9183) | fragment |
| [freqtrade, pułapki testów](https://brookmiles.github.io/freqtrade-stuff/2021/04/12/backtesting-traps) | fragment, praktyk |
| [Claeys, SL i TP w jednej świecy](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6240638) | streszczenie |
| [Bank Anglii, algorytmy w dniu zniesienia podłogi franka](https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2018/judgement-day-algorithmic-trading-around-the-swiss-franc-cap-removal) | fragment |
| [FOREX.com, frank 15.01.2015](https://www.forex.com/en-us/news-and-analysis/happy-5-year-anniversary-to-snb-peg-removal/?amp=true) | fragment, praktyk |
| [Swissinfo, straty brokerów po decyzji SNB](https://www.swissinfo.ch/eng/bloomberg/fxcm-faces-losses-as-swiss-shock-leaves-alpari--uk--insolvent/41219974) | fragment |
| [FXCM, statystyki wypełnień (broker o sobie)](https://www.fxcm.com/markets/slippage-statistics/) | fragment, praktyk |
| [Pepperstone, jak liczy się swap](https://pepperstone.com/en-eu/education/what-are-swaps-how-to-calculate-swaps) | fragment, praktyk |
| [Kaminski, Lo, kiedy SL pomaga](https://dspace.mit.edu/handle/1721.1/114876) | fragment |
| [Clare i in., SL w strategiach trendowych](https://openaccess.city.ac.uk/id/eprint/17842/) | fragment |
| [SL, praca na arXiv](https://arxiv.org/pdf/1701.03960) | fragment |
| [Magdon-Ismail, Atiya, największe obsunięcie](https://papers.ssrn.com/abstract=874069) | fragment |
| [Obsunięcie, praca na arXiv](https://arxiv.org/pdf/2007.04838) | fragment |
| [Neely, Weller 2011, przełączanie reguł](https://files.stlouisfed.org/files/htdocs/wp/2011/2011-021.pdf) | fragment |
| [6406 reguł na 41 rynkach, wybór ostatnio najlepszej](https://link.springer.com/content/pdf/10.1007/s11408-023-00433-2.pdf) | fragment |
| [CUSUM do oceny zarządzających](https://research.ibm.com/publications/using-statistical-process-control-to-monitor-active-managers) | fragment |
| [Aronson, 6402 reguły na S&P 500 (rozdział książki)](https://www.oreilly.com/library/view/evidence-based-technical-analysis/9780470008744/xhtml/Chapter09.html) | fragment |
| [Masters, permutacje (rozdział książki)](https://link.springer.com/chapter/10.1007/978-1-4842-4173-8_7) | fragment |
| [Tomasini, Jaekle, Trading Systems (spis treści)](https://www.everand.com/book/436371028/Trading-Systems-2nd-edition-A-new-approach-to-system-development-and-portfolio-optimisation) | fragment |
| [Walton, mediana wszystkich ustawień (SPP)](https://www.naaim.org/wp-content/uploads/2014/04/00A_Dave_walton_Know_your_system_topost.pdf) | fragment, praktyk |
| [CXO Advisory, omówienie SPP](https://www.cxoadvisory.com/big-ideas/generating-parameter-sensitivity-distributions-to-mitigate-snooping-bias/) | omówienie |
| [StrategyQuant, testy Monte Carlo](https://strategyquant.com/doc-new/monte-carlo-tests/) | fragment, praktyk |
| [StrategyQuant, 1,2 mln strategii walutowych](https://strategyquant.com/blog/what-we-have-learned-from-analyzing-1-2-million-fx-strategies/) | fragment, praktyk |
| [StrategyQuant, test droższego spreadu](https://strategyquant.com/blog/what-we-have-learned-from-analyzing-1-2-million-fx-strategies-part2-spread-robustness-check) | fragment, praktyk |
| [StrategyQuant, forum: co mówi Monte Carlo](https://strategyquant.com/forum/topic/4662-monte-carlo-simulations-seem-to-conclude-nothing-about-future-performance-of-a-strategy/) | fragment, praktyk |
| [Build Alpha, szum dodany do świec](https://buildalpha.blogspot.com/2019/09/noise-test.html) | fragment, praktyk |
| [Test pięciodniowego opóźnienia](https://hackernoon.com/the-five-day-delay-test-that-exposes-overfit-trading-strategies) | fragment, praktyk |
| [Opóźnienie wejścia, wpis MQL5](https://www.mql5.com/en/blogs/post/785700) | fragment, praktyk |
| [TradeStation, sprawność testu kroczącego](https://help.tradestation.com/09_01/tswfo/topics/walk-forward_summary_out-of-sample.htm) | fragment |
| [Backtrex, progi sprawności testu kroczącego](https://backtrex.com/en/blog/walk-forward-efficiency-ratio-thresholds) | fragment, praktyk |
| [Davey, proces budowy strategii](https://www.interactivebrokers.com/campus/ibkr-quant-news/algo-advantage-036-kevin-davey-part-i-its-all-about-process-in-algo-trading/) | fragment, praktyk |
| [Davey, testy wyjść](https://kjtradingsystems.com/algo-trading-exits.html) | fragment, praktyk |
| [Davey, odwracanie pozycji](https://kjtradingsystems.com/can-these-exits-beat-stop-and-reverse.html) | fragment, praktyk |
| [Breakeven i częściowe zamykanie (pierwszy wpis)](https://www.mql5.com/en/blogs/post/784138) | fragment, praktyk |
| [Breakeven i częściowe zamykanie (drugi wpis)](https://www.mql5.com/en/blogs/post/783337) | fragment, praktyk |
| [Breakeven i częściowe zamykanie (trzeci wpis)](https://www.mql5.com/zh/blogs/post/782394) | fragment, praktyk |
| [TP w strategiach trendowych](https://enlightenedstocktrading.com/trend-following-profit-targets-do-they-work) | fragment, praktyk |
| [Wyłączanie strategii po krzywej wyniku](https://www.mql5.com/en/blogs/post/782705) | fragment, praktyk |
| [Ta sama reguła zapisana na osiem sposobów](https://www.mql5.com/en/blogs/post/786880) | fragment, praktyk |

### 6.11 Katalogi strategii

| Źródło | Status |
|---|---|
| [awesome-systematic-trading: 4843 odtworzone prace](https://github.com/paperswithbacktest/awesome-systematic-trading) | otwarte, praktyk |
| [Kakushadze, Serur, „151 Trading Strategies”](https://papers.ssrn.com/abstract=3247865) | fragment |
| [QuantConnect, biblioteka strategii](https://www.quantconnect.com/docs/v2/writing-algorithms/strategy-library) | fragment, praktyk |
| [docs-forex-strategies-python: strategie walutowe w Pythonie](https://github.com/zeta-zetra/docs-forex-strategies-python) | otwarte, praktyk |
| [metatrader5: strategie w MQL5](https://github.com/geraked/metatrader5) | otwarte, praktyk |
| [quant-trading: zbiór strategii](https://github.com/je-suis-tm/quant-trading) | otwarte, praktyk |
| [EA31337-strategies: strategie na oscylatorach](https://github.com/EA31337/EA31337-strategies) | otwarte, praktyk |

### 6.12 Wyniki klientów detalicznych

| Źródło | Status |
|---|---|
| [KNF, wyniki klientów na rynku Forex w 2025 r.](https://www.knf.gov.pl/knf/pl/komponenty/img/Wyniki_Forex_%202025%20_97618.pdf) | fragment |
| [KNF, komunikat z 2017 r.](https://bip.knf.gov.pl/knf/pl/komponenty/img/Komunikat_wyniki_klientow_forex_25_04_2017.pdf) | fragment |
| [ESMA, decyzja o CFD z 2018 r.](https://eur-lex.europa.eu/eli/dec/2018/796/oj/eng) | fragment |
| [FCA, konsultacja CP16/40](https://www.fca.org.uk/publication/consultation/cp16-40.pdf) | fragment |
| [AMF, 14 799 klientów, omówienie prasowe](https://www.moneyvox.fr/bourse/actualites/47908/cfd-forex-10.000-euros-de-perte-moyenne-pour-les-boursicoteurs-francais) | omówienie |
| [SEBI, opcje i kontrakty w Indiach](https://www.sebi.gov.in/media-and-notifications/press-releases/sep-2024/updated-sebi-study-reveals-93-of-individual-traders-incurred-losses-in-equity-fando-between-fy22-and-fy24-aggregate-losses-exceed-1-8-lakh-crores-over-three-years_86906.html) | fragment |
| [Heimer, Simsek, ograniczenie dźwigni](https://dspace.mit.edu/bitstream/1721.1/134174/2/w24176.pdf) | fragment |
| [Czy traderzy detaliczni się uczą, City University](https://openaccess.city.ac.uk/id/eprint/15691/1/Learning.pdf) | fragment |

**Uwagi do listy**
- **„151 Trading Strategies”:** wydawca wycofał książkę z powodu praw do obrazków, nie treści. Autorska wersja jest na SSRN, ale jej nie otworzyliśmy.
- **Bez źródła, z pamięci:** HalfTrend oraz część nazw i opisów w punkcie 4.
- **Książki Crabela, Daveya i Lien:** nie ma legalnej otwartej wersji z wynikami, więc opisy ich strategii pochodzą z cudzych tekstów.
- **Najsłabiej sprawdzone miejsca:** wątki na ForexFactory i artykuły Alpha Architect. Przejrzeliśmy je tylko przy okazji.
