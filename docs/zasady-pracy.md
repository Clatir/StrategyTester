# Zasady pracy

Część wspólna trzech wcześniejszych programów właściciela, przeniesiona tu na jego polecenie (D22, 28.12.2026). Weszło tylko to, co obowiązuje w każdym z nich. Czytaj przed nowym zadaniem i przed wydaniem.

## 1. Co ma pierwszeństwo
1. Zasady nie do złamania z `CLAUDE.md` i zamrożony protokół badania.
2. Decyzje właściciela dla tego projektu (`docs/decyzje.md`, D).
3. Ten plik.

W czterech miejscach ten projekt ma własną, ważniejszą decyzję:

| Zasada wspólna | Tutaj |
|---|---|
| Po etapie pauza do słowa „dalej” | Praca idzie bez pauz i bez pytań (D1, D20). Wyjątek: sejf otwiera tylko właściciel |
| Szacunek przed etapem | Dodatkowo co pół godziny krótki stan prac z godziną końca (D14) |
| Wydanie tylko z CI | Najpierw instalator zbudowany lokalnie i wysłany w rozmowie, potem wydanie z CI (D15) |
| Zachowanie widoczne spoza zasad: pytanie | Rozstrzygamy sami według punktu 3 i wpisujemy do „Do przejrzenia” |

## 2. Rozmowa z właścicielem
- Po polsku, krótko, bez żargonu. Właściciel nie musi znać kodu, żeby zrozumieć odpowiedź.
- Przed większym zadaniem: co powstanie, co jest otwarte, ile to potrwa i o której się skończy. Szacunek opieraj na czasach faktycznych z `docs/postep.md`.
- Pytania zbieraj w jedną serię na początku. Każde ma gotowe odpowiedzi do wyboru, a pierwsza to rekomendacja z jednym zdaniem dlaczego.
- Brak odpowiedzi oznacza rekomendację. Praca nie staje na pytaniu.
- O rzecz rozstrzygniętą nie pytaj drugi raz.
- Wygląd, układ i nazwy pokazuj jako 2–4 warianty obok siebie, nie opisuj słowami.
- Gdy właściciela nie ma, zapisuj decyzje: co, dlaczego i jak cofnąć. Po powrocie zacznij od tej listy.
- Bez polecenia nie zaczynaj niczego spoza kolejki. Nic nieodwracalnego bez wyraźnej zgody: usuwanie danych, gałęzi i wydań, działania na kontach.

## 3. Kto o czym decyduje
- **Technika** (format, budowa kodu, wydajność, testy): sami. Wpis T w `docs/decyzje.md`.
- **Widoczne, ale wynika z zasad niżej i da się cofnąć jedną zmianą:** sami. Wpis T i pozycja w „Do przejrzenia” w `docs/postep.md`.
- **Zawsze decyzja właściciela:** znaczenie pojęć i progów, nowy automat, nowe powiadomienie, zmiana nazw i nawyków, usunięcie funkcji, zakres, nowe konto, klucz albo połączenie z siecią, koszty, zmiana decyzji D.
- Decyzji D nie zmieniaj bez pytania. Nowa decyzja wskazuje, którą zastępuje.
- Lista „Do przejrzenia” ma najwyżej 15 pozycji. Pokaż ją po wydaniu. Pozycja bez odpowiedzi do następnej wersji zostaje, jak jest.
- Gdy właściciel zmieni taką decyzję, zapisz wniosek, żeby nie powtórzyć tego wyboru.

**Jak ma się zachowywać program:**
- Ostrzega, nie blokuje. Blokuje tylko to, co zniszczyłoby dane, i sejf.
- Usuwanie i zmiany zbiorcze mają „Cofnij”. Pytanie przed działaniem tylko wtedy, gdy cofnąć się nie da.
- To samo słowo znaczy to samo na każdym ekranie. Usprawnienie obejmuje każde miejsce z danym pojęciem, więc zacznij od wyszukania go w całym kodzie.
- Brak danych to „brak danych”, nigdy zgadywanie. Liczba jest ta sama wszędzie, a szacunek podpisany jako szacunek.
- Najcichszy sposób, który wystarcza: jedna linia z „×” zamiast okna.
- Zwykłe słowa zamiast symboli i skrótów. Kolor zawsze coś znaczy.
- Działa bez internetu. Każde połączenie z siecią da się wyłączyć albo rusza dopiero po kliknięciu.
- Pełny zakres w zwykłej wersji zamiast MVP. Bez dodatków na zapas.
- Miejsca i skróty, do których właściciel przywykł, zostają. Nowe dochodzi obok.
- Wzorów szukaj najpierw w tym programie, potem w pozostałych programach właściciela, a dopiero potem wymyślaj.

