# Zmiany

## 1.1.0 (2026-12-28)
- Obok godzin wejścia można wybrać dni tygodnia, w strategii i w wariancie.
- Pozycję można trzymać przez weekend, do 60 dni, a po pierwszej części zysku przenieść SL na cenę wejścia.
- Zamiast TP strategia może wychodzić wtedy, gdy kończy się jej kontekst.
- Nowe klocki: korekty mierzone falami (1:1, AB=CD, złoty środek), sekwencja szczytów i dołków, kierunek dnia oraz cel na nietkniętym szczycie albo dołku.
- Strategia może porównywać pary: siła obu walut pary i dywergencja między parami (SMT).
- Dwanaście nowych strategii, od 9.1 do 10.4.
- Wynik mówi, które wersje strategii grały w teście. Dotąd był przy nim tylko opis wersji podstawowej.
- „Kiedy przestać” pokazuje się tylko przy strategii, która wykazała przewagę.
- Najwyższy i najniższy punkt krzywej w raporcie liczą się ze wszystkich transakcji, a nie z punktów wykresu.
- Strategie na liście idą po numerach, więc 10.1 jest po 9.8.

## 1.0.0 (2026-12-28)
- Ceny M1 z EODHD dla pięciu par od 2009 roku, pobierane Twoim kluczem, który zostaje na tym komputerze. Świece H1, H4 i D powstają z M1, a doba zaczyna się o 17:00 czasu nowojorskiego.
- 35 gotowych strategii: harmoniczne i Fibonacci, RSI, średnie, świece, wybicia, ICT, godziny i kalendarz, momentum oraz popularne wskaźniki. Własną składasz z tych samych klocków.
- Wejścia i wyjścia liczone na M1, zawsze ze spreadem, poślizgiem i swapem. Program odmawia wyniku strategii, która korzysta z wiedzy z przyszłości.
- Werdykt po teście kroczącym rok po roku i po porównaniu z 1000 losowych strategii. Wynik ma przedział, poprawkę na liczbę strategii i wkład każdego klocka.
- Wynik mówi też, kiedy przestać grać strategię, czego rozsądnie się po niej spodziewać i jaka przewaga mogła pozostać niezauważona.
- Licznik prób, którego nie da się wyzerować, i sejf z ostatnimi trzema latami, otwierany raz.
- Instalator bez praw administratora. Aktualizacja zachowuje ceny, wyniki i strategie i nie przerywa trwającego testu.
