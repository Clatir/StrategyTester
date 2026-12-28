Program na Windows 10 i 11.

**`TesterStrategii-Instalator.exe`** instaluje program tylko dla Ciebie, bez uprawnień administratora. Ten sam plik aktualizuje wcześniejszą wersję: zamyka ją, gdy nic nie liczy, a ceny, wyniki, strategie i licznik prób zostawia bez zmian. W trakcie testu aktualizacja poczeka na Ciebie i niczego nie przerwie. Odinstalowanie w ustawieniach Windows też nie usuwa danych.

Od wersji 1.2.0 program sam sprawdza nowe wydania, pobiera je w tle i instaluje, gdy go zamkniesz. Wyłącznik jest pod numerem wersji na dole strony.

`TesterStrategii.exe` to ten sam program w jednym pliku, bez instalacji. Uruchamia się wolniej, bo za każdym razem się rozpakowuje.

Pliki nie są podpisane, więc Windows może ostrzec przy pierwszym uruchomieniu: „Więcej informacji”, potem „Uruchom mimo to”. Sumy kontrolne są w `SHA256.txt`.

Do pobrania cen potrzebny jest własny klucz EODHD z planem obejmującym dane intraday. Klucz zostaje tylko na Twoim komputerze. Instrukcja na jedną stronę: `docs/instrukcja.md`.
