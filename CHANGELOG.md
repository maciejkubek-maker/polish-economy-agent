# Changelog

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
