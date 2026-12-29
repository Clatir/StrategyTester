# Moduł: silnik

Pliki: `src/tester/silnik/`. Ten dokument jest pełnym opisem reguł realizacji. Drugi, wolny silnik (`tests/drugi_silnik.py`) powstał tylko z niego i ze specyfikacji.

## Wejście
**Świece M1** jednej pary: `t` (początek minuty, sekundy UTC), `o h l c`, `zakaz` (minuta bez wejść z powodu złych danych). Ceny są na wykresie bid, chyba że koszty mówią inaczej.

**Zlecenia**, każde z polami:
| Pole | Znaczenie |
|---|---|
| `sygnal` | chwila, w której sygnał stał się znany |
| `gotowe` | chwila, w której spełnił się ostatni warunek; `gotowe >= sygnal`. Dla limitu: od kiedy zlecenie leży na poziomie |
| `wazne_do` | ostatnia chwila, w której wolno wejść (włącznie) |
| `niewazne_od` | od tej chwili zlecenie jest unieważnione (brak = nigdy) |
| `kier` | +1 long, −1 short |
| `limit` | poziom zlecenia limit albo brak = wejście rynkowe |
| `sl_typ`, `sl` | `cena`: poziom na wykresie; `dystans`: odległość od ceny wejścia |
| `tp_typ`, `tp1`, `tp2` | `cena`, `dystans` od wejścia albo `r` (wielokrotność ryzyka); mogą być puste, ale `tp2` tylko razem z `tp1` |
| `udzial1` | część pozycji zamykana na TP1; gdy nie ma TP2, zawsze całość |
| `sl_min`, `sl_max` | najmniejsza i największa odległość SL od ceny wejścia (różnica cen; brak = 0 i nieskończoność). Największa musi być większa od zera i nie mniejsza niż najmniejsza, inaczej zlecenia nie da się utworzyć |
| `tp_min`, `tp_max` | to samo dla TP1 i TP2 |
| `sl_pomin`, `tp_pomin` | 0: poziom spoza granic przesuwa się na granicę; 1: zlecenie przepada |
| `na_zero` | 1: gdy TP1 zamknął część pozycji, od następnej minuty stały SL reszty leży na cenie wejścia, o ile to bliżej ceny niż dotąd. Powód zamknięcia to nadal „SL” |

**Wyjścia strategii** (opcjonalne): stany „warunek wyjścia spełniony” dla long i short oraz poziomy kroczącego SL dla long i short, każdy z chwilą `znane`, od której obowiązuje, do następnego wpisu. Pierwszy wpis przed danymi nie istnieje: wtedy warunek nie jest spełniony, a poziomu nie ma.

**Zarządzanie pozycją** (jedno dla całej strategii, opcjonalne): próg i zapas „SL na cenę wejścia”, próg i udział zamykanej części, odległość kroczącego SL oraz poziomy „za swingiem” dla long i short, każdy z chwilą `znane`. Reguły są niżej, w osobnym rozdziale.

**Trzymanie** (jedno dla całej strategii): liczba dni (domyślnie 5) i zgoda na weekend (domyślnie nie). Ze zgodą na weekend:
- pozycja nie jest zamykana w piątek o 16:00, a limit czasu to podana liczba dni × 24 h,
- wejść można tylko w minucie `t` wcześniejszej niż `koniec danych − limit czasu − 24 h`. Koniec danych to koniec ostatniej minuty (`wiedza_do`). Transakcja ucięta końcem danych wypada z wyniku, a przy długim trzymaniu byłyby to głównie zyskowne,
- swap za weekend jest już w potrójnej środzie, a sam weekend nic nie dolicza.

**Godziny wejść:** lista przedziałów czasu nowojorskiego `[od, do)` w minutach doby. Pusta lista = cała doba. Przedział może przechodzić przez północ (20:00–02:00).

**Dni wejść:** dni kalendarza nowojorskiego w chwili wejścia, a nie sygnału. Pusta lista = wszystkie. Niedziela od 17:00 jest osobnym dniem, tak jak w podziale wyniku. Otwartą pozycję prowadzimy także w pozostałe dni.

