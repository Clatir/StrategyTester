# Moduł: program (web)

Serwer FastAPI na `127.0.0.1` i strona bez zależności z sieci. `web/api.py` to adresy, `testy.py` składa badanie z wyboru użytkownika, `wyniki.py` trzyma wyniki, `praca.py` liczy w tle, `start.py` uruchamia i zamyka, `static/` to pięć ekranów.

## Reguły
- Zapytanie z innym nagłówkiem `Host` albo zmieniające stan bez `X-Tester: 1` jest odrzucane. Bez tego dowolna strona w przeglądarce mogłaby sterować programem.
- Klucz EODHD jest zapisywany dopiero po udanej próbie i nigdy nie wraca w odpowiedzi. Na Windows szyfruje go system dla zalogowanego użytkownika.
- Test uruchamia tę samą drogę co badanie (`badanie.zbadaj`). Bez wariantów cały zakres jest testem. Z wariantami pierwsze trzy lata służą tylko do nauki.
- Poprawka Holma obejmuje każdą strategię, którą program kiedykolwiek policzył na tych danych (`wyniki.rodzina`).
- Zły wybór na ekranie albo brak świec jest zgłaszany przed dopisaniem próby do licznika.
- Naraz trwa jedna praca. Przerwanie kończy procesy od razu.
- Tryb próbny (`--probny`) używa sztucznych cen i osobnego licznika. Jego wyniki nigdy nie trafiają na listę prawdziwych.
- Program bez okna zamyka się po 15 minutach bez zapytań. Otwarta strona pyta cały czas, a trwające liczenie go podtrzymuje.

## Pułapki
- Teksty z plików (nazwy strategii) strona wstawia tylko przez `textContent`.
- Nowy moduł czytający surowe świece zatrzyma test sejfu; dopisz go tam świadomie.
- `sprawdz-program` to samosprawdzenie zbudowanego .exe. Uruchamia je workflow wydania.

## Wydanie
`wydanie/zbuduj.py` buduje jeden plik. Workflow `wydanie.yml` robi to na Windows, uruchamia samosprawdzenie i po scaleniu do `main` publikuje wydanie, gdy wersja w `tester/__init__.py` i `pyproject.toml` jest nowa i co najmniej 1.0.0.
