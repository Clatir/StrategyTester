# Moduł: program (web)

Serwer FastAPI na `127.0.0.1` i strona bez zależności z sieci. `web/api.py` to adresy, `testy.py` składa badanie z wyboru użytkownika, `wyniki.py` trzyma wyniki, `konto.py` to symulator konta, `podobienstwo.py` mówi, które strategie zarabiają i tracą razem, `praca.py` liczy w tle, `start.py` uruchamia i zamyka, `static/` to pięć ekranów.

## Reguły
- Zapytanie z innym nagłówkiem `Host` albo zmieniające stan bez `X-Tester: 1` jest odrzucane. Bez tego dowolna strona w przeglądarce mogłaby sterować programem.
- Klucz EODHD jest zapisywany dopiero po udanej próbie i nigdy nie wraca w odpowiedzi. Na Windows szyfruje go system dla zalogowanego użytkownika.
- Test uruchamia tę samą drogę co badanie (`badanie.zbadaj`). Bez wariantów cały zakres jest testem. Z wariantami pierwsze trzy lata służą tylko do nauki.
- Poprawka Holma obejmuje każdą strategię, którą program kiedykolwiek policzył na tych danych (`wyniki.rodzina`).
- Zły wybór na ekranie albo brak świec jest zgłaszany przed dopisaniem próby do licznika.
- Naraz trwa jedna praca. Przerwanie kończy procesy od razu.
- Tryb próbny (`--probny`) używa sztucznych cen i osobnego licznika. Jego wyniki nigdy nie trafiają na listę prawdziwych.
- Program bez okna zamyka się po 120 minutach bez zapytań, nie licząc uśpienia komputera. Otwarta strona pyta cały czas, a trwające liczenie go podtrzymuje.
- Działa jeden program na folder danych: decyduje blokada `program.zamek`, a `program.json` mówi, gdzie go szukać. Drugie uruchomienie otwiera okno pierwszego. `tester zamknij` zwraca 0, gdy program jest zamknięty, i 1, gdy liczy.
- Błąd ma postać `{blad, pole}`, zajęty program odpowiada kodem 409.
- Każdy plik zapisuje `pliki.py`: cały albo wcale, z ponowieniem, gdy Windows trzyma go otwartego. Wynik ma `format: 1`, a o zgodności decyduje `metoda`, nie wersja programu.
- `wyniki/wartosci_p.jsonl` jest tylko do dopisywania. Do poprawki Holma wchodzi największe p każdej strategii.

