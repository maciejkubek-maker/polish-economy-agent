# TASK-FINAL-RELEASE-V031 — raport wydania v0.3.1

- Status `DONE`
- Gałąź `main`
- Wersja `0.3.1` (`APPROVED_MVP`)
- Tag wydania `v0.3.1`
- Commit bazowy `fadff23de34d80057316f48d8aa13f853cdec349`
- Commit SHA `wskazuje git log -1 --format=%H -- docs/agent-reports/TASK-FINAL-RELEASE-V031.md`
- Data `2026-12-08`

## Co wykonałem

- Zaktualizowano wersję projektu w `pyproject.toml` i `uv.lock` z `0.3.0` do `0.3.1` (`uv lock --offline`, w lockfile zmieniono wyłącznie wersję pakietu `polish-economy-agent`).
- Wykonano rzeczywiste zrzuty przeglądarkowe (headless Chrome) najnowszego opublikowanego raportu LIVE `RUN_439e0036c720` (`REP_V2_1ecf03b058`, 8 grudnia 2026, `report.html`) do `docs/images/report-overview-v031.png` oraz `docs/images/report-scenarios-v031.png`, zachowując wszystkie wcześniejsze zrzuty `v0.3.0` oraz `docs/images/report-preview.png`.
- Zaktualizowano `README.md` (sekcje EN i PL) oraz `CHANGELOG.md` dla wydania `0.3.1`, zachowując osadzony diagram `docs/images/architecture.svg`, opisując oryginalny status najnowszego LIVE `RUN_439e0036c720` (`PARTIAL` z pominiętymi `c4_eur` i `c4_usd`) oraz dodając dokumentację ograniczeń deterministycznej walidacji narracji i wykorzystania Tavily.
- Zaktualizowano przykładowy raport `docs/MVP_SAMPLE_REPORT.md` na podstawie kompletnego odtworzenia offline migawki LIVE `RUN_963652b171c2` (`ACCEPTED`, `COMPLETE`, `VALIDATED`, 17 twierdzeń, 0 ostrzeżeń), oznaczając jego pochodzenie i pierwotny status LIVE (`PARTIAL` przed zmianą w `fadff23`).
- Zapisano w `docs/ROADMAP.md` warunkowy walidator LLM jako kierunek rozwoju `v0.4.0` (`PROPOSED`), z zachowaniem deterministycznej kontroli faktów i pochodzenia oraz bramek budżetowych dla płatnych API.

## Zmienione pliki

| Ścieżka | Opis |
|---|---|
| `pyproject.toml` | Aktualizacja wersji projektu do `0.3.1`. |
| `uv.lock` | Synchronizacja wersji pakietu `polish-economy-agent` do `0.3.1`. |
| `README.md` | Wersja `0.3.1` (EN/PL), zrzuty LIVE `RUN_439e0036c720`, zachowany diagram `architecture.svg`, ograniczenia walidacji narracji i Tavily, odnośnik do `RUN_963652b171c2`. |
| `CHANGELOG.md` | Wpis wydawniczy `0.3.1` z podsumowaniem zmian i ograniczeń MVP. |
| `docs/MVP_SAMPLE_REPORT.md` | Kompletny raport z replay `RUN_963652b171c2` wraz z metadanymi pochodzenia. |
| `docs/ROADMAP.md` | Sekcja `Kierunek rozwoju — v0.4.0 (PROPOSED)` z warunkowym walidatorem LLM. |
| `docs/images/report-overview-v031.png` | Zrzut nagłówka, kafelków KPI, wykresów i sekcji 1 raportu `RUN_439e0036c720` (`1680x3704`, bez metadanych EXIF/tEXt). |
| `docs/images/report-scenarios-v031.png` | Zrzut sekcji 5 (werdykt, scenariusz bazowy i alternatywny, informacja o pominiętych twierdzeniach) raportu `RUN_439e0036c720` (`1680x3665`, bez metadanych EXIF/tEXt). |
| `docs/agent-reports/TASK-FINAL-RELEASE-V031.md` | Niniejszy raport wydawniczy. |

## Testy i kontrole

| Polecenie | Status PASSED/FAILED/NOT_RUN | Wynik |
|---|---|---|
| `uv lock --offline --check` | `PASSED` | 63 pakiety rozwiązane, lockfile spójny. |
| `uv sync --offline --locked --group dev` | `PASSED` | 63 pakiety rozwiązane, 61 sprawdzonych. |
| `uv run --offline --no-sync pytest -q` | `PASSED` | 400 zaliczonych, 0 nieudanych w `31.23s`, bez sieci i płatnych API. |
| `uv run --offline --no-sync python -m modules.replay_validator instance/diagnostics/RUN_963652b171c2.json` | `PASSED` | Kod wyjścia `0`, `ACCEPTED`, `analysis_status=COMPLETE`, `fact_integrity_status=VALIDATED`, 17 twierdzeń, 0 ostrzeżeń, oba porównania FX i oba scenariusze. |
| `PRAGMA quick_check` (SQLite v1 i v2 RO) | `PASSED` | `ok` dla `instance/economy_agent.db` i `instance/economy_agent_v2.db`. |
| Walidacja XML `docs/images/architecture.svg` i PNG | `PASSED` | SVG parsuje się poprawnie; nowe PNG mają wyłącznie chunki `IHDR`, `IDAT`, `IEND`. |
| Nowy przebieg LIVE / płatne API | `NOT_RUN` | Zabronione w zakresie wydania (`Nowy LIVE`, `Platne API`). |

