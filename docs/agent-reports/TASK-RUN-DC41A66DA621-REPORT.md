# TASK-RUN-DC41A66DA621 — Raport naprawy walidatora granic kontekstu przypisów

**Status:** `DONE`  
**Branch:** `fix/validator-claim-context-boundaries`  
**Commit SHA:** `462a28af36bc2a6591643f36da5627c44a39fb88`  
**PR:** `https://github.com/maciejkubek-maker/polish-economy-agent/pull/new/fix/validator-claim-context-boundaries`  
**Data:** `2026-11-26`

## 1. Diagnoza awarii RUN_dc41a66da621

### Wyniki analizy logów diagnostycznych (`instance/logs/last_run.json`, `instance/logs/agent.log`, `instance/logs/steps.jsonl`)
- W przebiegu `RUN_dc41a66da621` konektory GUS DBW oraz BDL zakończyły się błędem/timeoutem sieciowym (`GUS_CONNECTOR_ERROR`). W zweryfikowanym rejestrze SQLite zabrakło odczytów `PL_CPI_YOY` oraz `PL_UNEMPLOYMENT_REGISTERED_RATE`.
- Z oficjalnego API NBP pobrano prawidłowo stopę referencyjną `PL_NBP_REFERENCE_RATE = 3.75%` (przypis `[7]`).
- Model GPT w tabeli `claims` prawidłowo powiązał `3.75%` z `PL_NBP_REFERENCE_RATE` i przypisem `[7]` (NBP).
- W treści tekstowej sekcji raportu model podał stopę NBP 3.75% [7], jednocześnie odnosząc się kontekstowo do bezrobocia rejestrowanego (jako brak bieżącej publikacji GUS / tło rynku pracy).
- Walidator `modules/evaluator.py` zgłosił błąd:
  `ValueError: Niepoprawne powiązanie przypisów ze źródłami: Twierdzenie '3.75%' o 'PL_UNEMPLOYMENT_REGISTERED_RATE' przypisane do źródła innego wskaźnika [7] (PL_NBP_REFERENCE_RATE)`

### Kluczowy wniosek:
GPT **nie przypisał** stopy NBP do bezrobocia. Walidator **błędnie wyznaczył granice kontekstu zdaniowego**:
1. W pętli sekcji 8 w `_validate_structured_report` granica początkowa `prev_boundary` wynosiła 0 (lub była ucinana bezpośrednio za przypisem poprzedniej liczby). W rezultacie zdanie poprzedzające lub klauzula wprowadzająca dotyczące bezrobocia były w całości doklejane do segmentu kontekstu liczby `3.75%`.
2. Segment kontekstu był ucinany tuż za nawiasem przypisu `[7]`, co z kolei gubiło orzeczenia i treść następującą po liczbie.
3. W funkcji `_detect_claim_indicator` sekwencyjne sprawdzanie `if ... elif` powodowało, że przy obecności w segmencie słów kluczowych bezrobocia funkcja natychmiast zwracała `PL_UNEMPLOYMENT_REGISTERED_RATE`, ignorując obecność `PL_NBP_REFERENCE_RATE`.

## 2. Co wykonano (Zakres zmian)

1. **Precyzyjne wyznaczanie granic kontekstu w `modules/evaluator.py` (`_validate_structured_report`)**:
   - Wprowadzono separatory granic zdań (`_SENTENCE_BOUNDARY_RE`: `. `, `! `, `? `, `; `, `\n`) oraz klauzul współrzędnych i przeciwstawnych (`_CLAUSE_BOUNDARY_RE`: `, a `, `, natomiast `, `, z kolei `, `, podczas gdy `, itp.).
   - Granica początkowa `context_start` nie przenika przez poprzedzające zdania ani klauzule podrzędne (`_SUBORDINATE_START_RE`).
   - Granica końcowa `clause_end` obejmuje orzeczenie i dopełnienie po liczbie/przypisie aż do końca zdania lub separatora klauzuli, co zapobiega gubieniu kontekstu przy zapisie liczby na początku zdania.
2. **Neutralizacja kolizji wieloznacznych w `_detect_claim_indicator`**:
   - Jeśli w analizowanym segmencie wystąpią odniesienia do sprzecznych wskaźników z różnych domen makroekonomicznych, funkcja nie zgaduje wskaźnika na podstawie kolejności w kodzie (zwraca `None`), przekazując rozstrzygnięcie do reguły spójności domenowej `domain_markers`.
   - Zachowano pełną detekcję sprzeczności metodologicznych (np. BAEL vs rejestrowane, CPI vs HICP, r/r vs kw/kw) oraz geograficznych (PL vs EU).
3. **Bezwzględne utrzymanie rygoru walidacji**:
   - Nie dopuszczono żadnych błędnych przypisów.
   - Wszelkie odwrócone przypisy, niezgodności wartości ze źródłem oraz fałszywe orzeczenia w tekście są natychmiast odrzucane.

## 3. Zmienione pliki

| Ścieżka | Opis |
|---|---|
| `modules/evaluator.py` | Poprawa wyznaczania granic zdań/klauzul w `_validate_structured_report`, wykrywanie przypisów bezpośrednio przy liczbie oraz neutralizacja kolizji wskaźników w `_detect_claim_indicator`. |
| `tests/test_systemic_validator.py` | Dodanie 8 dedykowanych regresyjnych testów offline odzwierciedlających scenariusz awarii `RUN_dc41a66da621` (zdania pojedyncze, złożone, odwrócone przypisy, fałszywe orzeczenia). |
| `docs/agent-reports/TASK-RUN-DC41A66DA621-REPORT.md` | Raport diagnostyczny i podsumowanie naprawy dla recenzenta. |

## 4. Testy i kontrole

| Polecenie | Status | Wynik |
|---|---|---|
| `uv run pytest tests/test_systemic_validator.py -k "run_dc41a66da621" -v` | **PASSED** | 8 testów regresyjnych zakończonych sukcesem (0.23s) |
| `uv run pytest -q` | **PASSED** | **241 passed** w 13.54s (pełna regresja repozytorium bez błędów) |

## 5. Stan danych i bezpieczeństwa

- Czy zmodyfikowano `instance/economy_agent.db` lub `instance/economy_agent_v2.db`? **NIE**. Bazy danych produkcyjne i testowe nie były modyfikowane ani kasowane.
- Czy były wywołania płatnych API (OpenAI, Tavily)? **NIE**. Całość prac wykonano w 100% offline.
- Czy usunięto/zmieniono źródła danych lub SQLite? **NIE**.
- Czy pozostają znane podatności? **BRAK**.

## 6. Ryzyka / ograniczenia

- Zmiana ogranicza się ściśle do wyznaczania granic kontekstu w tekście oraz wykrywania sprzeczności wskaźników w evaluatorze. Nie wpływa na pipeline pobierania danych, migracje ani logikę konektorów.

## 7. JSON status

```json
{
  "task_id": "RUN_dc41a66da621",
  "status": "READY_FOR_REVIEW",
  "branch": "fix/validator-claim-context-boundaries",
  "commit_sha": "462a28af36bc2a6591643f36da5627c44a39fb88",
  "pull_request": "https://github.com/maciejkubek-maker/polish-economy-agent/pull/new/fix/validator-claim-context-boundaries",
  "tests": {"status": "PASSED", "passed": 241, "failed": 0},
  "files_changed": [
    "modules/evaluator.py",
    "tests/test_systemic_validator.py",
    "docs/agent-reports/TASK-RUN-DC41A66DA621-REPORT.md"
  ],
  "risks": [],
  "requires_decision": []
}
```