- Szacowany czas testu liczy `czas_testu.py`: wzór ze stałymi zmierzonymi na sztucznych cenach, razy poprawka tego komputera (środkowy stosunek z ostatnich pięciu testów, dla testów i dla Automatu ta sama funkcja). Czasy leżą w `dane/czasy_testow.json`, nigdy w wyniku ani w odcisku zlecenia. Nie uczą: test przerwany, z błędem, dokończony po przerwie i szacowany na mniej niż pół minuty. Zmiana stałej zeruje naukę, bo stare czasy porównano z innym wzorem. Nowy klocek ze zleceniem na poziomie dopisz do `NA_POZIOMIE`.
- Strony nie da się osadzić w ramce (`frame-ancestors 'none'`). Kliknięcie w niewidocznej ramce miałoby nagłówki samego programu.
- Po „Zamknij” proces kończy się od razu, także gdy EODHD milczy, i dopiero wtedy oddaje blokadę. Inaczej stary program pisałby obok nowego.
- Pusta odpowiedź EODHD jest zapisywana tylko przed pierwszą świecą pary. W innym miejscu to błąd, bo zostałaby dziurą na zawsze.
- Wynik wczytany z pliku ma `z_pliku` i nie otwiera sejfu.
- Wynik nie wymienia godziny, w której strategia nie mogła wejść. Nazwy sesji i godzin przycina `static/js/pora.js`, a w raporcie `raport_badania._sesja`, do godzin wersji, które grały w oknach testu. Grupa w wyniku (`Azja (17–3)`) zostaje, bo jest kluczem filtra i starszych wyników.
- Zasady obok wyniku (panel „Założenia”, pora wejścia na wykresie transakcji) biorą się z wersji, które grały w oknach testu, a nie z podstawowej. Transakcja ma `wariant`.
- Zapis strategii podaje `slad` wersji, od której zaczęła karta. Gdy plik różni się i od niej, i od wysłanej treści, odpowiedzią jest 409 z wersją z dysku, a ekran pyta, która zostaje (T104). Zapis bez `slad` nadpisuje jak dawniej, więc nowe miejsce, które zapisuje istniejącą strategię, musi go podać.
- `strategia.json` wyniku układa `strategie.z_wyniku`: zasady wersji podstawowej i warianty jako różnice od niej, tak jak w edytorze. „Otwórz w edytorze” bierze ten sam plik. Nie składaj go drugi raz w JS.
- Czy strategia z wyniku nadal jest na liście, decydują zasady bez `nazwa` i `uzasadnienie`, bo te dwa pola nie zmieniają zleceń.
- `uwagi` ostrzegają i niczego nie blokują (T106). Czy w tych godzinach i dniach jest jakaś minuta wejścia, mówi `Tasma` silnika na jednym tygodniu, a nie druga lista zamkniętych godzin.
- Strata to wynik poniżej zera, a dokładne zero ma własną pozycję filtra. Trafność się nie zmienia: to zyski ze wszystkich transakcji.
- Folder wyniku i przeszukiwania zajmuje `wyniki.nowe_id`. Nazwa ma sekundę i cztery losowe znaki, więc bez zajęcia folderu dwa zapisy z jednej sekundy mogłyby się nadpisać. Zdarzyło się to raz na CI.
- `web/aktualizacja.py` pyta GitHuba tylko w zbudowanym programie, 15 s po starcie i co 6 godzin. Bez zgodnej sumy SHA-256 plik jest odrzucany, a suma jest liczona drugi raz tuż przed uruchomieniem. Instalator rusza po zatrzymaniu serwera, sam najwyżej raz na wersję (`proba` w `dane/aktualizacja/stan.json`). Gdy program zamyka instalator albo druga kopia (`gdy_bezczynny`), niczego nie instaluje.
- Plik, który dwa razy zniknął z dysku (`znikal`), nie jest pobierany trzeci raz. Wydanie wycofane z GitHuba kasuje pobrany plik.
- `wydanie/instalator.nsi` rozpakowuje nową wersję do `_nowa`, a stara działa do końca. Zanim odda miejsce, instalator liczy pliki nowej i sprawdza, czy się uruchamia (`--version`). Potem cztery zmiany nazwy, każda z drogą powrotu. Drugi instalator naraz odmawia. Flagi od programu: `/AKTUALIZACJA` (wróć, jeśli użytkownik otworzył program w trakcie) i `/URUCHOM` (wróć zawsze). `/D=` musi być ostatnie i bez cudzysłowów.
- Bezczynne połączenie żyje 75 s (`start.BEZCZYNNE_S`), a strona pyta o stan co 5 s, w ukrytej karcie co minutę. Przy równych czasach pytanie trafiało czasem w zamykane połączenie. Przeglądarka sama je wtedy ponawia, ale testy ekranu zgłaszały `ERR_FAILED`.
- `TESTER_AKTUALIZACJE` podstawia serwer wydań do testów. Działa tylko z adresem `http://127.0.0.1:port`.

