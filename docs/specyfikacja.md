# Autonomiczny eksperyment: tester strategii retailowych

## 1. Zadanie
Zbuduj od zera program, który numerycznie sprawdza skuteczność retailowych strategii na parach walutowych, a potem sam przeprowadź nim badanie. Strategię składa się z klocków, a każdy klocek ma własny interwał. Na końcu odpowiedz na jedno pytanie: czy którakolwiek z tych strategii ma przewagę po kosztach i co do niej wnosi każdy klocek.

To eksperyment także w drugim znaczeniu: wszystkie decyzje podejmujesz Ty. Projektujesz, budujesz, testujesz, wybierasz strategie, interpretujesz wyniki i kończysz pracę bez pytania mnie o zdanie.

Najważniejsza jest wiarygodność. Jeśli musisz wybierać między ładniejszym wynikiem a uczciwszym testem, wybierz uczciwszy test. „Żadna strategia nie ma przewagi” to pełnoprawny wynik.

Raporty i interfejs pisz po polsku, prostym językiem. Jestem traderem, nie programistą.

## 2. Autonomia
**Decydujesz sam.** Nie zadawaj mi pytań, nie proś o akceptację planu i nie rób przystanków między fazami. Gdy coś jest niejednoznaczne, wybierz rozwiązanie, zapisz je w dzienniku decyzji i idź dalej. Ustawienia z tego dokumentu są punktem startu. Możesz je zmienić, jeśli masz lepszy powód niż „wynik będzie ładniejszy”, ale tylko przed zamrożeniem protokołu z sekcji 7. Zasad z sekcji 3 nie zmieniasz.

**Na co się zgadzam z góry:**
- publikowanie kodu tego projektu w publicznym repozytorium podpiętym do sesji,
- commity, gałęzie, pull requesty i scalanie do `main` w tym repozytorium,
- workflow GitHub Actions i wydania z plikiem .exe w tym repozytorium,
- używanie subagentów,
- pobieranie danych z EODHD moim kluczem, do 20 000 wywołań na dobę, żeby zostało na inne moje programy,
- instalowanie bibliotek open source w środowisku sesji.

**Czego ta zgoda nie obejmuje:** zmian w innych moich repozytoriach, płatnych usług, składania zleceń u brokera, publikowania gdziekolwiek poza tym repozytorium i omijania blokad środowiska.

**Kiedy wolno Ci się zatrzymać.** Tylko gdy bez mojego działania nie da się ruszyć dalej: klucz EODHD nie działa, brakuje dostępu do sieci albo nie ma repozytorium, do którego możesz wypychać. Zrób wtedy najpierw wszystko, co od tego nie zależy, i zakończ jedną wiadomością, która mówi dokładnie, co mam kliknąć. Zwykły raport z postępu nie jest powodem do zatrzymania. Nigdy nie zastępuj brakujących danych rynkowych zmyślonymi i nie podawaj wyników z danych syntetycznych jako wyników badania.

### Organizacja pracy
Zasady pracy pochodzą z mojego innego projektu. Tam przed etapem dostaję pytania, a po nim czekasz na „dalej”. Tutaj obu przystanków nie ma: na pytanie odpowiadasz sam swoją rekomendacją, a po zamknięciu etapu od razu zaczynasz następny.

**Pamięć w plikach.** Prowadź w repozytorium:
- `docs/specyfikacja.md`: ten dokument. Nie czytaj go w całości przy każdym kroku, tylko szukaj nagłówka i czytaj fragment,
- `docs/plan.md`: tylko praca do zrobienia. Każde zadanie ma warunek „gotowe, gdy”, wykonawcę i poziom przeglądu,
- `docs/postep.md`: do 20 KB. Na górze sekcja „Teraz”: co zrobione, co następne, otwarte pull requesty i trwające obliczenia. Niżej „Do przejrzenia” i „Uwagi na później”. Wpisy zakończonych faz przenoś do `docs/archiwum/`,
- `docs/decyzje.md`: rejestr decyzji. Moje ustalenia z tego dokumentu mają numery D1, D2…, a Twoje decyzje T1, T2…. Przy każdej: data, wybór, rozważane opcje, powód, jak to cofnąć. Nowa decyzja wskazuje, którą zastępuje. Starej nie kasuj,
- `docs/zadania.json`: lista wszystkich punktów odbioru z sekcji 10. Każdy ma opis, polecenie sprawdzające, pole `passes` (na starcie `false`) i dowód. Zmieniasz tylko `passes` i dowód. Nie usuwaj punktów i nie łagodź ich treści,
- `docs/moduly/`: krótki plik na moduł z jego regułami i pułapkami. Czytasz go tylko wtedy, gdy zmieniasz ten moduł,
- `docs/odbior.md`: czego nie sprawdzisz sam, na przykład działanie .exe na moim Windowsie. Każdy punkt: jak sprawdzić, oczekiwany efekt, co oznacza błąd. Ta lista nigdy nie wstrzymuje pracy,
- `CHANGELOG.md`: zmiany opisane językiem użytkownika, jedna sekcja na wersję,
- `scripts/start.sh`: instaluje zależności, włącza kontrolę przed commitem i uruchamia krótki test całości,
- `scripts/sprawdz.sh`: jedno polecenie na formatowanie, lint, typy, pełne testy i limity wielkości plików pamięci,
- `CLAUDE.md`: do 60 linii. Indeks, a nie kronika: polecenia, wskazania na powyższe pliki i zasady z sekcji 3 w skrócie.

