# Fazy 0–4: co zrobiono i czego nauczyły

## Faza 0–1. Start i dane
- Klucz nigdy nie trafia do adresu ani dziennika, a kontrola przed commitem blokuje klucze i dane rynkowe.
- Pięć par M1 z EODHD od 25.09.2009. Trzy wady źródła, o których dokumentacja milczy: zły zegar do 2021, skażone ceny od stycznia 2021 do lipca 2024 i ceny bid (T3–T5).
- Gotowe H1 z EODHD okazało się innym strumieniem cen. Dlatego punkt 1.2 zostaje niespełniony z opisanym powodem, a poprawność M1 potwierdzają otwarcie tygodnia, dane z rynku pracy USA i trójkąt walut.

## Faza 2. Silnik
- Reguły realizacji zapisane słownie przed kodem. Drugi, wolny silnik napisał ktoś, kto znał tylko specyfikację, i listy transakcji są takie same.
- Strażnik przyszłości liczy każdy klocek dwa razy: na pełnych i na uciętych danych.

## Faza 3. Klocki
- Każdy klocek ma po 20 losowych przykładów na prawdziwych cenach, obejrzanych bez liczenia zysku. Błędne przykłady z pierwszych rund skończyły się poprawkami z testami. Klocki dodane później przeszły to samo: 620 przykładów, żadnego złego, 10 wątpliwych, z których dwa poprawiły opis klocka.

## Faza 4. Badanie i kalibracja
- Trzy rundy przeglądu i świeże oko. Najważniejsze znaleziska: losowe strategie zbyt podobne do badanej, luka przy otwieraniu sejfu z ekranu, puste odpowiedzi EODHD zapisywane jako pobrane, moneta rozstrzygająca po potwierdzeniu.
- Kontrola na metodzie celowo zepsutej wymaga tylu zestawów co kontrola na szumie, bo podglądanie zawyża wynik tylko o ok. 0,01R (T38).
- Kalibracja na końcowym kodzie: na szumie „Obiecująca” w 1,5% zestawów bez kosztów i 0% z kosztami, metoda celowo zepsuta wykryta, dodany trend znaleziony w 100% zestawów. Pułapka: 0,35 dziennej zmienności dziennie to dla badania tej długości za mało, żeby przewagę wykrywać za każdym razem.
- Strażnik przyszłości zajmował ok. 95% czasu badania. Pokazała to dopiero próba generalna na pełnej liście, dlatego warto ją robić przed zamrożeniem zasad (T55).
- Program zbudowany w Wine działał w Wine, ale na czystym Windows by nie ruszył: brakowało `msvcp140.dll`. Budowa sprawdza to teraz sama.
