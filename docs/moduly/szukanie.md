# Moduł: szukanie (ekran „Automat”)

Pliki: `src/tester/szukanie/` (plan, przesiew, wybór), `web/szukania.py` i `web/szukanie_api.py` (kolejka i API), `static/js/ekrany/automat*.js`. Wspólne typy: `szukanie/umowa.py`.

## Zasada
Program sam układa konfiguracje i liczy wszystkie na wcześniejszych latach (**przesiew**). Najwyżej kilka najlepszych (**finaliści**) przechodzi zwykły pełny test na późniejszych latach (**sprawdzian**). Werdykt wydaje ten sam kod, który ocenia każdy test. Podział lat ustala reguła (`umowa.podziel_lata`), a nie użytkownik. Sejf nie jest otwierany.

## Słowa
`MIARA` = `{"n": int, "srednia": R, "dol": R, "gora": R, "trafnosc": 0–1}`. Przedział jest jak wszędzie w programie (`statystyka.UFNOSC`). Trafność nigdy nie stoi sama.

## Umowa między Pythonem a ekranem
Pola `strategie`, `pary`, `od`, `do`, `koszty`, `ziarno` mają ten sam zapis i tę samą kontrolę co w zwykłym teście (`web/testy.przygotuj`). Czas: sekundy UTC albo dni ISO, tak jak tam.

`ZLECENIE` (POST): `{"strategie": [id] | "wszystkie", "szablon": id, "osie": {klucz osi: [numery wartości]} | null, "limit": {"konfiguracje": int, "minuty": int | null}, "pary": [...] | null, "pary_osobno": bool, "od", "do", "koszty", "ziarno", "finalistow": 1–5}`. Brak pola = domyślne z `GET /api/szukanie`.

| Zapytanie | Odpowiedź |
|---|---|
| `GET /api/szukanie` | `{"szablony": [{"id", "nazwa", "opis", "wlasny": bool}], "domyslne": ZLECENIE, "limity": {"konfiguracje": [500, 2000], "maks": 5000}, "pozycje": [POZYCJA], "nieczytelne": [...]}`, najnowsze na końcu. Własny szablon ma też `zlecenie`, a `nieczytelne` to uszkodzone pliki przeszukiwań |
| `POST /api/szukanie/podglad` | `{"konfiguracji", "mozliwych", "nowych_prob", "sekund", "lata": {"przesiew": [od, do], "sprawdzian": [od, do]}, "ostrzezenia": [str], "osie": [{"klucz", "nazwa", "grupa", "wartosci": [str], "domyslnie": bool}]}`; `osie` tylko dla jednej strategii, inaczej `[]`. `domyslnie: false`: szablon jej nie rusza, ale użytkownik może ją włączyć. Zła wartość to błąd 422, który też ma `osie` |
| `POST /api/szukanie` | `{"id": str}` |
| `POST /api/szukanie/{id}/wstrzymaj`, `/wznow`, `/ukryj` | `{"ok": true}` |
| `DELETE /api/szukanie/{id}` | tylko pozycja, która jeszcze nie ruszyła |
| `GET /api/szukanie/{id}` | WYNIK, a przed końcem `{"pozycja": POZYCJA}` |
| `GET /api/szukanie/{id}/konfiguracje.csv` | plik |
| `POST /api/szukanie/{id}/zapisz-strategie` z `{"nr"}` | `{"id": id strategii}` |
| `POST /api/szukanie/szablony` z `{"nazwa", "zlecenie": ZLECENIE}`, `DELETE /api/szukanie/szablony/{id}` | `{"id"}` |

`POZYCJA` = `{"id", "nazwa", "stan": "czeka" | "trwa" | "wstrzymane" | "gotowe" | "blad", "etap": str, "policzone": int, "wszystkich": int, "zostalo_s": int | null, "komunikat": str | null, "naglowek": str | null, "kiedy": s}`.

`WYNIK` = `{"format": 1, "id", "nazwa", "kiedy", "dane": "syntetyczne" | "prawdziwe", "zlecenie": ZLECENIE, "lata": {...}, "podstawy": [{"id", "nazwa"}], "planowano": int, "policzono": int, "werdykt": {"naglowek": str, "notatka": str | null}, "przypadek": {"p": 0–1, "na_100": int} | null, "finalisci": [FINALISTA], "konfiguracje": {kolumna: [...]}, "kod_zasad", "skroty_danych": {para: str}}`.
`FINALISTA` = `{"nr", "opis", "wynik_id", "wynik_nr", "przesiew": MIARA, "sprawdzian": MIARA, "werdykt": str, "sciagnieta": R, "sasiedzi": {"na_plusie", "wszystkich"}, "lata": {"na_plusie", "wszystkich"}}`.
Kolumny `konfiguracje`: `nr`, `podstawa` (numer w `podstawy`), `opis`, `pary`, `n`, `srednia`, `dol`, `gora`, `trafnosc`, `powod` (null = finalista). Gdy `n` = 0, miary są null.

