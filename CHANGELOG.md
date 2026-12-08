# Changelog

## 0.3.1 — Fact-First Economic Reasoning MVP — 2026-12-08

- Zsynchronizowano wersję projektu w `pyproject.toml` i `uv.lock` do `0.3.1`.
- Zaostrzono kontrolę pokrycia sekcji i porównań FX w kontrakcie Fact-First V6, odtworzono diagram architektury (`docs/images/architecture.svg`) oraz dodano walidację zakresów dat dziennych (`od ... do ...`) i dłuższych list dowodów powyżej 12 pozycji (`modules/fact_first.py`, `modules/economic_claims.py`).
- Dodano rzeczywiste zrzuty najnowszego przebiegu LIVE `RUN_439e0036c720` z 8 grudnia 2026 (`docs/images/report-overview-v031.png`, `docs/images/report-scenarios-v031.png`), zachowując poprzednie zrzuty `v0.3.0` i oryginalny status archiwalny `PARTIAL` tego przebiegu (`c4_eur` i `c4_usd` pominięte przez zapis `"Między 2 a 8 grudnia 2026"`).
- Zaktualizowano przykładowy raport (`docs/MVP_SAMPLE_REPORT.md`) na podstawie kompletnego odtworzenia offline migawki LIVE `RUN_963652b171c2` (`ACCEPTED`, `COMPLETE`, `VALIDATED`, 17 twierdzeń, 0 ostrzeżeń na `0.3.1`), z jawnym oznaczeniem pochodzenia i pierwotnego statusu LIVE (`PARTIAL`).
- Udokumentowano ograniczenia deterministycznej walidacji narracji i wykorzystania Tavily w `README.md` oraz zapisano warunkowy walidator LLM w `docs/ROADMAP.md` jako kierunek `v0.4.0`.

### Znane ograniczenia MVP (0.3.1)

- **Walidacja narracji:** walidator deterministyczny kontroluje strukturę JSON, pochodzenie dowodów, porównania ustrukturyzowane, pokrycie i składnię okresów/liczb. Nie weryfikuje logiki przyczynowej ani zgodności semantycznej swobodnego tekstu z faktami, a warianty językowe spoza wyrażeń regularnych (np. `"Między 2 a 8 grudnia 2026"` w LIVE `RUN_439e0036c720`) odrzuca jako `number_outside_calendar_period`.
- **Wykorzystanie Tavily:** wyniki Tavily (`untrusted_press_context`, `SEARCH_SNIPPET`) pełnią wyłącznie rolę niezaufanego tła jakościowego; nie mogą być cytowane jako `supporting_fact_ids`/`supporting_source_ids` w twierdzeniach V6, nie mają pełnej treści dokumentów, a w razie niedostępności w LIVE nie są zastępowane fixture'ami demo (przebieg otrzymuje status `PARTIAL`).
- **Zakres i pamięć podręczna:** każdy przebieg uruchamia pobieranie (`force_refresh` pozostaje argumentem kompatybilności), dane obejmują różne okresy publikacji, a GPT pozostaje modelem syntezy LIVE (Gemini jest opcją rozwoju).

## 0.3.0 — Fact-First Economic Reasoning MVP — 2026-12-07

- Odczyty powtórzone w kolejnym przebiegu zachowują wersję i własny dowód źródłowy. Zmiana wartości w porównywalnej serii tworzy rewizję.
- Diagnostyka rozróżnia obserwacje pobrane i rzeczywiście dopisane do SQLite.
- Fact-First V6 ukierunkowuje GPT na kierunek i tempo zmian oraz konkretne skutki dla gospodarstw i firm. Scenariusze pokazują założenia i warunki weryfikacji w listach.
- Dokumentacja obejmuje rzeczywisty przepływ LIVE, statusy przebiegu, odtworzenie offline i przykładowy raport z zapisanej odpowiedzi modelu.
- Przykład i zrzuty przeglądarki pochodzą z zatwierdzonego LIVE `RUN_d8a628a1941d` z 7 grudnia 2026.

### Znane ograniczenia MVP

- Każdy przebieg uruchamia pobieranie. `force_refresh` pozostaje argumentem kompatybilności. Cache i pobieranie przyrostowe są poza zakresem.
- Walidacja deterministyczna kontroluje strukturę, wartości źródłowe i pochodzenie. Interpretacja, przyczynowość oraz założenia scenariuszy wymagają oceny merytorycznej.
- Dane mają różne okresy publikacji. Aplikacja działa lokalnie i obejmuje skonfigurowany katalog wskaźników.
- GPT generuje analizę LIVE. Gemini pozostaje opcją projektową.
