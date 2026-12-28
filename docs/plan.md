# Plan

Tylko praca do zrobienia. Zamknięte zadania znikają stąd, a ich dowody są w `docs/zadania.json`.

Fazy 0–7 są zamknięte (wersja 1.0.0). Trwa szukanie przewagi w rundach (T56).

1. **Runda 1** (`docs/runda-1.md`): kalibracja nowej metody, strażnik na prawdziwych cenach, zamrożenie, wynik, odtworzenie, przegląd świeżym okiem, raport.
2. **Runda 2:** inne źródła sygnału. Szkic zapisany przed wynikiem rundy 1, żeby wynik nie podpowiadał pomysłów:
   - siła dolara i euro policzona z kilku par naraz, jako kontekst. Klocek widzi dziś tylko jedną parę, więc `Rynek` musi umieć podać świece innych, z tym samym `known_at`.
   - różnica dwuletnich stóp procentowych i jej zmiana (FRED, EBC), znana od chwili publikacji, a nie od daty, której dotyczy.
   - skrajne pozycje dużych graczy z raportu COT (CFTC): stan z wtorku, znany w piątek o 15:30 NY.
   - EODHD w naszym planie nie daje stóp ani kalendarza, a strony FRED, EBC i CFTC blokuje sieć sesji. Dostęp to decyzja właściciela.
3. **Runda 3:** łączenie, tylko gdy coś zarabia przed kosztami więcej niż losowe wejścia.
4. **Nieoglądane rynki:** USDJPY, USDCAD i złoto (T63), jeden raz, dla kandydatów ze wszystkich rund.