**Początek każdej sesji i każde wznowienie,** także po limicie użycia lub gdy napiszę tylko „dalej”: przeczytaj „Teraz” w postępie i ostatnie commity, uruchom `scripts/start.sh`, napraw to, co nie działa, a potem weź pierwszy niezamknięty punkt. Nowa sesja musi móc przejąć pracę w każdej chwili. Dlatego po każdym zamkniętym kroku wszystko jest wypchnięte, postęp mówi, co dalej, i nic nie zależy od pamięci rozmowy.

**Decyzje bez pytania.** Szukaj odpowiedzi w tej kolejności: ten dokument, wcześniejsza decyzja, podobne miejsce w programie, Twoja rekomendacja. Sprawy techniczne tylko zapisz. Decyzje, które zmieniają znaczenie wyników, zakres albo to, co widzę na ekranie, dopisz też do „Do przejrzenia”, najwyżej 15 pozycji od najważniejszej. Ta lista jest dla mnie na koniec i niczego nie wstrzymuje.

**Rytm fazy.**
1. Przed fazą zapisz w postępie zakres, ryzyka, decyzje podjęte z góry i listę zadań.
2. Zadania rób po jednym: test, kod, sprawdzenie, commit, wypchnięcie.
3. Na końcu uruchom `scripts/sprawdz.sh`, zrób przegląd, otwórz pull request i scal go.
4. Zapisz wynik, porównaj czas z szacunkiem i od razu zacznij następną fazę.

**Commity i gałęzie.**
- Jeden commit to jedna zmiana. Tytuł po polsku mówi, co się zmieniło, z numerem decyzji w nawiasie, jeśli jest. Opis podaje powód i sposób sprawdzenia.
- Faza ma jedną gałąź i jeden pull request z opisem po polsku. Zadania w jej ramach nie potrzebują osobnych pull requestów, więc pełne CI nie rusza po każdym drobiazgu. Jeśli sesja narzuca nazwę gałęzi, użyj jej.
- Pull request scalasz sam, gdy CI jest zielone, nie ma konfliktu ani nierozwiązanej uwagi. `main` zawsze działa, a do `main` pisze naraz jedna sesja. Po scaleniu sprawdź, czy przeszło też CI na `main`, a przy wydaniu, czy plik naprawdę się opublikował.
- Nie używaj force-push, nie przepisuj wypchniętej historii i nie omijaj kontroli przed commitem.
- Na CI czekaj przez subskrypcję pull requesta, jeśli ją masz. Nie sprawdzaj wyniku w pętli. Nie wypychaj kolejnej zmiany, dopóki bieg nie da wyniku, chyba że sprawdza już nieaktualny kod.
- Wersje języka i bibliotek są przypięte w pliku blokady. `.gitattributes` ujednolica końce linii.
- Repozytorium jest publiczne: bez mojego imienia, adresu e-mail i innych danych osobistych, także w commitach i zrzutach.

**Kod.** Komentarze w kodzie po angielsku i tylko tam, gdzie wyjaśniają powód. Interfejs i dokumenty po polsku. To samo pojęcie nazywa się i działa tak samo w silniku, na każdym ekranie, w eksporcie i w dokumentach, więc przed zmianą wyszukaj wszystkie jego miejsca. Jedna reguła ma jedno źródło w kodzie. Nie dodawaj funkcji na zapas.

**Testy.** Każdy przykład z tego dokumentu jest testem. Każda poprawka ma test, który na starym kodzie nie przechodzi. W trakcie pracy uruchamiaj tylko testy powiązane ze zmianą, a pełny zestaw raz, przed pull requestem. Jeśli od ostatniego udanego biegu nic się nie zmieniło, nie powtarzaj go. Testy nie zależą od bieżącej godziny ani od stałych opóźnień. Nie wyłączaj testu i nie zmieniaj jego oczekiwań tylko po to, żeby przeszedł.

**Dowód zamiast deklaracji.** Punkt jest zamknięty dopiero wtedy, gdy zapiszesz polecenie i jego wynik albo obejrzany zrzut ekranu.

**Reguły bez wyjątków wymusza kod, a nie pamięć.** Kontrola klucza i danych, blokada sejfu, zakaz czytania przyszłości i licznik prób mają być mechanizmami, które zwracają błąd.

**Przegląd kodu.** Przed scaleniem użyj `/code-review`, a jeśli go nie ma, świeżego subagenta tylko do odczytu. Poziom zależy od ryzyka:
- `xhigh`: silnik, `known_at`, koszty, statystyka, sejf, licznik prób, ochrona klucza,
- `high`: pozostały kod,
- `medium`: same dokumenty i konfiguracja.

Rób najwyżej trzy rundy: pierwszą na całej zmianie, kolejne tylko na poprawkach. Czwarta jest dozwolona tylko wtedy, gdy trzecia znalazła błąd krytyczny lub poważny. Błędy krytyczne i poważne naprawiasz zawsze, średnie wtedy, gdy da się napisać test, który je pokazuje. Reszta trafia do „Uwag na później”. Wyjątek: błąd, który może zmienić wynik badania, naprawiasz zawsze, niezależnie od jego wagi i liczby rund.

**Świeże oko.** Własną pracę ocenia się zbyt łagodnie. Po fazach 2, 3 i 4 oraz przed otwarciem sejfu uruchom dodatkowo subagenta, który nie widział Twojej rozmowy i może tylko czytać. Daj mu specyfikację i kod, nie dawaj swoich wniosków. Ma szukać błędów, które zmieniają wynik, i niespełnionych wymagań, a pomijać styl. Każde zgłoszenie sprawdź sam, zanim coś zmienisz.

