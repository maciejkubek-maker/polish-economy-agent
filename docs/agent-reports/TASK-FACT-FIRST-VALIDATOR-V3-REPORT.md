# FACT_FIRST_VALIDATOR_V3

- Status `DONE` dla implementacji i testów offline
- Gałąź `feature/fact-first-validator-v3`
- Commit implementacji `5857a615b3d94901181fd8345f557705f3675252`
- [Draft PR #14 do main](https://github.com/maciejkubek-maker/polish-economy-agent/pull/14)
- Data 2026-12-06

## Zakres

- `modules/fact_first.py` buduje niemutowalny rejestr odczytów `VERIFIED` z bieżącego przebiegu, sprawdza powiązanie przypisu z obserwacją i renderuje wartości, daty i przypisy. Realna stopa NBP jest obliczana za pomocą `Decimal`, z dwoma obserwacjami i przypisami oraz limitem 90 dni dla wieku CPI i różnicy okresów.
- `modules/evaluator.py` kieruje LIVE do kontraktu `fact-first-v3`. GPT wybiera bloki i zdania analityczne bez wypisywania odpowiedzi w terminalu. Python sprawdza analizę względem wskazanych faktów i tworzy bibliografię. Stary walidator jest odłączony od LIVE.
- `modules/report_indicator_policy.py` mapuje przypisy według `observation_id`. Python umieszcza główny odczyt CPI, bezrobocia rejestrowanego, stopy NBP lub PKB r/r w odpowiedniej części raportu i ustala, kiedy zgłosić brak danych.
- `modules/diagnostics.py`, `modules/replay_validator.py` i `.gitignore` zapewniają lokalny, atomowy zapis odrzuconych kandydatów z redakcją sekretów i ograniczonym dostępem. Odtworzenie przez `uv run python -m modules.replay_validator ŚCIEŻKA` używa migawki z datą odniesienia i wersją reguł.
- `modules/pipeline_v2.py` zachowuje sekwencję `PENDING → PUBLISHED`. Błąd przed podmianą HTML pozostawia poprzedni plik, a błąd po podmianie przywraca jego kopię.
- `tests/test_fact_first_validator.py` dodaje 50 przypadków, w tym produkcyjną ścieżkę LIVE z atrapą GPT, replay i przywrócenie HTML. `tests/conftest.py` i testy diagnostyki, stabilizacji, potoku, realnej stopy, polityki wskaźników oraz walidatora systemowego zachowują regresje starego formatu jako testy jawnej ścieżki legacy. Dwa testy publikacji przeniesiono na kontrakt v3, a test klienta modelu sprawdza brak streamingu odpowiedzi LIVE.

## Dowód historyczny

`instance/logs/agent.log:1602` rejestruje przypisanie PKB kw/kw `0,8% [4]` do kontekstu bezrobocia rejestrowanego. Odczyt SQLite w trybie tylko do odczytu potwierdził wartości PKB `0.8` za trzeci kwartał 2026 i bezrobocia rejestrowanego `5.8` za październik 2026. Test zestawia te dwa odczyty z przypisami `[4]` i `[10]` jako oznaczoną rekonstrukcję. Pełny kandydat jest niedostępny.

## Testy i kontrole

| Polecenie lub kontrola | Status | Wynik |
|---|---|---|
| `uv sync --group dev --locked` | `PASSED` | Pakiety z lokalnej pamięci uv. |
| Pierwszy pełny `uv run pytest -q` | `FAILED` | 304 zaliczone, 3 błędy wynikające ze starych atrap i oczekiwania streamingu. Blokada sieci zatrzymała próby z nieprzełączonych atrap. |
| `uv run pytest tests/test_fact_first_validator.py -q` | `PASSED` | 50 zaliczonych. |
| Końcowy `uv run pytest -q` | `PASSED` | 312 zaliczonych w 17,96 s, zero prób połączeń zewnętrznych. |
| SHA-256 plików `instance/*.db` | `PASSED` | Identyczne przed i po testach. |
| Płatny przebieg z usługami zewnętrznymi | `NOT_RUN` | Zakres wdrożenia obejmuje weryfikację offline. |

## Ograniczenia i decyzje

- Walidacja semantyczna dopuszcza katalog zdań o sprawdzalnych warunkach. Model wybiera interpretację oraz jej podstawę, dzięki czemu dowolna proza, w tym własne prognozy i nowe twierdzenia, jest odrzucana.
- Snapshot zawiera oczyszczoną odpowiedź. Replay odtwarza werdykt dla zapisanych danych oraz obsługiwanej wersji reguł. Oryginał zawierający zredagowane sekrety pozostaje niedostępny.
- Scalenie pozostaje decyzją właściciela po recenzji PR.
