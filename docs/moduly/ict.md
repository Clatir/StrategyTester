# Moduł: modele ICT (nurt „Płynność i struktura”)

Reguły klocków `otwarcie`, `cisd`, `breaker`, `ote` i rozszerzeń `wymiatanie`, `luka` (D24, wersja 1.3.0). Według tego opisu powstają dwie niezależne wersje: kod w `klocki/` i `tests/drugie_ict.py`. Porównanie objęło 129 536 zdarzeń na M5–H4, bez różnic poza jednym układem opisanym przy `wymiatanie`; `zrodlo: swing` i `powrot: nastepny_dzien` to stare reguły i druga wersja ich nie ma. Niejasność poprawiamy tutaj, a nie w jednej z wersji. Skąd modele i czego nie obejmują: `docs/przeglad.md`.

Kod: `klocki/plynnosc.py` (podstawa, `wymiatanie`, `luka`), `klocki/ict_sesje.py` (`otwarcie`, `cisd`), `klocki/ict_strefy.py` (`breaker`, `ote`).

## Zasady wspólne
- Opis jest dla long, short lustrzanie. Godziny w `America/New_York`.
- „Za” poziomem = 0,1 × ATR(14) interwału klocka (`BUFOR`). ATR z D pochodzi z ostatniej zamkniętej doby.
- Minuty 16:45–18:00 NY nie tworzą szczytów ani dołków i nie wypełniają zleceń na poziomie. Pozostałe minuty to „spokojne”.
- Zlecenie na poziomie: poziom i kontekst muszą być znane przed początkiem minuty dotknięcia. `known_at` zdarzenia = koniec tej minuty.
- Żaden warunek nie korzysta ze świecy przed jej zamknięciem.

Nurt wszystkich: „Płynność i struktura (ICT)”.

## Wspólne parametry
| Klucz | Domyślnie | Zakres | Uwagi |
|---|---|---|---|
| `min_sl` | 10 | 0–200 pipsów | istniejący `MIN_SL` |
| `cel` | `ryzyko` | `ryzyko`, `plynnosc` | jak w `struktura`, przez `z_celem` |
| `min_rr` | 2 | 0,5–20, krok 0,5 | tylko z `plynnosc` |

## `otwarcie`: „Fałszywy ruch od otwarcia (Judas swing)”
Role: kontekst, sygnał, potwierdzenie. TP 2R (bez `cel`: w plikach służy jako kontekst).

| Klucz | Domyślnie | Zakres |
|---|---|---|
| `od` | `polnoc` | `polnoc` (00:00), `0830` |
| `min_odejscie` | 0,15 × ATR(14) D | 0,02–2, krok 0,01 |
| `maks_odejscie` | 0,5 × ATR(14) D | 0,05–5, krok 0,05 |
| `godzin` | 5 | 1–12 |
| `sesja` | `nie` | `nie`, `tak` |
| `min_sl` | 10 | wspólny |

**Algorytm.** O = `open` pierwszej M1 od wybranej godziny, spóźnionej najwyżej o 5 minut; inaczej w tym dniu nie ma zdarzenia. Od tej minuty (włącznie) szukaj pierwszej spokojnej minuty, która odeszła od O o co najmniej `min_odejscie`. Jej strona wyznacza jedyny kierunek dnia (pod O → long). Gdy jedna minuta spełnia obie strony, dnia nie ma. Potem: pierwsza świeca interwału, która zamyka się po właściwej stronie O (ściśle, `EPS`), najpóźniej `godzin` po otwarciu. Gdy wcześniej ruch przekroczył `maks_odejscie`, dnia nie ma. `sesja: tak`: skrajny punkt do chwili zamknięcia leży ściśle za skrajem zakresu Asia (przy `0830`: Londynu).
**Doprecyzowanie.** Minuta otwarcia najpóźniej 00:05 (08:35), a `godzin` biegnie od pełnej godziny. Powrót liczy się najpóźniej o 16:45, bo potem są minuty szerokiego spreadu, a o 17:00 zdarzenie i tak wygasa; na D klocek nic nie daje. `maks_odejscie` obejmuje też świecę powrotu, a świeca z fałszywym ruchem może być świecą powrotu. Przy `sesja: tak` decyduje pierwszy powrót; sesja krótsza niż 120 minut nie daje zdarzenia.
**Zdarzenie.** `znane` = zamknięcie świecy powrotu; strefa [skraj, O]; SL za skrajem; `niewazne` = pierwsze zamknięcie za skrajem, najpóźniej 17:00 NY. Punkty: otwarcie, skraj, powrót.
**Pułapki.** (1) „Pierwsza strona” ocenia się na bieżąco, nie po dniu. (2) Skraj to najniższa cena do zamknięcia powrotu, nie do końca sesji. (3) O jest znane po zamknięciu swojej minuty. (4) ATR z doby zamkniętej przed otwarciem. (5) Zmiana czasu: godzina liczona zegarem NY.