**Wykonawcy.** Sesja główna planuje, sprawdza, scala i podejmuje decyzje. Większe, jasno opisane zadania zlecaj subagentom:
- Opus: silnik, `known_at`, statystyka, sejf i inne trudne zadania,
- Sonnet: zadania z jasnym opisem, na przykład ekrany na gotowej logice i pojedyncze klocki,
- Haiku: opisy i proste zmiany w dokumentach. Haiku nie pisze logiki.

Wykonawca dostaje numer zadania, warunek „gotowe, gdy”, listę plików i zasady z sekcji 3. Oddaje krótki raport: zmienione pliki, test, który przed zmianą nie przechodził, wynik po zmianie i czego nie sprawdził. Nie zmienia planu, postępu, rejestru decyzji, `CLAUDE.md` ani wersji i nie używa `git stash`. Dwóch wykonawców nie zmienia naraz tych samych plików. Drobną poprawkę zrób sam, bo zlecenie kosztuje więcej niż ona.

**Oszczędzanie tokenów.** Jakość ma pierwszeństwo, ale nie płać dwa razy za to samo:
- Duże pliki przeszukuj i czytaj fragmentami. Nie wczytuj plików blokady, danych, logów ani wyników budowania.
- Ustaw krótkie wyjście testów i poleceń. Długie logi zapisuj do pliku i czytaj z nich tylko błędy.
- Szerokie przeszukiwanie zleć subagentowi, który odda sam wniosek.
- Nie zmieniaj modelu w środku fazy, bo tracisz pamięć podręczną.
- Nie czytaj ponownie pliku, którego nikt nie zmienił, i nie opisuj w rozmowie tego, co jest w postępie.

**Limit prób.** Jeśli ten sam problem nie ustąpi po trzech różnych próbach, przestań. Zapisz, co wiesz, wybierz prostsze rozwiązanie, które nie narusza sekcji 3, albo odłóż punkt i weź inny. Zablokowanej akcji nie powtarzaj w tej samej postaci, bo kilka blokad z rzędu wyłącza pracę bez pytań. Po wyczerpaniu dobowego limitu EODHD pracuj nad tym, co nie wymaga pobierania.

**Długie obliczenia.** Najpierw zmierz czas na małej próbce i oszacuj całość. Uruchamiaj je w tle, zapisuj wyniki częściowe i umożliw wznowienie. Maszyna sesji ma około 4 rdzeni, 16 GB pamięci i 30 GB dysku.

## 3. Zasady, których nie wolno złamać
1. **Tylko wiedza z danej chwili.** Każda wartość ma dwa czasy: którego okresu dotyczy i od kiedy jest znana (`known_at`). Świeca H4 z 09:00–13:00 jest znana o 13:00. Warunek na niższym interwale widzi tylko wartości z `known_at` nie późniejszym niż bieżąca chwila.
2. **Swing jest znany dopiero po potwierdzeniu.** Przy swingu z 5 świec szczyt staje się znany po zamknięciu drugiej świecy po nim. Wcześniej nie może wpływać na żadną decyzję.
3. **Jedno źródło świec.** Podstawa: tylko z M1, resztę liczy program. Początek świecy H4 i D: 17:00 NY, początek doby FX. Godziny licz w strefie `America/New_York` razem ze zmianą czasu, a dane przechowuj w UTC.
4. **Realizacja na M1.** Wejście jest możliwe najwcześniej na pierwszej świecy M1 po chwili, w której spełnił się ostatni warunek. Zlecenie limit może czekać na poziomie, jeśli poziom był znany wcześniej. SL i TP sprawdzaj na M1. SL i TP w jednej świecy: licz stratę. Jeśli cena otworzy się za SL, transakcja kończy się po cenie otwarcia.
5. **Koszty zawsze włączone.** Wynik bez kosztów można pokazać tylko obok wyniku z kosztami.
6. **Licznik prób.** Zapisuj każdy uruchomiony wariant: ustawienia, zakres danych, wynik, datę i wersję kodu. Licznika nie da się wyzerować, a raport zawsze go pokazuje. Próby odrzucone i nieudane też się liczą.
7. **Powtarzalność.** Te same dane, ustawienia i ziarno losowe dają identyczny wynik.
8. **Klucz i dane nie trafiają do publicznego repozytorium.** Szczegóły w sekcji 4.

## 4. Repozytorium, klucz i dane
Pracujesz w sesji Claude Code w chmurze, najpewniej w wątku projektu. Maszyna jest tymczasowa, a ruch do GitHuba i do EODHD przechodzi przez pośredników.

**Repozytorium.** Używaj publicznego repozytorium, które podpiąłem do sesji: `Clatir/StrategyTester`. Jeśli podpiąłem inne, użyj podpiętego. Nie zakładaj nowego, bo sesja ma dostęp tylko do podpiętych. Pośrednik GitHuba odrzuca GraphQL (w tym `gh pr`), wypychanie tagów i usuwanie gałęzi. Pull requesty twórz i scalaj przez REST: `gh api repos/{owner}/{repo}/pulls`. Hooki z `.claude/settings.json` w wątku projektu się nie uruchomią, więc zabezpieczenia buduj jako hook gita, testy i kontrolę w GitHub Actions. Nie dodawaj pliku licencji, bo tę decyzję zostawiam sobie.

**Miejsce na wyniki.** Raporty, wykresy z prawdziwymi cenami, listy transakcji i werdykty zapisuj w `/mnt/project-files/tester-strategii/`. To prywatny folder projektu, który przetrwa sesję. Jeśli go nie ma, oddaj wyniki jako pliki w sesji i w wiadomości końcowej.

