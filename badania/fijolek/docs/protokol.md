# Protokół drugiego badania: układy z nagrań Łukasza Fijołka

**Zamrożony 28.12.2026, przed pierwszym wynikiem na prawdziwych cenach.** Dowodem kolejności jest data commita. Skrót zasad: `9a53549da5c335a8`. Metoda: `6976c10bc13b`. Program odmawia badania przy innym skrócie albo innej metodzie.

Uruchomienie: `tester badanie --repo badania/fijolek --folder badanie-fijolek`.

Wszystko, czego tu nie ma, jest takie samo jak w `docs/protokol.md`: dane, okna testu, wybór wariantu, realizacja, koszty, miary, wkład klocka, werdykty i sejf. Zmiana zasad po pierwszym wyniku jest możliwa tylko jako aneks naprawiający błąd, z testem.

## Pytanie
Czy układy opisywane w publicznych nagraniach Łukasza Fijołka z lat 2014–2023, zapisane jako jednoznaczne reguły, mają przewagę po kosztach. Badamy nasz zapis tych reguł, a nie wyniki autora ani jego wskaźniki. Tam, gdzie nagrania podają regułę uznaniową, liczbę wybraliśmy my. Lista jest niżej.

## Różnice wobec pierwszego badania
- **Pary:** doszedł GBPUSD, bo według nagrań ponad 60% transakcji autora przypadało na dwie pary, EURUSD i GBPUSD. Spread GBPUSD 1,5 pipsa, założenie robocze.
- **Liczba strategii:** 9 nowych i 52 wariantów. Poprawka Holma liczy je razem z 27 z pierwszego badania, które dostają p = 1, bo używały tych samych lat i tych samych cen. Próg jest więc taki, jakby badanych było 36.
- **Ziarno:** 20261228.
- **Licznik prób** na tej maszynie zaczyna od zera, bo wpisy pierwszego badania zostały na innej. Dlatego Deflated Sharpe Ratio jest tu zbyt łagodny o próby z tamtego badania. Nie wchodzi on do werdyktu.

## Czego nie da się zbadać
- **Wolumen skumulowany** (od ok. 2016 potwierdzenie, w jednym nagraniu warunek wejścia). EODHD nie podaje wiarygodnego wolumenu dla walut. Badanie dotyczy więc układów bez tego filtra.
- **Wskaźnik TREND i Diamenty Fibonacciego.** Wzór nie jest znany, więc checklisty z 2023 roku nie ma w badaniu.
- **Podstawowe nagrania o OneToOne, FTS i SSW** nie mają transkrypcji. Te trzy układy są złożone z tego, co pada w innych nagraniach.
- **Wybór na oko:** który impuls zmierzyć, które wsparcie jest ważne, czy świeca jest „zdecydowana”.
- **Limity dnia** (najwyżej 3 albo 5 pozycji, koniec po stracie) i **break even**. Bierzemy opisany w nagraniach wariant bez zarządzania: SL albo TP. Tam, gdzie pozycja jest dzielona, każda część ma własny TP.
- **DAX, złoto, ropa, indeksy.** Program ma tylko waluty.

## Założenia, których nie ma w nagraniach
| Czego brakuje | Co przyjęliśmy | Gdzie sprawdzamy inaczej |
|---|---|---|
| Ile świec wyznacza szczyt i dołek | 5 (dwie po każdej stronie), znane po zamknięciu drugiej świecy po nim | – |
| Najmniejsza fala | 1 × ATR(14) | – |
| Co jest trendem | dwa ostatnie szczyty i dwa ostatnie dołki coraz wyżej (dla short coraz niżej), na wyższym interwale | overbalance: 3 korekty |
| Tolerancja OneToOne | 10%, tyle samo co dla AB=CD | – |
| Od czego liczyć 50 i 61,8% | pędząca: od B do C; prosta: od X do A | – |
| „Kilka pipsów” za poziomem | 5, dla FTS 10; markowanie 15, bo wejście jest dopiero po wyrzucie | wariant 10, dla FTS 5 |
| Drugi test | zamknięcie świecy co najmniej 0,5 × ATR(14) od poziomu, potem ponowne dotknięcie, bez zamknięcia za poziomem | – |
| Jak blisko mają leżeć poziomy w POK | 8 pipsów, tak jak w FTS | 5 pipsów |
| Jak blisko mają leżeć poziomy w reakcji | 5 pipsów | 3 pipsy |
| SSW: skąd wiadomo, że był sygnał | zwrot nie dalej niż 8 pipsów od 127,2% albo 161,8% poprzedniej korekty | – |
| SSW: „odległy” cel | 161,8% fali odjazdu | 3 R |
| XABCD: tolerancja punktu B | 3 p.p. | 5 p.p. |
| Motyl: punkt B | 78,6%, jak w literaturze | – |
| Markowanie: duży korpus | 70% świecy | – |
| Jak długo czekać na punkt D | 100 świec | – |

