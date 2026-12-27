# Rejestr decyzji

D = ustalenia właściciela (ze specyfikacji), T = decyzje podjęte w trakcie pracy. Starej decyzji nie kasujemy: nowa wskazuje, którą zastępuje.

## Ustalenia właściciela (27.12.2026)
| Nr | Ustalenie | Źródło |
|---|---|---|
| D1 | Pełna autonomia: bez pytań, bez akceptacji planu, bez przystanków między fazami | spec. 2 |
| D2 | Zasady z sekcji 3 są nienaruszalne | spec. 3 |
| D3 | Publiczne repozytorium bez cen, wykresów z prawdziwymi cenami, transakcji i liczb z wyników | spec. 4 |
| D4 | Klucz EODHD tylko w nagłówku; w adresie nigdy nie ma `api_token` | spec. 4 |
| D5 | Cztery strategie startowe 5.1–5.4 i do 10 własnych, razem najwyżej 14, do 20 wariantów na strategię | spec. 5, 7 |
| D6 | Definicje klocków według sekcji 6 | spec. 6 |
| D7 | Test kroczący, ostatnie 3 lata w sejfie, sejf otwierany raz | spec. 7 |
| D8 | Werdykt od 100 transakcji, 1000 losowych strategii, wkład każdego klocka, poprawka Holma, DSR | spec. 7 |
| D9 | EURUSD, AUDUSD, EURAUD, EURGBP, USDCHF od 2009, tylko z M1; H4 i D od 17:00 NY | spec. 8 |
| D10 | Koszty: spread 1 / 1,4 / 2,5 / 1,6 / 1,6 pipsa, poślizg 0,5, swap 0,5 za noc (środa ×3), spread ×3 wokół 17:00 NY | spec. 8 |
| D11 | Weekend: zamknięcie w piątek o 16:00 NY; transakcja do 5 dni | spec. 8 |
| D12 | Program .exe na Windows, pięć ekranów, eksport CSV i pliku strategii | spec. 9 |
| D13 | Robimy od razu wersję finalną, nie MVP: pełny zakres faz 0–7 | wiadomość z 27.12.2026 |

## Decyzje podjęte w trakcie
Format: numer, data, wybór | opcje | powód | jak cofnąć.

**T1** (27.12.2026) Wyniki trafiają do folderu ze zmiennej `TESTER_WYNIKI`, a do właściciela jako pliki w sesji. | `/mnt/project-files`, pliki w sesji | Folderu `/mnt/project-files` w tej sesji nie ma. | Ustawić zmienną na inny folder.

**T2** (27.12.2026) Python 3.12, NumPy i Numba w silniku, Polars tylko do Parquet i czasu, FastAPI z interfejsem w przeglądarce, bez bibliotek do backtestu. | Rust, pandas, gotowe biblioteki backtestowe | Zgodne z propozycją ze specyfikacji; każdą regułę realizacji widać w jednym pliku. | Wymiana modułu `silnik`.