## Umowa w Pythonie
- `zakresy.SZABLONY: dict[str, Szablon]`, `zakresy.osie(d, szablon, *, dostepne) -> tuple[Os, ...]`; `dostepne`: identyfikatory klocków, które mają dane.
- `siatka.uloz(podstawy, osie, pary, *, pary_osobno, limit, ziarno) -> tuple[Konfiguracja, ...]`, `siatka.ile_mozliwych(osie, *, pary) -> int`. `podstawy`: definicje, `osie`: krotka osi dla każdej podstawy. Kolejność jest stała: plan z limitem n to początek planu z limitem 2n.
- `prowadz.przesiej(plan, lata, koszty, zrodlo, *, licznik, dane, pula, folder, postep, przerwij, do_kiedy=None) -> Przesiew`; argumenty jak w `badanie.Liczenie`, `do_kiedy` (sekundy zegara) zatrzymuje między transzami.
- `wybor.podsumuj(x, plan, lata, *, ziarno, ile) -> dict` z polami `przypadek`, `konfiguracje` i `finalisci` (bez `wynik_id`, `wynik_nr`, `sprawdzian`, `werdykt`), `wybor.werdykt(werdykty, *, planowano, policzono, lata) -> str`.

## Reguły
**Plan (`zakresy`, `siatka`)**
- Najpierw podstawy, potem pojedyncze zmiany, potem losowe połączenia 2–4 zmian z ziarna. Strategie idą na przemian. Pełna siatka zmieniałaby prawie wszystko naraz i nie byłoby z czym jej porównać. Mała siatka wychodzi w całości.
- Jedna oś to jeden klucz w `zmiany`. Klucze `sl.granice`, `tp.granice`, `kontekst.0.klocek`, `kontekst.dodaj` i `potwierdzenie.dodaj` rozumie tylko `zakresy.zmien`, a `badanie.rozwin` nie.
- Najwyżej jeden nowy albo podmieniony klocek na konfigurację. Dodane potwierdzenie wydłuża ważność sygnału do co najmniej 3 świec, bo inaczej nie zdążyłoby przyjść.
- Osie zegara (godziny, minuty) są wyłączone domyślnie. Podgląd podaje je z `domyslnie: false` (`zakresy.reczne`), a włącza je tylko użytkownik.
- Konfiguracje, które dają te same zlecenia, wchodzą do planu raz (`bez_skutku.skutek`), bo powtórka na stałe podnosi licznik prób. Przykład: odległość SL z sygnału nic nie robi, gdy strategia ma własny SL, ale działa, gdy ta sama konfiguracja zmienia SL na „według sygnału”. Dlatego oś zostaje, a odpada tylko połączenie bez skutku. Reguły sprawdza na zleceniach `tests/test_bez_skutku.py`: nowy klocek z ustawieniem samego SL albo TP musi być na liście. W razie wątpliwości reguły nie ma.
- Godziny i dni wpisane w strategii też są wtedy wyłączone domyślnie, w każdym szablonie oprócz „pora” (T102). Przy wielu strategiach osi nie da się włączyć, więc zostają. Zlecenia w kolejce mają gotowy `plan.json`, dlatego zmiana domyślnych osi nie podnosi `WERSJA_SZUKANIA`.
- `mozliwych` to górna granica: część połączeń odrzuca `wczytaj` albo `skutek`.

**Przesiew (`prowadz`, `pracownik`)**
- Cały wsad trafia do licznika, zanim powstanie pierwsza liczba (T90). Zgodność co do bitu z `badanie` jest liczona na parę; łączna suma dodaje pary alfabetycznie i może różnić się na ostatnich bitach.
- Strażnik rusza przed każdą transzą, po jej wpisie do licznika i przed jej liczbami, na tym, czego nie było w poprzednich (T92). Sprawdza każdy klocek z kompletem ustawień osobno, podstawę każdej strategii w całości i tyle całych konfiguracji, żeby wystąpił każdy rodzaj SL i TP i każda liczba kontekstów i potwierdzeń. Godzin, dni i trzymania nie sprawdza, bo czyta je tylko silnik.
- Klocek sprawdza się **bez kontekstów i potwierdzeń**. Dodany kontekst potrafi zabrać wszystkie zlecenia na poziomie i strażnik nie ma wtedy na co patrzeć.
- Gotowe części mają w nazwie wersję całej metody, więc po zmianie strażnika liczą się od nowa.
- Limit czasu działa między transzami. Pierwsza transza liczy się zawsze, a gotowe części zostają. Wznowienie zapisuje nowe przebiegi, ale liczba prób przez to nie rośnie.
- `zrodlo` jest jedno na całe przeszukiwanie i już po `obok.z_obok`.