## Koszty
- `spread` pary w pipsach, trzy razy większy w minutach 16:45–17:59 NY (początek minuty w `[16:45, 18:00)`).
- Wykres bid: `bid = cena`, `ask = cena + spread`. Wykres mid: po pół spreadu w każdą stronę.
- Poślizg 0,5 pipsa: wejście rynkowe, SL i każde wyjście rynkowe. TP bez poślizgu. Limit bez poślizgu, chyba że przy otwarciu minuty cena jest już na poziomie lub za nim: wtedy to wejście rynkowe i poślizg jest doliczany, ale cena wejścia nigdy nie jest gorsza niż `limit`.
- Swap: 0,5 pipsa za każde przejście 17:00 NY od poniedziałku do piątku, w środę potrójnie. Liczony od części pozycji otwartej w chwili przejścia.
- Long kupuje po ask i zamyka po bid. Short sprzedaje po bid i zamyka po ask.

## Kiedy wolno wejść
Minuta nadaje się do wejścia, gdy jednocześnie:
1. początek minuty mieści się w godzinach i w dniach wejść,
2. nie jest to 16:45–17:59 NY,
3. nie jest to piątek od 16:00 NY,
4. `zakaz` jest wyłączony,
5. minęło co najmniej 60 minut od końca ostatniej luki. Luka to co najmniej 30 brakujących minut otwartego rynku. Rynek jest otwarty od niedzieli 17:00 do piątku 17:00 NY. Koniec luki to początek pierwszej minuty po niej. Początek danych nie jest końcem luki. Święta liczą się jak otwarty rynek.

## Szukanie wejścia
Przeglądamy minuty od pierwszej z `t >= sygnal`, dopóki `t <= wazne_do` i `t < niewazne_od`. Wejść wolno od `t >= gotowe`. O powodzie odrzucenia decyduje to, co stało się pierwsze:
- „wygasło”: minął `wazne_do` albo skończyły się dane,
- „unieważnione”: nadeszło `niewazne_od`, a `niewazne_od <= wazne_do`,
- „SL przed wejściem” lub „TP przed wejściem”: poniżej. Gdy oba w jednej minucie, powodem jest SL.

**Unieważnienie przez cenę.** Liczy się też minuta, w której wejście było zabronione. Dotyczy tylko poziomów typu `cena`. Zlecenie przepada, gdy w którejkolwiek minucie z `t >= sygnal`, wcześniejszej niż minuta wejścia, cena zamknięcia transakcji (bid dla long, ask dla short) dotknęła SL albo TP1. Tak samo dla wejścia rynkowego i limitu.

**Minuta nadająca się do wejścia:**
- rynkowe: wejście na otwarciu po `ask + poślizg` (long) lub `bid − poślizg` (short),
- limit long: gdy `ask` w minucie zszedł do poziomu (`low + spread <= limit` na wykresie bid), wejście po niższej z cen: `limit` albo `ask` na otwarciu + poślizg. Short odwrotnie: `bid high >= limit`, wejście po wyższej z cen: `limit` albo `bid` na otwarciu − poślizg. Koszt poślizgu wejścia limitem to różnica między ceną wejścia a ceną na otwarciu, gdy wejście wypadło gorzej niż otwarcie, a w pozostałych przypadkach zero. Bez dotknięcia czekamy dalej.

