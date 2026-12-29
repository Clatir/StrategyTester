# Przeszukiwanie 1: Automat na prawdziwych cenach

**Zamknięte 29.12.2026.** Policzone w wersji 1.7.0 na commicie `0f9fcae`, dokładnie według zasad niżej. Wynik jest w folderze prywatnym (`szukania/`). Drugie liczenie od zera, na kopii danych i licznika sprzed startu, dało to samo co do bitu i nie dopisało prób. Program nie zmienił godzin ani dni w żadnej strategii, która ma własne. Drugiego przeszukiwania na tych latach nie będzie.

**Zapisane 29.12.2026, zanim Automat policzył cokolwiek na prawdziwych cenach.** Dowodem kolejności jest data commita. Zlecił je właściciel (D28). To nie jest czwarta runda badania: nie ma tu nowych pomysłów, są tylko inne ustawienia strategii, które program już zna.

## Zlecenie
Dokładnie to, co robi przycisk „Uruchom przeszukiwanie” bez żadnych zmian na ekranie, w wersji 1.7.0. Nie dobieraliśmy niczego.

| Co | Wartość |
|---|---|
| Strategie | wszystkie z biblioteki, które mają dane |
| Szablon | „Po trochu wszystkiego”. Godziny i dni wpisane w strategii zostają (T102) |
| Konfiguracje | 2000, ziarno 0 |
| Pary | pięć z badania, razem |
| Lata | przesiew od 25.09.2009 do listopada 2014, sprawdzian od 2015 do 7 stycznia 2021 |
| Koszty | domyślne (D10) |
| Finaliści | najwyżej trzech |

Sejf zostaje zamknięty. Nowych rynków nie pobieramy.

## Co uznamy za wynik
- Liczy się tylko werdykt finalisty z lat sprawdzianu, według tych samych warunków co w `docs/protokol.md`. W poprawce Holma są wszystkie 43 strategie z pierwszego badania i trzech rund, z ich własnym p. Program sam widział tylko pierwsze badanie, więc wyniki rund dołożyliśmy do jego folderu przed startem. Bez nich próg byłby za łagodny.
- **Obiecująca** znaczy tu „kandydat”. Następny krok to jeden test na parach, których nikt nie oglądał (T63), i decyduje o nim właściciel.
- Każdy inny werdykt znaczy, że przeszukiwanie nic nie znalazło. Dobry wynik z samych lat przesiewu niczego nie zmienia, bo najlepsza z 2000 konfiguracji wygląda dobrze także wtedy, gdy żadna nie działa.
- Drugiego przeszukiwania z innym szablonem, ziarnem albo liczbą konfiguracji nie będzie, jeśli to nic nie znajdzie. Szukanie do skutku zawsze w końcu coś znajduje.

## Uczciwość
- Lata 2015–2020 na tych parach oglądamy piąty raz. Same strategie wybraliśmy, znając wyniki trzech rund, więc nawet dodatni werdykt jest słabszy, niż wygląda.
- Przeszukiwanie dodaje do licznika 2000 konfiguracji, finalistów i próby z ich testów. Finaliści zostają w poprawce Holma na zawsze i podnoszą próg dla każdej następnej strategii.
- Wynik, także słaby, jest w folderze prywatnym i w rozmowie z właścicielem. Tutaj nie ma z niego żadnej liczby.
