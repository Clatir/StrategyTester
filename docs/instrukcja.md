# Instrukcja na jedną stronę

**1. Uruchom.** Pobierz `TesterStrategii.exe` z zakładki [Releases](https://github.com/Clatir/StrategyTester/releases) i kliknij dwa razy. Windows może ostrzec przed nieznanym programem: „Więcej informacji”, potem „Uruchom mimo to”. Pierwszy start trwa do minuty, potem otwiera się karta przeglądarki. Program działa tylko na Twoim komputerze.

**2. Pobierz ceny.** Ekran **Dane**: wklej klucz EODHD i kliknij „Zapisz i sprawdź”, potem „Pobierz braki”. Pięć par od 2009 roku to kilka minut i ok. 1400 z 20 000 dziennych wywołań. Klucz zostaje na tym komputerze.

**3. Wybierz albo ułóż strategię.** Ekran **Strategie**: jest dziesięć gotowych. Własna składa się z kontekstu (kiedy wolno grać), jednego sygnału i potwierdzeń. Pod edytorem widać zdanie, które opisuje całość. Jeśli brzmi inaczej, niż myślisz o tej strategii, popraw warunki.

**4. Uruchom test.** Ekran **Test**: pary, daty, koszty, start. Lata od 2021 do lipca 2024 mają w EODHD zepsute ceny, a ostatnie trzy lata są w sejfie. Każdy uruchomiony wariant zostaje w liczniku prób na zawsze, bo im więcej prób, tym łatwiej o wynik z przypadku.

**5. Czytaj wynik od góry.**
- **Werdykt.** „Obiecująca” znaczy: przedział wyniku nad zerem, lepsza od 95% losowych wejść, odporna na wyższe koszty i na liczbę prób. „Brak przewagi” podaje powód. „Za mało danych” to mniej niż 100 transakcji.
- **Średni R** to wynik jednej transakcji w jednostkach ryzyka. 0,1R przy ryzyku 100 zł to 10 zł. Trafność bez średniego R nic nie mówi.
- **Wkład klocka** pokazuje, o ile zmienia się wynik po jego usunięciu.
- **Transakcje.** Kliknięcie otwiera wykres z zaznaczoną formacją i chwilą, w której każdy warunek był znany.

**6. Sejf.** Strategię „Obiecująca” można raz sprawdzić na ostatnich trzech latach. Po otwarciu ta wersja strategii nie dostanie drugiej próby.

**7. Przenieś na inny komputer.** Strategia to jeden plik: „Pobierz plik”, a tam „Wczytaj z pliku”. Tak samo można przenieść cały wynik.

**Gdy coś nie działa:** zamknij program przyciskiem na dole strony i uruchom ponownie. Dziennik `tester.log` leży w folderze danych, który pokazuje ekran **Dane**. Klucza w nim nie ma.