## `cisd`: „Zmiana stanu dostawy ceny (CISD)”
Role: sygnał, potwierdzenie, kontekst.

| Klucz | Domyślnie | Zakres |
|---|---|---|
| `poziom` | `pierwsza` | `pierwsza`, `ostatnia` świeca serii |
| `min_serii` | 1 | 1–10 |
| `okno` | 24 świece | 2–200 |
| `korpus` | 0 × ATR(14) | 0–5, krok 0,1 |
| `wejscie` | `zamkniecie` | `zamkniecie`, `poziom` (limit) |
| `waznosc` | 24 świece | 1–500, tylko z `poziom` |
| `min_sl`, `cel`, `min_rr` | wspólne | |

**Algorytm** dla każdej świecy i, tylko z danych do i:
1. e = świeca z najniższym dołkiem bez minut szerokiego spreadu z ostatnich `okno` świec (i − `okno` … i); z równych ostatnia.
2. Koniec serii r1 = e, gdy e jest spadkowa; inaczej e − 1, gdy ta jest spadkowa; inaczej brak układu.
3. Początek r0: cofaj się, dopóki świece są spadkowe i następują bez przerwy. Świeca z `c = o`, brakująca świeca, weekend i świeca złożona z samych minut 16:45–18:00 kończą serię.
4. Długość ≥ `min_serii`. Poziom P = `open` świecy r0 (albo r1).
5. Zdarzenie, gdy i > r1, i jest wzrostowa, `c[i]` > P, korpus ≥ `korpus` × ATR(14) z i − 1 i żadna świeca z (r1, i) nie zamknęła się nad P.

**Zdarzenie.** `zamkniecie`: `znane` = zamknięcie i, strefa [dołek, P], ważne 120 świec. `poziom`: limit P, `znane` = koniec minuty dotknięcia (`powroty`). SL za dołkiem. `niewazne` = zamknięcie za dołkiem. Jako kontekst liczy się sam kierunek, bez strefy, tak jak w `struktura`: luka powstała po sygnale leży zwykle nad P.
**Doprecyzowanie.** e − 1 musi być bezpośrednio przed e. Świeca z samych minut 16:45–18:00 nie daje sygnału, ale jej zamknięcie nad P liczy się jako pierwsze. Bez ATR(14) z i − 1 nie ma zdarzenia, także przy `korpus: 0`. Gdy dołek wypadnie z `okno`, kolejny dołek po tej samej serii daje nowy sygnał z bliższym SL.
**Pułapki.** (1) Dołek z danych do i, nigdy z potwierdzonego później swingu. (2) Nowy, niższy dołek po sygnale tworzy nowy układ i nie może zmienić starego. (3) Bez wymiecenia w kontekście sygnał jest bardzo częsty; tak trzeba napisać w podpowiedzi.

## `breaker`: „Breaker po wymieceniu, z luką (Unicorn)”
Role: sygnał, kontekst.