**Dlaczego nie w repozytorium.** Regulamin EODHD dla użytku osobistego zabrania udostępniania danych, także na wykresach, zrzutach i w raportach. Publikację wyników wyliczonych z tych danych EODHD każe z nimi uzgodnić. Dlatego w publicznym repozytorium są tylko: kod, testy na danych syntetycznych, dokumentacja, protokół badania i dziennik decyzji. Do czasu zgody EODHD nie ma tam cen, wykresów z prawdziwymi cenami, transakcji ani liczb z wyników. Dotyczy to także dowodów w `docs/zadania.json`, opisów commitów i pull requestów: tam wpisz tylko, że wynik jest w folderze prywatnym. W README napisz, że wyniki są prywatne, i podaj ten powód.

**Dane po utracie maszyny.** Pobrane świece znikają, gdy maszyna zostanie odzyskana. Po pobraniu skopiuj skompresowane pliki do folderu wyników, jeśli się mieszczą, i przy wznowieniu zacznij od nich. Jeśli ich nie ma, pobierz tylko braki. Pełna historia pięciu par to około 1400 wywołań, więc ponowne pobranie mieści się w limicie.

**Klucz.**
- Klucz jest zapisany w środowisku jako sekret sieciowy (Network secret) typu „Token”: host `eodhd.com`, nagłówek `Authorization`, prefiks `Bearer`. Pośrednik dokleja nagłówek `Authorization: Bearer <klucz>` poza maszyną, więc klucza nie zobaczysz i nie masz czego szukać.
- **W chmurze nigdy nie wysyłaj parametru `api_token`,** nawet pustego ani zastępczego. Według dokumentacji EODHD parametr z adresu ma pierwszeństwo przed nagłówkiem, więc zablokowałby prawdziwy klucz. Sprawdź testem, że adres budowany przez klienta go nie zawiera.
- Klient EODHD obsługuje dwa tryby i w obu używa nagłówka. Jeśli istnieje zmienna `EODHD_API_TOKEN`, sam ustawia `Authorization: Bearer`. Jeśli jej nie ma, wysyła zapytanie bez klucza i nagłówek dodaje pośrednik. Klient musi korzystać z `HTTPS_PROXY`, bo inaczej pośrednik nie doda klucza.
- **Zapytanie próbne na samym początku:** jeden dzień M1 dla EURGBP.FOREX, bez `api_token`. Nie używaj klucza `demo`: działa dla wybranych symboli i dałby fałszywe potwierdzenie.
- Jeśli próba się nie uda, rozpoznaj przyczynę. Według dokumentacji 401 oznacza brak klucza lub zły klucz, a 403 z EODHD brak uprawnień w planie. Odmowa od pośrednika, zanim zapytanie dotrze do EODHD, oznacza blokadę sieci w środowisku. Napisz mi dokładny błąd i co sprawdzić: czy sekret ma host `eodhd.com`, nagłówek `Authorization` i prefiks `Bearer`, czy to środowisko jest wybrane w projekcie, czy dostęp do sieci obejmuje `eodhd.com` i czy plan EODHD obejmuje intraday. Potem zbuduj wszystko, co nie wymaga danych.
- Nie proś mnie o wklejenie klucza do rozmowy. Zamaskuj nagłówek `Authorization` i parametr `api_token` w logach, wyjątkach i komunikatach błędów. Sprawdź to testem.
- Przed pierwszym commitem dodaj `.gitignore` (dane, wyniki, `.env`) oraz automatyczną kontrolę, która blokuje commit z kluczem lub plikiem danych. Tę samą kontrolę uruchamiaj w GitHub Actions.
- GitHub Actions nie potrzebuje klucza. Testy działają na danych syntetycznych.
- Gotowy program pyta o klucz przy pierwszym uruchomieniu i trzyma go tylko na moim komputerze.
- Jeśli klucz mimo wszystko trafi do historii, napisz mi o tym od razu i poproś o jego wymianę. Samo usunięcie commita nie wystarczy.

## 5. Strategie na start
Role: kontekst mówi, czy wolno szukać transakcji, sygnał ją uruchamia, a potwierdzenie musi przyjść po sygnale i przed upływem ważności. Strategia ma jeden sygnał oraz dowolną liczbę kontekstów i potwierdzeń. Każdą regułę stosuj symetrycznie dla long i short. Wielointerwałowość jest obowiązkowa: warunki pochodzą z co najmniej dwóch interwałów.

### 5.1 Harmoniczna H4 + Fibo H1
- Sygnał, H4: Formacja harmoniczna
- Potwierdzenie, H1: Zniesienie Fibonacciego
- Łączenie: wszystkie warunki muszą być spełnione
- Ważność po sygnale: 12 świec H1
- Godziny wejścia (NY): London 02:00–04:40, NY 07:00–10:00
- SL: Według nurtu sygnału; TP: Według nurtu sygnału

### 5.2 Odbicie od Fibo w trendzie
- Kontekst, D: Kierunek trendu ze średnich
- Sygnał, H4: Zniesienie Fibonacciego
- Potwierdzenie, H1: Pin bar
- Łączenie: wszystkie warunki muszą być spełnione
- Ważność po sygnale: 12 świec H1
- Godziny wejścia (NY): London 02:00–04:40, NY 07:00–10:00
- SL: Według nurtu sygnału; TP: Według nurtu sygnału