## Symulator konta (`konto.py`)
Podejście to jeden start od kapitału początkowego do celu albo do złamania limitu. Program układa zamknięte transakcje wyniku w 4000 podejść i liczy, jak często się kończą celem, limitem albo niczym.
- To nie jest próba: nie czyta cen, niczego nie zapisuje i nie zmienia werdyktu. Nie wolno dodać rankingu strategii według tej szansy, bo to byłby już wybór.
- Losujemy serie kolejnych tygodni, średnio co najmniej 4, wszystkie pary razem. Pojedyncze tygodnie rozbijają złe okresy i zaniżają ryzyko.
- Ryzyko to stały procent kapitału początkowego. Dlatego te same podejścia służą każdemu ryzyku, a zmieniają się tylko progi w R.
- Transakcja liczy się w dniu zamknięcia. Z zamkniętych w tej samej minucie strata idzie pierwsza. Najgorszego punktu otwartej pozycji nie ma w wyniku, więc wiersz z dużym ryzykiem ma `mniej_dokladne`.
- Dotknięcie limitu to złamanie. Cel i limit tego samego dnia to limit, oba limity to dzienny. Limit podążający liczy się od najwyższego salda z końca doby.
- Inną średnią (granice przedziału, zero) robią same zyski, straty zostają. Przesunięcie wszystkich wyników robi ze straty -1R większą i zawyża limit dzienny.
- Tryb zależy od liczby transakcji i werdyktu (`_tryb`). Poniżej 30 transakcji nie ma liczb, poniżej 100 jest tylko gra bez przewagi. Po sejfie, który nie potwierdził przewagi, werdykt zostaje „Obiecująca”, więc jest osobny tryb „sejf”.
- Liczby są w `float64`, porcjami po 250 podejść. W `float32` suma po kilkudziesięciu dniach myli się o więcej niż tolerancja i dotknięcie progu przepada.
- `/api/stan` podaje `metoda` obok `kod`: nowy ekran zmienia `kod`, a nie zmienia żadnego wyniku.

Zestawy zasad na ekranie nie mają nazw firm. Ich źródła, odczytane 28.12.2026:

| Zestaw | Cel | Dzienny | Całkowity | Dni | Doba | Źródło |
|---|---|---|---|---|---|---|
| Dwa etapy: etap 1 | 10 | 5 | 10, stały | 4 | polska | FTMO 2-Step, `ftmo.com/en/trading-objectives/` |
| Dwa etapy: etap 2 | 5 | 5 | 10, stały | 4 | polska | jak wyżej |
| Jeden etap, limit podąża za saldem | 10 | 3 | 10, podążający | 0 | polska | FTMO 1-Step, jak wyżej |
| Jeden etap, ciasny limit | 10 | 3 | 6, stały | 2 | nowy_jork | FundedNext Stellar 1-Step, `help.fundednext.com`, artykuły 17252927 i 9941519 |

FundedNext liczy dobę od 00:00 serwera (GMT+2 zimą, GMT+3 latem), czyli od 17:00 w Nowym Jorku. Strona nie mówi, według których dat zmienia czas, więc przez kilka tygodni w roku może to być godzina różnicy.

## Podobieństwo strategii (`podobienstwo.py`)
Sekcja „Czy to różne strategie?” na ekranie „Porównanie”, od dwóch strategii, liczona z zapisanych transakcji na żądanie (`POST /api/wyniki/podobienstwo`, najwyżej 60). Nie jest próbą, niczego nie zapisuje i nie zmienia werdyktu.
- Podobieństwo to korelacja tygodniowych sum R. Tydzień jest ten sam co w badaniu (`ocena.tygodnie`), transakcja należy do tygodnia wejścia, tydzień bez transakcji to 0.
- Liczą się tylko transakcje, które weszły we wspólnym okresie testu, co do sekundy, a nie co do tygodnia. Inaczej tydzień na granicy byłby u jednej pełny, a u drugiej ucięty.
- Poniżej 30 tygodni, w których grały obie, nie ma liczby, tylko powód: `malo`, `okres` (brak wspólnego okresu) albo `stale` (co tydzień ten sam wynik).
- Słowo zależy od liczby po zaokrągleniu do setnych: od 0,7 „prawie to samo”, od 0,3 „podobne”, od −0,3 w dół „odwrotne”. Przy 0,3 dwie strategie wahają się jak 1,5 niezależnej, przy 0,7 jak 1,2.
- Liczba niezależnych strategii to n² / suma macierzy korelacji, bo tyle niezależnych zakładów daje takie samo wahanie. To miara wahania, a nie liczenie odmian: cztery kopie i jedna inna dają 1,5. Dlatego „prawie jak jedna” jest tylko wtedy, gdy wszystkie pary to „prawie to samo”, a inna strategia jest wymieniona z nazwy. Ujemne liczą się jako 0. Przez to przypadek trochę ją zaniża: z 12 naprawdę niezależnych po 11 latach zostaje ok. 10, a po dwóch ok. 8. Strategia bez liczby z którąś z pozostałych wypada z tego rachunku, a ekran mówi która.
- Wspólne wejście to ta sama para, kierunek i doba od 17:00 NY. Procent jest z wszystkich wejść obu strategii.