| Klucz | Domyślnie | Zakres |
|---|---|---|
| `luka` | `tak` | `tak` (Unicorn), `nie` |
| `swieca` | `przeciwna` | `przeciwna` (wzrostowa dla long), `z_ruchem` (spadkowa) |
| `okno` | 24 świece | 2–200 |
| `korpus` | 1 × ATR(14) | 0–5 |
| `swing` | 5 | jak `SWING` |
| `wejscie` | `krawedz` | `krawedz`, `srodek` |
| `sl` | `dolek` | `dolek` (za L2), `blok` |
| `waznosc` | 48 świec | 1–500 |
| `min_sl`, `cel`, `min_rr` | wspólne | |

**Algorytm.** `przelamania_rynku` z `okno` daje przełamanie b, szczyt H (świeca j), dołek L2 (świeca e).
1. L1 = ostatni swing dołka o świecy < j, potwierdzony przed minutą L2. Wymagane L2 < L1.
2. Breaker = najbliższa H świeca wybranego koloru spośród j − 5 … j; wysokość ≤ `MAKS_BLOK` × ATR(14); `c[b]` nad jej szczytem.
3. `luka: tak`: pierwsza luka w górę, której pierwsza świeca nie jest wcześniejsza niż e, trzecia zamyka się najpóźniej w b + 1 i która ma z breakerem część wspólną o dodatniej wysokości. Strefa = ta część. Progi luki jak w `blok`: korpus środkowej świecy ≥ `korpus`, wysokość ≥ 0,25 × ATR(14). Zamknięcie za luką przed b jej nie kasuje.
4. `znany` = późniejsze z: zamknięcie b, zamknięcie trzeciej świecy luki. Gdy świeca b + 1 kończy lukę i sama dotknęła strefy, zdarzenia nie ma (jak w `blok`). Świeca b i wcześniejsze przechodzą przez strefę z natury.
5. Dalej `powroty`: limit, unieważnienie, `min_sl`. `waznosc` liczy się od `znany`. SL `blok` idzie za cały breaker, a unieważnienie liczy się od dolnej krawędzi strefy. ATR: do wysokości breakera ze świecy b, do SL ze świecy, od której strefa jest znana.

**Pułapki.** (1) L1 i H potwierdzone przed L2, inaczej kolejność L1 → H → L2 widać dopiero później. (2) Strefa nie działa przed zamknięciem trzeciej świecy luki. (3) Nowsza luka nie zmienia już ogłoszonej strefy.

## `ote`: „Głębokie cofnięcie po zmianie struktury (OTE)”
Role: sygnał, kontekst.

| Klucz | Domyślnie | Zakres |
|---|---|---|
| `poziom` | 70,5% | 50–90, krok 0,5 |
| `okno` | 24 świece | 2–200 |
| `korpus` | 1 × ATR(14) | 0–5 |
| `swing` | 5 | jak `SWING` |
| `waznosc` | 24 świece od przełamania | 1–500 |
| `cel` | `ruch` | `ruch`, `ryzyko`, `plynnosc` |
| `odch` | 0 × ruch | 0–2, krok 0,01; tylko z `ruch` |
| `min_sl`, `min_rr` | wspólne | |

**Algorytm.** `przelamania_rynku` z `okno` daje b i L. Od zamknięcia b idź po spokojnych minutach. W = najwyższa cena od minuty L (bez niej) do końca **poprzedniej** minuty. Poziom F = W − `poziom`% × (W − L). Gdy dołek minuty ≤ F: zdarzenie z `limit` = F. Inaczej dołącz szczyt minuty do W i idź dalej. Najwyżej jedno zdarzenie na przełamanie. Gdy po L nie było jeszcze spokojnej minuty, nie ma W ani zlecenia. ATR do SL jest ze świecy b.
**Zdarzenie.** `znane` = koniec minuty dotknięcia; strefa od 79% do 62% (poszerzona do F); SL za L; TP = W + `odch` × (W − L). `niewazne` i koniec czekania: zamknięcie za L albo `waznosc`.
**Pułapki.** (1) **Najważniejsza:** W nie może obejmować minuty dotknięcia ani późniejszych. Rysunek fibo „od dołka do szczytu” z gotowego wykresu zna szczyt, którego wtedy nie było widać. (2) Minuta z nowym szczytem i dotknięciem naraz: obowiązuje F sprzed minuty. (3) Wszystkie sztuczne minuty strażnika muszą dać to samo F. Czwarta najpierw robi nowy szczyt, a potem dotyka poziomu; bez niej strażnik przepuszczał W liczone razem z minutą dotknięcia.

