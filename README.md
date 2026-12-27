# Tester strategii retailowych

Program sprawdza, czy popularne strategie forex (formacje harmoniczne, Fibonacci, RSI, średnie, wybicia, świece) mają przewagę po kosztach, i pokazuje, co wnosi każdy klocek strategii. Wejścia i wyjścia liczy na świecach M1, z kosztami i bez wiedzy z przyszłości.

- **Specyfikacja:** `docs/specyfikacja.md`
- **Protokół badania** zapisany przed wynikami: `docs/protokol.md` (powstaje w fazie 5)
- **Decyzje:** `docs/decyzje.md`
- **Uruchomienie w kodzie:** `scripts/start.sh`, sprawdzenie całości: `scripts/sprawdz.sh`

## Dlaczego nie ma tu wyników
Dane pochodzą z EODHD. Regulamin dla użytku osobistego nie pozwala ich udostępniać, także na wykresach i w raportach, a publikację wyników wyliczonych z tych danych trzeba uzgodnić z EODHD. Dlatego repozytorium zawiera tylko kod, testy na danych syntetycznych, dokumentację i protokół. Wyniki są prywatne.

Program służy do badania historii. Nie składa zleceń i nie jest poradą inwestycyjną.
