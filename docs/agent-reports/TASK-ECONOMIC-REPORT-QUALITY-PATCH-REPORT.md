# ECONOMIC_REPORT_QUALITY_PATCH

- Status `DONE` · do odbioru przed wydaniem `v0.3.1`
- Gałąź `main`
- Baza `v0.3.0`
- Commit implementacji `4276630b1321373646977e13fe49f3d532b34ff7`
- Data 2026-12-07

## Zakres zmian

| Pliki i funkcje | Zmiana |
|---|---|
| `modules/economic_claims.py` · `render_narrative` | Główna narracja ma postać zwykłego tekstu. Hipotezy, scenariusze i prognozy nadal pokazują niepewność, horyzont, założenia i warunki sprawdzenia. |
| `modules/fact_first.py` · `validate_and_render`, `comparable_series`, rejestr i porównania | Wnioski oraz powiązane dane pojawiają się obok siebie. Python zestawia odczyty z tej samej definicji, liczy różnice `Decimal` w p.p. i oznacza luki w kontekście modelu. Nazwa `une_rt_m` w raporcie to „Zharmonizowana stopa bezrobocia Eurostat (Polska)”. |
| `modules/evaluator.py` · `evaluate_from_v2`, `_run_fact_first_synthesis` | Model otrzymuje szeregi wraz z aktualnością, ostatnim punktem i historycznymi punktami odniesienia, kierunkiem i wielkością zmian. Prompt zaczyna od syntetycznej oceny gospodarki, wymaga zależności oraz praktycznych konsekwencji, a rozbieżności pozostawia z widoczną niepewnością. |
| `modules/connectors/gus.py` · `fetch_dbw_history`, `modules/connectors/nbp.py` · `fetch_recent_exchange_rates`, `modules/pipeline_v2.py` · `fetch_official_data` | GUS próbuje pobrać dwa poprzednie miesiące w stosunku do ostatniego odczytu każdej z dwóch serii DBW. NBP pobiera po maksymalnie pięć notowań EUR i USD, z próbą pobrania odczytu bieżącego z jego endpointu przy awarii serii. Każdy punkt ma dowód z bieżącego przebiegu. |
| `modules/diagnostics.py`, `modules/pipeline_v2.py`, `modules/replay_validator.py` | Udana walidacja V6 zapisuje lokalną migawkę przez istniejący mechanizm redakcji sekretów i atomowego zapisu. Diagnostyka oraz metadane raportu zachowują pokrycie analizy. `replay_validator --html` umożliwia odtworzenie HTML z migawki. |
| `tests/test_connectors.py`, `tests/test_fact_first_validator.py`, `docs/ARCHITECTURE.md` | Regresje pozyskania danych, porównywalności, prezentacji i odtwarzania oraz opis kontraktu audytowego. |

Kontrakty endpointów sprawdzono w dokumentacji dostawców. Dwa wywołania historii DBW używają słownika miesięcy oraz dotychczasowych parametrów roku i okresu. Powrót z 2026 do 2025 korzysta z metodologii CPI właściwej danemu rokowi. Tabela A NBP dokumentuje serię dla waluty pod `/rates/A/{code}/last/{topCount}/`. [NBP Web API](https://api.nbp.pl/) · [API DBW GUS](https://api-dbw.stat.gov.pl/apidocs/index.html)

## Przed i po

Oryginalny kandydat z `RUN_12bc7794a868` pozostał identyczny. Odtworzenie na obu wersjach miało status `COMPLETE`, 21 zaakceptowanych twierdzeń i zero ostrzeżeń. W poprawionej wersji sekcja trendów otwiera się oceną wzrostu i jego wolniejszego tempa. Bezpośrednio przy niej widnieje m.in. porównanie dynamiki PKB r/r z 4,0% do 3,6%, czyli spadek dynamiki o 0,4 p.p. Spadek tempa wzrostu jest w tekście odróżniony od spadku poziomu PKB.

| Element HTML | Przed | Po |
|---|---:|---:|
| Akapity | 61 | 42 |
| Etykiety „Interpretacja”, „Wniosek”, „Ograniczenie” | 8 | 0 |
| Etykiety stopnia niepewności pod akapitami | 10 | 0 |
| Scenariusze z widoczną niepewnością | 2 | 2 |
| Warunki weryfikacji scenariuszy w oryginalnym brzmieniu | 6 | 6 |

Lokalne artefakty znajdują się w `instance/diagnostics/economic-quality-preview/`. `before.html` i `after.html` korzystają z renderera aplikacji, a `audit.json` zawiera typy twierdzeń, źródła, przesłanki i pokrycie. Na tej samej migawce kredyty, ceny i rynek pracy mają aktualne dane, lecz w odpowiednich sekcjach kandydat sformułował ograniczenia, bez odrębnej interpretacji. Pokrycie ujawnia ten brak pomimo kompletności kontraktu V6.

## Weryfikacja

| Kontrola | Status | Wynik |
|---|---|---|
| `uv sync --offline --locked --group dev` | `PASSED` | Synchronizacja z lokalnej pamięci uv. |
| `uv run --offline --no-sync pytest -q` | `PASSED` | 376 zaliczonych, 0 nieudanych, 21,68 s. Testy obejmują replay V3–V6 oraz dotychczasowe zabezpieczenia HTML i integralności. |
| `replay_validator RUN_12bc7794a868.json --html …` | `PASSED` | Oryginalna migawka i oba scenariusze `c13` i `c14`. HTML z CLI zgodny z podglądem. |
| Nienaruszalność danych | `PASSED` | Sumy obu baz, migawki, produkcyjnego HTML i podsumowania ostatniego przebiegu zgodne przed i po. |
| Sieć i płatne API | `PASSED` | Regresja i akceptacja z blokadą połączeń w Pythonie, bez wywołań GPT lub rzeczywistych konektorów. |

Próba z wymuszonym `PYTHONIOENCODING=utf8` nie zaliczyła testu komunikatu migratora, ponieważ jego proces nadrzędny dekodował wyjście w domyślnym kodowaniu Windows. Końcowa regresja zachowała domyślne kodowanie, a UTF-8 ustawiono osobno dla JSON z replay.

## Ograniczenia i decyzje

Diagnostyka pokrycia sprawdza aktualność dowodów i obecność twierdzeń analitycznych. Trafność interpretacji i jej użyteczność nadal podlegają ocenie merytorycznej. Wykonane testy bezpieczeństwa nie wykazały regresji. Przebieg LIVE z rozszerzonymi konektorami i odpowiedź GPT na nowy prompt mają status `NOT_RUN`. Odtworzenie potwierdza sposób prezentacji tej samej wypowiedzi.

Licznik wywołań GPT pozostaje jeden, automatyczne ponowienia zero. Patch nie wymaga migracji SQLite. Wycofanie kodu jest możliwe przez `git revert` commita implementacji. Wydanie `v0.3.1` pozostaje do odbioru. Tagów nie zmieniano.
