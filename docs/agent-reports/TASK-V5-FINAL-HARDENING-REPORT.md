# V5_FINAL_HARDENING

- Status `DONE`
- Gałąź `main`
- Commit implementacji `4bade255d8366ccaa072a544f504485916a6dfae`
- Data `2026-12-07`

## Zakres

- V5 pomija z ostrzeżeniem opcjonalne bloki faktu, faktu pochodnego i porównania, jeśli model wybrał identyfikator spoza odpowiedniego rejestru. Uszkodzone źródła, obserwacje, przypisy i obowiązkowe odwołania nadal blokują publikację. Walidator odrzuca błędną strukturę bloków faktów oraz nieprawdziwą deklarację braku danych.
- Wniosek otrzymuje `allowed_sections`, nazwę wskaźnika, okres każdego odczytu i przypisy. Bieżące wnioski korzystają z najnowszego odczytu danej serii. Porównania mogą użyć wcześniejszego, porównywalnego okresu.
- GPT otrzymuje listy wniosków przypisane do sekcji. Schemat i niezależna walidacja lokalna sprawdzają przypisanie. Udokumentowane Structured Outputs w Chat Completions dla `gpt-6-sol` wykorzystują ścisły `response_format: json_schema`. Ścieżka V5 pomija parametr `temperature` dla tego modelu. [Karta modelu](https://developers.openai.com/api/docs/models/gpt-6-sol), [Chat Completions](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create), [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
- Gdy GPT pominie wszystkie dostępne wnioski, HTML prezentuje zweryfikowane odczyty i informację o niekompletnej analizie. Metadane publikacji oraz podsumowanie zapisują `INCOMPLETE` i ostrzeżenia, a przebieg kończy się jako `PARTIAL`. `NO_SUPPORTED_ANALYSIS` oznacza pusty rejestr wniosków. Brak jakichkolwiek zweryfikowanych faktów blokuje raport jak dotychczas.

## Zmienione pliki

| Ścieżka | Zmiana |
|---|---|
| `modules/fact_first.py` | Dobór bieżących odczytów, okresy wniosków, zakres sekcji, ostrzeżenia i kompletność. |
| `modules/evaluator.py` | Kontrakt GPT-6 Sol, kontekst per sekcja i diagnostyka. |
| `modules/pipeline_v2.py`, `app.py` | Metadane, podsumowanie i komunikat dla przebiegu częściowego. |
| `modules/replay_validator.py` | Status kompletności dostępny w wyniku odtworzenia. |
| `tests/test_fact_first_validator.py`, `tests/test_pipeline_v2.py` | Regresje kontraktu i pełny LIVE z atrapą modelu. |

## Testy i kontrole

| Polecenie lub kontrola | Status | Wynik |
|---|---|---|
| `uv sync --group dev --locked` przy `UV_OFFLINE=1` | `PASSED` | Synchronizacja z lokalnej pamięci uv. |
| `uv run pytest -q` przy `UV_OFFLINE=1` | `PASSED` | 340 zaliczonych, 0 nieudanych, 21,29 s. |
| `uv run python -m modules.replay_validator instance/diagnostics/RUN_805134ce0d12.json` | `PASSED` | Zgodne z oczekiwaniem odrzucenie oryginału V4, kod wyjścia 1, `UNSUPPORTED_ANALYSIS` / `requires_derived_real_rate`. |
| Pełne odtworzenie migawki przez `replay_snapshot` w V5 z blokadą połączeń | `PASSED` | 15 obserwacji, 12 bloków, 14 wniosków, 4 ostrzeżenia i `COMPLETE`. |
| Render HTML z odtworzenia | `PASSED` | Lokalny plik `instance/diagnostics/v5-final-hardening-preview/report.html`, 458 988 bajtów. Wygenerowany rendererem aplikacji z realną stopą 0,25 p.p. i obydwoma przypisami. |
| Wywołanie produkcyjnego API GPT | `NOT_RUN` | Wykonano test konfiguracji i pełnego LIVE z atrapą. |

Odtworzenie V5 zachowało wszystkie obserwacje, przypisy, okresy i pozycje bloków oryginału. Klucze utworzono przez dopasowanie reguły i zestawu identyfikatorów faktów do rejestru V5. Realna stopa została powiązana z faktem pochodnym o tych samych wejściach. Pominięto dwa ogólne wnioski bez dopuszczonego odpowiednika oraz dwa wybory z niewłaściwej sekcji. Do HTML dodano blok wyliczonego faktu pochodnego, aby pokazać wartość obok wniosku.

## Dane, ryzyka i decyzje

- Sumy SHA-256 `instance/economy_agent.db` i `instance/economy_agent_v2.db` były zgodne przed i po testach. Zmiana nie wymaga migracji.
- Walidacja V3 i V4 zachowuje dotychczasową ścieżkę. Odtworzenie historycznego kandydata zachowuje jego wersję kontraktu. Wycofanie implementacji jest możliwe przez `git revert 4bade255d8366ccaa072a544f504485916a6dfae`.
- Podgląd pochodzi z lokalnej migawki i pozostaje w katalogu diagnostyki. Testy korzystały z tymczasowych baz, bez płatnych wywołań. Rzeczywista odpowiedź endpointu dla obecnego kontraktu pozostaje niezweryfikowana.
- Brak decyzji wymagających akceptacji.
