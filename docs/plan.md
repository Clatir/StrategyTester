# Plan

Tylko praca do zrobienia. Zamknięte zadania znikają stąd, a ich dowody są w `docs/zadania.json`. Wykonawca „główna” to sesja prowadząca.

| Zadanie | Gotowe, gdy | Wykonawca | Przegląd |
|---|---|---|---|
| **Faza 1. Dane** | | | |
| 1a. Magazyn M1 (Parquet poza repozytorium), pobieranie braków, limity | przerwane pobieranie wznawia się bez powtórek | główna | high |
| 1b. Składanie interwałów z M1, czas NY | testy zmiany czasu USA i Europy | główna | xhigh |
| 1c. Kontrola H1 z EODHD, raport luk, bid czy mid | punkty 1.1–1.3 | główna | high |
| **Faza 2. Silnik** | | | |
| 2a. Reguły realizacji zapisane słownie, testy odbioru przed kodem | testy istnieją i nie przechodzą | główna | xhigh |
| 2b. Silnik M1 (Numba), koszty, licznik prób, ochrona przed przyszłością | punkty 2.1–2.4, 2.6 | główna | xhigh |
| 2c. Drugi silnik z samych reguł | punkt 2.5 | subagent Opus | porównanie list |
| **Faza 3. Klocki** | | | |
| 3a. Swingi, ATR, harmoniczne, Fibo, price action, trend, oscylatory, wybicia | punkt 3.1 | główna | xhigh |
| 3b. Wykresy przykładów i ich ocena | punkt 3.2 | główna | high |
| **Faza 4. Łączenie i statystyka** | | | |
| 4a. Role, ważność, wkład klocków, losowe porównanie, test kroczący, sejf, werdykt | punkty 4.1, 4.2 | główna | xhigh |
| **Faza 5. Badanie** | | | |
| 5a. Protokół zamrożony i wypchnięty | punkt 5.1 | główna | świeże oko |
| 5b. Obliczenia, werdykty, sejf, raport | punkt 5.2 | główna | świeże oko |
| **Faza 6. Interfejs i wydanie** | | | |
| 6a. Pięć ekranów | punkty 6.1, 6.2 | subagent Sonnet, główna | high |
| 6b. Budowa .exe, wydanie, instrukcja | punkty 6.3, 6.4 | główna | high |
| **Faza 7. Przegląd końcowy** | punkty 7.1, 7.2 | subagent Opus | – |