## Rozszerzenia `wymiatanie`
- **`zrodlo`**, dwie nowe wartości:
  - `londyn`: skraje 02:00–05:00 NY, min. 120 minut z danymi, znane o 05:00, działa do 17:00. Uogólnić `zakres_sesji` o parametry od/do.
  - `tydzien`: skraje dób poprzedniego tygodnia FX bez minut szerokiego spreadu (min. 3 doby), znane od niedzieli 17:00 NY **z kalendarza**, działa do piątku 17:00.
- **Nowe parametry** (`dodany=True`):

| Klucz | Domyślnie | Zakres |
|---|---|---|
| `cel` | `ryzyko` | `ryzyko`, `zakres` (druga strona tego samego zakresu) |
| `odch` | 0 × wysokość zakresu | −0,5…4, krok 0,5 |
| `min_rr` | 1 × ryzyko | 0,5–20, krok 0,5 |

`zakres`: TP = druga strona + `odch` × wysokość (−0,5 = połowa, 1 = jedno odchylenie). Warunki w chwili `znane`: druga strona nietknięta od powstania poziomu (`_koniec_poziomu`), TP co najmniej `min_rr` × ryzyko od ceny powrotu. Inaczej brak zdarzenia i wpis w `pominiete`. `sprawdz`: ze `swing` błąd, bo pojedynczy swing nie ma drugiej strony.
**Doprecyzowanie.** „Nietknięta” znaczy, że cena nie wyszła za nią (ściśle, `EPS`); dotknięcie co do punktu nie przeszkadza, a minuta powrotu jeszcze się liczy. Przy `odch` innym niż 0 nietknięta ma być druga strona, nie sam cel. `tydzien`: doba liczy się, gdy ma choć jedną spokojną minutę, a przy `powrot: cena` powrót jest najpóźniej 24 godziny po przebiciu, jak przy `swing`. „Obie strony naraz” porównuje świecę powrotu z drugą stroną znaną **na jej otwarciu**. Świeca H4 21–01 zaczyna się przed końcem Azji, więc jest to Azja z poprzedniego dnia. Druga wersja robi to inaczej i jej test ten układ (`asia` i poziomy H1 na H4) pomija.
**Pułapki.** Piątek świąteczny: koniec tygodnia brany z ostatniej doby w danych byłby znany w innej chwili po ucięciu, dlatego chwila pochodzi z kalendarza. Ten sam indeks poziomu dla obu stron (dziś zawsze równe poza `swing`).

## Rozszerzenia `luka`
- **`powstanie`** (`dodany=True`): `zawsze`, `sb`, `sb_pierwsza`. Okna 3–4, 10–11, 14–15 NY: środkowa świeca zaczyna się nie wcześniej niż okno, trzecia zamyka się najpóźniej z jego końcem. „Pierwsza” liczona osobno na okno i stronę, w kolejności zamknięcia trzeciej świecy i tylko spośród luk, które spełniają progi. Tylko ze zwykłą luką.
- **`wejscie: przebicie`**: zdarzenie na zamknięciu, które odwróciło lukę; korpus tej świecy w stronę transakcji ≥ `korpus` × ATR(14) z końca świecy przed nią. Świeca za słaba albo złożona z samych minut 16:45–18:00 zużywa lukę i nie daje sygnału. Tylko z odwróconą luką.
- **`cel`, `min_rr`** (`dodany=True`): jak w `struktura`.

**`korpus: 0`** w każdym klocku znaczy „bez wymagania”: świeca z zamknięciem równym otwarciu też wystarcza.

