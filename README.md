# Polish Economy Agent

<p align="center"><img src="static/logo.png" alt="Polish Economy Agent" width="120"></p>

[English](#english) · [Polski](#polski) · [Architecture / Architektura](docs/ARCHITECTURE.md) · [Sample / Przykład](docs/MVP_SAMPLE_REPORT.md) · [Changelog](CHANGELOG.md)

## English

**Version 0.3.0 · Fact-First Economic Reasoning MVP**

Polish Economy Agent builds a Polish macroeconomic report from official data. The local Flask app displays the published HTML, with original source links, observation periods and units. [Approved LIVE report from 7 December 2026](docs/MVP_SAMPLE_REPORT.md)

![Report header, economic indicators and trend analysis](docs/images/report-overview-v030.png)

*Report overview and trends from LIVE run `RUN_d8a628a1941d`.*

![Baseline and alternative scenarios with assumptions and verification conditions](docs/images/report-scenarios-v030.png)

*Baseline and alternative scenarios from the same published report.*

### Data flow and Fact-First V6

1. NBP, GUS and Eurostat connectors retrieve official observations. The pipeline stores source evidence and normalized observations in append-only SQLite v2 with a link to the current `run_id`.
2. Storage compares `Decimal` values within the same source, definition, unit, frequency and observation period. An unchanged value retrieved in a new run gets fresh evidence and an observation with the same version. A changed value within a comparable series gets a new version and a predecessor link. Diagnostics distinguish observations returned by the connectors (`records_fetched`) from rows actually inserted (`observations_saved`).
3. Tavily contributes untrusted qualitative context. Verified observations from this run, comparable history and deterministic calculations form the factual record for one GPT call. GPT writes its own analysis under `fact-first-v6`, with claim types, fact and source IDs, assumptions, qualitative uncertainty and verification conditions.
4. Python produces the numeric facts and citations from the registry. It checks claim structure, source attribution and structured comparisons and discards invalid optional claims. A complete V6 analysis includes an interpretation or inference and both a baseline and an alternative scenario. The HTML renderer escapes untrusted content. [Architecture diagram and details](docs/ARCHITECTURE.md)

### Local use

Requires Python 3.11+ and `uv`. Set up `.env` from `.env.example`. The example starts in offline mode with empty API keys. On Windows PowerShell, use `Copy-Item .env.example .env`.

```bash
cp .env.example .env
uv sync --group dev
uv run python app.py
```

Open <http://127.0.0.1:5000/>. The offline demo uses local fixtures and a deterministic generator. To use LIVE deliberately, set `OFFLINE_MODE=false` and configure `OPENAI_API_KEY` and `TAVILY_API_KEY` in the local, untracked `.env`. `OPENAI_MODEL` selects the model. The SQLite v2 database defaults to `instance/economy_agent_v2.db`. Preserve the legacy `instance/economy_agent.db`.

### Run outcomes

| Status | Meaning |
|---|---|
| `COMPLETED` | A report was published and the pipeline recorded neither a component error nor incomplete reasoning. |
| `PARTIAL` | A report was published despite a component error, unavailable LIVE Tavily context or incomplete V6 reasoning. |
| `FAILED` | The run failed. A fatal LIVE validation or GPT error does not publish a replacement report. |

Consult `instance/logs/last_run.json` and `steps.jsonl` for run-scoped details. Optional-claim warnings include the affected claim and field and can coexist with a complete analysis.

### Offline verification

After dependencies are available locally, run:

```bash
uv sync --offline --locked --group dev
uv run --offline --no-sync pytest -q
uv run --offline --no-sync python -m modules.replay_validator instance/diagnostics/RUN_12bc7794a868.json
```

Release audit: **366 tests passed**. The replay command reads a saved local snapshot and validates the original candidate without GPT or an application database. Snapshots are local diagnostic files and are excluded from Git. The sample and screenshots use the approved LIVE report. [Quality gates](docs/QUALITY_GATES.md)

### MVP limitations

- `force_refresh` is a compatibility parameter. Both values run ingestion and, in LIVE, make connector requests. Caching and incremental collection are outside this MVP.
- Reports combine multiple publication periods. Free-text economic inference, causal explanations and scenario plausibility need human review. Deterministic validation checks structure and provenance, and only structured comparisons are checked for comparability.
- GPT is the LIVE synthesis model. Gemini remains a design option. The MVP runs locally and covers the configured set of macroeconomic series.

## Polski

**Wersja 0.3.0 · Fact-First Economic Reasoning MVP**

Polish Economy Agent sporządza raport makroekonomiczny Polski z oficjalnych danych. Lokalna aplikacja Flask prezentuje opublikowany HTML z linkami do źródeł, okresami i jednostkami obserwacji. [Zatwierdzony raport LIVE z 7 grudnia 2026](docs/MVP_SAMPLE_REPORT.md)

![Nagłówek raportu, wskaźniki gospodarcze i analiza trendów](docs/images/report-overview-v030.png)

*Przegląd raportu i trendy z przebiegu LIVE `RUN_d8a628a1941d`.*

![Scenariusz bazowy i alternatywny z założeniami oraz warunkami weryfikacji](docs/images/report-scenarios-v030.png)

*Scenariusz bazowy i alternatywny z tego samego opublikowanego raportu.*

### Przepływ danych i Fact-First V6

1. Konektory NBP, GUS i Eurostatu pobierają oficjalne obserwacje. Potok zapisuje dowody źródłowe i znormalizowane obserwacje w SQLite v2 w trybie append-only, z powiązaniem do bieżącego `run_id`.
2. Magazyn porównuje wartości `Decimal` dla tego samego źródła, definicji, jednostki, częstotliwości i okresu. Powtórny odczyt tej samej wartości zachowuje wersję i otrzymuje dowód oraz obserwację z bieżącego przebiegu. Zmiana wartości w porównywalnej serii otrzymuje kolejną wersję i odwołanie do poprzednika. Diagnostyka odróżnia obserwacje zwrócone przez konektory (`records_fetched`) od rzeczywiście dopisanych wierszy (`observations_saved`).
3. Tavily dostarcza niezaufanego kontekstu jakościowego. Zweryfikowane odczyty z bieżącego przebiegu, porównywalna historia i deterministyczne obliczenia są podstawą jednego wywołania GPT. W kontrakcie `fact-first-v6` GPT pisze własną analizę z typami twierdzeń, identyfikatorami faktów i źródeł, założeniami, jakościową niepewnością i warunkami sprawdzenia.
4. Python odtwarza fakty liczbowe i przypisy z rejestru. Weryfikuje strukturę twierdzeń, pochodzenie danych i porównania ustrukturyzowane, a błędne opcjonalne twierdzenia pomija. Kompletna analiza zawiera interpretację lub wniosek oraz scenariusz bazowy i alternatywny. Renderer stosuje ucieczkę znaków w treści niezaufanej. [Diagram architektury i szczegóły](docs/ARCHITECTURE.md)

### Uruchomienie lokalne

Wymagania to Python 3.11+ i `uv`. Skopiuj `.env.example` do `.env`. Przykład domyślnie ustawia tryb offline i puste klucze API. W PowerShell użyj `Copy-Item .env.example .env`.

```bash
cp .env.example .env
uv sync --group dev
uv run python app.py
```

Otwórz <http://127.0.0.1:5000/>. Demo offline korzysta z lokalnych danych testowych i deterministycznego generatora. Aby świadomie uruchomić LIVE, ustaw `OFFLINE_MODE=false` i skonfiguruj `OPENAI_API_KEY` oraz `TAVILY_API_KEY` w lokalnym pliku `.env` poza Gitem. `OPENAI_MODEL` wybiera model. Domyślna baza SQLite v2 to `instance/economy_agent_v2.db`. Zachowaj bazę legacy `instance/economy_agent.db`.

### Statusy przebiegu

| Status | Znaczenie |
|---|---|
| `COMPLETED` | Raport opublikowano, a potok nie zarejestrował błędu komponentu ani niekompletnej analizy. |
| `PARTIAL` | Raport opublikowano pomimo błędu komponentu, niedostępnego kontekstu Tavily w LIVE lub niekompletnej analizy V6. |
| `FAILED` | Przebieg się nie powiódł. Błąd krytyczny walidacji LIVE lub GPT nie powoduje publikacji raportu zastępczego. |

Szczegóły przebiegu znajdują się w `instance/logs/last_run.json` i `steps.jsonl`. Ostrzeżenia dotyczące opcjonalnych twierdzeń wskazują twierdzenie i pole. Mogą wystąpić przy kompletnej analizie.

### Weryfikacja offline

Po udostępnieniu zależności lokalnie uruchom:

```bash
uv sync --offline --locked --group dev
uv run --offline --no-sync pytest -q
uv run --offline --no-sync python -m modules.replay_validator instance/diagnostics/RUN_12bc7794a868.json
```

W audycie wydania **zaliczono 366 testów**. Polecenie odtwarza walidację oryginalnego kandydata z lokalnej migawki, bez GPT i bez bazy aplikacji. Migawki diagnostyczne pozostają poza Gitem. Przykład i zrzuty pochodzą z zatwierdzonego raportu LIVE. [Bramki jakości](docs/QUALITY_GATES.md)

### Ograniczenia MVP

- `force_refresh` pozostaje argumentem kompatybilności. Obie wartości uruchamiają pobieranie, a w LIVE wykonują żądania konektorów. Cache i pobieranie przyrostowe są poza zakresem MVP.
- Raporty obejmują różne okresy publikacji. Swobodne wnioskowanie, przyczynowość i zasadność scenariuszy wymagają oceny człowieka. Walidacja deterministyczna sprawdza strukturę i pochodzenie, a porównywalność sprawdza w porównaniach ustrukturyzowanych.
- GPT generuje syntezę LIVE. Gemini pozostaje opcją projektową. MVP działa lokalnie i obejmuje skonfigurowany zestaw szeregów makroekonomicznych.

[Zasady pracy na main / Agent Git workflow](AGENTS.md)
