# FINAL_MVP_RELEASE_0_2_0 — raport odbioru

- Status techniczny kandydata `READY_FOR_RELEASE`
- Publikacja oznaczonego wydania `BLOCKED_EXISTING_TAG`
- Gałąź `main`
- SHA kandydata `596e383f9a4b4ce8e6d06264377d6800508044da`
- Data 2026-12-07

## Zakres zmian

- Powtórny odczyt zachowuje wersję i nowy dowód bieżącego `run_id`. Zmiana wartości `Decimal` podnosi wersję i wskazuje poprzednika w tej samej serii po sprawdzeniu m.in. kodu, wymiarów definicji, źródła, jednostki, częstotliwości i pełnego okresu. SQLite zachowuje historyczne rekordy. Zapis obserwacji jest atomowy w obrębie partii.
- `records_fetched` zlicza obserwacje zwrócone przez konektory, a `observations_saved` wiersze faktycznie zapisane. Dotychczasowe `records_validated` zachowuje kompatybilność jako licznik zapisanych obserwacji. Zapis dowodów zwraca rzeczywistą liczbę wstawionych wierszy. `force_refresh` pozostaje argumentem kompatybilności. Obie wartości uruchamiają pobieranie.
- Instrukcje V6 wymagają kierunku i tempa zmian w porównywalnych okresach oraz konkretnych skutków dla gospodarstw i firm. GPT nadal tworzy własną analizę w jednym wywołaniu. HTML porządkuje akapity oraz osobne listy założeń i warunków sprawdzenia. Przykład odtwarza zapisaną odpowiedź, więc wynik nowych instrukcji LIVE pozostaje `NOT_RUN`.
- README w obu językach opisuje rzeczywisty przepływ, statusy, odtwarzanie i ograniczenia. Diagram dokumentuje działającą ścieżkę GPT. Gemini pozostaje opcją rozwoju. [README](../../README.md) · [Architektura](../ARCHITECTURE.md) · [Przykład](../MVP_SAMPLE_REPORT.md)

## Zmienione pliki

| Ścieżki | Zakres |
|---|---|
| `modules/storage_v2.py`, `modules/pipeline_v2.py`, `modules/diagnostics.py` | Rewizje, liczniki, powiązanie dowodu z przebiegiem. |
| `modules/evaluator.py`, `modules/fact_first.py`, `modules/economic_claims.py` | Instrukcje syntezy i prezentacja V6. |
| `tests/test_pipeline_v2.py`, `tests/test_fact_first_validator.py` | Powtórzenia, zmiana wartości, granice porównania, liczniki i HTML. |
| `README.md`, `AGENTS.md`, `CHANGELOG.md` | Dokumentacja MVP, zasady Git i historia zmian. |
| `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/INDEX.md`, `docs/ROADMAP.md`, `docs/QUALITY_GATES.md`, `docs/MVP_SAMPLE_REPORT.md` | Diagram, decyzje, bramki i odtworzony raport. |
| `docs/agent-reports/DECISION_REQUESTS.md` | Decyzja o numerze i tagu wydania. |

## Weryfikacja wydania

| Kontrola | Wynik |
|---|---|
| `uv sync --offline --locked --group dev` | `PASSED` z lokalnej pamięci uv. |
| `uv run --offline --no-sync pytest -q` | `PASSED`. 366 zaliczonych, 0 nieudanych, 21,13 s. |
| Oryginalny kandydat `RUN_12bc7794a868` | `COMPLETE`. 21 twierdzeń, 0 ostrzeżeń, oba scenariusze i wszystkie 6 warunków w oryginalnym brzmieniu. |
| Renderer produkcyjny HTML | `PASSED`. Pozycje warunków w listach, nagłówki podsekcji i kompletna treść. Podgląd lokalny `instance/diagnostics/mvp-release-preview/report.html`, 465 541 bajtów. |
| Integralność danych | `PRESERVED`. Sumy SHA-256 obu baz, migawki i produkcyjnego HTML zgodne przed i po testach oraz odtworzeniu. `PRAGMA quick_check` zwróciło `ok` w obu bazach otwartych tylko do odczytu. |
| Sekrety i artefakty | `PASSED`. Przejrzano listę plików i przeskanowano dodane linie pod kątem wzorców kluczy, tokenów i prywatnych ścieżek. W indeksie brak baz, pliku środowiska, migawek, logów i HTML produkcyjnego. |
| Wywołania płatnych API | 0. Odtworzenie wykonało walidację i renderowanie z blokadą połączeń. |
| README | `CURRENT`. Oba języki zawierają wynik 366 testów. |

W zakresie wykonanych testów nie wykryto regresji bezpieczeństwa. Walidator sprawdza pochodzenie, liczby i strukturę, a trafność przyczynowa swobodnej narracji wymaga odbioru merytorycznego. Zmiana nie wymaga migracji. Wycofanie kodu jest możliwe przez `git revert` SHA kandydata. Obserwacje i dowody dopisane przez SQLite pozostają historią przebiegów.

## Opis proponowanego wydania

MVP generuje audytowalne raporty makroekonomiczne z oficjalnych danych NBP, GUS i Eurostatu, z kontekstem Tavily i analizą GPT w Fact-First V6. Rozróżnia ponowne pobranie od rewizji, publikuje warunkowe scenariusze i umożliwia odtworzenie raportu z oryginalnej odpowiedzi offline. [CHANGELOG](../../CHANGELOG.md)

## Decyzja przed oznaczeniem wydania

`git tag --list`, `git show-ref --tags -d` i `git ls-remote --tags origin` potwierdziły, że lokalny i zdalny `v0.2.0` wskazują `d4aad2d576b624da297e7ee9d565eac2a7439043`. Zgodnie z warunkiem zadania `pyproject.toml` i `uv.lock` zachowują wersję `0.1.0`. Istniejące tagi zachowano. Utworzenie tagu dla tego kandydata wymaga wyboru wolnego numeru po końcowym odbiorze. [DR-004](DECISION_REQUESTS.md#dr-004--numer-oznaczonego-wydania-mvp)