### 5.3 RSI na wsparciu
- Kontekst, H4: Cena na wsparciu lub oporze
- Sygnał, H1: RSI wraca z wyprzedania lub wykupienia
- Łączenie: wszystkie warunki muszą być spełnione
- Ważność po sygnale: 4 świece H1
- Godziny wejścia (NY): London 02:00–04:40, NY 07:00–10:00
- SL: Według nurtu sygnału; TP: Według nurtu sygnału

### 5.4 Przecięcie średnich
- Kontekst, D: Kierunek trendu ze średnich
- Sygnał, H1: Przecięcie średnich
- Łączenie: wszystkie warunki muszą być spełnione
- Ważność po sygnale: 4 świece H1
- Godziny wejścia (NY): Cała doba
- SL: Według nurtu sygnału; TP: Według nurtu sygnału

### Twoje własne strategie
Zaprojektuj do 10 dodatkowych strategii z klocków z sekcji 6. Każda potrzebuje jednego zdania uzasadnienia, dlaczego miałaby działać, zapisanego przed testem. Co najmniej jedna ma używać nurtu: Wybicia, bo strategie startowe go pomijają. Nie twórz strategii, które różnią się tylko jednym parametrem. To są warianty i wchodzą do limitu wariantów.

## 6. Definicje klocków
Każdy klocek to osobny moduł z tym samym interfejsem: wejściem są świece jednego interwału i parametry, a wyjściem zdarzenia z kierunkiem, strefą cenową, `known_at`, warunkiem unieważnienia oraz proponowanym SL i TP. Nowy klocek można dodać bez zmian w silniku.

### Harmoniczne
- Które formacje wykrywa program? Gartley, Bat, Butterfly, Crab
- O ile proporcja może odbiegać od wzorca? ±3 punkty procentowe
- Co jest szczytem i dołkiem dla punktów X, A, B, C? Swing z 5 świec
- Kiedy formacja daje sygnał? Gdy cena dotknie strefy D wyliczonej z X, A, B i C
- Co unieważnia formację? Zamknięcie świecy za dalszą krawędzią strefy D
- Gdzie stoi SL? Za X w Gartleyu i Bacie, za strefą D w Butterfly i Crabie
- Gdzie są cele? 38.2% i 61.8% ruchu od A do D

### Fibonacci
- Od czego liczyć Fibo, gdy potwierdza harmoniczną? Od pierwszego odbicia ze strefy D
- Która strefa zniesienia się liczy? 61.8–78.6%
- Jak duży musi być ruch, od którego mierzę Fibo? Co najmniej 2 × ATR(14)
- Co jest reakcją na strefę? Dotknięcie i zamknięcie świecy w stronę transakcji
- Gdzie stoi SL, gdy Fibo jest sygnałem? Za początkiem ruchu (100%)
- Gdzie są cele, gdy Fibo jest sygnałem? Koniec ruchu (0%), potem 127.2%

### Price action
- Kiedy poziom jest wsparciem lub oporem? Co najmniej 2 wcześniejsze odbicia
- Jak szeroka jest strefa wokół poziomu? ±0.25 × ATR(14)
- Co jest pin barem? Knot to co najmniej 2/3 świecy
- Co jest objęciem? Korpus obejmuje poprzedni korpus
- Gdzie stoi SL, gdy sygnałem jest świeca? Za knotem świecy sygnału
- Gdzie jest cel, gdy sygnałem jest świeca? Najbliższy przeciwny poziom

### Podążanie za trendem
- Które średnie? SMA 50 i 200
- Kiedy trend jest wzrostowy? Szybka nad wolną i zamknięcie nad szybką
- Kiedy wychodzić, gdy sygnałem jest przecięcie? Przy przeciwnym przecięciu
- Gdzie stoi SL przy przecięciu? 2 × ATR(14) od wejścia

### Oscylatory
- Jakie ustawienia RSI? RSI 14, progi 30 i 70
- Kiedy RSI daje sygnał? Gdy zamknie się z powrotem między progami
- Jak liczyć dywergencję? Dwa potwierdzone swingi ceny i RSI w tych samych świecach
- Gdzie stoi SL? Za ostatnim ekstremum ceny
- Kiedy wychodzić? Gdy RSI dojdzie do 50

### Wybicia
- Jak długi kanał Donchiana? 20 świec
- Co jest wybiciem? Samo przebicie poziomu
- Jakie godziny ma zakres Asia? (czas nowojorski) 20:00–00:00
- Gdzie stoi SL? 2 × ATR(20) od wejścia
- Kiedy wychodzić? Przebicie kanału z 10 świec w drugą stronę

### Proporcje formacji harmonicznych
| Formacja | B jako zniesienie XA | C jako zniesienie AB | CD jako rozszerzenie BC | D względem XA |
| --- | --- | --- | --- | --- |
| Gartley | 0.618 | 0.382–0.886 | 1.272–1.618 | 0.786 |
| Bat | 0.382–0.500 | 0.382–0.886 | 1.618–2.618 | 0.886 |
| Butterfly | 0.786 | 0.382–0.886 | 1.618–2.240 | 1.272 |
| Crab | 0.382–0.618 | 0.382–0.886 | 2.618–3.618 | 1.618 |
| Deep Crab | 0.886 | 0.382–0.886 | 2.240–3.618 | 1.618 |