## 4. Kod i dane
- Interfejs i dokumenty po polsku, komentarze w kodzie po angielsku i tylko o powodach.
- Obliczenia to czyste funkcje, osobno od plików, sieci i ekranu. Folder danych zapisuje tylko jeden proces.
- Nowe pole dochodzi obok starych. Zmiana, która psuje stary zapis, wymaga kroku przejścia i testu.
- Plik uszkodzony albo z nowszej wersji: pomiń, powiedz o nim, nigdy nie nadpisuj. Zapis jest cały albo wcale.
- Dane, klucze i zrzuty właściciela nigdy nie trafiają do repozytorium. Pliki do testów są sztuczne.
- Wersje bibliotek i narzędzi są przypięte. Akcje CI przypięte do pełnego skrótu, uprawnienia do zapisu ma tylko zadanie, które wydaje.
- Po trudnej pułapce dopisz regułę do `docs/moduly/<moduł>.md`, żeby nikt nie trafił na nią drugi raz.

## 5. Testy
- Każda poprawka ma test, który na starym kodzie nie przechodzi. Sprawdź to, zanim uznasz ją za gotową.
- Każdy przykład ze specyfikacji jest testem.
- W trakcie pracy uruchamiaj tylko powiązany plik. Pełny zestaw raz, przed commitem.
- Żadnych stałych opóźnień: test czeka na warunek. Zegar i daty test ustawia sam.
- Testy nie łączą się z prawdziwą siecią i nie dotykają prawdziwych folderów użytkownika.
- Instalację i aktualizację sprawdza CI na Windows, nigdy komputer właściciela.
- Testu nie wyłączaj ani nie osłabiaj po to, żeby przeszedł.

## 6. Przegląd kodu
- Poziom zależy od ryzyka. Najwyższy: silnik, statystyka, dane, sejf, instalator i aktualizacja. Zwykły: ekrany. Lekki: dokumenty.
- Najwyżej trzy rundy. Pierwsza na całej zmianie, następne tylko na poprawkach. Czwarta tylko po poważnym błędzie w trzeciej.
- Poważne błędy poprawiamy zawsze, z testem. Średnie, gdy da się napisać test. Reszta idzie do „Uwag na później”.
- Uwaga z przeglądu nie zmienia sama zachowania widocznego dla użytkownika.
- Zanim poprawisz poważne znalezisko, potwierdź je w kodzie.
- Duży przegląd wielu agentów tylko dla nowego obszaru.

## 7. Podział pracy między modele
- **Sesja główna** prowadzi: opis zadania z warunkiem „gotowe, gdy”, przegląd każdej zmiany, pełne testy, git, dokumenty, wydanie.
- **Wykonawca** (subagent) pisze test i kod. Nie robi commitów, nie zmienia decyzji, wersji ani listy zmian. Poprawki po przeglądzie wracają do tego samego wykonawcy.
- Model dobieraj do ryzyka: najmocniejszy do silnika, danych i aktualizacji, średni do ekranów na gotowej logice, najtańszy do tekstów i wyszukiwania. Najtańszy nie pisze logiki.
- Wszystko, co może iść równolegle, idzie równolegle (D26). Zadania bez wspólnych plików: każde we własnym drzewie roboczym, z umową między nimi zapisaną przed startem. Projekt następnego wydania powstaje w czasie testów i CI poprzedniego. Zależne dopiero po scaleniu poprzednich. Równoległość nie skraca testów ani przeglądu, a ciężkie przebiegi nie mogą przeciążyć maszyny.
- Dobry opis zadania podaje pliki, istniejące funkcje i pułapki. Wynik agenta zawsze sprawdź w kodzie.
- Model zmieniaj tylko między zadaniami.

## 8. Kontekst i pamięć
Rozmowa może zniknąć w każdej chwili. Pamięcią projektu są pliki.

