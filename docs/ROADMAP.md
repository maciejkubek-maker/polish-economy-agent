# ROADMAP — etapowa refaktoryzacja Polish Economy Agent

## Kandydat MVP (v0.3.1)

- Aktualny etap obejmuje oficjalne konektory, dowody śledzone przez SQLite v2, Tavily, raport LIVE Fact-First V6 i odtwarzanie offline. GPT tworzy własną analizę, a kontrola faktów pozostaje deterministyczna.
- Odbiór wymaga pełnej regresji offline, kompletnego odtworzenia zapisanego kandydata V6 z oboma scenariuszami i zerem ostrzeżeń oraz weryfikacji integralności baz. Numer i tag wydania wymagają końcowego odbioru. [Bramki jakości](QUALITY_GATES.md)
- Cache, pobieranie przyrostowe, szerszy katalog wskaźników i ewentualna integracja Gemini wymagają osobnego zakresu.

## Kierunek rozwoju — v0.4.0 (`PROPOSED`)

- **Warunkowy walidator LLM:** pomocniczy etap walidacji uruchamiany warunkowo dopiero wtedy, gdy deterministyczny walidator kontraktu odrzuci lub oflaguje wariant językowy (np. alternatywny zapis zakresu dat dziennych w polszczyźnie, jak w LIVE `RUN_439e0036c720`) albo gdy wymagana jest ocena spójności semantycznej swobodnej narracji z cytowanymi faktami.
- **Zasady nienaruszalne dla v0.4.0:** warunkowy walidator LLM nie może zastępować deterministycznej kontroli liczb, jednostek, okresów, identyfikatorów faktów ani pochodzenia źródeł, nie może dopisywać własnych odczytów ani modyfikować faktów z rejestru Pythona, a jego włączenie wymaga osobnej akceptacji budżetu płatnych wywołań API.
- **Dalszy zakres po MVP:** cache i pobieranie przyrostowe, rozszerzenie katalogu wskaźników oraz ewentualna integracja Gemini jako dodatkowego modelu ekstrakcji lub oceny wtórnej.

## Archiwalny punkt wyjścia z 2026-11-02
- PR #1 `refactor/01-safety-baseline`: otwarty Draft, 43 testy zgłoszone przez Codexa jako PASSED. Nie jest naprawą XSS.
- Zmieniamy architekturę **ewolucyjnie**, bez big-bang rewrite.

| Kolejność | Zadanie | Zakres | Kryterium wyjścia |
|---|---|---|---|
| 0 | Przegląd stanu bazowego | Zweryfikować diff, testy i backup | wyniki przeglądu udokumentowane |
| 1 | TASK-02 | Bezpieczny renderer HTML + testy produkcyjnych funkcji | brak przechodzącego XSS, regresja zielona |
| 2 | TASK-03 | Projekt katalogu wskaźników, schematu, migracji i ADR | zatwierdzone kontrakty, bez migracji |
| 3 | TASK-04 | Nowy schemat + bezstratna migracja copy-to-copy | wszystkie 75 legacy wejść zachowane, idempotencja |
| 4 | TASK-05 | Pierwsze oficjalne API i testy stubowane | identyfikowalny dataset, sprawdzona jednostka/okres |
| 5 | TASK-06 | Zachowanie i ulepszenie Tavily, dowody źródłowe | deduplikacja URL, daty, retry i źródła |
| 6 | TASK-07 | Reguły, konflikty, freshness per wskaźnik | niezweryfikowane nie zasilają faktów raportu |
| 7 | TASK-08 | Interpretacje modelu na zweryfikowanych danych | raport odróżnia fakty, opinie i rozbieżności. LIVE używa GPT |
| 8 | TASK-09 | Raportowanie, bezpieczne HTML, widoczność źródeł | użyteczny raport + dokumentacja portfolio |
| 9 | TASK-10 | README, sample report, CI, opcjonalny deployment | demonstracja gotowa dla rekrutera |

## Warunki przejścia do następnego zadania
1. Zmiana przeszła wymaganą weryfikację, a w przypadku danych ma potwierdzoną kompatybilność i procedurę wycofania.
2. Nie rozwijamy kolejnej warstwy, jeżeli otwarty jest problem krytyczny bezpieczeństwa uniemożliwiający bezpieczne testy/demonstrację.
3. Pracuj i publikuj wyłącznie na `main` zgodnie z [polityką Git](../AGENTS.md).
4. Odrębna decyzja właściciela jest wymagana dla aktywacji płatnych API, migracji realnych danych, zmian wdrożeniowych i usunięcia śledzonej bazy.

## Zakres minimalnego działającego produktu
W pierwszej wersji produkcyjno-demonstracyjnej wystarczą wybrane wskaźniki z oficjalnymi danymi, wyszukiwanie publikacji, walidacja, spójny raport i testy offline. Nie próbujemy budować od razu wszystkich wskaźników gospodarki.
