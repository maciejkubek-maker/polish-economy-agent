# FINAL_RELEASE_V0_3_0 — Fact-First Economic Reasoning MVP

- Gałąź `main`
- Wersja `0.3.0`
- Tag wydania `v0.3.0`
- Data odbioru 2026-12-07

## Bramka LIVE

Ostatni rzeczywisty przebieg LIVE `RUN_d8a628a1941d` zakończył się 7 grudnia 2026 o 16:00:33 UTC. `last_run.json` i archiwum SQLite potwierdziły `COMPLETED`, analizę `COMPLETE` oraz zero ostrzeżeń. Raport `REP_V2_4e6444f2c4` ma status `PUBLISHED`, datę 7 grudnia 2026 i metadane tego samego przebiegu. Zapisany plik HTML jest zgodny z archiwum po ujednoliceniu zakończeń linii. Raport zawiera scenariusz bazowy i alternatywny, każdy z założeniami i dwoma warunkami weryfikacji.

## Zmienione pliki

| Ścieżki | Zakres |
|---|---|
| `pyproject.toml`, `uv.lock` | Wersja 0.3.0, wersje zależności pozostają zgodne z poprzednim lockfile. |
| `README.md`, `CHANGELOG.md` | Wersja wydania, dwujęzyczna prezentacja zrzutów i ograniczenia MVP. |
| `docs/MVP_SAMPLE_REPORT.md` | Oryginalna treść zatwierdzonego raportu z archiwum i oznaczenie daty oraz pochodzenia. |
| `docs/images/report-overview-v030.png`, `docs/images/report-scenarios-v030.png` | Zrzuty istniejącego lokalnego HTML z Chrome w trybie headless. |
| `docs/agent-reports/DECISION_REQUESTS.md` | Opcja A przyjęta. DR-004 zamknięta. |

## Testy i kontrole

| Kontrola | Wynik |
|---|---|
| `uv lock --offline --check` oraz `uv sync --offline --locked --group dev` | `PASSED`. W lockfile zmieniono wyłącznie wersję projektu. |
| `uv run --offline --no-sync pytest -q` | `PASSED`. 366 zaliczonych, 0 nieudanych. Drugi przebieg izolował domyślną diagnostykę w lokalnym katalogu roboczym. |
| `PRAGMA quick_check` | `ok` w obu bazach otwartych tylko do odczytu. |
| Integralność | Sumy SHA-256 obu baz, istniejącego raportu HTML i przywróconego podsumowania LIVE zgodne przed i po regresji z izolowaną diagnostyką. |
| Zrzuty i odnośniki | Sprawdzono względne ścieżki, widoczność logo i treści, kompletność obu scenariuszy oraz brak pól tekstowych i EXIF w PNG. |
| Płatne API i ponowne generowanie raportu | 0 wywołań. Zrzuty i próbka korzystają z zapisanych artefaktów LIVE. |

Pierwsze wykonanie testów zaliczyło 366 przypadków. Testy korzystające z domyślnej diagnostyki dopisały wpisy offline do lokalnych logów i zastąpiły `last_run.json`. Przywrócono wcześniej odczytane podsumowanie LIVE, a ponowne testy wykonano z przekierowaniem diagnostyki. Raport i lokalne bazy zachowały integralność. W zestawie testów bezpieczeństwa nie wykryto regresji.

## Informacje o wydaniu

Fact-First Economic Reasoning MVP łączy oficjalne dane NBP, GUS i Eurostatu z jakościowym kontekstem Tavily. Wersja rozróżnia ponowne pobranie od rewizji, prezentuje samodzielną analizę GPT w kontrakcie V6 i zachowuje ślad od twierdzenia do źródła. Walidacja sprawdza strukturę i pochodzenie. Trafność narracji i scenariuszy pozostaje przedmiotem odbioru merytorycznego. Brak cache i pobierania przyrostowego, a Gemini jest opcją rozwoju. [CHANGELOG](../../CHANGELOG.md)

Sprawdzono dostępność `v0.3.0` lokalnie i na `origin`. Istniejące tagi pozostają zachowane. Tag wskazuje końcowy commit wydania zawierający ten raport. GitHub CLI w tej sesji nie jest uwierzytelniony, a dostępny konektor nie udostępnia tworzenia GitHub Release. [Tag v0.3.0](https://github.com/maciejkubek-maker/polish-economy-agent/tree/v0.3.0)
