# FINAL_PROFESSIONAL_REPORT

- Status `DONE` dla implementacji, testów offline i kontroli podglądu
- Gałąź `main`
- Baza wejściowa `a22ffd68a9ff2440350fb81db1a55bdf1ec4b257`
- Publikacja bezpośrednio na `origin/main`, zgodnie z poleceniem właściciela

## Zakres zmian

- `modules/connectors/gus.py` wybiera krajowe CPI r/r z przekroju COICOP obowiązującego w danym roku. Rozróżnia brak publikacji od błędu API, połączenia, mapowania lub odpowiedzi. Cofnięcie okresu jest możliwe tylko po braku publikacji.
- `modules/report_indicator_policy.py` odróżnia dane bieżące, dane archiwalne, roczne odczyty historyczne i obowiązujące decyzje NBP. Stopę NBP uznaje za obowiązującą na podstawie oficjalnego zestawienia z bieżącego przebiegu.
- `modules/fact_first.py`, `modules/evaluator.py` i `modules/replay_validator.py` wdrażają kompozycyjne wnioski Fact-First v4. Python sprawdza fakt, metodologię, okres i kierunek zmiany oraz oblicza różnice z `Decimal`. Raport przenosi archiwalne odczyty do osobnej sekcji, unika ponownego cytowania wartości w analizie i formatuje okresy po polsku.
- `modules/storage_v2.py` odczytuje istniejący czas walidacji. Schemat SQLite pozostaje ten sam.
- `app.py` renderuje responsywny panel KPI, kontrolowane wykresy, nagłówki, akapity i listy, skrócone etykiety źródeł oraz układ do wydruku. Dane prezentacji podlegają escapowaniu.
- `tests/test_connectors.py`, `tests/test_fact_first_validator.py` i `tests/test_pipeline_v2.py` obejmują zmianę przekroju CPI, błędy API, aktualność, wnioski i pełną ścieżkę raportu z atrapą GPT.

## Potwierdzenie źródła CPI

- GUS oznacza przekrój `736` jako COICOP 1999 do 2025 r. Dla 2026 r. użyto oficjalnego przekroju `1722`, w którym opublikowano krajowy agregat ogółem. Przekrój `1698` zawiera odpowiednią pozycję w metadanych, lecz przeszukane strony za październik nie zawierały tego rekordu. [Metadane GUS](https://dbw.stat.gov.pl/meta/305)
- Publiczne API DBW zwróciło indeks r/r `103,50000` dla kombinacji zmienna `305`, przekrój `1722`, Polska `33617`, COICOP ogółem `14916914`, gospodarstwa ogółem `6902025`, miara `5` i okres `256`. Naprawiony konektor zwrócił `PL_CPI_YOY = 3.5 PCT` za 1–31 października 2026 r. Odczyt okresu `257` zwrócił 404. [Odpowiedź API GUS za październik](https://api-dbw.stat.gov.pl/api/variable/variable-data-section?id-zmienna=305&id-przekroj=1722&id-rok=2026&id-okres=256&ile-na-stronie=5000&numer-strony=0&lang=pl)

## Weryfikacja

| Kontrola | Status | Wynik |
|---|---|---|
| `uv sync --group dev --locked` | `PASSED` | Lokalna pamięć uv. |
| `uv run pytest -q` | `PASSED` | 322 testy, zero prób połączeń zewnętrznych. |
| Publiczne API GUS | `PASSED` | Potwierdzony krajowy CPI r/r w odczycie bez zapisu. |
| Podgląd offline | `PASSED` | Odczyt zapisanych danych `RUN_3cfbf33ff4fc` przez SQLite w trybie tylko do odczytu. |
| Kontrola wizualna | `PASSED` | Chrome, szerokość 1440 px oraz emulacja mobilna 390 px, bez poziomego przepełnienia. |
| OpenAI i Tavily | `NOT_RUN` | Testy i podgląd używają atrap. |

Podgląd i zrzuty zapisano lokalnie w `instance/diagnostics/professional-preview/`. Odtworzony raport zachowuje stan danych z tego przebiegu, więc w panelu CPI widnieje brak aktualnego potwierdzenia. Zweryfikowanego osobno odczytu październikowego nie dopisywano do historii. Sumy SHA-256 baz SQLite pozostały identyczne podczas testów. Istniejąca lokalna modyfikacja `report.html` jest poza zakresem commita.