**Wybór (`wybor`)**
- `przypadek` liczy test maksimum z błędem liczonym od nowa w każdym losowaniu (T88) i obejmuje tylko konfiguracje z wystarczającą liczbą transakcji. `na_100` jest zaokrąglane w górę.
- `sciagnieta` traktuje konfiguracje jak niezależne, więc przy podobnych ściąga mocniej, niż trzeba.
- Zdanie nad tabelą i kolejność według wyniku na ekranie pomijają powody „za mało transakcji” i „bez transakcji”. Inaczej najlepsza jest zawsze ta z jedną wygraną.
- `sasiedzi` to konfiguracje różniące się jedną osią. Przy `wszystkich` = 0 ekran nie pokazuje tej linii.
- Lata pisze `slownie`: końcówka roku krótsza niż 60 dni jest pomijana, jak w `badanie.okna_lat`.

## Pułapki
- Numer wartości znaczy coś tylko w jednej strategii i w jednej jej wersji. Ekran trzyma więc przy numerach odcisk strategii i wartości zapisanych słowami (`odcisk` w `automat.js`), a dla uruchomionych przeszukiwań w `automat_wybrane`. Gdy odcisk się nie zgadza, wracają domyślne wartości. Start czeka na to sprawdzenie.
- Odcisk obejmuje też własne liczby i nazwę ich osi. Brak numerów znaczy w nim „wartości domyślne”, bo tak zapisuje je serwer. Własny szablon przynosi swoje liczby i zabiera je, gdy wybiera się inny.
- Zła liczba nie kasuje reszty. Wartości wracają do domyślnych tylko wtedy, gdy odcisk się nie zgadza albo strategia nie ma już takiej osi. Dlatego błąd wartości podaje też `osie`: bez nich ekran nie narysuje pola, przy którym ma stanąć.
- Lista przeszukiwań stoi w kolejności z serwera (gotowe od najnowszego). Przestawiany jest tylko wiersz, który nie stoi na swoim miejscu, bo przestawiony traci fokus.
- Listę liczb czyta `liczby.js`: spacja albo średnik rozdziela, przecinek w środku liczby to ułamek, `10-50 co 10` to zakres. Zakres i krok sprawdza serwer, błąd staje przy tym samym polu.
- Własny szablon zawsze zapisuje `limit`, bo dla jednej strategii ekran zaczyna od mniejszej liczby niż serwer.
- `OPENBLAS` z czterema wątkami na zajętej maszynie liczy `przypadek` kilka razy dłużej niż z jednym.
- Finalistów może być 0: wtedy wszystkie konfiguracje mają powód, a werdykt mówi to wprost.

## Kolejka (`web/szukania.py`)
- Jeden wątek liczy jedno przeszukiwanie naraz. Po starcie programu wznawia niedokończone, chyba że zostały wstrzymane ręcznie. Po ręcznym wstrzymaniu i po końcu każdej innej pracy następne czeka 60 s: da się wtedy uruchomić zwykły test i zobaczyć, jak skończył się poprzedni.
- `plan.json` trzyma pełne definicje, więc wznowienie nie zależy od `uloz`. „Policzone” liczy tylko pełne transze, bo reszta policzy się jeszcze raz.
- Zmiana cen albo zasad w przerwie: liczenie rusza od nowa, z komunikatem.
- `wlasne`: `{klucz osi: [liczby]}` dodaje liczby użytkownika do wybranych wartości. Oś przyjmuje je, gdy podgląd podaje przy niej `pole` (`min`, `maks`, `krok`, `jednostka`). Przy jednej strategii zła liczba to błąd, a przy wielu (z własnego szablonu) jest pomijana. Liczba, która pasuje dopiero razem z inną zmianą, zostaje na osi, a niepoprawne połączenia odrzuca `uloz`.
- Własny szablon pamięta wartości słowami, bo ten sam numer w innej strategii znaczy co innego. Oś z własnymi liczbami jest w podglądzie zawsze, także z pustą listą `wartosci`: nic nie może liczyć się niewidocznie. Przy wielu strategiach własne liczby z szablonu wymienia zdanie w `ostrzezenia`.
- Finaliści jeszcze niepoliczeni wchodzą do poprawki Holma jako p = 1 (`wykonaj(..., inne=…)`).
- Stan trwającego przeszukiwania jest w pamięci, a na dysk trafia co 5 s. Zajęty plik nie kończy liczenia, zapis powtarza się przy następnym postępie.
- `/ukryj` przyjmuje też `{"ukryty": false}`. Lista podaje wszystkie przeszukiwania z polem `ukryty`, a ukryte chowa ekran.
