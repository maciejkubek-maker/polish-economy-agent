# FINAL_ACCEPTANCE_PR_14

- Status `DONE` dla implementacji i akceptacji offline
- Gałąź `feature/fact-first-validator-v3`
- [PR #14 do main](https://github.com/maciejkubek-maker/polish-economy-agent/pull/14)
- Data 2026-12-06

## Zakres

- `modules/fact_first.py` rozszerza katalog o warunkowe wnioski dotyczące ryzyka dla popytu, kosztu kredytu, dezinflacji, bezrobocia rejestrowanego i kosztu importu. Każde zdanie wymaga zgodnych faktów oraz właściwego kierunku zmiany, jeżeli opisuje dwa okresy.
- `modules/report_indicator_policy.py` zapewnia obecność wszystkich dziewięciu podstawowych odczytów, niezależnie od wyboru GPT. Python zgłasza brak danego odczytu. CPI/HICP oraz bezrobocie rejestrowane/BAEL mają osobne definicje.
- `tests/test_fact_first_validator.py` dodaje test produkcyjnej ścieżki LIVE z atrapą klienta GPT i rzeczywistym zapisem w tymczasowej bazie SQLite. Test sprawdza dziewięć odczytów, okresów, przypisów i bezpośrednich adresów źródeł w opublikowanym HTML oraz bibliografii. Pięć nowych przypadków sprawdza odrzucanie kontrolowanych zdań przy niepasujących faktach.
- `tests/test_pipeline_v2.py` potwierdza, że USD pojawia się w raporcie także wtedy, gdy GPT wybiera wyłącznie EUR.

## Weryfikacja

| Polecenie lub kontrola | Status | Wynik |
|---|---|---|
| `uv sync --group dev --locked` | `PASSED` | Synchronizacja z lokalnej pamięci uv. |
| `uv run pytest -q` | `PASSED` | 318 zaliczonych w 21,08 s. |
| Blokada połączeń zewnętrznych | `PASSED` | Zero prób, płatne wywołania niewykonane. |
| Sumy SHA-256 `instance/*.db` | `PASSED` | Identyczne przed i po testach. |
| Przebieg z rzeczywistymi usługami | `NOT_RUN` | Akceptacja offline. |

Oczyszczanie gałęzi wykonuje się po scaleniu i wyłącznie dla końców gałęzi obecnych w historii `main`. Gałęzie używane przez osobne drzewa robocze pozostają zachowane.