| Co | Gdzie | Limit |
|---|---|---|
| Indeks, polecenia, zasady nie do złamania | `CLAUDE.md` | 60 linii |
| Stan, kolejka, „Do przejrzenia”, „Uwagi na później” | `docs/postep.md` | 20 KB |
| Tylko praca do zrobienia | `docs/plan.md` | – |
| Decyzje D i T | `docs/decyzje.md` | 200 KB |
| „Gotowe, gdy” z dowodem | `docs/zadania.json` | zmieniasz tylko `passes` i `dowod` |
| Reguły i pułapki modułu | `docs/moduly/*.md` | 20 KB na plik, poza generowanym spisem klocków |
| Zmiany dla użytkownika | `CHANGELOG.md` | – |
| Zamknięte zapisy | `docs/archiwum/` | – |

- Limity sprawdza `scripts/limity.py`. Do `CLAUDE.md` nie dopisuj mapy kodu ani historii.
- Po przerwie, limicie albo streszczeniu rozmowy najpierw przeczytaj `docs/postep.md` i zacznij od zapisanego miejsca.
- Duży dokument czytaj wyszukiwaniem po nagłówku albo numerze, nie w całości.
- Zapisuj w trakcie, nie na końcu: decyzję w chwili podjęcia, stan po każdym zamkniętym kroku.
- Po każdym zamkniętym kroku powiedz, czy rozmowę można bezpiecznie wyczyścić. Można, gdy wszystko jest wypchnięte, `docs/postep.md` mówi, co dalej, i nic nie zależy od pamięci rozmowy.
- Po scaleniu pull requestu zaproponuj czystą rozmowę.
- Oszczędzanie tokenów nigdy nie zabiera testów, przeglądu ani CI.

## 9. Bramki
- Zmiana jest gotowa, gdy przechodzi `scripts/sprawdz.sh`: format, lint, typy, testy, limity, kontrola publikacji.
- Hook przed commitem blokuje klucze, dane osobiste i liczby z wyników. Nie omijaj go.
- Bez force-push i bez przepisywania wypchniętej historii.
- Mów, co naprawdę sprawdzono. Test nieuruchomiony to test nieuruchomiony.

## 10. Gałęzie, CI i wydania
- Praca idzie na gałęzi roboczej. CI rusza na pull requeście i na `main`.
- Kilka gotowych zmian to jedna paczka: jeden numer wersji, jedna sekcja w `CHANGELOG.md`, jeden pull request, jedna runda CI. Poprawki po CI zbieraj w jeden push.
- Numer wersji jest w `src/tester/__init__.py` i `pyproject.toml`. Wydania w wersji 1.x są zwykłe, nie próbne.
- `CHANGELOG.md` pisz językiem użytkownika, bo program pokazuje go jako „Co nowego”.
- Pull request scalamy sami, gdy CI jest zielone, nie ma konfliktu ani otwartych uwag i nic nie czeka na właściciela.
- Po scaleniu sprawdź, czy wydanie naprawdę wyszło. Czerwone zadanie na `main` oznacza brak wydania.
- Na CI czekaj jednym powiadomieniem, nie odpytuj w kółko. Po dwóch nieudanych próbach zapisz przyczynę i rób to, co od CI nie zależy.
- Każde wydanie ma instalator i plik sum SHA-256. Buduje je CI z kodu, który przeszedł testy.
- Odbiór przez właściciela nie blokuje wydania. To, czego chmura nie sprawdzi, trafia do `docs/odbior.md`.

## 11. Aktualizacje programu
- Program sam sprawdza wydania na GitHubie: chwilę po starcie i potem co kilka godzin.
- Nową wersję pobiera w tle i porównuje sumę SHA-256. Bez zgodnej sumy odmawia. Pobiera tylko przez HTTPS.
- Instaluje ją przy zamknięciu programu albo od razu po kliknięciu „Zainstaluj teraz”. Trwającego liczenia nie przerywa.
- Mówi o tym jedną linią. Po aktualizacji pokazuje „Co nowego”.
- Sprawdzanie da się wyłączyć. Brak internetu ani błąd GitHuba niczego nie psują.
- Ceny, wyniki, strategie, klucz i licznik prób zostają nienaruszone.
- Nieudana instalacja nie powtarza się w kółko. Program mówi, co zrobić ręcznie.
- Przejście ze starej wersji na nową sprawdza CI na Windows.

## 12. Czego nie przenieśliśmy
Te zasady ma tylko jeden albo dwa z tamtych programów: wydania próbne obok zwykłych, instalacja w nocy i przy starcie Windows, aplikacja na telefon, pomijanie testów na `main` dla tego samego kodu. Nie weszły też reguły ich dziedzin i ustawienia z komputera właściciela, których sesja w chmurze nie widzi.
