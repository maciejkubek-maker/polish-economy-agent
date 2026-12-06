# VALIDATOR_ROOT_CAUSE_FIX

- Status `DONE`
- Gałąź `main`

## Diagnoza i poprawka

Replay lokalnej migawki `RUN_805134ce0d12` zwrócił `UNSUPPORTED_ANALYSIS`. Pierwszy odrzucony wniosek jest w `3.credits`, blok 0, wniosek 1. Reguła `real_rate_positive` otrzymała surową stopę NBP 3,75% obowiązującą od 5 marca 2026 i CPI 3,5% z października 2026. Reguła wymagała jednego faktu pochodnego. Wcześniejszy limit odległości od daty decyzji wykluczał realną stopę mimo potwierdzenia jej obowiązywania.

- `modules/fact_first.py` buduje niemutowalny rejestr wniosków przed syntezą. Każdy wpis wiąże `analysis_id` z regułą, faktami, treścią i przypisami. Porównania wymagają zgodnych metadanych i kolejnych okresów. Ogólne reguły `higher` i `lower` nie wchodzą do rejestru LIVE.
- `modules/evaluator.py` przekazuje GPT gotowe wnioski. Modele z rozpoznanym wsparciem dostają ścisły schemat JSON z listami dozwolonych identyfikatorów. Pozostałe używają trybu JSON z lokalną walidacją i tym samym rejestrem. Błąd wyboru analizy daje ostrzeżenie w raporcie i poufną migawkę diagnostyczną. Błąd integralności nadal zatrzymuje publikację.
- `modules/replay_validator.py` odtwarza V3, V4 i V5. Diagnostyka V4 wskazuje sekcję, indeksy liczone od zera, regułę, fakty, wartości, okresy i niespełniony warunek. Replay V5 odtwarza również pominięcia opcjonalnych wniosków.
- `tests/test_fact_first_validator.py` oraz `tests/test_pipeline_v2.py` obejmują kontrakt LIVE, losowe przypadki, rozbieżną metodologię, brak danych, oba przypisy, ostrzeżenia, błąd integralności i bezpieczeństwo HTML.

## Weryfikacja

| Kontrola | Status | Wynik |
|---|---|---|
| `uv sync --group dev --locked` | `PASSED` | Lokalna pamięć uv. |
| `uv run pytest -q` | `PASSED` | 328 testów w 20,00 s. |
| Blokada sieci i SHA-256 SQLite | `PASSED` | Zero prób połączeń zewnętrznych. Sumy baz identyczne. |
| `python -m modules.replay_validator instance/diagnostics/RUN_805134ce0d12.json` | `PASSED` | Pierwotne odrzucenie odtworzone offline, warunek `requires_derived_real_rate`. |
| Podgląd V5 z tej samej migawki | `PASSED` | Realna stopa 0,25 p.p. z dwoma przypisami. Plik lokalny `instance/diagnostics/validator-root-cause-preview/report.html`. |
| Przebieg produkcyjny | `NOT_RUN` | Weryfikacja z atrapą GPT. |

Oryginalna migawka i lokalny `report.html` pozostały poza zmianami i publikacją.
