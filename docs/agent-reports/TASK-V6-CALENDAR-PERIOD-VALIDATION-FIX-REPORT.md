# V6_CALENDAR_PERIOD_VALIDATION_FIX

- Status `DONE`
- Gałąź `main`
- Commit implementacji `f585eb6981451e84853956d489c93f769bc7b9e3`
- Data 2026-12-07

## Diagnoza i zakres

Odtworzenie `RUN_12bc7794a868` przed zmianą zwróciło dwa ostrzeżenia `invalid_narrative` i status `INCOMPLETE`. W obu scenariuszach filtr odrzucił rok w warunkach weryfikacji, m.in. w zapisach „IV kwartał 2026” oraz „z października 2026”.

Walidator V6 rozpoznaje rok powiązany z polską nazwą miesiąca, również odmienioną, albo z oznaczeniem kwartału. Wyłączenie tych fragmentów z kontroli liczb dotyczy wyłącznie walidacji. W raporcie pozostaje pełne brzmienie twierdzenia. W polu horyzontu dopuszczalne są także liczby określające długość okresu, np. „3 miesiące”. Filtr odrzuca pozostałe liczby, zapisy procentowe, znaczniki, adresy i fałszywe przypisy. Swobodna narracja nadal wymaga oceny merytorycznej.

Ostrzeżenie o odrzuconym twierdzeniu podaje jego identyfikator, pole i powód. Przy pozycji w liście podaje również indeks. Komunikat niekompletności wymienia konkretne brakujące elementy. Numer kontraktu pozostaje V6.

## Zmienione pliki

| Ścieżka | Zmiana |
|---|---|
| `modules/economic_claims.py` | Rozpoznawanie okresów kalendarzowych, kontrola wartości liczbowych i szczegółowy powód odrzucenia. |
| `modules/fact_first.py` | Diagnostyka odrzuconych twierdzeń i wskazanie brakujących części analizy. |
| `modules/evaluator.py` | Polecenie dla GPT zgodne z regułami zapisu okresów. |
| `tests/test_fact_first_validator.py` | Regresje sześciu warunków z przebiegu, wartości procentowych, obcych liczb, fałszywych przypisów i XSS. |

## Testy i kontrole

| Polecenie lub kontrola | Status | Wynik |
|---|---|---|
| `uv sync --offline --locked --group dev` | `PASSED` | Zależności dostępne w środowisku PyCharm `venv`. |
| `uv run --offline --no-sync pytest -q` | `PASSED` | 359 zaliczonych, 0 nieudanych, 20,83 s. |
| Odtworzenie oryginalnego kandydata przez `replay_snapshot` | `PASSED` | `c13` i `c14` zaakceptowane. Łącznie 21 twierdzeń, 0 ostrzeżeń i `COMPLETE`. |
| Pełny render przez `build_html_template` | `PASSED` | 465 538 bajtów. Wszystkie sześć warunków zachowano dosłownie w HTML. |
| Wywołanie API GPT | `NOT_RUN` | Odtworzenie użyło zapisanej odpowiedzi i blokady połączeń sieciowych. |

Podgląd zapisano w `instance/diagnostics/v6-calendar-preview/report.html`. Lokalny skrypt odtworzenia `.venv/replay_v6_calendar.py` korzysta z istniejącego walidatora oraz renderera. Aby powtórzyć odtworzenie, ustaw `PYTHONPATH=.` i `UV_PROJECT_ENVIRONMENT=venv`, następnie uruchom `uv run --offline --no-sync python .venv/replay_v6_calendar.py`. Migawka i podgląd są lokalnymi artefaktami diagnostycznymi.

## Dane, ograniczenia i decyzje

- Sumy SHA-256 oryginalnej migawki, produkcyjnego `report.html` i obu lokalnych baz są zgodne przed i po odtworzeniu oraz testach. Zmiana nie wymaga migracji.
- Wykonane testy bezpieczeństwa nie wykazały regresji. Formaty liczbowe bez nazwy miesiąca lub kwartału, np. izolowany rok w warunkach weryfikacji, nadal są odrzucane.
- Zakres nie wymaga dodatkowych decyzji. Wycofanie zmiany jest możliwe przez `git revert` commita implementacji.
