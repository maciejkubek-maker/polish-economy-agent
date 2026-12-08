# TASK-FIX-V6-VALIDATOR-CONTRACT

- Status `DONE`
- Gałąź `main`
- Data `2026-12-08`
- SHA bazowy `5f7fa7ea8875c5bdeee0041cba0c495497a5544e`
- SHA commita kodu i raportu wskazuje `git log -1 --format=%H -- docs/agent-reports/TASK-FIX-V6-VALIDATOR-CONTRACT.md`.

## Diagnoza i zmiany

| Twierdzenia | Powód odrzucenia przed zmianą | Poprawka |
|---|---|---|
| `c4_eur`, `c4_usd` | `number_outside_calendar_period` dla „Od 2 do 8 grudnia 2026”. Reguła pojedynczej daty pozostawiała cyfrę `2`. | Zakres dzienny jest rozpoznawany w całości. Oba końce muszą być uporządkowane i odpowiadać wskazanym obserwacjom dziennym. |
| `c5_verdict`, `c5_alternative` | `invalid_unknown_or_duplicate_fact_ids` przy odpowiednio 14 i 13 poprawnych identyfikatorach. Walidator odrzucał listę powyżej 12. | Lista identyfikatorów podlega kontroli typu, obecności w rejestrze, unikalności i dokładnej zgodności źródeł. Twierdzenia faktograficzne nadal wymagają jednego identyfikatora właściwego rodzaju. |

`modules/economic_claims.py` zawiera obie poprawki. `tests/test_fact_first_validator.py` sprawdza poprawne i odwrócone zakresy, nieudokumentowane końce, niepoprawną datę i niezweryfikowaną liczbę obok zakresu. Testy długiej listy obejmują poprawne dowody, duplikaty, nieznane identyfikatory, element innego typu i niezgodne źródło.

## Testy i kontrole

| Kontrola | Status | Wynik |
|---|---|---|
| `uv sync --offline --locked --group dev` | PASSED | 63 pakiety rozwiązane, 61 sprawdzonych. |
| `uv run --offline --no-sync python -` z `pytest.main(["-q"])` | PASSED | 400 testów w izolowanej kopii plików z atrapami kluczy i blokadą gniazd. Zero prób połączenia. |
| Replay oryginalnego `RUN_963652b171c2` | PASSED | Przed zmianą 13 zaakceptowanych twierdzeń, 4 ostrzeżenia, `INCOMPLETE` i `VALIDATED_WITH_OMISSIONS`. Po zmianie 17 twierdzeń, 0 ostrzeżeń, `COMPLETE` i `VALIDATED`. |
| Test LIVE | NOT_RUN | Odbiór na podstawie oryginalnej migawki i regresji offline. |

## Stan danych i ograniczenia

- SHA-256 migawki przed i po to `df4802765db3d2535746da14fd0a7a0251dafa07615218c87817bfe197167bbe`. SHA-256 kandydata to `ebdb082fb54b91a28ed485f4f018cc4411e0e46d60b19a357a81442dd472c85d` w obu replayach.
- Sumy SHA-256 plików SQLite oraz `report.html` były zgodne przed i po. Istniejąca lokalna zmiana HTML pozostała w katalogu roboczym. Nie wykonano płatnych wywołań API.
- W zakresie zmiany nie stwierdzono `KNOWN_VULNERABILITY`. Walidator potwierdza pochodzenie końców zakresu i identyfikatorów. Zasadność wnioskowania gospodarczego pozostaje przedmiotem przeglądu merytorycznego.

## Decyzje wymagane

Brak decyzji blokujących to zadanie.