## Stan danych i bezpieczeństwa

- Czy zmodyfikowano `instance/economy_agent.db`? **NIE** (`73 728 B`, SHA-256 `e6c5f318ffe1eceeb34191a7a74ec9f7f7de6069c4f298850792734277ecde3b` zgodne przed i po testach).
- Czy zmodyfikowano `instance/economy_agent_v2.db`? **NIE** (`21 340 160 B`, SHA-256 `19fb3b98b49db0f714118ec4389cd933ee840f8be584d6f219955cdf3b4973cc` zgodne przed i po testach).
- Czy zmodyfikowano migawki diagnostyczne? **NIE** (`RUN_439e0036c720.json` SHA-256 `81d0353f4f1e100fd149e8cef039a21eec9496e0e9afb7e9895d60bab66316ff`, `RUN_963652b171c2.json` SHA-256 `df4802765db3d2535746da14fd0a7a0251dafa07615218c87817bfe197167bbe` zgodne przed i po).
- Stan `instance/logs/last_run.json` i `report.html`: testy korzystające z domyślnej ścieżki diagnostyki nadpisały `instance/logs/last_run.json` wpisem demo offline; plik został przywrócony bajt po bajcie do oryginalnego podsumowania LIVE `RUN_439e0036c720` o statusie `PARTIAL` (SHA-256 `c29f63bd6d483094614601519bf7e8aec4bd98d2d8d51eccac880ffa823d822b`). Lokalny `report.html` pozostał niezmieniony w katalogu roboczym (SHA-256 `b48365200a3bb49ab22fe3b0c30f31ce435b9767afb7a276b655af1d0fc7b65c`) i nie został włączony do commita.
- Czy były wywołania płatnych API? **NIE** (0 wywołań).
- Czy pozostają znane podatności? W zakresie wydania nie stwierdzono nowych podatności (`KNOWN_VULNERABILITY` brak); istniejące ograniczenia walidacji narracji oraz wykorzystania niezaufanego kontekstu Tavily udokumentowano w `README.md` i `CHANGELOG.md`.

## Ryzyka / regresje / ograniczenia

- Walidator deterministyczny opiera się na ścisłych wyrażeniach regularnych dla okresów i zakresów dat, dlatego poprawne warianty językowe (jak `"Między 2 a 8 grudnia 2026"` w LIVE `RUN_439e0036c720`) mogą skutkować pominięciem opcjonalnego twierdzenia i statusem `PARTIAL`.
- Walidator nie weryfikuje semantyki przyczynowej ani spójności treści z kierunkiem liczb; ocena merytoryczna narracji i scenariuszy wymaga przeglądu człowieka.
- Kontekst Tavily w V6 jest niezaufanym tłem jakościowym (`untrusted_press_context`), bez możliwości cytowania w `supporting_fact_ids` i bez gwarancji pełnej treści artykułów.
- Uruchamianie pełnego `pytest` bez przekierowania domyślnej diagnostyki nadal zapisuje wpisy testowe w `instance/logs/` (dlatego po regresji przywrócono oryginalne `last_run.json`).

## Decyzje wymagane

- BRAK — zakres wydania `v0.3.1` zatwierdzony jako `APPROVED_MVP`. Ewentualne wdrożenie warunkowego walidatora LLM w `v0.4.0` wymaga osobnego zadania i zgody na wywołania API.

## Następny sugerowany krok

- Rozpoczęcie prac projektowych nad `v0.4.0` (warunkowy walidator LLM oraz izolacja domyślnego `diagnostics_dir` w testach lub cache/pobieranie przyrostowe) po zatwierdzeniu kolejnego zakresu.

## JSON status (opcjonalnie)
```json
{
  "task_id": "FINAL_RELEASE_V0_3_1",
  "status": "DONE",
  "branch": "main",
  "commit_sha": "wskazuje git log -1 --format=%H -- docs/agent-reports/TASK-FINAL-RELEASE-V031.md",
  "tag": "v0.3.1",
  "tests": {"status": "PASSED", "passed": 400, "failed": 0},
  "risks": [
    "Ścisła reguła zapisu zakresu dat odrzuca warianty typu 'Między 2 a 8 grudnia 2026' (zachowane PARTIAL w LIVE RUN_439e0036c720).",
    "Walidacja deterministyczna nie ocenia logiki przyczynowej ani trafności semantycznej swobodnej narracji.",
    "Tavily pozostaje wyłącznie niezaufanym kontekstem jakościowym poza rejestrem faktów V6."
  ],
  "requires_decision": []
}
```