**Warunki w chwili wejścia.** Jeśli któryś nie jest spełniony, zlecenie przepada. Gdy jest ich kilka, powodem jest pierwszy z listy:
- cena zamknięcia transakcji na otwarciu tej minuty nie przekroczyła SL (long: `bid_open > SL`, short: `ask_open < SL`), a sam SL leży po stronie straty względem ceny wejścia: `kier × (wejście − SL) > 0`,
- odległość SL od ceny wejścia mieści się w `sl_min`–`sl_max` albo daje się do nich przesunąć (niżej: „Granice SL i TP”),
- TP1 leży po stronie zysku względem ceny wejścia, a TP2 dalej niż TP1 (powód dla tego punktu i pierwszego: „cena za SL lub TP”). TP2 bez TP1 jest błędem i zlecenia nie da się utworzyć,
- odległości TP1 i TP2 od ceny wejścia mieszczą się w `tp_min`–`tp_max` albo dają się do nich przesunąć,
- stan „warunek wyjścia spełniony”, znany w chwili `t`, jest wyłączony,
- poziom kroczącego SL, znany w chwili `t`, nie jest przekroczony na otwarciu i leży po stronie straty względem ceny wejścia, tak samo jak SL (powód dla tych dwóch punktów: „warunek wyjścia już spełniony”).

**Granice SL i TP.** Liczą się w chwili wejścia, od prawdziwej ceny wejścia (ze spreadem i poślizgiem). Odległość równa granicy jest w granicach.
- `sl_pomin = 1` i odległość SL poza granicami: zlecenie przepada, powód „SL lub TP poza granicami”. Tak samo `tp_pomin = 1`, gdy poza granicami jest TP1 albo TP2.
- W przeciwnym razie poziom przesuwa się dokładnie na bliższą z przekroczonych granic. Ryzyko, czyli 1R, liczy się od przesuniętego SL, także dla TP typu `r`. TP typu `r` najpierw powstaje z tego ryzyka, a dopiero potem przechodzi przez własne granice.
- SL typu `cena` musi być nieprzekroczony na otwarciu **przed** przesunięciem: sygnał, którego poziom już padł, nie wraca do gry dzięki szerszemu SL. SL typu `dystans` przed przesunięciem nie jest sprawdzany. Zaraz po przesunięciu, przed TP, cały pierwszy warunek z listy obowiązuje każdy typ, a przesunięty SL musi leżeć dalej od ceny wejścia niż spread tej minuty: bliższy byłby przebity już w chwili wejścia, także gdy zlecenie limit wypełnia się później niż na otwarciu. Powód obu: „cena za SL lub TP”.
- Warunki „TP1 po stronie zysku” i „TP2 dalej niż TP1” dotyczą poziomów sprzed przesunięcia. Gdy po przesunięciu TP2 nie leży dalej niż TP1, TP2 znika i całość zamyka się na TP1.
- Bez TP jego granice nic nie znaczą. Unieważnienie przez cenę przed wejściem, kroczący SL i `na_zero` działają na poziomach, jakie podała strategia; granice ich nie dotyczą, więc kroczący SL może być bliżej niż `sl_min`. W wyniku `sl`, `tp1` i `tp2` są już po przesunięciu.

## Jedna pozycja naraz
Dla każdego zlecenia minuta wejścia jest liczona niezależnie. Potem zlecenia idą w kolejności: minuta wejścia, `gotowe`, kolejność na liście. Zlecenie, którego minuta wejścia nie jest późniejsza niż minuta zamknięcia poprzedniej transakcji, przepada. Wyjątek: gdy poprzednia zamknęła się na **otwarciu** minuty (sygnał wyjścia, luka przez SL, weekend, limit czasu), nowa może wejść w tej samej minucie. Bez tego strategie, które odwracają pozycję, traciły zlecenia.

