# Moduł: dane

Pliki: `src/tester/dane/`, `czas.py`, `swiece.py`, `sejf.py`. Pełny raport liczbowy: folder prywatny, `kontrola_danych.md` (`tester kontrola-danych`).

## Droga danych
1. `eodhd.py` pobiera M1 (do 120 dni na zapytanie, 5 wywołań). Klucz tylko w nagłówku.
2. `magazyn.py` zapisuje każde zapytanie w osobnym pliku Parquet. Plik raz zapisany się nie zmienia; nazwa mówi, jaki zakres obejmuje.
3. `dostep.wczytaj` to jedyne wejście dla silnika: pilnuje sejfu, poprawia zegar, czyści.
4. `swiece.zloz` składa interwały. Świeca istnieje dopiero po zamknięciu (`znane` = `known_at`).

## Co naprawdę zwraca EODHD (sprawdzone 27.12.2026)
- **Początek:** M1 od 25.09.2009, nie od stycznia 2009. Dotyczy wszystkich pięciu par.
- **Zegar:** do znacznika 7.01.2021 23:59 czas jest nowojorski, choć opisany jako UTC. Od 8.01.2021 00:00 jest prawdziwe UTC. Pięć godzin powtarza się w obu wersjach. Dowody: tydzień otwiera się o „17:00” latem i zimą, NFP rusza ceną o „08:30”, a zwroty zgadzają się z H1 dopiero po przesunięciu o 4 lub 5 godzin.
- **Okres skażony 8.01.2021 – 31.07.2024:** M1 miesza dwa strumienie cen. Dołki leżą na pełnym pipsie i są zaniżone. Wejścia zabronione; wskaźniki mogą się na tym rozgrzewać.
- **Bid, nie mid:** EURAUD − EURUSD/AUDUSD ma stałe ujemne odchylenie, takie jak dla cen bid. W 2026 jest bliskie zera, więc ostatni rok może być mid.
- **H1 z EODHD** to inny strumień: EURUSD i AUDUSD są tam odwrotnością zaokrąglonych kursów. Nadaje się do kontroli zegara, nie do kontroli cen co do pipsa.
- **Weekend:** od 2021 są notowania z soboty i niedzieli. Wycinamy wszystko poza niedziela 17:00 – piątek 17:00 NY.

- **Dziury:** są wielodniowe braki po stronie EODHD (AUDUSD 04.2011, 04.2014, 05.2020; EURAUD 05.2011; EURGBP 11.2013, 09.2016; USDCHF 05.2021). Ponowne zapytania też zwracają zero świec.

## Stopy i COT
`dane/makro.py` pobiera je poleceniem `tester pobierz-makro` do `<dane>/makro/`. Zasady publikacji opisuje `docs/runda-3.md`, a decyzje to T72–T75. `makro.Szereg.na` daje ostatnią znaną wartość, a `DaneM1.do` tnie szeregi razem ze świecami.

## Pułapki
- Bank Anglii odrzuca klienta o domyślnej nazwie biblioteki, a FRED zrywa połączenie z każdą inną. Nagłówek jest więc osobny dla Banku Anglii.
- Szereg CHF kończy się 31.07.2025. Potem pary z frankiem nie mają sygnałów ze stóp.
- Nowe zawieszenie publikacji COT trzeba dopisać do `ZALEGLE`, inaczej zaległe raporty będą znane za wcześnie.
- Po pobraniu nowych danych uruchom `tester kontrola-danych`. Bez niej `wczytaj` odmawia zakresu po 1.08.2024.
- Polars i `fork` się nie lubią: procesy uruchamiaj przez `rownolegle.pula` (spawn).
- `magazyn.czytaj_surowe` omija sejf. Wolno go używać tylko w `dane/` (pilnuje tego test).
- `kolce` działa tylko na danych od 2021. W starszym źródle pojedynczy długi knot to prawdziwy ruch.
