# FIX_AGENT_GIT_POLICY

- Status `DONE`
- Gałąź `main`

## Zakres

- `AGENTS.md` i `README.md` określają pracę wyłącznie na `main` w istniejącym drzewie roboczym oraz publikację przez `git push origin main` po weryfikacji. Tworzenie gałęzi, PR i dodatkowych drzew roboczych, detached HEAD oraz wymuszony push są zabronione.
- `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/INDEX.md`, `docs/QUALITY_GATES.md`, `docs/ROADMAP.md` oraz bieżące szablony w `docs/agent-reports/` odwołują się do tego samego procesu. Indeks oznacza dawne specyfikacje i szablon zadania jako archiwalne.
- Kod aplikacji, istniejące raporty i lokalny `report.html` pozostały poza zmianą.

## Weryfikacja

- `git diff --cached --check` oraz przegląd aktywnych instrukcji Git.
- `uv run pytest -q` — `PASSED`, 322 testy. Blokada sieci nie wykryła prób połączeń zewnętrznych. Sumy SHA-256 SQLite pozostały identyczne.