Godziny z nagrań (8:00–11:00 i 14:30–17:00 w Polsce) to 02:00–05:00 i 08:40–11:00 w Nowym Jorku. Początek o 08:40 zostawia 10 minut po danych z 14:30. Przez 3–4 tygodnie w roku, gdy zegary USA i Europy rozchodzą się o godzinę, okna są przesunięte.

## Sprzeczności w nagraniach i co z nimi robimy
- **Czy 50/61,8% jest konieczne w układach 1:1.** Podstawą jest sama geometria, a wymóg Fibonacciego jest wariantem.
- **Pierwszy czy drugi test, dotknięcie czy zamknięcie świecy.** Wszystkie wersje są wariantami. Rok po roku wygrywa ta, która wcześniej była lepsza.
- **Gartley i zysk do ryzyka 2:1.** Przy D na 78,6%, SL za 88,6% i pierwszym celu w B (61,8%) zysk wynosi najwyżej 1,68 ryzyka. Obie reguły autora naraz wykluczają więc Gartleya. Podstawą strategii 9.8 jest wersja bez progu 2:1, a próg jest wariantem.

## Co wiedzieliśmy przed badaniem
Przed zamrożeniem policzyliśmy tylko, ile zleceń daje każdy wariant. Zysku nikt nie liczył. Na tej podstawie:
- podstawą 9.1, 9.2 i 9.4 jest wersja z większą liczbą zleceń, bo druga nie dałaby 100 transakcji,
- 9.3 nie ma filtra trendu z H4, z tego samego powodu; kierunek daje sam impuls,
- 9.7 gra całą dobę, a same otwarcia giełd są wariantem. Mimo to grozi jej werdykt „Za mało danych”.

Wynik pierwszego badania („brak przewagi” w pokrewnych strategiach Fibonacciego i harmonicznych albo inny) nie był znany tej sesji. Najbardziej prawdopodobny jest brak przewagi: SL ma tu zwykle 5–15 pipsów, więc koszt 2–3 pipsów zabiera na starcie ok. 0,2–0,4R.

## Strategie

### 9.1 OneToOne
**Dlaczego:** Druga fala korekty równa pierwszej ma kończyć cofnięcie, a trend po wybiciu A ma iść dalej.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: 2 ostatnie szczyty i dołki są coraz wyższe (dla short coraz niższe). Sygnał daje H1: korekta pędząca OneToOne: C wybiło A, a CD jest równe AB z dokładnością do 10% (wejście: zlecenie na poziomie, pierwszy test; zysk do ryzyka co najmniej 2:1). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za strefą D. TP: punkt C, ostatni szczyt lub dołek. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Równe fale (OneToOne, AB=CD) H1: wymagane zniesienie 50% lub 61,8% w tym samym miejscu „tak”
3. Równe fale (OneToOne, AB=CD) H1: wejście „po zamknięciu świecy, która dotknęła poziomu i nie zamknęła się za nim”
4. Równe fale (OneToOne, AB=CD) H1: wejście „zlecenie na poziomie, drugi test”
5. Równe fale (OneToOne, AB=CD) H1: SL: ile pipsów za poziomem 10 pipsów
6. interwał sygnału M15
7. godziny 03:00–05:00 i 09:00–11:00

