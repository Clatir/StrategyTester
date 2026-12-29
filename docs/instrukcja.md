# Instrukcja na jedną stronę

**1. Zainstaluj.** Pobierz `TesterStrategii-Instalator.exe` z zakładki [Releases](https://github.com/Clatir/StrategyTester/releases) i kliknij dwa razy. Nie potrzebujesz praw administratora. Nowszą wersję program pobiera sam i instaluje, gdy go zamkniesz, a ceny, wyniki i strategie zostają. Wyłączysz to pod numerem wersji na dole strony. Windows może ostrzec przed nieznanym programem: „Więcej informacji”, potem „Uruchom mimo to”. Po starcie otwiera się karta przeglądarki. Program działa tylko na Twoim komputerze.

**2. Pobierz ceny.** Ekran **Dane**: wklej klucz EODHD i kliknij „Zapisz i sprawdź”, potem „Pobierz braki”. Pięć par od 2009 roku to kilka minut i ok. 1400 z 20 000 dziennych wywołań. Klucz zostaje na tym komputerze. Stopy procentowe i raporty COT pobiera osobny przycisk, bez klucza. Potrzebują ich tylko strategie 11.1–11.4 i klocki „Dane spoza wykresu”.

**3. Wybierz albo ułóż strategię.** Ekran **Strategie**: są gotowe: klasyczne, ICT, godzinowe i popularne wskaźniki. Własna składa się z kontekstu (kiedy wolno grać), jednego sygnału i potwierdzeń. Wybierasz też godziny i dni tygodnia, w których wolno wejść, oraz najmniejszy i największy SL i TP w pipsach. „Zarządzanie pozycją” przenosi SL na cenę wejścia, zamyka część pozycji albo prowadzi SL za ceną. Pod edytorem widać zdanie, które opisuje całość. Jeśli brzmi inaczej, niż myślisz o tej strategii, popraw warunki.

**4. Uruchom test.** Ekran **Test**: pary, daty, koszty, start. Obok przycisku widać, ile to potrwa. Lata od 2021 do lipca 2024 mają w EODHD zepsute ceny, a ostatnie trzy lata są w sejfie. Każdy uruchomiony wariant zostaje w liczniku prób na zawsze, bo im więcej prób, tym łatwiej o wynik z przypadku.

**Albo zostaw to programowi.** Ekran **Automat**: „Uruchom przeszukiwanie”. Program sam układa konfiguracje wybranych strategii, wybiera najlepsze na wcześniejszych latach i sprawdza je na późniejszych. Możesz dodać kilka przeszukiwań do kolejki i zostawić komputer na noc. Jedną strategię przeszukasz przyciskiem „Przeszukaj ustawienia” na ekranie **Strategie**. W „Więcej ustawień” dopiszesz wtedy własne wartości, na przykład SL „1-3 co 0,5” (× ATR). Najczęstszy uczciwy wynik to „Nic nie przeszło sprawdzianu”.

**5. Czytaj wynik od góry.**
- **Werdykt.** „Obiecująca” znaczy: przedział wyniku nad zerem, lepsza od 95% losowych wejść, odporna na wyższe koszty i na liczbę prób. „Brak przewagi” podaje powód. „Za mało danych” to mniej niż 100 transakcji.
- **Średni R** to wynik jednej transakcji w jednostkach ryzyka. 0,1R przy ryzyku 100 zł to 10 zł. Trafność bez średniego R nic nie mówi.
- **Kiedy przestać** (tylko przy strategii, która wykazała przewagę). Spadek większy niż podany, liczony od początku roku, zdarza się tej strategii raz na 20 lat. Po takim spadku przestań grać i sprawdź ją od nowa.
- **Wkład klocka** pokazuje, o ile zmienia się wynik po jego usunięciu.
- **Symulator konta** liczy, jak często ta strategia doszłaby do celu, zanim złamie limity straty. Porównaj tę liczbę z grą bez przewagi, która stoi obok.
- **Transakcje.** Kliknięcie otwiera wykres z zaznaczoną formacją i chwilą, w której każdy warunek był znany.

**6. Zanim zagrasz naprawdę.** Jeśli broker bierze prowizję, dolicz ją do spreadu: 7 USD za lot to ok. 0,7 pipsa na EURUSD. Zacznij od konta demo albo najmniejszego lota i porównaj swoje transakcje z tymi z testu. Różnice w cenach wejścia pokażą, czy założone koszty są prawdziwe.

**7. Sejf.** Strategię „Obiecująca” można raz sprawdzić na ostatnich trzech latach. Po otwarciu ta wersja strategii nie dostanie drugiej próby.

**8. Przenieś na inny komputer.** Strategia to jeden plik: „Pobierz plik”, a tam „Wczytaj z pliku”. Tak samo można przenieść cały wynik.

**Gdy coś nie działa:** zamknij program przyciskiem na dole strony i uruchom ponownie. Dziennik `tester.log` leży w folderze danych, który pokazuje ekran **Dane**. Klucza w nim nie ma.
