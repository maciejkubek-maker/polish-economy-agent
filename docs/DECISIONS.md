# Rejestr decyzji architektonicznych (ADR-lite)

Statusy: **ACCEPTED** — ustalone wspólnie; **PROPOSED** — do potwierdzenia; **OPEN** — wymagają rozstrzygnięcia.

| ID | Status | Decyzja | Uzasadnienie |
|---|---|---|---|
| ADR-001 | ACCEPTED | Oficjalne API i Tavily/Web Search są równoległymi, uzupełniającymi się kanałami | Wiarygodne serie liczbowe + bieżące komunikaty i kontekst |
| ADR-002 | ACCEPTED | Nie usuwać funkcji przeszukiwania internetu | To integralna funkcja produktu |
| ADR-003 | ACCEPTED | GPT generuje analizę LIVE. Gemini pozostaje opcją ekstrakcji i dodatkowej interpretacji | MVP wykorzystuje jedno wywołanie GPT, a dalsze integracje wymagają osobnego zakresu |
| ADR-004 | ACCEPTED | Nie nadpisywać bez kontroli danych bazowych | Historia oraz możliwości audytu |
| ADR-005 | PROPOSED | Na obecnym etapie SQLite zamiast PostgreSQL | Mała skala, niższa złożoność operacyjna; ocenić ponownie przy wymogach współbieżności |
| ADR-006 | PROPOSED | Jeden rejestr definicji wskaźników i wersjonowane obserwacje | Usuwa chaos aliasów, nie gubiąc rewizji |
| ADR-007 | PROPOSED | Niepewne odczyty otrzymują status, nie są ukrywane ani losowo rozstrzygane | Wiarygodność raportów |
| ADR-008 | PROPOSED | Raport AI korzysta tylko z obserwacji zaakceptowanych lub opisanych jako niepewne, zgodnie z polityką publikacji | Eliminacja wniosków na podstawie nieweryfikowanych liczb |
| ADR-009 | ACCEPTED | Fact-First V6 — własna narracja GPT, fakty i wyliczenia z rejestru Pythona | 2026-12-07. Model interpretuje dane i formułuje scenariusze. Katalog gotowych zdań nie może zastępować tej pracy. Walidator sprawdza dowody i strukturę, a zasadność narracji podlega ocenie merytorycznej |
| ADR-010 | ACCEPTED | Powtórny odczyt zachowuje wersję i dowód bieżącego przebiegu | 2026-12-07. Zmiana wartości `Decimal` w obrębie porównywalnej definicji, jednostki i okresu tworzy rewizję. SQLite zachowuje wcześniejsze rekordy |

## Otwarta lista pytań
1. Które wskaźniki mają wejść do pierwszego katalogu MVP (CPI, PKB, stopa bezrobocia rejestrowanego, liczba zarejestrowanych bezrobotnych, wynagrodzenia, produkcja, stopa NBP, PMI)?
2. Jak prezentujemy wskaźniki bez dostępnego oficjalnego API: jako zweryfikowaną publikację, szacunek, czy sekcję kontekstową?
3. Czy raport ma pozostać okresowy i statyczny czy również oferować interaktywny widok i historię?
4. Czy dopuszczamy ręczną akceptację problematycznych odczytów? Jeśli tak, kto i jak ją audytuje?
5. Jak długo zatrzymywać surowe dokumenty oraz odpowiedzi API, z uwzględnieniem licencji źródeł?
6. Gdzie działa docelowa aplikacja: lokalnie, serwer VPS, usługa chmurowa? Wpływa to na trwałość SQLite i harmonogram odświeżania.

## Reguła zmian decyzji
Zmianę architektury udokumentuj w tym rejestrze wraz z uzasadnieniem i datą. Opublikuj aktualizację razem ze zmianą na `main`. Zmiana statusu z `OPEN` lub `PROPOSED` na `ACCEPTED` wymaga uzgodnienia z właścicielem.