### 9.2 AB=CD
**Dlaczego:** Zygzak o równych falach kończy się w pobliżu połowy albo 61,8% impulsu, czyli tam, gdzie zwykle kończą się korekty.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: 2 ostatnie szczyty i dołki są coraz wyższe (dla short coraz niższe). Sygnał daje H1: korekta prosta AB=CD: C nie wybiło A, a CD jest równe AB z dokładnością do 10% (wejście: po zamknięciu świecy, która dotknęła poziomu i nie zamknęła się za nim; zysk do ryzyka co najmniej 2:1). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za strefą D. TP: punkt C, ostatni szczyt lub dołek. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Równe fale (OneToOne, AB=CD) H1: wymagane zniesienie 50% lub 61,8% w tym samym miejscu „tak”
3. Równe fale (OneToOne, AB=CD) H1: wejście „zlecenie na poziomie, pierwszy test”
4. Równe fale (OneToOne, AB=CD) H1: SL: ile pipsów za poziomem 10 pipsów
5. interwał sygnału M15
6. godziny 03:00–05:00 i 09:00–11:00

### 9.3 Złoty środek (FTS)
**Dlaczego:** Zniesienie całego impulsu i projekcja najmniejszej fali wskazują jedną cenę z dwóch niezależnych pomiarów.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień roboczy w krajach euro (bez świąt TARGET). Sygnał daje H1: zniesienie 61,8% impulsu i 161,8% fali BC leżą najwyżej 8 pipsów od siebie (wejście: po zamknięciu świecy, która dotknęła poziomu i nie zamknęła się za nim; zysk do ryzyka co najmniej 2:1). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–10:00 czasu nowojorskiego. SL: 10 pipsów za dalszym poziomem. TP: połowa na 38,2% korekty od A do D, reszta na 161,8%. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Złoty środek (FTS) H1: wejście „zlecenie na poziomie, pierwszy test”
3. Złoty środek (FTS) H1: największa odległość poziomów 12 pipsów
4. Złoty środek (FTS) H1: SL: ile pipsów za poziomem 5 pipsów
5. interwał sygnału M15

### 9.4 Overbalance
**Dlaczego:** Dopóki cofnięcie nie jest większe niż największa dotychczasowa korekta, trend trwa, a jej granica daje tanie wejście.

**Reguły:** Szukam transakcji tylko wtedy, gdy H4: 2 ostatnie szczyty i dołki są coraz wyższe (dla short coraz niższe). Sygnał daje H1: cofnięcie dochodzi do wielkości największej korekty trendu, w którym było ich co najmniej 2 (wejście: zlecenie na poziomie, pierwszy test; zysk do ryzyka co najmniej 2:1). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za poziomem. TP: punkt C, ostatni szczyt lub dołek. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Overbalance H1: wejście „zlecenie na poziomie, drugi test”
3. Overbalance H1: wymagane zniesienie 50% lub 61,8% w tym samym miejscu „tak”
4. Overbalance H1: SL: ile pipsów za poziomem 10 pipsów
5. Overbalance H1: ile korekt w trendzie co najmniej 3
6. interwał sygnału M15

### 9.5 Pomiar ostatniej korekty (POK)
**Dlaczego:** Zniesienia zewnętrzne dwóch korekt w jednym miejscu mają wskazywać koniec trendu.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień roboczy w krajach euro (bez świąt TARGET). Sygnał daje H1: zniesienia zewnętrzne (127,2% i 161,8%) ostatniej i poprzedniej lub większej korekty leżą najwyżej 8 pipsów od siebie, gram odwrócenie (wejście: zlecenie na poziomie, pierwszy test; zysk do ryzyka co najmniej 2:1). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za dalszym poziomem. TP: koniec ostatniej korekty. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Pomiar ostatniej korekty (POK) H1: poziomy „tylko 161,8%”
3. Pomiar ostatniej korekty (POK) H1: wejście „po zamknięciu świecy, która dotknęła poziomu i nie zamknęła się za nim”
4. Pomiar ostatniej korekty (POK) H1: SL: ile pipsów za poziomem 10 pipsów
5. Pomiar ostatniej korekty (POK) H1: największa odległość poziomów 5 pipsów
6. interwał sygnału M15

### 9.6 Spóźnione wejście (SSW)
**Dlaczego:** Kto nie zdążył na zwrot, dostaje drugą szansę na pierwszej korekcie zamiast gonić cenę.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień roboczy w krajach euro (bez świąt TARGET). Sygnał daje H1: po zwrocie na zniesieniu zewnętrznym 127,2% lub 161,8% cena pierwszy raz cofa się do 61,8% fali odjazdu (wejście: zlecenie na poziomie, pierwszy test; zysk do ryzyka co najmniej 2:1). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za zniesieniem 61,8% albo głębszym. TP: 161,8% fali odjazdu. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Spóźnione wejście (SSW) H1: zniesienie fali odjazdu 50%
3. Spóźnione wejście (SSW) H1: wejście „po zamknięciu świecy, która dotknęła poziomu i nie zamknęła się za nim”
4. Spóźnione wejście (SSW) H1: SL: ile pipsów za poziomem 10 pipsów
5. interwał sygnału M15
6. TP 3 R

