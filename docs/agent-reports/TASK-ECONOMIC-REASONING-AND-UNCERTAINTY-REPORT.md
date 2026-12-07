# ECONOMIC_REASONING_AND_UNCERTAINTY

- Status `DONE`
- Gałąź `main`
- Commit implementacji `99137b74fa3875f2d6e3b64675599fd974b14129`
- Data 2026-12-07

## Zakres odbioru

Produkcja używa kontraktu `fact-first-v6`. GPT otrzymuje wyłącznie zweryfikowane odczyty liczbowe, do 12 okresów na wskaźnik z tego samego przebiegu, wyniki obliczeń Pythona i kontekst źródłowy. Tavily nadal dostarcza kontekst prasowy oznaczony jako niezaufany. Jedno wywołanie GPT, bez automatycznych ponowień, tworzy własną narrację ekonomiczną oraz metadane. Tryb demo offline zachowuje dotychczasowe wejście. Odtworzenie kontraktów V3–V5 zachowuje ich zasady.

V6 obsługuje `FACT`, `DERIVED_FACT`, `INFERENCE`, `INTERPRETATION`, `ASSUMPTION`, `HYPOTHESIS`, `SCENARIO`, `FORECAST` i `LIMITATION`. Fakt i fakt pochodny wskazują po jednym rekordzie odpowiedniego typu. Python odtwarza ich treść, okresy, jednostki, wartości i przypisy z rejestru. W metadanych raportu pozostają identyfikatory twierdzeń oraz dokładne zbiory źródeł, w tym źródła wszystkich wejść obliczenia. Znane daty publikacji nowych obserwacji trafiają do istniejącej kolumny metadanych.

Hipoteza, scenariusz i prognoza wymagają zweryfikowanej podstawy, założeń, horyzontu, jakościowej niepewności z uzasadnieniem i warunków sprawdzenia. Systemowe polecenie wymaga argumentów za i przeciw oraz odróżniania współwystępowania od przyczynowości. Raport otrzymuje `COMPLETE` po zaakceptowaniu przynajmniej jednej interpretacji lub wniosku oraz obu ról scenariuszy. W przeciwnym razie raport zachowuje dostępne fakty i ma status `INCOMPLETE`. Błędne opcjonalne twierdzenia są pomijane z ostrzeżeniem. Błędy integralności rejestrów i przypisów nadal blokują publikację.

## Zmienione pliki

| Ścieżka | Zmiana |
|---|---|
| `modules/economic_claims.py` | Metadane, klasyfikacja, pochodzenie i walidacja pojedynczego twierdzenia. |
| `modules/fact_first.py` | Walidacja V6, porównywalność okresów, kanoniczne fakty i etykiety narracji. |
| `modules/evaluator.py` | Kontekst z szeregiem i dowodami, prompt V6, ścisły schemat odpowiedzi i jedno wywołanie. |
| `modules/storage_v2.py`, `modules/pipeline_v2.py` | Zachowanie znanej daty publikacji i archiwizacja zaakceptowanych twierdzeń w istniejących metadanych. |
| `modules/replay_validator.py` | Odtwarzanie migawek V6. |
| `tests/test_fact_first_validator.py`, `tests/test_pipeline_v2.py` | Regresje kontraktu, kompatybilność V5 i integracja V6 z atrapą modelu. |
| `scripts/replay_economic_reasoning.py`, `docs/agent-reports/TASK-ECONOMIC-REASONING-SAMPLE.md` | Powtarzalne odtworzenie i przykładowy raport. |

## Testy i kontrole

| Polecenie lub kontrola | Status | Wynik |
|---|---|---|
| `uv sync --offline --locked --group dev` | `PASSED` | Synchronizacja z lokalnej pamięci uv, w środowisku PyCharm `venv`. |
| `uv run --offline --no-sync pytest -q` | `PASSED` | 351 zaliczonych, 0 nieudanych, 18,67 s. Obejmuje istniejące testy bezpieczeństwa HTML. |
| `uv run --offline --no-sync python -m scripts.replay_economic_reasoning instance/economy_agent_v2.db .venv/economic-reasoning-preview` | `PASSED` | 10 wskaźników, 64 odczyty, 1 fakt pochodny, 8 zaakceptowanych twierdzeń, 0 ostrzeżeń, `COMPLETE`. |
| Produkcyjne API GPT | `NOT_RUN` | Kontrakt transportu i jedno wywołanie zweryfikowano z atrapą. |

Odtworzenie korzysta z danych `RUN_46a529fc9b23` i daty 7 grudnia 2026, otwiera SQLite tylko do odczytu i blokuje połączenia sieciowe. Narrację przygotowano do testu i wprowadzono przez atrapę w produkcyjnej ścieżce walidacji. Raport pokazuje m.in. porównanie dynamiki PKB kw/kw z drugiego i trzeciego kwartału, różnicę między obowiązującą stopą NBP i CPI równą 0,25 p.p., interpretację, hipotezę i oba scenariusze. Skrypt zapisuje także HTML i JSON z metadanymi. [Raport przykładowy](TASK-ECONOMIC-REASONING-SAMPLE.md)

Regresje obejmują hipotezę przypisaną do niewłaściwego źródła, narrację oznaczoną jako fakt, przypisanie faktu z niewłaściwego rejestru, fałszywy przypis, nieporównywalne szeregi, niepełne źródła obliczenia, prognozę bez podstawy lub warunków, procentowe prawdopodobieństwo i próbę osadzenia HTML. Test integracyjny potwierdza publikację prawidłowych twierdzeń pomimo odrzucenia opcjonalnej prognozy.

## Dane, ograniczenia i decyzje

- Sumy SHA-256 obu lokalnych baz były zgodne przed i po odtworzeniu. Testy korzystają z baz tymczasowych. Zmiana nie wymaga migracji. Wycofanie następuje przez `git revert` commita implementacji. Dodatkowe pola JSON są opcjonalne dla starszych raportów.
- Walidator sprawdza dowody, format i klasyfikację faktów. Ocena logicznego związku między cytowanymi faktami a swobodną narracją pozostaje przedmiotem odbioru merytorycznego. Liczby w narracji są ograniczone do kanonicznych bloków faktów, a pole horyzontu dopuszcza zapis dat i długości okresu.
- Wykonane testy bezpieczeństwa nie wykazały podatności w nowej ścieżce. Rzeczywista odpowiedź produkcyjnego modelu na nowy schemat pozostaje do sprawdzenia.
- Zakres nie wymaga dodatkowych decyzji.