## Prowadzenie pozycji
Kolejne minuty, od minuty wejścia włącznie. W każdej, w tej kolejności:
1. **Swap**, jeśli między poprzednią minutą a tą minęła 17:00 NY (nie dotyczy minuty wejścia). Jeśli minęło kilka dób, każda się liczy: poniedziałek, wtorek, czwartek, piątek po 1, środa 3, sobota i niedziela 0.
2. **SL na otwarciu** (nie dotyczy minuty wejścia): cena zamknięcia na otwarciu jest na SL lub za nim → zamknięcie po cenie otwarcia z poślizgiem. SL to bliższy cenie z dwóch poziomów: stałego i kroczącego znanego w chwili `t`. Powód „SL”, a gdy bliższy jest kroczący, „SL kroczący”. Kroczący poziom może się cofnąć albo zniknąć z kolejnym wpisem.
3. **Wyjście o czasie** (nie dotyczy minuty wejścia), po cenie otwarcia z poślizgiem, gdy: `t` jest równe lub późniejsze niż piątek 16:00 NY tygodnia wejścia („weekend”, tylko bez zgody na weekend), `t >= wejście + liczba dni × 24 h` („czas”; bez zgody na weekend i przy 5 dniach ten limit nigdy nie zadziała pierwszy, zostaje jako zabezpieczenie), albo stan „warunek wyjścia spełniony” znany w chwili `t` jest włączony („sygnał wyjścia”). Kolejność powodów jak na tej liście.
4. **SL w środku minuty:** cena zamknięcia dotknęła SL → zamknięcie całej pozostałej pozycji na poziomie SL z poślizgiem. Jeśli w tej samej minucie był też TP, liczy się tylko SL.
5. **TP:** cena zamknięcia dotknęła TP1 → zamknięcie `udzial1` dokładnie po TP1. Potem, także w tej samej minucie, TP2 → zamknięcie reszty. Lepsza cena przy luce nie jest liczona. W minucie wejścia limitem TP się nie liczy, bo nie wiadomo, czy był po wejściu (tak samo, gdy limit wypełnił się już na otwarciu: ostrożniej).

## Zarządzanie pozycją
Bez niego obowiązuje dokładnie to, co wyżej. Dotyczy tylko otwartej pozycji: wejścia, granic SL i TP ani odrzuceń nie zmienia.

`ryzyko = |cena wejścia − pierwszy SL|`, już po granicach, i nie zmienia się do końca. Zysk liczy się po stronie zamknięcia (long: bid, short: ask) od prawdziwej ceny wejścia. „Po 1” znaczy: zysk doszedł do 1 × ryzyko.

| Część | Ustawienia | Co robi |
|---|---|---|
| zamknięcie części | próg w × ryzyko, udział większy od 0 i mniejszy od 1 | raz zamyka podany udział tego, co jest jeszcze otwarte, dokładnie po cenie progu |
| SL na cenę wejścia | próg w × ryzyko, zapas w pipsach | raz przesuwa SL na cenę wejścia + zapas po stronie zysku |
| kroczący × ryzyko | odległość w × ryzyko | SL idzie za najlepszą ceną w tej odległości, dopiero gdy zysk do niej dojdzie |
| za swingiem | poziomy z chwilą `znane` | SL przechodzi na nowy poziom, gdy jest bliższy ceny |

**Kolejność w minucie** (uzupełnia listę z „Prowadzenie pozycji”):
1. Swap za minioną noc, tylko od otwartej części.
2. Poziomy „za swingiem” znane najpóźniej na otwarciu tej minuty. Gdy po brakujących minutach jest ich kilka, zostaje najbliższy ceny. Poziom, który jest już za ceną, zamyka pozycję po otwarciu. Liczą się tylko poziomy poznane **po** otwarciu minuty wejścia.
3. SL na otwarciu: cała reszta po cenie otwarcia z poślizgiem.
4. Weekend, limit dni, sygnał wyjścia: cała reszta.
5. SL w środku minuty: cała reszta po cenie SL z poślizgiem. W tej minucie nie liczy się wtedy ani część, ani TP, ani przesunięcie SL.
6. Bez SL w tej minucie: część na swoim progu, TP1 i TP2, w kolejności od najbliższego poziomu, a na równi najpierw część. Dokładne ceny, bez poślizgu.
7. Koniec minuty: „SL na cenę wejścia” i kroczący × ryzyko, z najlepszej ceny tej minuty. **Nowy SL działa od następnej minuty.** Jeśli ona otworzy się już za nim, zamknięcie jest po jej otwarciu.

