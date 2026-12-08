# TASK-FINAL-LIVE-REGRESSION-FIX

- Status `DONE` dla odbioru offline
- Gałąź `main`
- Data `2026-12-08`
- Baza porównania `115d6c8c88f2e4cdfd01f325a2b2ee9b63593a27`
- SHA zmiany i raportu wskazuje `git log -1 --format=%H -- docs/agent-reports/TASK-FINAL-LIVE-REGRESSION-FIX-REPORT.md`.

## Diagnoza

`instance/logs/steps.jsonl` przypisuje początek pobierania o 14:54:37 UTC do `RUN_d9bcfc79848d`. `instance/logs/last_run.json` identyfikuje raport `REP_V2_3b49fb0362` i koniec przebiegu o 14:55:38 UTC. Replay lokalnej migawki `instance/diagnostics/RUN_d9bcfc79848d.json` przed zmianą odtworzył oba ostrzeżenia.

| Twierdzenie | Sekcja / indeks bloku od zera | Pole | Odrzucony zapis | Warunek i przyczyna | Dowód |
|---|---|---|---|---|---|
| `c5` | `2` / `1` | `text` | `początku 2026` | `invalid_narrative` / `number_outside_calendar_period`. Rok pozostał po usunięciu rozpoznanych okresów. | Styczniowy odczyt Eurostatu `OBS_API_d38f1b2f5e02` 3,0%, odczyty od sierpnia do października po 3,6%. |
| `c10` | `4` / `2` | `text` | `8 grudnia 2026` | `invalid_narrative` / `number_outside_calendar_period`. Reguła rozpoznała miesiąc i rok, pozostawiając dzień `8`. | Odczyty NBP z 8 grudnia dla EUR/PLN `OBS_API_68c3a4b83dd1` i USD/PLN `OBS_API_5190023e705e`. |

Oryginalny tekst `c5`:

> Stabilizacja bezrobocia Eurostatu w ostatnich miesiącach nie usuwa ryzyka dla zatrudnienia: jego stopa wzrosła względem początku 2026. Nie wiadomo jednak, czy oznacza to mniej ofert pracy, ponieważ rejestr nie zawiera danych o wakatach ani zatrudnieniu.

Oryginalny tekst `c10`:

> Od grudniowego szczytu widocznego w podanych odczytach kursy EUR/PLN i USD/PLN spadły do 8 grudnia 2026. Dla importerów płacących w euro lub dolarach oznacza to niższy koszt waluty potrzebnej na niezmienioną fakturę, co może wspierać marżę; dla eksporterów otrzymujących te waluty działa odwrotnie. Kilka dziennych notowań nie przesądza o trwałym trendzie ani o faktycznych marżach firm.

`c10` zawiera interpretację walutową. Syntetyczna ocena `c1` już przeszła walidację bazową i była wyświetlana w trendach. Stare podsumowanie zaczynało się od scenariusza bazowego.

## Zmienione pliki

| Ścieżka | Zmiana |
|---|---|
| `modules/economic_claims.py` | `_plain_error` i `claim_error` wiążą oba rodzaje odniesień z okresami wskazanych obserwacji. `render_narrative` przedstawia powód niepewności i ogranicza powtórzenia etykiet. |
| `modules/fact_first.py` | `_change` i `comparable_series` obliczają zmiany względne FX i różnicę w całym porównaniu. `_render_series` rozdziela szeregi i zakresy porównań. `report_overview` wyprowadza tytuł z porównywalnych odczytów PKB r/r. `validate_and_render` umieszcza zaakceptowany werdykt przed scenariuszami i rozlicza pokrycie analizy. |
| `modules/evaluator.py` | `_run_fact_first_synthesis` wymaga werdyktu w podsumowaniu oraz interpretacji dostępnych porównań walutowych z dowodami. |
| `modules/pipeline_v2.py` | Zapisuje status integralności faktów oddzielnie od pokrycia analizy w metadanych i podsumowaniu przebiegu. |
| `tests/test_fact_first_validator.py` | Regresje dokładnych tekstów `c5` i `c10` z kontrolami błędnych dat i niezweryfikowanej liczby. Asercje rozróżniają poprawne fakty od niekompletnej analizy. |

## Porównanie replay offline

Podglądy lokalne `instance/diagnostics/final-live-regression-preview/before.html` i `after.html` powstały z tego samego pola `candidate`. Przed zmianą zaakceptowano 11 twierdzeń i pominięto dwa. Po zmianie zaakceptowano wszystkie 13 z zerem ostrzeżeń. Oba warianty zachowały scenariusz bazowy i alternatywny. Po zmianie ich opis poprzedza zaakceptowane `c1`, każdy szereg ma własny akapit, a tytuł brzmi „Polska gospodarka: wolniejszy wzrost PKB r/r”. Powód niepewności jest widoczny, a poziom pozostaje w metadanych.

