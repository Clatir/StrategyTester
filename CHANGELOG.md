# Zmiany

## W przygotowaniu
- Układy z nagrań Łukasza Fijołka jako klocki i dziewięć strategii (9.1–9.9): OneToOne, AB=CD, złoty środek, overbalance, POK, spóźnione wejście, markowanie, XABCD i reakcja na klastrze. To nasz zapis reguł, z jawną listą założeń.
- Osobne badania z własnym protokołem i folderem wyników: `tester badanie --repo … --folder …`.

## 1.0.0 (2026-12-28)
- Ceny M1 z EODHD dla pięciu par od 2009 roku, pobierane Twoim kluczem, który zostaje na tym komputerze. Świece H1, H4 i D powstają z M1, a doba zaczyna się o 17:00 czasu nowojorskiego.
- 35 gotowych strategii: harmoniczne i Fibonacci, RSI, średnie, świece, wybicia, ICT, godziny i kalendarz, momentum oraz popularne wskaźniki. Własną składasz z tych samych klocków.
- Wejścia i wyjścia liczone na M1, zawsze ze spreadem, poślizgiem i swapem. Program odmawia wyniku strategii, która korzysta z wiedzy z przyszłości.
- Werdykt po teście kroczącym rok po roku i po porównaniu z 1000 losowych strategii. Wynik ma przedział, poprawkę na liczbę strategii i wkład każdego klocka.
- Wynik mówi też, kiedy przestać grać strategię, czego rozsądnie się po niej spodziewać i jaka przewaga mogła pozostać niezauważona.
- Licznik prób, którego nie da się wyzerować, i sejf z ostatnimi trzema latami, otwierany raz.
- Instalator bez praw administratora. Aktualizacja zachowuje ceny, wyniki i strategie i nie przerywa trwającego testu.