**Skutki:**
- W minucie wejścia zleceniem oczekującym nie liczy się część, próg ani kroczący, tak samo jak TP. SL się liczy.
- SL tylko się zbliża. Nowy poziom zastępuje stary, gdy jest bliższy ceny o więcej niż tolerancja. Kroczący × ryzyko przesuwa go dopiero wtedy, gdy nowy poziom jest co najmniej na cenie wejścia.
- Gdy działa kilka SL (pierwszy, na cenie wejścia, nasz kroczący, kroczący z wyjść strategii), wygrywa najbliższy ceny. Kroczący z wyjść strategii może się cofać jak dotąd, ale nie dalej niż pozostałe.
- Powód zamknięcia mówi, który SL wygrał: „SL”, „SL na cenie wejścia”, a dla kroczącego i „za swingiem” „SL kroczący”.
- Część, której próg leży dalej niż ostatni TP, nigdy się nie zdarza. Na równi z TP liczy się najpierw część.
- Zapas większy niż próg może postawić SL za ceną. Pozycja zamyka się wtedy na następnym otwarciu po cenie rynku, chyba że cena zdążyła uciec dalej niż ten SL.
- Gdy dwa SL stają na tym samym poziomie, powód daje ten, który jest wcześniej w kolejności minuty: TP1 z `na_zero`, potem „SL na cenie wejścia”, potem kroczący.
- Każdy udział liczy się od tego, co jest otwarte: 50% po 1 × ryzyko i `udzial1` = 0,5 dają 50%, 25% i 25%, niezależnie od kolejności. `na_zero` zleceń działa jak dotąd, z powodem „SL”.
- Spread i poślizg liczą się od zamykanego udziału, swap od reszty. Jedna transakcja to nadal jeden wynik R.
- Wynik podaje minutę i cenę zamkniętej części (`czesc_t` = 0, gdy jej nie było). `sl` to zawsze pierwszy SL.

Losowe wejścia mają to samo zarządzanie. Progi liczą się od ryzyka danej losowej transakcji, a poziomy „za swingiem” są z miejsca, w które trafiła.

## Koniec danych
Gdy dane kończą się przed zamknięciem transakcji, nie ma jej w wynikach, a późniejsze zlecenia przepadają jako „pozycja już otwarta”. Silnik podaje tylko chwilę jej wejścia (`otwarta_od`).

## Wynik
`R = suma(udział × (cena zamknięcia − cena wejścia) × kier) / ryzyko − swap / ryzyko`, gdzie `ryzyko = |cena wejścia − początkowy SL|`.
`wyjście` to cena ostatniego zamknięcia, a `wyjście 1` cena i minuta TP1, gdy zamknął tylko część.
Osobno podajemy koszt w R, zawsze dodatni: spread (połowa spreadu z minuty wejścia i z minuty każdego wyjścia, razy zamykana część), poślizg i swap.
Oznaczenie „przez lukę”: w czasie trwania pozycji, po minucie wejścia i do minuty zamknięcia włącznie, wystąpiła luka co najmniej 30 minut otwartego rynku.

Na wykresie bid long zamykany w 16:45–17:59 nie płaci potrójnego spreadu, bo świece bid już go zawierają, a short płaci go w całości. W tym oknie „wynik + koszty” nie musi więc równać się wynikowi bez kosztów.

## Dostęp do prawdziwych cen
Silnik odmawia liczenia bez trwającego wpisu w liczniku prób z tymi samymi zasadami, kosztami, parą i zakresem (`BezLicznika`) i po wejściu w sejf bez przepustki (`SejfZamkniety`).

## Tryb kontrolny
`konflikt="losowo"`: gdy w jednej minucie są i SL, i TP1, rozstrzyga rzut monetą. Gdy wypada zysk, część z zarządzania i TP1 zamykają swoje udziały, a reszta pozycji kończy na SL. Tylko do testu kontrolnego 2.1 (losowe wejścia mają dawać 0R). Wszędzie indziej, także w porównaniu z losowymi strategiami, konflikt to strata.

## Pułapki
- Ceny i czasy porównuj na tablicach float64 i int64. Poziomy porównuj z tolerancją 1e-9, żeby `1.1 + 0.0001` dotykało `1.1001`.
- Nie dodawaj do silnika wiedzy o klockach. Zna tylko zlecenia i stany wyjścia.