- Tolerancję z odpowiedzi stosuj do B, C i D mierzonych względem XA lub AB. Rozszerzenie BC jest dodatkowym warunkiem z tą samą tolerancją względną.
- Strefa D to część wspólna przedziału wyznaczonego z XA i przedziału wyznaczonego z BC. Jeśli nie mają części wspólnej, formacji nie ma.
- X, A, B i C muszą być potwierdzonymi swingami, zanim cena dotknie strefy D. Jeśli dotknie jej wcześniej, formacja przepada i trafia do statystyki pominiętych.
- Jeśli po C cena przebije C, zanim dojdzie do strefy D, formacja przepada.
- Gdy kilka formacji pasuje do tych samych punktów, zostaw tę z najmniejszym łącznym odchyleniem i zapisz pozostałe.
- W Butterfly, Crabie i Deep Crabie D leży za X, dlatego SL za X jest tam niedopuszczalny.
- Przykłady do testów, dla ruchu XA równego 1: Gartley B 0.618, C 0.618, D 0.786; Bat B 0.500, C 0.618, D 0.886; Butterfly B 0.786, C 0.618, D 1.272; Crab B 0.618, C 0.700, D 1.618. Każdy musi zostać rozpoznany jako dokładnie jedna formacja, w wersji byczej i niedźwiedziej.

### Fibo jako potwierdzenie harmonicznej
Wariant na start: od pierwszego odbicia ze strefy D.
- „Od pierwszego odbicia ze strefy D”: po dotknięciu strefy D czekaj na potwierdzony swing w stronę transakcji na niższym interwale. Zmierz ruch od ekstremum w strefie D do tego swingu. Potwierdzeniem jest reakcja w wybranej strefie zniesienia tego ruchu.
- „Od ostatniego ruchu w stronę D”: zmierz rozszerzenia ostatniego ruchu na niższym interwale i sprawdź, czy 127.2% lub 161.8% wypada w strefie D.
- „Od ruchu XA”: strefa zniesienia pokrywa się wtedy z definicją formacji. Strefa 61.8–78.6% przepuszcza Gartleya, a odrzuca Bata, Butterfly i Craba, więc taki filtr tylko wybiera typ formacji.

## 7. Protokół badania
- Jak dzielimy historię? Test kroczący, a ostatnie 3 lata zamknięte w sejfie
- Ile razy można otworzyć sejf? Raz na strategię, z zapisem w historii
- Od ilu transakcji wynik dostaje werdykt? 100
- Z czym porównujemy strategię? Z 1000 losowych strategii o tych samych godzinach, SL i TP
- Czy program sprawdza wkład każdego klocka? Zawsze: test bez każdego klocka po kolei
- Ile wariantów ustawień można sprawdzić w jednej strategii? Do 20

**Zamrożenie protokołu.** Zanim policzysz pierwszy wynik strategii na prawdziwych cenach, zapisz `docs/protokol.md`: listę strategii z uzasadnieniami, dokładne reguły, warianty, podział dat, koszty, miary i progi werdyktu. Wypchnij go do publicznego repozytorium. Data commita dowodzi, że zasady powstały przed wynikami. Późniejszą zmianę protokołu dopisz jako aneks z powodem. Wyniki sprzed aneksu zostają w raporcie. Do sprawdzania danych i detektorów możesz używać prawdziwych cen wcześniej, ale bez liczenia zysku.

**Budżet.** Najwyżej 14 strategii i najwyżej 20 wariantów na strategię. Gdy budżet się skończy, badanie też się kończy. Nie dokładaj prób dlatego, że nic nie wyszło.

**Podział danych.** Sejf jest oddzielony od reszty: silnik odmawia jego odczytu, dopóki strategia nie jest zamrożona. W teście kroczącym ustawienia wybierasz na wcześniejszym oknie, a wynik liczysz na następnym. Między oknami zostaw przerwę nie krótszą niż najdłuższa możliwa transakcja.

**Otwarcie sejfu.** Robisz to sam, bez pytania, jeden raz i dla wszystkich strategii „Obiecujących” naraz. Przed otwarciem wypchnij commit z ich ostateczną wersją. Po otwarciu niczego już nie poprawiaj. Jeśli żadna nie jest „Obiecująca”, sejf zostaje zamknięty.

**Porównanie z losowymi wejściami.** Losowe strategie mają tę samą liczbę transakcji, te same pary, kierunki, godziny, rozkład SL i TP oraz koszty. Podaj, od jakiego odsetka z nich strategia jest lepsza.

**Wkład klocków.** Dla strategii z klocków A + B + C policz także wersje bez każdego z nich. Podaj zmianę średniego wyniku w R i liczby transakcji. Zaznacz, gdy klocek tylko zmniejsza liczbę transakcji, a nie poprawia wyniku ponad niepewność. Te wersje służą wyjaśnieniu, więc nie wolno z nich wybierać nowej strategii.

**Niepewność.** Podaj 95% przedział dla średniego wyniku w R metodą bootstrapu blokowego po tygodniach, ze wszystkimi parami razem, bo pary z tą samą walutą nie są niezależne. Podaj też Deflated Sharpe Ratio (Bailey i López de Prado) z liczbą prób z licznika. Przy ocenie wielu strategii naraz zastosuj poprawkę Holma.

**Werdykt.** Każda strategia dostaje jeden:
- „Za mało danych”: mniej transakcji niż próg z odpowiedzi.
- „Brak przewagi”: dolna granica przedziału jest równa 0R lub niższa, strategia nie bije 95% losowych albo wynik znika po poprawce Holma.
- „Obiecująca”: dolna granica jest powyżej 0R po kosztach, wynik przechodzi poprawkę Holma, strategia bije co najmniej 95% losowych i nadal zarabia przy kosztach większych o połowę.
- „Potwierdzona w sejfie”: była obiecująca, a wynik w sejfie po kosztach też jest dodatni i mieści się w przedziale z testu.

