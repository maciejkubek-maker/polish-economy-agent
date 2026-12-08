# Polish Economy Agent

<p align="center"><img src="static/logo.png" alt="Polish Economy Agent" width="120"></p>

[English](#english) · [Polski](#polski) · [Architecture / Architektura](docs/ARCHITECTURE.md) · [Sample / Przykład](docs/MVP_SAMPLE_REPORT.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)

## English

**Version 0.3.1 · Fact-First Economic Reasoning MVP**

Polish Economy Agent builds a Polish macroeconomic report from official data. The local Flask app displays the published HTML, with original source links, observation periods and units. [Sample report from complete offline replay of `RUN_963652b171c2`](docs/MVP_SAMPLE_REPORT.md)

![Report header, KPI cards, trend charts and trend analysis from LIVE run RUN_439e0036c720](docs/images/report-overview-v031.png)

*Report overview and trends from the latest LIVE run `RUN_439e0036c720` (8 December 2026, report `REP_V2_1ecf03b058`, original status `PARTIAL`).*

![Verdict, baseline and alternative scenarios with validation notice from LIVE run RUN_439e0036c720](docs/images/report-scenarios-v031.png)

*Verdict, baseline and alternative scenarios, and honest validation omission notice from LIVE run `RUN_439e0036c720` (`c4_eur` and `c4_usd` omitted due to strict calendar-range phrasing).*

### Data flow and Fact-First V6

![Architecture showing LIVE, offline demo, replay and the audit archive](docs/images/architecture.svg)

1. NBP, GUS and Eurostat connectors retrieve official observations. The pipeline stores source evidence and normalized observations in append-only SQLite v2 with a link to the current `run_id`.
2. Storage compares `Decimal` values within the same source, definition, unit, frequency and observation period. An unchanged value retrieved in a new run gets fresh evidence and an observation with the same version. A changed value within a comparable series gets a new version and a predecessor link. Diagnostics distinguish observations returned by the connectors (`records_fetched`) from rows actually inserted (`observations_saved`).
3. Tavily contributes untrusted qualitative context. Verified observations from this run, comparable history and deterministic calculations form the factual record for one GPT call. GPT writes its own analysis under `fact-first-v6`, with claim types, fact and source IDs, assumptions, qualitative uncertainty and verification conditions.
4. Python renders numbers and citations from the registry and checks claim structure, provenance and comparability. Invalid optional claims are omitted with a warning. A separate coverage check looks for accepted analysis with current, section-relevant evidence. Firms must cite the latest and a comparable older reading for each available FX comparison. The outlook needs its own assessment supported by two current domains when available, followed by both scenarios. The HTML renderer escapes untrusted content. [Architecture details](docs/ARCHITECTURE.md)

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
uv run --offline --no-sync python -m modules.replay_validator instance/diagnostics/RUN_963652b171c2.json
```

The offline test suite executes 400 tests without network access or paid APIs. Replay validates a saved LIVE snapshot without GPT or an application database. On `0.3.1`, replaying `RUN_963652b171c2` returns `ACCEPTED`, `analysis_status=COMPLETE`, `fact_integrity_status=VALIDATED`, 17 claims (including both FX comparisons and both scenarios) and zero warnings, whereas its original pre-fix LIVE run had `PARTIAL`. The latest LIVE run `RUN_439e0036c720` retains its original `PARTIAL` status in the archive. Local snapshots remain excluded from Git. [Release report](docs/agent-reports/TASK-FINAL-RELEASE-V031.md)

### MVP limitations

- **Narrative validation limitations:** Deterministic checks verify JSON shape, `supporting_fact_ids`/`supporting_source_ids` provenance, structured comparisons, section coverage and plain-text numeric/calendar syntax (e.g., calendar periods, `"od X do Y"` daily ranges, `"początku YYYY"`). They do not verify semantic correctness, causal claims or whether prose direction matches cited figures; human review remains required. Natural Polish phrasing outside supported regexes (such as `"Między 2 a 8 grudnia 2026"` in LIVE `RUN_439e0036c720`) fails `number_outside_calendar_period`, omitting optional claims and grading the run `PARTIAL`. A conditional LLM validator is planned as a `v0.4.0` direction ([Roadmap](docs/ROADMAP.md)).
- **Tavily usage limitations:** Tavily runs five topic queries (up to 20 snippets), classifies domains (`OFFICIAL_COMMUNIQUE` vs `MEDIA_COMMENTARY`) and archives snippets as `SEARCH_SNIPPET` (`SRC_TAVILY`). Under Fact-First V6 LIVE, Tavily is passed solely as `untrusted_press_context` (`title` and `description`): it cannot provide `supporting_fact_ids` or `supporting_source_ids` and is not cited in V6 HTML footnotes. Snippets are truncated excerpts without guaranteed full-document context or uniform publication dates, depend on `TAVILY_API_KEY` and external uptime in LIVE (no silent demo fallback; absence yields `PARTIAL`), and rely on schema isolation and HTML escaping rather than semantic screening against prompt injection.
- **Scope and caching:** `force_refresh` is a compatibility parameter; both values run ingestion and, in LIVE, make connector requests. Caching and incremental collection are outside this MVP. Reports combine multiple publication periods. GPT is the LIVE synthesis model; Gemini remains a design option.

## Polski

**Wersja 0.3.1 · Fact-First Economic Reasoning MVP**

Polish Economy Agent sporządza raport makroekonomiczny Polski z oficjalnych danych. Lokalna aplikacja Flask prezentuje opublikowany HTML z linkami do źródeł, okresami i jednostkami obserwacji. [Przykładowy raport z kompletnego replay `RUN_963652b171c2`](docs/MVP_SAMPLE_REPORT.md)

![Nagłówek raportu, kafelki KPI, wykresy trendów i analiza trendów z przebiegu LIVE RUN_439e0036c720](docs/images/report-overview-v031.png)

*Przegląd raportu i trendy z najnowszego przebiegu LIVE `RUN_439e0036c720` (8 grudnia 2026, raport `REP_V2_1ecf03b058`, oryginalny status `PARTIAL`).*

![Werdykt, scenariusz bazowy i alternatywny oraz informacja o pominiętych twierdzeniach z LIVE RUN_439e0036c720](docs/images/report-scenarios-v031.png)

*Werdykt, scenariusz bazowy i alternatywny oraz jawna informacja o pominięciu dwóch twierdzeń w przebiegu LIVE `RUN_439e0036c720` (`c4_eur` i `c4_usd` odrzucone przez ścisłą regułę zapisu zakresu dat).*

### Przepływ danych i Fact-First V6

![Architektura obejmująca LIVE, demo offline, replay i archiwum audytowe](docs/images/architecture.svg)

1. Konektory NBP, GUS i Eurostatu pobierają oficjalne obserwacje. Potok zapisuje dowody źródłowe i znormalizowane obserwacje w SQLite v2 w trybie append-only, z powiązaniem do bieżącego `run_id`.
2. Magazyn porównuje wartości `Decimal` dla tego samego źródła, definicji, jednostki, częstotliwości i okresu. Powtórny odczyt tej samej wartości zachowuje wersję i otrzymuje dowód oraz obserwację z bieżącego przebiegu. Zmiana wartości w porównywalnej serii otrzymuje kolejną wersję i odwołanie do poprzednika. Diagnostyka odróżnia obserwacje zwrócone przez konektory (`records_fetched`) od rzeczywiście dopisanych wierszy (`observations_saved`).
3. Tavily dostarcza niezaufanego kontekstu jakościowego. Zweryfikowane odczyty z bieżącego przebiegu, porównywalna historia i deterministyczne obliczenia są podstawą jednego wywołania GPT. W kontrakcie `fact-first-v6` GPT pisze własną analizę z typami twierdzeń, identyfikatorami faktów i źródeł, założeniami, jakościową niepewnością i warunkami sprawdzenia.
4. Python odtwarza liczby i przypisy z rejestru oraz weryfikuje strukturę twierdzeń, pochodzenie danych i porównywalność. Pominięcie błędnego twierdzenia opcjonalnego generuje ostrzeżenie. Osobna kontrola pokrycia sprawdza aktualne dowody właściwe dla każdej sekcji. W sekcji firm każde dostępne porównanie walutowe wymaga najnowszego i starszego porównywalnego notowania. W perspektywach osobny werdykt opiera się na dwóch aktualnych domenach, jeśli są dostępne, i poprzedza oba scenariusze. Renderer stosuje ucieczkę znaków w treści niezaufanej. [Szczegóły architektury](docs/ARCHITECTURE.md)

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
uv run --offline --no-sync python -m modules.replay_validator instance/diagnostics/RUN_963652b171c2.json
```

Zestaw offline obejmuje 400 testów uruchamianych bez dostępu do sieci i płatnych API. Replay weryfikuje zapisaną migawkę LIVE bez GPT i bazy aplikacji. Na wersji `0.3.1` odtworzenie `RUN_963652b171c2` daje `ACCEPTED`, `analysis_status=COMPLETE`, `fact_integrity_status=VALIDATED`, 17 twierdzeń (w tym oba porównania kursowe i oba scenariusze) oraz 0 ostrzeżeń, podczas gdy jego pierwotny przebieg LIVE przed poprawką miał `PARTIAL`. Najnowszy przebieg LIVE `RUN_439e0036c720` zachowuje w archiwum oryginalny status `PARTIAL`. Migawki pozostają poza Gitem. [Raport wydania](docs/agent-reports/TASK-FINAL-RELEASE-V031.md)

### Ograniczenia MVP

- **Ograniczenia walidacji narracji:** Walidacja deterministyczna sprawdza schemat JSON, pochodzenie `supporting_fact_ids`/`supporting_source_ids`, porównywalność w zestawieniach ustrukturyzowanych, pokrycie sekcji oraz składnię liczb i okresów w zwykłym tekście (np. nazwy okresów, zakresy dzienne `"od X do Y"`, `"początku YYYY"`). Nie ocenia trafności semantycznej, przyczynowości ani zgodności kierunku opisu z liczbami — konieczny jest przegląd człowieka. Naturalne sformułowania poza obsługiwanymi wyrażeniami regularnymi (np. `"Między 2 a 8 grudnia 2026"` w LIVE `RUN_439e0036c720`) wywołują błąd `number_outside_calendar_period`, pomijają twierdzenia opcjonalne i nadają przebiegowi status `PARTIAL`. Warunkowy walidator LLM jest zapisany jako kierunek rozwoju `v0.4.0` ([Roadmap](docs/ROADMAP.md)).
- **Ograniczenia wykorzystania Tavily:** Tavily wykonuje pięć zapytań tematycznych (do 20 wycinków), klasyfikuje domeny (`OFFICIAL_COMMUNIQUE` vs `MEDIA_COMMENTARY`) i zapisuje wycinki w SQLite v2 jako `SEARCH_SNIPPET` (`SRC_TAVILY`). W Fact-First V6 LIVE kontekst Tavily trafia do GPT wyłącznie jako `untrusted_press_context` (`title` i `description`): nie może zasilać `supporting_fact_ids` ani `supporting_source_ids` i nie pojawia się w przypisach V6 HTML. Wycinki są skrótami bez pełnej treści artykułów i jednolitej daty publikacji, zależą od `TAVILY_API_KEY` oraz dostępności usługi w LIVE (brak cichego fallbacku do fixture'ów; niedostępność daje `PARTIAL`), a ochrona przed *prompt injection* opiera się na izolacji schematu i ucieczce znaków HTML, bez semantycznego filtrowania treści wycinków.
- **Zakres i pamięć podręczna:** `force_refresh` pozostaje argumentem kompatybilności; obie wartości uruchamiają pobieranie, a w LIVE wykonują żądania konektorów. Cache i pobieranie przyrostowe są poza zakresem MVP. Raporty obejmują różne okresy publikacji. GPT generuje syntezę LIVE, a Gemini pozostaje opcją projektową.

[Zasady pracy na main / Agent Git workflow](AGENTS.md)
