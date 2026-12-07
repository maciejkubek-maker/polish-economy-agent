# Architektura MVP

```mermaid
flowchart TD
    API["NBP · GUS · Eurostat"] --> PARSE["Konektory · normalizacja i walidacja"]
    PARSE --> DB[("SQLite v2 · dowody i obserwacje z run_id")]
    DB --> FACTS["Fact-First · zweryfikowane odczyty i obliczenia"]
    TAV["Tavily"] --> CTX["Niezaufany kontekst jakościowy"]
    FACTS --> GPT["Jedno wywołanie GPT · analiza V6"]
    CTX --> GPT
    GPT --> VALID{"Walidator V6"}
    FACTS --> VALID
    VALID -->|publikacja| HTML["HTML · fakty, narracja i źródła"]
    VALID -->|błąd krytyczny| FAIL["FAILED · ślad diagnostyczny"]
    SNAP["Lokalna migawka · zapisane fakty i odpowiedź GPT"] --> VALID
    HTML --> ARCHIVE[("Archiwum raportów SQLite v2")]
```

## Dane i pochodzenie

Konektory przypisują kod wskaźnika, kraj, częstotliwość, okres, jednostkę, status i identyfikator dowodu. Dowód zawiera URL, źródło, czas pobrania i skrót odpowiedzi. SQLite dopisuje dowody i obserwacje powiązane z bieżącym `run_id`. Odczyty z innych przebiegów nie uzupełniają braków LIVE.

Magazyn porównuje `Decimal` w obrębie źródła, definicji, kraju, jednostki, częstotliwości, statusu i pełnego okresu. Definicję identyfikuje kod katalogu oraz istotne wymiary serii dostarczone przez konektor. Powtórzenie zachowuje wersję i nowy dowód. Zmiana wartości w tej samej serii zwiększa wersję i wskazuje poprzedni rekord. Powtórna próba zapisu tego samego ID nie zwiększa licznika wstawionych wierszy. Istniejące rekordy są chronione przez triggery append-only.

## Synteza i publikacja

GPT otrzymuje aktualne odczyty oraz do dwunastu okresów na wskaźnik z tego samego przebiegu, deterministyczne obliczenia i oznaczony kontekst prasowy Tavily. Analiza V6 jest własną narracją GPT. Każde twierdzenie podaje typ, podstawę i źródła, a tam, gdzie jest to wymagane, także założenia, niepewność, horyzont i warunki weryfikacji. Python odtwarza wartości i przypisy z rejestru, sprawdza porównania ustrukturyzowane i zachowuje oba scenariusze, jeśli przechodzą walidację.

Błąd integralności blokuje raport. Błędne opcjonalne twierdzenie można pominąć z ostrzeżeniem. Raport z niekompletną analizą lub błędem komponentu może zostać opublikowany ze statusem `PARTIAL`. Ucieczka znaków i kontrola schematów URL chronią wyświetlany HTML. Walidator nie rozstrzyga zasadności przyczynowej swobodnego tekstu. [Bramki jakości](QUALITY_GATES.md)

## Ścieżki offline i dalszy zakres

Tryb demo wykorzystuje lokalne dane testowe i generator deterministyczny. Odtworzenie migawki uruchamia walidator na zapisanych wejściach i oryginalnym kandydacie, bez modelu i bazy aplikacji. Gemini jest rozważany do ekstrakcji lub dodatkowej interpretacji w przyszłości. Cache oraz przyrostowe pobieranie pozostają poza MVP. [Decyzje](DECISIONS.md) · [Przykładowy raport](MVP_SAMPLE_REPORT.md)