Obok werdyktu zawsze podaj liczbę transakcji i liczbę prób. Nie używaj słów „pewna” ani „zyskowna” i nie obiecuj przyszłych wyników.

## 8. Dane i koszty
### Dane
- Które pary testujemy? EURUSD, AUDUSD, EURAUD, EURGBP, USDCHF
- Od kiedy bierzemy historię? Od 2009, czyli wszystko, co jest
- Z jakich świec składamy interwały? Tylko z M1, resztę liczy program
- O której zaczyna się świeca H4 i D? 17:00 NY, początek doby FX
- Co przy brakujących danych? Bez wejść w pobliżu luki, transakcja przez lukę oznaczona
- Co, gdy EODHD ma za mało danych M1 dla pary? Pomiń parę, która ma mniej niż 8 lat danych M1

### Koszty i realizm
- Założony spread w pipsach: EURUSD 1, AUDUSD 1.4, EURAUD 2.5, EURGBP 1.6, USDCHF 1.6
- Jaki poślizg na wejściach rynkowych i SL? 0.5 pipsa
- Co ze spreadem wokół 17:00 NY? Bez wejść w tym czasie, spread 3 razy większy
- Co, gdy SL i TP mieszczą się w jednej świecy M1? Licz stratę
- Jak liczyć swap? 0.5 pipsa kosztu za noc, w środę potrójnie
- Co z pozycją na weekend? Zamknij w piątek o 16:00 NY
- Jak długo może trwać transakcja? Do 5 dni
- Czy SL ma limit w pipsach? Bez limitu, wynik liczony w R

Spready i swap to założenia, a nie dane z mojego brokera. W raporcie pokaż dodatkowo, przy jakim spreadzie każda strategia przestaje zarabiać.

### Co wiadomo o EODHD
Stan z dokumentacji z grudnia 2026. Żadnego z tych punktów nie sprawdzono jeszcze prawdziwym zapytaniem.
- Adres: `https://eodhd.com/api/intraday/EURUSD.FOREX?interval=1m&from=...&to=...&fmt=json`, czas w sekundach Unix, UTC. Pary mają końcówkę `.FOREX`.
- M1 ma być dostępne od 2009, a M5 i H1 od października 2020.
- Jedno zapytanie M1 obejmuje najwyżej 120 dni i kosztuje 5 wywołań. Pełna historia jednej pary od 2009 to około 55 zapytań, czyli 275 wywołań.
- Plany płatne mają 100 000 wywołań na dobę i 1000 zapytań na minutę. Po błędzie 429 odczekaj czas z nagłówka `Retry-After`.
- Intraday dla FX jest w planach EOD + Intraday oraz All-in-One.
- Dokumentacja nie mówi, czy ceny są bid, czy mid. Ustal to, jeśli się da. Jeśli nie, przyjmij mid, dolicz połowę spreadu z każdej strony i zapisz to założenie.
- Na forum Wealth-Lab zgłaszano krótką historię intraday dla krosów, w tym EURAUD i EURGBP.
- Nie używaj wolumenu FX jako warunku, dopóki nie wykażesz, co on w tych danych oznacza.

Surowe dane trzymaj w Parquet poza katalogiem repozytorium. Pobieraj tylko braki i nigdy nie nadpisuj surowych plików danymi po czyszczeniu. Źródło danych schowaj za interfejsem, żeby można je było wymienić.

## 9. Program
- Jak chcesz uruchamiać program? Program na Windows (.exe) pobierany z GitHuba
- Co ma być na ekranie wyniku? Werdykt jednym zdaniem, Krzywa wyniku w R i obsunięcie, Lista transakcji, Wykres każdej transakcji z zaznaczoną formacją, Wkład każdego klocka, Wynik w podziale na lata, pary i godziny
- W jakiej formie eksport? CSV z transakcjami i plik z ustawieniami strategii

Proponowana technologia: Python 3.12, Polars i Parquet do danych, Numba w pętli silnika, FastAPI z lokalnym interfejsem w przeglądarce lub oknie programu. Wybierz inną, jeśli masz lepszy powód. Plik .exe buduje GitHub Actions na maszynie z Windows i publikuje jako wydanie po scaleniu do `main`. Tag i wydanie tworzy sam workflow, bo z sesji chmurowej nie da się wypchnąć tagu. Workflow uruchamia też zbudowany .exe w trybie testowym na danych syntetycznych.

Ekrany:
1. **Strategie:** lista i edytor klocków bez pisania kodu. Przy każdym warunku rola, nurt, interwał i parametry. Pod spodem zdanie, które opisuje całą strategię zwykłym językiem.
2. **Test:** pary, zakres dat, koszty i postęp z możliwością przerwania.
3. **Wynik:** werdykt jednym zdaniem, Krzywa wyniku w R i obsunięcie, Lista transakcji, Wykres każdej transakcji z zaznaczoną formacją, Wkład każdego klocka, Wynik w podziale na lata, pary i godziny. Obok zawsze założenia o kosztach i danych.
4. **Porównanie:** kilka strategii obok siebie, z liczbą transakcji i liczbą prób.
5. **Dane:** zakres i luki dla każdej pary, pobieranie braków, klucz API.

Każda strategia zapisuje się w jednym czytelnym pliku, który można przenieść na drugi komputer.

## 10. Kolejność pracy
Przechodzisz do następnej fazy dopiero wtedy, gdy sam sprawdzisz wszystkie punkty odbioru. Jeśli punkt nie przechodzi, napraw przyczynę. Nie luzuj progu i nie wyłączaj testu.