## Zestaw strategii (`razem.py`)
Sekcja „Gdyby grać je razem” pod podobieństwem, w tej samej odpowiedzi serwera (`razem`). Nie jest próbą i nie zmienia werdyktu.
- Każda strategia ma równą część ryzyka (R dzielone przez ich liczbę), więc zestaw ryzykuje tyle, ile jedna strategia za całość. Bez tego obsunięcie rośnie z samą liczbą strategii i niczego nie mówi.
- Suma zestawu to średnia sum, a nie zysk z łączenia. Mówi o tym opis pod liczbą.
- Liczą się transakcje, które weszły we wspólnym okresie testów. Saldo zmienia się w chwili zamknięcia, a z zamkniętych w tej samej minucie strata idzie pierwsza, jak w symulatorze konta. Straty na otwartych pozycjach nie widać, i mówi o tym zdanie pod wynikiem.
- Obok średniego obsunięcia pojedynczej strategii stoi najpłytsze: zestaw bywa lepszy od średniej, a gorszy od najspokojniejszej z nich.
- Pozycja zamknięta w minucie nowego wejścia już się nie liczy do otwartych naraz. Pozycja otwarta i zamknięta w tej samej minucie się liczy.
- Zamiast liczb jest powód: `okres` (brak wspólnego okresu), `krotko` (poniżej 30 tygodni) albo `puste` (strategia bez transakcji w tym okresie). Zdanie nazywa strategie, bez których zestaw da się policzyć albo okres będzie dłuższy (`zawezaja`).

## Testy ekranów
`node tests/e2e/przebieg.cjs` klika w prawdziwej przeglądarce. `--czesc nazwa` uruchamia jedną część, `--przypadek tekst` jeden przypadek, `--zrzuty folder` zapisuje obrazy. `TESTER_PROGRAM=ścieżka` sprawdza zbudowany .exe zamiast kodu.

## Pułapki
- Podczas ładowania ekranu stara treść ma `inert`, żeby kliknięcie nie trafiło w znikający przycisk.
- Teksty z plików (nazwy strategii) strona wstawia tylko przez `textContent`.
- Nowy moduł czytający surowe świece zatrzyma test sejfu; dopisz go tam świadomie.
- `sprawdz-program` to samosprawdzenie zbudowanego .exe. Uruchamia je workflow wydania.

## Wydanie
`wydanie/zbuduj.py` buduje folder programu (`--folder`) albo jeden plik .exe, a `wydanie/instalator.py` składa z folderu instalator NSIS. `wydanie/sprawdz_instalacje.py` instaluje, uruchamia, aktualizuje i odinstalowuje program i sprawdza, że dane zostały. Aktualizacja w trakcie testu odmawia i niczego nie rusza.
Workflow `wydanie.yml` robi to wszystko na Windows i po scaleniu do `main` publikuje instalator, .exe i `SHA256.txt`, gdy wersja w `tester/__init__.py` i `pyproject.toml` jest nowa i co najmniej 1.0.0. Treść wydania jest w `wydanie/opis.md`, a ekran nowości czyta `CHANGELOG.md`.
Instalator jest 32-bitowy, więc Wine bez 32 bitów uruchamia tylko jego odmianę 64-bitową.