### 9.7 Markowanie ceny w AB=CD
**Dlaczego:** Gwałtowny wyrzut ceny do punktu D na otwarciu giełdy ma zbierać zlecenia przed zwrotem.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień roboczy w krajach euro (bez świąt TARGET). Sygnał daje H1: korekta prosta AB=CD: C nie wybiło A, a CD jest równe AB z dokładnością do 10% (wejście: zlecenie na poziomie, pierwszy test; zysk do ryzyka co najmniej 2:1). Potem w ciągu 2 świec M30 musi przyjść M30: świeca o ruchu co najmniej 30 pipsów przeciw transakcji, z korpusem co najmniej 70% (markowanie ceny). Wchodzę przez całą dobę. SL: 15 pipsów za strefą D. TP: punkt C, ostatni szczyt lub dołek. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Markowanie ceny M30: najmniejszy ruch świecy 20 pipsów
3. godziny 02:00–04:30 i 09:30–11:00
4. ważność 4 świece M30

### 9.8 Układy XABCD
**Dlaczego:** Proporcje fal układów harmonicznych wskazują punkt D, w którym korekta ma się skończyć.

**Reguły:** Szukam transakcji tylko wtedy, gdy D: jest dzień roboczy w krajach euro (bez świąt TARGET). Sygnał daje H1: cena dochodzi do punktu D układu Gartley, Nietoperz, Leonardo, Krab lub Motyl (tolerancja punktu B 3 p.p., AB trwa dłużej niż CD) (wejście: zlecenie na poziomie, pierwszy test). Sygnał jest ważny przez 1 świecę H1. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za D, a przy D na 78,6% za 88,6%. TP: połowa w punkcie B, reszta w punkcie C. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Układ XABCD (Gartley, Nietoperz, Leonardo, Krab, Motyl) H1: najmniejszy zysk do ryzyka 2
3. Układ XABCD (Gartley, Nietoperz, Leonardo, Krab, Motyl) H1: fala AB trwa dłużej niż CD „nie”
4. Układ XABCD (Gartley, Nietoperz, Leonardo, Krab, Motyl) H1: tolerancja punktu B 5 p.p.
5. Układ XABCD (Gartley, Nietoperz, Leonardo, Krab, Motyl) H1: SL: ile pipsów za poziomem 10 pipsów
6. interwał sygnału M15

### 9.9 Reakcja na klastrze
**Dlaczego:** Gdy dwa zniesienia wypadają w jednym miejscu, pierwsze dotknięcie ma dać choć krótkie odbicie.

**Reguły:** Szukam transakcji tylko wtedy, gdy H1: 2 ostatnie szczyty i dołki są coraz wyższe (dla short coraz niższe). Sygnał daje M15: zniesienia wewnętrzne dwóch ruchów zakończonych w tym samym punkcie (38,2, 50 lub 61,8%) leżą najwyżej 5 pipsów od siebie (wejście: zlecenie na poziomie, pierwszy test). Sygnał jest ważny przez 1 świecę M15. Wchodzę w godzinach 02:00–05:00 i 08:40–11:00 czasu nowojorskiego. SL: 5 pipsów za dalszym poziomem. TP: 12 pipsów. W piątek o 16:00 czasu nowojorskiego zamykam pozycję. Dla short wszystko działa odwrotnie.

**Warianty:**
1. bez zmian
2. Reakcja na klastrze Fibonacciego M15: TP 8 pipsów
3. Reakcja na klastrze Fibonacciego M15: TP 16 pipsów
4. Reakcja na klastrze Fibonacciego M15: największa odległość poziomów 3 pipsów
5. Reakcja na klastrze Fibonacciego M15: wejście „zlecenie na poziomie, drugi test”
6. Reakcja na klastrze Fibonacciego M15: SL: ile pipsów za poziomem 10 pipsów, TP 16 pipsów

## Aneksy
Brak.