## Odciski
Nowe wartości w `opcje` nie zmieniają odcisków. Nowe parametry mają `dodany=True`, więc przy wartości domyślnej znikają z definicji. Potrzebny test na wszystkich plikach z `strategie/`.

## Przykłady ręczne
Ceny w pipsach ponad 1,1000, świece `o h l c`. Przed układem 14 świec o wysokości 20, żeby ATR(14) ≈ 20; `min_sl: 0`.

**`cisd`** (`korpus: 0`): `45 51 44 50`, `50 52 40 42`, `42 44 30 32`, `32 33 20 24`, `24 38 22 36`, `36 55 35 53`.
- `pierwsza`: poziom 50, zdarzenie na zamknięciu 6. świecy (53 > 50), SL = 20 − 0,1 × ATR.
- `ostatnia`: poziom 32, zdarzenie już na 5. świecy (36).
- `min_serii: 4`: nic. Szósta świeca z zamknięciem 49 i szczytem 55: nic (knot się nie liczy).
- `wejscie: poziom`, następna świeca schodzi do 48: limit 50.

**`breaker`**: `60 62 55 57`, `57 58 45 47`, `47 48 30 33` (L1 = 30), `33 44 32 43`, `43 55 40 54`, `54 70 52 68` (H = 70), `68 69 50 52`, `52 53 33 35`, `35 36 20 24` (L2 = 20), `24 45 23 44`, `44 74 43 73` (MSS), `73 85 71 83`, `83 84 69 75`.
- Breaker [52, 70], luka [45, 71], strefa [52, 70], znana po 12. świecy. 13. świeca dotyka 70: limit 70, SL = 20 − 0,1 × ATR.
- `z_ruchem`: świeca 3, [30, 48]. Pierwsza luka ma z nią część wspólną [36, 43], znaną już po 11. świecy: limit 43.
- L2 = 31 (nad L1): nic. 12. świeca z dołkiem 69: strefa dotknięta, zanim była znana, nic.

**`ote`**: te same świece do MSS. Na zamknięciu 11. świecy W = 74, F = 74 − 0,705 × 54 = 35,93.
- 12. świeca ma szczyt 85: F = 85 − 0,705 × 65 = 39,175. Pierwsza minuta z dołkiem ≤ 39,175: limit 39,175, TP 85.
- Jedna minuta ze szczytem 90 i dołkiem 39: limit nadal 39,175, TP nadal 85.
- `odch: 0.27`: TP = 85 + 0,27 × 65 = 102,55.

**`otwarcie`**: otwarcie o 00:00 = 100, ATR(14) D = 60 (progi 9 i 30 pipsów).
- 02:10 dołek 88, M5 z 02:35 zamyka się na 101: long, znane 02:35, strefa [88, 100].
- Wcześniej, o 01:00, szczyt 110: pierwszą stroną jest góra, więc long tego dnia nie ma.
- Dołek 69: nic. Powrót o 05:05: nic. Zmiana czasu w marcu i listopadzie: ta sama godzina NY.

**`wymiatanie`, `cel: zakres`**: świeca H4 21–01 ma szczyt 60 i dołek 20; świeca 01–05 ma dołek 14, szczyt 45, zamknięcie 25.
- Znane 05:00, TP 60. `odch: -0.5` → 40, `odch: 1` → 100.
- Świeca 01–05 ze szczytem 61: nic. `min_rr: 3`: nic.
- `tydzien`: piątek bez danych (święto) nie przesuwa chwili znania; tydzień z 2 dobami danych nie daje poziomu.

**`luka.powstanie: sb`**: M5 od 09:55, 10:00, 10:05 liczy się; od 10:50, 10:55, 11:00 nie (trzecia zamyka się 11:05). `sb_pierwsza`: druga luka tej samej strony w oknie nic nie daje, pierwsza przeciwnej strony daje.

**`luka.wejscie: przebicie`**: zamknięcie za luką z korpusem 0,9 × ATR: nic; 1,0 × ATR: zdarzenie na tym zamknięciu, bez limitu.
