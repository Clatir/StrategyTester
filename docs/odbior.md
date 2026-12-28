# Lista odbioru na Twoim komputerze

Tego nie da się sprawdzić w chmurze. Lista nie wstrzymuje pracy.

| Nr | Jak sprawdzić | Oczekiwany efekt | Co oznacza błąd |
|---|---|---|---|
| O1 | Uruchom `TesterStrategii-Instalator.exe` i zainstaluj program | Program jest w menu Start, a po uruchomieniu otwiera się przeglądarka z ekranem „Strategie” | Windows SmartScreen może ostrzec, bo plik nie jest podpisany: „Więcej informacji”, potem „Uruchom mimo to”. Inny błąd: prześlij plik `tester.log` z folderu danych programu |
| O2 | Ekran „Dane”: wpisz klucz EODHD i pobierz EURGBP | Pasek postępu dochodzi do końca, widać zakres dat | „Klucz odrzucony”: sprawdź klucz i czy plan EODHD obejmuje intraday |
| O3 | Ekran „Test”: uruchom strategię 5.1 na EURGBP | Ekran „Wynik” z werdyktem i krzywą | Zapisz treść komunikatu i `tester.log` |
| O4 | Uruchom instalator jeszcze raz, gdy program jest otwarty i nic nie liczy | Instalator sam zamyka program i instaluje go ponownie, a wyniki i klucz zostają | „Program jeszcze działa albo liczy test”: poczekaj na koniec testu albo go przerwij i zacznij jeszcze raz. Brak wyników po aktualizacji: niczego nie usuwaj i prześlij `tester.log` |
| O5 | W trakcie testu zostaw komputer na czas dłuższy niż ustawione usypianie | Komputer nie zasypia, a test dochodzi do końca | Komputer zasnął: test można wznowić, policzone pary zostają |
| O6 | Zamknij program i uruchom go ponownie | Program nie pyta drugi raz o klucz EODHD | Pyta: Windows nie odszyfrował klucza, wpisz go jeszcze raz i prześlij `tester.log` |
| O7 | Gdy wyjdzie wersja nowsza niż 1.2.0, zostaw program otwarty na kilka minut, a potem go zamknij i uruchom ponownie | Najpierw jedna linia „Wersja … jest pobrana”, po ponownym uruchomieniu „Co nowego” z nowym numerem na dole strony | „Nie zainstalowała się”: kliknij „Pobierz z GitHuba”, zainstaluj ręcznie i prześlij `tester.log` |
