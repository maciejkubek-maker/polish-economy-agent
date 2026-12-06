# TASK-CPI-HICP — walidacja przypisań CPI i HICP

**Status** `DONE` dla poprawki i testów. Klasyfikacja incydentu pozostaje nierozstrzygnięta.  
**Gałąź** `fix/validator-cpi-hicp-attribution`  
**Commit poprawki** `237c40f8749344ecfbadc9c7e2486f351fac6b95`  
**Draft PR** [#12](https://github.com/maciejkubek-maker/polish-economy-agent/pull/12)  
**Data** 2026-12-06

## Diagnoza RUN_b90694491153

- `instance/logs/last_run.json` i `instance/logs/steps.jsonl` potwierdzają `VALIDATION_FAILED`. Synteza zwróciła kandydata o długości 5689 znaków.
- `instance/logs/agent.log:1366` rejestruje `INDICATOR_MISMATCH`, wartość tekstową `3,7%`, wykrytą etykietę `PL_CPI_YOY` oraz zatwierdzone powiązanie `[6] → PL_HICP_YOY (3.7), Eurostat`. W bazie odczytanej w trybie tylko do odczytu odpowiada mu obserwacja `OBS_API_d09ee471cca2`, `SRC_EUROSTAT`, za okres 2026-10-01–2026-10-31.
- Szczegóły błędu wskazują na pierwszą kontrolę w `_verify_claim_context_consistency()`. Walidator dotarł do niej po zatwierdzeniu roszczenia `PL_HICP_YOY` o wartości numerycznej `3.7` z przypisem `6`. Dokładne wartości pól z surowego JSON GPT, w tym zapis `value_decimal` i `observation_id`, pełne zdanie oraz dokładny `context_segment` są niedostępne w lokalnych logach. Identyfikator odczytu z bazy jest dowodem dotyczącym źródła.
- Nie da się rozstrzygnąć, czy GPT nazwał odczyt HICP inflacją CPI, czy CPI pojawiło się w porównaniu. Offline odtworzono oba przypadki, w tym wariant porównawczy generujący ten sam typ błędu.
- Czysta gałąź wejściowa `feature/model-update-gpt-6-sol` (`9080cfa`) zawiera `d73f729df698d5c025962d9c62ba2d87994c16ea`. Jest bazą PR, dzięki czemu jego zakres obejmuje samą poprawkę walidatora, testy i raport.

## Zmienione pliki

| Ścieżka | Zmiana |
|---|---|
| `modules/evaluator.py` | Kontrola semantyczna pomija nazwę wskaźnika będącego dopełnieniem jawnego zwrotu porównawczego. Pozostałe oznaczenia CPI/HICP podlegają kontroli względem zatwierdzonej obserwacji i przypisu. |
| `tests/test_systemic_validator.py` | 14 przypadków offline, w tym `3,7% [6]`, porównania w obu kierunkach, dwa przypisy w jednym zdaniu, wartości nazwane błędnym wskaźnikiem i zamienione przypisy. |
| `docs/agent-reports/TASK-CPI-HICP-REPORT.md` | Diagnoza, dowody i wyniki testów. |

## Testy i kontrole

| Polecenie | Status | Wynik |
|---|---|---|
| `uv sync --group dev --locked` | `PASSED` | Synchronizacja z lokalnej pamięci uv w trybie offline. |
| `uv run --no-sync pytest tests/test_systemic_validator.py -q -k cpi_hicp_attribution` przed poprawką | `FAILED` | 3 poprawne porównania odrzucone, 10 przypadków przeszło, 23 pominięto filtrem. |
| `uv run pytest tests/test_systemic_validator.py -q` | `PASSED` | 37 testów, w tym 14 nowych przypadków. |
| `uv run pytest -q` | `PASSED` | 262 testy. |
| Ponowny przebieg live | `NOT_RUN` | Weryfikacja offline. |

## Dane, bezpieczeństwo i ograniczenia

- Sumy SHA-256 plików `instance/*.db` przed i po testach są identyczne. Wywołania płatnych API: 0.
- Kontrole okresu, jednostki, oficjalnego źródła i zgodności przypisu zachowują dotychczasowe działanie. CPI i HICP pozostają odrębnymi wskaźnikami.
- Rozpoznanie porównań obejmuje jawne konstrukcje wyszczególnione we wzorcu w kodzie. Brak zapisu odrzuconej odpowiedzi ogranicza weryfikację historycznego przebiegu.
- Decyzje wymagane w zakresie poprawki: brak. PR pozostaje otwarty do recenzji właściciela.