**Faza 0. Start.** Zapytanie próbne do EODHD, zabezpieczenia z sekcji 4, plan w `docs/plan.md`, pierwszy commit.
Odbiór: EODHD zwraca świece EURGBP albo dokładny powód blokady jest zapisany. Próbny plik z fałszywym kluczem zostaje zablokowany przed commitem.

**Faza 1. Dane.** Najpierw sprawdź zasięg: dla każdej pary znajdź pierwszą datę z M1 i pobierz po jednym dniu z lat 2009, 2012, 2016, 2020 i 2026. Potem pobierz całość. Para z brakami: pomiń parę, która ma mniej niż 8 lat danych M1.
Odbiór: H1 złożone z M1 zgadza się z gotowym H1 z EODHD w okresie, w którym oba istnieją, także w tygodniach zmiany czasu w USA i Europie. Raport luk jest gotowy.

**Faza 2. Silnik i test kontrolny.** Realizacja na M1, koszty, wielointerwałowość, licznik prób. Testy z odbioru napisz przed silnikiem. Potem przeprowadź jedną prostą strategię na danych syntetycznych przez całą drogę, od świec do raportu, zanim dołożysz resztę.
Odbiór:
- Losowe wejścia z SL równym TP bez kosztów dają średnio 0R w granicach błędu, a z kosztami tracą tyle, ile wynoszą koszty w R. W tym jednym teście konflikt SL i TP w świecy M1 rozstrzygaj losowo, żeby zasada „licz stratę” nie zaniżała średniej.
- Wynik do dnia T jest identyczny niezależnie od tego, czy dane kończą się w T, czy rok później.
- Strategia, która specjalnie czyta niezamkniętą świecę H4, zostaje wykryta i zatrzymana.
- Zgadzają się ręcznie policzone przykłady: zwykły TP, zwykły SL, SL i TP w jednej świecy, luka przez SL, weekend, wejście o 17:00 NY.
- Subagent, który zna tylko specyfikację, napisał drugi silnik: prosty i wolny. Na tej samej próbce oba dają identyczną listę transakcji, a każda różnica jest wyjaśniona.

**Faza 3. Klocki.** Wszystkie wybrane nurty.
Odbiór: testy na danych syntetycznych przechodzą. Dla każdego klocka narysuj 20 losowo wybranych przykładów z prawdziwych danych, z zaznaczonymi punktami i chwilą `known_at`, obejrzyj obrazy i zapisz ocenę każdego. Szukaj też pominiętych przypadków, nie tylko błędnych. Wykresy trafiają do folderu prywatnego.

**Faza 4. Łączenie i statystyka.** Role, ważność sygnału, wkład klocków, losowe porównanie, test kroczący, sejf, werdykt.
Odbiór: na co najmniej 200 zestawach sztucznego szumu bez przewagi werdykt „Obiecująca” pojawia się najwyżej w 5% przypadków, a sztucznie dodaną wyraźną przewagę program znajduje.

**Faza 5. Badanie.** Zamroź protokół, uruchom strategie, policz werdykty i w razie potrzeby otwórz sejf.
Odbiór: każda liczba w raporcie daje się odtworzyć jednym poleceniem.

**Faza 6. Interfejs i wydanie.** Pięć ekranów z sekcji 9, budowa programu, instrukcja na jedną stronę.
Odbiór: w automatycznej przeglądarce odtwarzasz strategię 5.1 od zera i uruchamiasz test. Obejrzyj zrzuty każdego ekranu i popraw, co jest nieczytelne.

**Faza 7. Przegląd końcowy.** Zleć świeżemu subagentowi przegląd całości z zadaniem: znajdź powód, żeby nie wierzyć tym wynikom. Ma sprawdzić wiedzę z przyszłości, koszty, strefy czasowe i licznik prób. Jeśli błąd zmienia wyniki, popraw go, powtórz badanie z tym samym protokołem i opisz różnicę. Sejfu nie otwieraj dla nowych strategii.

## 11. Co dostaję na końcu
Jedna wiadomość po polsku, najwyżej na jeden ekran:
1. odpowiedź na pytanie z sekcji 1,
2. tabela strategii: werdykt, średni wynik w R z przedziałem, liczba transakcji, największe obsunięcie,
3. liczba prób i informacja, czy sejf był otwarty,
4. trzy najważniejsze decyzje, które podjąłeś za mnie, i link do pełnej listy „Do przejrzenia”,
5. czego nie udało się sprawdzić, na przykład działania .exe na moim komputerze, z linkiem do listy odbioru,
6. link do repozytorium i do wydania.

Pełny raport dołącz jako plik z folderu prywatnego.

## 12. Czego nie robić
- Nie pokazuj samej skuteczności w procentach bez średniego wyniku w R.
- Nie ukrywaj strategii, które wypadły słabo.
- Nie zmieniaj po cichu definicji strategii, żeby poprawić wynik.
- Nie dodawaj połączenia z brokerem, alertów na żywo ani modeli uczenia maszynowego.
- Nie używaj ogólnych bibliotek do backtestu, jeśli nie potrafisz pokazać, że spełniają sekcję 3.

Praca jest skończona dopiero wtedy, gdy każdy punkt w `docs/zadania.json` ma `passes: true` z dowodem albo opisany powód blokady, a raport z sekcji 11 jest wysłany. Do tego czasu po każdym punkcie bierz następny.

Zacznij teraz od fazy 0 i pracuj do końca fazy 7.