| Porównanie | Od → do | Zmiana |
|---|---:|---:|
| PKB r/r, II–III kwartał | 4,0% → 3,6% | −0,4 p.p. |
| PKB kw/kw, II–III kwartał | 1,1% → 0,8% | −0,3 p.p. |
| CPI, wrzesień–październik | 4,1% → 3,5% | −0,6 p.p. |
| CPI, sierpień–październik | 3,4% → 3,5% | +0,1 p.p. |
| HICP, wrzesień–październik | 4,0% → 3,7% | −0,3 p.p. |
| EUR/PLN, 4–8 grudnia | 4,4490 → 4,4382 | −0,0108 zł / −0,24% |
| USD/PLN, 4–8 grudnia | 4,1175 → 4,0913 | −0,0262 zł / −0,64% |

Pokrycie po zmianie obejmuje trendy (`c1–c3`), ryzyka (`c4–c5`), kredyty (`c6–c7`), ceny (`c8`), rynek pracy (`c9`), firmy i obie waluty (`c10–c11`) oraz perspektywy (werdykt `c1` i scenariusze `c12–c13`). Wynik `analysis_status=COMPLETE` i `fact_integrity_status=VALIDATED`.

## Testy i kontrole

| Polecenie lub kontrola | Status | Wynik |
|---|---|---|
| `uv sync --offline --locked --group dev` | PASSED | 63 pakiety rozwiązane, 61 sprawdzonych w środowisku projektu. |
| `uv run --offline --no-sync python -` z `pytest.main(["-q"])` | PASSED | 378 testów w izolowanej kopii plików z atrapami kluczy i blokadą gniazd. Zero prób połączenia. |
| Replay kontraktów V3–V6 | PASSED | V3 i V5 z przypadków testowych. V4 `RUN_805134ce0d12` zachowuje oczekiwane odrzucenie `requires_derived_real_rate`. Starszy V6 `RUN_12bc7794a868` zachowuje zero ostrzeżeń i oba scenariusze. Nowa kontrola pokrycia zwraca dla niego `INCOMPLETE` z powodu dostępnych i niewykorzystanych w odpowiednich podsekcjach danych o kredytach, cenach i rynku pracy. |
| Replay `RUN_d9bcfc79848d` | PASSED | 13 zaakceptowanych twierdzeń, zero ostrzeżeń, dwa scenariusze, potwierdzone wszystkie wyliczenia. |
| `PRAGMA integrity_check` w trybie tylko do odczytu | PASSED | `ok` dla legacy, v2 i kopii v2. Ich SHA-256 oraz SHA-256 produkcyjnego HTML zgodne z pomiarem wejściowym. |

## Stan danych i ograniczenia

- SHA-256 oryginalnego kandydata przed i po to `923f1c9f8bfcb09fb9cca0bcbd5b815b4a404dee696f8f067a716aa5e19c27f0`. Kopia `original-candidate.json` jest bajtowo zgodna z tekstem z pola `candidate` w migawce. SHA-256 migawki przed i po to `21b32f551d088ca66c437cfca643aec6d15117d27a9be7c2a85948688bff2f6e`.
- `report.html` miał lokalną zmianę przed zadaniem. SHA-256 przed i po to `943738cc7b9544bb77614ed3b3ce70879b45aac31161790192f9f3ac49c0efd7`. Testy pisały do odrębnej kopii roboczej plików. Podglądy i kopia kandydata pozostają poza Gitem.
- Wykonano zero wywołań GPT i zero płatnych wywołań API. `NOT_RUN` dla testu LIVE oraz oceny zachowania GPT po aktualizacji instrukcji. Pokrycie opiera się na zaakceptowanych typach twierdzeń i identyfikatorach dowodów. Ocena sensu ekonomicznego kolejnych odpowiedzi wymaga przeglądu merytorycznego.
- W zakresie zmian nie stwierdzono `KNOWN_VULNERABILITY`. Testy istniejącej ochrony HTML przeszły razem z pełnym zestawem.
- Wycofanie zmiany polega na odwróceniu commita kodu i testów. Zakres obejmuje wyłącznie logikę aplikacji i testy, więc wycofanie nie wymaga operacji na SQLite.

## Decyzje wymagane

Odbiór wydania `v0.3.1` pozostaje odrębną decyzją właściciela.
