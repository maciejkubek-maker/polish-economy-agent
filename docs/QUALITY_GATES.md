# Quality gates — definicja gotowości do publikacji

## Gate A: kod i proces
- [ ] Zmiana jest na `main` w istniejącym drzewie roboczym. Zakres commita odpowiada zadaniu.
- [ ] Weryfikacja poprzedza commit i publikację przez `git push origin main`. [Polityka Git](../AGENTS.md)
- [ ] Zmiana ma wąski zakres i opis ryzyk, kompatybilności oraz rollback.
- [ ] Brak sekretów, `.env`, backupów SQLite, danych wrażliwych lub raportów ze ścieżkami lokalnymi.
- [ ] Uruchomiono testy offline albo wyraźnie oznaczono `NOT_RUN` i wyjaśniono przyczynę.
- [ ] Nie wykonywano płatnych API bez zgody.

## Gate B: poprawność danych
- [ ] Zachowane wartości oryginalne i źródła.
- [ ] Jednoznaczna identyfikacja definicji wskaźnika i okresu.
- [ ] Testy na: separator dziesiętny, jednostki, brak danych, lata i kwartały rzymskie, różne formaty okresów, rewizje, duplikaty.
- [ ] Dane konfliktowe oznaczone, brak arbitralnego wyboru LLM.
- [ ] Powtórny odczyt zachowuje wersję i dowód z bieżącego przebiegu. Licznik wierszy zapisanych odzwierciedla faktyczne inserty.
- [ ] Testowane przypadki API niedostępne/nieaktualne/niezgodne ze źródłem wtórnym.

## Gate C: bezpieczeństwo
- [ ] Untrusted HTML/Markdown/URL zostają bezpiecznie escapowane/sanityzowane.
- [ ] Testujemy funkcje **produkcyjne**, a nie tylko oddzielny `proposed_*` helper.
- [ ] Testy wykazujące podatność są przepisane na oczekiwanie bezpiecznego wyniku, oznaczone jako historyczne lub usunięte po naprawie — nie mogą nadal asercyjnie wymagać zagrożenia.
- [ ] Brak ukrytego wykonania kodu z treści wyszukiwarki / prompt injection.

## Gate D: operacje na bazie
- [ ] Backup spoza repo sprawdzony przez odtworzenie.
- [ ] Dry-run migracji na kopii.
- [ ] Re-run migracji nie duplikuje danych.
- [ ] Niezmienne archiwum 75 starych rekordów; mapa legacy-to-new i statystyka błędów.
- [ ] Przewidziany rollback i brak zapisu do oryginalnej bazy przy testach.

## Gate E: raport i AI
- [ ] Przy każdej podanej liczbie dostępne źródło, jednostka i okres.
- [ ] Wnioski LLM nie są przedstawiane jako źródłowe obserwacje.
- [ ] Konflikty oraz brak danych są oznaczone w raporcie.
- [ ] Dostępny test generowania raportu na deterministycznej fixture bez API.
- [ ] LIVE zachowuje V6 oraz własną analizę GPT. Swobodna interpretacja ekonomiczna wymaga przeglądu merytorycznego.

## Gate F — odbiór MVP

- [ ] Pełne testy offline zaliczone, a README podaje sprawdzoną liczbę testów.
- [ ] Oryginalna migawka `RUN_12bc7794a868` daje `COMPLETE`, zero ostrzeżeń i oba scenariusze w HTML.
- [ ] Sumy kontrolne baz, migawki i HTML produkcyjnego są identyczne przed i po weryfikacji.
- [ ] Sprawdzono lokalne i zdalne tagi. Utworzenie wolnego tagu następuje po końcowym odbiorze.

## Uruchamianie (po instalacji zależności)
```bash
uv sync --offline --locked --group dev
uv run --offline --no-sync pytest -q
```
Nie zakładać CI, dopóki nie zostanie skonfigurowane. Sam log testów przekazany przez Codexa nie zastępuje kontroli patcha.

## Kategoryzacja statusu
- `PASSED`: test uruchomiony, wynik zielony.
- `FAILED`: test uruchomiony, wynik czerwony.
- `NOT_RUN`: nie uruchomiono.
- `KNOWN_VULNERABILITY`: obecne ryzyko celowo udokumentowane testem.
- `FIXED`: poprawka wdrożona w produkcyjnej funkcji i potwierdzona testami bezpieczeństwa.

Nigdy nie utożsamiać `KNOWN_VULNERABILITY` z `FIXED`.
