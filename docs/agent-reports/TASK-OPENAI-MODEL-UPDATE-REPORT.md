# TASK-OPENAI-MODEL-UPDATE — Raport aktualizacji modelu OpenAI API

**Status:** `DONE`  
**Branch:** `feature/model-update-gpt-6-sol`  
**Commit SHA:** `45c38d1570cb4be32d7f1a8a70236094de7b5d78`  
**PR:** `https://github.com/maciejkubek-maker/polish-economy-agent/pull/new/feature/model-update-gpt-6-sol`  
**Data:** `2026-11-26`

## 1. Wybór modelu i uzasadnienie

- **Poprzedni model:** `gpt-4o`
- **Nowy model (identyfikator API):** `gpt-6-sol`
- **Dlaczego wybrano `gpt-6-sol`:**
  - Jest to oficjalny, zbalansowany model nowej generacji z rodziny GPT-6 OpenAI (pozycjonowany pomiędzy lekkim `gpt-6-luna` a flagowym `gpt-6-astra`).
  - Został zoptymalizowany pod kątem złożonych przepływów agentowych, wieloetapowego wnioskowania i rygorystycznej analizy analityczno-ekonomicznej.
  - Posiada pełne wsparcie dla generowania ustrukturyzowanych danych JSON (`response_format={"type": "json_object"}`), co jest kluczowe dla tabeli twierdzeń `claims` i sekcji 1–5 raportu.
  - Wspiera terminalowy streaming LangChain (`StreamingStdOutCallbackHandler`).
  - Zapewnia doskonałą jakość analizy w języku polskim z zachowaniem dyscypliny faktograficznej.

## 2. Porównanie kosztów (na 1 mln tokenów)

| Model | Input (Standard) | Input (Cached) | Output |
|---|---|---|---|
| `gpt-4o` (poprzedni) | **$2.50** | $1.25 | **$10.00** |
| `gpt-6-sol` (nowy) | **$2.00** (-20%) | **$0.20** (-84%) | **$10.00** |

Nowy model oferuje znacznie głębsze możliwości wnioskowania, 20% niższy koszt tokenów wejściowych oraz 84% tańszy odczyt z pamięci podręcznej promptów (prompt caching) przy identycznej cenie tokenów wyjściowych.

## 3. Dostosowanie parametrów wywołania

- **Parametr `temperature`:** Modele wnioskujące z rodziny GPT-6 (w tym `gpt-6-sol`) mają domyślnie aktywny mechanizm reasoning (`reasoning_effort="medium"`). Przekazywanie parametrów próbkowania, takich jak `temperature`, przy aktywnym reasoning powoduje w API OpenAI błąd HTTP `400 Bad Request`. W kodzie zaimplementowano bezpieczne sterowanie: dla modeli z rodziny reasoning (`sol`, `astra`, `luna`, `o1`, `o3`, `o4`) parametr `temperature` jest pomijany, natomiast dla tradycyjnych modeli (np. `gpt-4o`) zachowano `temperature=0.2` (lub `0.1`).
- **Format JSON i Streaming:** Zachowano `streaming=True`, listę callbacków oraz wymóg formatu JSON `model_kwargs={"response_format": {"type": "json_object"}}`.

## 4. Konfiguracja przez `.env`

- W `config.py` wprowadzono zmienną `OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6-sol")`.
- Zachowano pełną wsteczną kompatybilność: `DEFAULT_OPENAI_MODEL = OPENAI_MODEL`.
- Zaktualizowano plik `.env.example` oraz dokumentację w `README.md` (zarówno sekcję angielską, jak i polską).

## 5. Zmienione pliki

| Ścieżka | Opis |
|---|---|
| `config.py` | Definicja `OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6-sol")` oraz `DEFAULT_OPENAI_MODEL = OPENAI_MODEL`. |
| `.env.example` | Dodanie zmiennej konfiguracyjnej `OPENAI_MODEL=gpt-6-sol`. |
| `README.md` | Zaktualizowanie opisu modelu w sekcji polskiej i angielskiej na `gpt-6-sol` z informacją o zmiennej `OPENAI_MODEL`. |
| `modules/evaluator.py` | Zastosowanie `OPENAI_MODEL` oraz bezpieczne wykluczenie `temperature` dla modeli reasoning przy syntezie raportu. |
| `modules/data_fetcher.py` | Zastosowanie `OPENAI_MODEL` i bezpieczna obsługa parametrów ChatOpenAI. |
| `modules/gpt_fetcher.py` | Zastosowanie `OPENAI_MODEL` i bezpieczna obsługa parametrów ChatOpenAI. |
| `modules/sources.py` | Zastosowanie `OPENAI_MODEL` jako domyślnego modelu w konstruktorze `PolishEconomySourceChecker`. |
| `modules/diagnostics.py` | Rejestracja `OPENAI_MODEL` w podsumowaniu diagnostycznym `base_run_summary`. |
| `tests/test_pipeline_v2.py` | Dostosowanie asercji modelu i temperatury w teście `test_gpt_report_uses_gpt4o_with_terminal_streaming`. |
| `tests/test_openai_model_config.py` | Zestaw 7 testów offline sprawdzających konfigurację modelu, nadpisywanie przez `.env`, tryb offline i brak `temperature` dla modeli reasoning. |
| `docs/agent-reports/TASK-OPENAI-MODEL-UPDATE-REPORT.md` | Raport końcowy z aktualizacji modelu. |

## 6. Wyniki testów (Offline by Default)

- `uv run pytest tests/test_openai_model_config.py -v` -> **7 passed** w 0.90s.
- `uv run pytest -q` -> **248 passed** w 14.75s (wszystkie testy w projekcie przechodzą pomyślnie).
- 0 wywołań płatnych API (OpenAI, Tavily).
- Brak modyfikacji lokalnych baz SQLite.

## 7. JSON status

```json
{
  "task_id": "TASK-OPENAI-MODEL-UPDATE",
  "status": "READY_FOR_REVIEW",
  "branch": "feature/model-update-gpt-6-sol",
  "commit_sha": "45c38d1570cb4be32d7f1a8a70236094de7b5d78",
  "pull_request": "https://github.com/maciejkubek-maker/polish-economy-agent/pull/new/feature/model-update-gpt-6-sol",
  "tests": {"status": "PASSED", "passed": 248, "failed": 0},
  "files_changed": [
    "config.py",
    ".env.example",
    "README.md",
    "modules/evaluator.py",
    "modules/data_fetcher.py",
    "modules/gpt_fetcher.py",
    "modules/sources.py",
    "modules/diagnostics.py",
    "tests/test_pipeline_v2.py",
    "tests/test_openai_model_config.py",
    "docs/agent-reports/TASK-OPENAI-MODEL-UPDATE-REPORT.md"
  ],
  "risks": [],
  "requires_decision": []
}
```
