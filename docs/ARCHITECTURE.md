# Architektura MVP

![Przepływ od oficjalnych API do raportu HTML, ścieżki offline i archiwum](images/architecture.svg)

## Dane i pochodzenie

Konektory przypisują kod wskaźnika, kraj, częstotliwość, okres, jednostkę, status i identyfikator dowodu. Dowód zawiera URL, źródło, czas pobrania i skrót odpowiedzi. SQLite dopisuje dowody i obserwacje powiązane z bieżącym `run_id`. Odczyty z innych przebiegów nie uzupełniają braków LIVE.

Magazyn porównuje `Decimal` w obrębie źródła, definicji, kraju, jednostki, częstotliwości, statusu i pełnego okresu. Definicję identyfikuje kod katalogu oraz istotne wymiary serii dostarczone przez konektor. Powtórzenie zachowuje wersję i nowy dowód. Zmiana wartości w tej samej serii zwiększa wersję i wskazuje poprzedni rekord. Powtórna próba zapisu tego samego ID nie zwiększa licznika wstawionych wierszy. Istniejące rekordy są chronione przez triggery append-only.

## Synteza i publikacja

GPT otrzymuje aktualne odczyty oraz do dwunastu okresów na wskaźnik z tego samego przebiegu, deterministyczne obliczenia i oznaczony kontekst prasowy Tavily. Analiza V6 jest własną narracją GPT. Każde twierdzenie podaje typ, podstawę i źródła, a tam, gdzie jest to wymagane, także założenia, niepewność, horyzont i warunki weryfikacji. Python odtwarza wartości i przypisy z rejestru, sprawdza porównania ustrukturyzowane i zachowuje oba scenariusze, jeśli przechodzą walidację.

Błąd integralności blokuje raport. Błędne opcjonalne twierdzenie można pominąć z ostrzeżeniem. Raport z niekompletną analizą lub błędem komponentu może zostać opublikowany ze statusem `PARTIAL`. Ucieczka znaków i kontrola schematów URL chronią wyświetlany HTML. Walidator nie rozstrzyga zasadności przyczynowej swobodnego tekstu. [Bramki jakości](QUALITY_GATES.md)

Raport łączy narrację GPT z porównywalnymi odczytami i różnicami obliczonymi w Pythonie. Typ, niepewność, uzasadnienie oraz powiązania z faktami i źródłami pozostają w metadanych SQLite i lokalnej migawce. HTML pokazuje powód niepewności, założenia, horyzont i warunki weryfikacji hipotez, scenariuszy i prognoz.

Diagnostyka raportuje integralność faktów i pokrycie analizy osobno. Dostępność danych oraz pokrycie opierają się na tym samym zbiorze aktualnych obserwacji właściwych dla obszaru. Fakty pochodne wnoszą dowody swoich obserwacji wejściowych. Dla kredytów wymagany jest odczyt stopy referencyjnej NBP, dla cen CPI lub HICP, dla pracy bezrobocie GUS lub Eurostatu, a dla firm PKB, stopa NBP, ceny lub kursy. Porównanie walutowe zalicza zaakceptowana interpretacja w sekcji firm z najnowszym notowaniem i starszym odczytem z porównywalnej serii.

W sekcji perspektyw zaakceptowany wniosek lub interpretacja stanowi werdykt, jeśli ma aktualne dowody z dwóch domen przy ich dostępności. Do pokrycia potrzebne są również oba scenariusze. Brak werdyktu daje `INCOMPLETE` i pozwala opublikować raport ze statusem `PARTIAL`. Status `COMPLETED` oznacza publikację bez błędu komponentu ani niepełnej analizy. Przebieg z błędem krytycznym kończy się jako `FAILED`, ze śladem diagnostycznym.

## Ścieżki offline i dalszy zakres

Tryb demo podaje konektorom lokalne dane testowe i buduje raport generatorem deterministycznym. Replay uruchamia walidator na zapisanych wejściach i oryginalnym kandydacie, bez modelu i bazy aplikacji. Cache oraz przyrostowe pobieranie pozostają poza MVP. [Decyzje](DECISIONS.md) · [Przykładowy raport](MVP_SAMPLE_REPORT.md)

Po walidacji LIVE zapisywana jest też lokalna migawka zaakceptowanego kandydata. Odtworzenie z zapisem HTML do osobnego pliku działa bez GPT.

```bash
uv run --offline --no-sync python -m modules.replay_validator instance/diagnostics/RUN_d9bcfc79848d.json --html replay.html
```
