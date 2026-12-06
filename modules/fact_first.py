"""Deterministic validation and rendering of the fact-first report contract."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
import json
import re
from types import MappingProxyType
from urllib.parse import urlsplit

from modules.report_indicator_policy import FreshnessStatus, ReportIndicatorPolicy
from modules.storage_v2 import DEFAULT_INDICATOR_CATALOG, DEFAULT_UNITS

VERSION = "fact-first-v3"
PROFESSIONAL_VERSION = "fact-first-v4"
REPORT_METADATA_PREFIX = "FACT-FIRST-REPORT "
MONTHS = ("styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec",
          "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień")
REFERENCES = ("PL_NBP_REFERENCE_RATE", "PL_POLICY_RATE_REF", "PL_INTEREST_RATE_REFERENCE")
SECTION_NAMES = {"credits": "Kredyty i Raty", "prices": "Ceny i Zakupy", "employment": "Praca i Zarobki"}
CATALOG = {code: (name, unit, domain) for code, name, _, _, unit, domain, _ in DEFAULT_INDICATOR_CATALOG}
for reference in REFERENCES:
    _, unit, domain = CATALOG[reference]
    CATALOG[reference] = ("Stopa referencyjna NBP", unit, domain)
FREQUENCIES = {code: frequency for code, _, _, frequency, *_ in DEFAULT_INDICATOR_CATALOG}
SYMBOLS = {code: symbol for code, _, symbol, *_ in DEFAULT_UNITS}
SYMBOLS["PP"] = "p.p."
OBSERVATION_FIELDS = (
    "observation_id", "indicator_code", "evidence_id", "source_id", "source_url",
    "period_start", "period_end", "unit_code", "value_decimal", "run_id",
    "country_code", "status", "revision_type", "frequency", "is_current_table",
    "validated_at_utc",
)
SOURCES = {
    "SRC_NBP": ("NBP", {"api.nbp.pl", "static.nbp.pl", "nbp.pl", "www.nbp.pl"}),
    "SRC_GUS": ("GUS", {"stat.gov.pl", "www.stat.gov.pl"}),
    "SRC_GUS_DBW": ("GUS", {"api-dbw.stat.gov.pl"}),
    "SRC_GUS_BDL": ("GUS", {"bdl.stat.gov.pl"}),
    "SRC_EUROSTAT": ("Eurostat", {"ec.europa.eu", "www.ec.europa.eu"}),
}
ANALYSIS_RULES = {
    "Dodatnia dynamika PKB wskazuje na wzrost produkcji w ujęciu tego odczytu.": "gdp_positive",
    "Ujemna dynamika PKB wskazuje na spadek produkcji w ujęciu tego odczytu.": "gdp_negative",
    "Dodatnia inflacja oznacza wzrost poziomu cen w ujęciu tego odczytu.": "inflation_positive",
    "Ujemna inflacja oznacza spadek poziomu cen w ujęciu tego odczytu.": "inflation_negative",
    "Przy wzroście cen utrzymanie nominalnego budżetu oznacza słabszą siłę nabywczą względem koszyka tego odczytu.": "inflation_positive",
    "Stopa referencyjna jest punktem odniesienia przy ocenie kosztu kredytów o zmiennym oprocentowaniu.": "credit",
    "Stopa bezrobocia rejestrowanego pomaga ocenić sytuację osób zarejestrowanych w urzędach pracy.": "employment",
    "Jeśli złoty osłabnie względem tej waluty, zakup tej samej kwoty waluty będzie wymagał więcej złotych.": "fx",
    "Po odjęciu odczytu CPI od stopy referencyjnej wynik jest dodatni.": "real_rate_positive",
    "Po odjęciu odczytu CPI od stopy referencyjnej wynik jest ujemny.": "real_rate_negative",
    "W nowszym okresie odczyt tego wskaźnika jest wyższy.": "higher",
    "W nowszym okresie odczyt tego wskaźnika jest niższy.": "lower",
    "Przy spadku PKB przedsiębiorstwa są narażone na słabszy popyt krajowy.": "gdp_negative",
    "Jeśli oprocentowanie kredytu o zmiennej stopie wzrośnie, przy niezmienionym saldzie wzrośnie jego koszt odsetkowy.": "credit",
    "Ceny nadal rosły, ale w nowszym odczycie ich roczna dynamika była niższa.": "cpi_disinflation",
    "W nowszym okresie wzrósł udział bezrobotnych zarejestrowanych według metodologii GUS.": "registered_unemployment_higher",
    "Jeśli złoty osłabnie względem tej waluty, import rozliczany w niej podrożeje w złotych przy niezmienionych cenach dostawcy.": "fx",
}


class FactValidationError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class Fact:
    fact_id: str
    indicator_code: str
    value_decimal: Decimal
    unit_code: str
    period_start: date
    period_end: date
    country_code: str
    run_id: str
    evidence_id: str
    source_id: str
    source_url: str
    citations: tuple[int, ...]
    frequency: str
    effective: bool = False
    input_ids: tuple[str, ...] = ()
    methodology: str = ""

    @property
    def label(self):
        if self.input_ids:
            return "Realna stopa referencyjna NBP (stopa NBP minus CPI GUS)"
        if self.indicator_code in REFERENCES:
            return "Stopa referencyjna NBP"
        return CATALOG[self.indicator_code][0]


def _require(condition, code, message):
    if not condition:
        raise FactValidationError(code, message)


def _valid_period(start, end, frequency):
    if frequency == "DAILY":
        return start == end
    if frequency == "IRREGULAR":
        return True
    if start.day != 1 or end.day != monthrange(end.year, end.month)[1] or start.year != end.year:
        return False
    if frequency == "MONTHLY":
        return start.month == end.month
    if frequency == "QUARTERLY":
        return start.month in (1, 4, 7, 10) and end.month == start.month + 2
    return frequency == "ANNUAL" and start.month == 1 and end.month == 12


def build_fact_registry(observations, citations, *, run_id, as_of):
    """Freeze verified SQLite rows and their exact, run-scoped citation links."""
    _require(bool(run_id), "INVALID_RUN", "Wymagany jest identyfikator przebiegu.")
    by_id = {}
    indices = set()
    for citation in citations:
        obs_id = citation.get("observation_id")
        if obs_id is None and citation.get("is_official") is False:
            continue
        idx = citation.get("idx")
        _require(isinstance(obs_id, str) and obs_id and obs_id not in by_id and
                 type(idx) is int and idx > 0 and idx not in indices,
                 "INVALID_CITATION", "Niepoprawny albo powtórzony przypis.")
        by_id[obs_id] = citation
        indices.add(idx)

    facts = {}
    for row in observations:
        fact_id = row.get("observation_id")
        code = row.get("indicator_code")
        _require(isinstance(fact_id, str) and re.fullmatch(r"[A-Za-z0-9_-]+", fact_id)
                 and not fact_id.upper().startswith(("OBS_LEGACY", "DERIVED_")) and fact_id not in facts,
                 "INVALID_OBSERVATION", "Niepoprawny albo powtórzony identyfikator obserwacji.")
        _require(row.get("run_id") == run_id and row.get("status") == "VERIFIED"
                 and row.get("revision_type") != "FORECAST"
                 and not (row.get("metadata") or {}).get("is_forecast"),
                 "UNVERIFIED_OBSERVATION", "Odczyt musi być zweryfikowany w bieżącym przebiegu.")
        country = row.get("country_code")
        _require(code in CATALOG and (code.startswith("PL_") and country in ("PL", "Polska")
                 or code.startswith("EU_") and country in ("EU", "EA")),
                 "INVALID_INDICATOR", "Nieznany wskaźnik albo niezgodny kraj.")
        _, unit, domain = CATALOG[code]
        _require(row.get("unit_code") == unit, "INVALID_UNIT", "Jednostka niezgodna z katalogiem.")
        try:
            value = Decimal(str(row.get("value_decimal")))
            start = date.fromisoformat(row.get("period_start", ""))
            end = date.fromisoformat(row.get("period_end", ""))
        except (InvalidOperation, ValueError, TypeError) as error:
            raise FactValidationError("INVALID_OBSERVATION", "Niepoprawna wartość lub okres.") from error
        _require(value.is_finite() and abs(value.adjusted()) <= 24 and len(value.as_tuple().digits) <= 28,
                 "INVALID_VALUE", "Odczyt musi być skończoną liczbą z katalogowego zakresu zapisu.")
        _require(start.isoformat() == row["period_start"] and end.isoformat() == row["period_end"]
                 and start <= end <= as_of, "INVALID_PERIOD", "Niepoprawny lub przyszły okres odczytu.")
        frequency = row.get("frequency")
        supported_frequencies = {FREQUENCIES[code]}
        if code in REFERENCES:
            supported_frequencies.add("IRREGULAR")
        if code == "PL_UNEMPLOYMENT_REGISTERED_RATE":
            supported_frequencies.add("ANNUAL")
        _require(frequency in supported_frequencies and _valid_period(start, end, frequency),
                 "INVALID_PERIOD", "Okres niezgodny z częstotliwością.")
        source_id = row.get("source_id")
        source_url = row.get("source_url") or ""
        institution, hosts = SOURCES.get(source_id, ("", set()))
        expected = (
            {"NBP"} if domain in ("FX", "MONETARY_POLICY") or code == "PL_CORE_INFLATION_YOY"
            else {"Eurostat"} if "HICP" in code or "LFS" in code or code.startswith("EU_")
            else {"GUS", "Eurostat"} if domain == "ECONOMIC_GROWTH"
            else {"GUS"}
        )
        try:
            url = urlsplit(source_url)
            safe_url = (url.scheme == "https" and url.netloc.lower() in hosts and
                        not any(char.isspace() or char in "<>\\`" for char in source_url))
        except ValueError:
            safe_url = False
        _require(institution in expected and safe_url and bool(row.get("evidence_id")),
                 "INVALID_SOURCE", "Źródło niezgodne z katalogiem oficjalnych danych.")
        citation = by_id.get(fact_id, {})
        _require(citation.get("is_official") is True and citation.get("url") == source_url
                 and all(citation.get(field) == row.get(field) for field in (
                     "indicator_code", "evidence_id", "source_id", "period_start", "period_end",
                     "unit_code", "value_decimal", "run_id",
                 )), "INVALID_CITATION", "Przypis nie wskazuje dokładnie tej obserwacji.")
        facts[fact_id] = Fact(
            fact_id, code, value, unit, start, end, "PL" if country == "Polska" else country,
            run_id, row["evidence_id"], source_id, source_url, (citation["idx"],), frequency,
            bool(row.get("is_current_table") and institution == "NBP" and code in REFERENCES),
            methodology=str((row.get("metadata") or {}).get("gus_dbw_przekroj") or ""),
        )
    _require(facts.keys() == by_id.keys(), "INVALID_CITATION", "Przypis bez zweryfikowanej obserwacji.")
    _require(bool(facts), "NO_VERIFIED_FACTS", "Brak zweryfikowanych obserwacji do raportu.")
    return MappingProxyType(facts)


def build_derived_facts(registry, *, as_of):
    def latest(codes):
        return max((f for f in registry.values() if f.indicator_code in codes and f.country_code == "PL"),
                   key=lambda f: (f.period_end, f.period_start, f.fact_id), default=None)

    ref = latest(REFERENCES)
    cpi = latest(("PL_CPI_YOY",))
    if (not ref or not cpi or not 0 <= (as_of - cpi.period_end).days <= 90
            or ref.period_end > as_of or abs((ref.period_end - cpi.period_end).days) > 90):
        return MappingProxyType({})
    fact_id = "DERIVED_PL_REAL_INTEREST_RATE"
    with localcontext() as context:
        context.prec = 100
        difference = ref.value_decimal - cpi.value_decimal
    return MappingProxyType({fact_id: Fact(
        fact_id, "PL_REAL_INTEREST_RATE", difference, "PP",
        min(ref.period_start, cpi.period_start), max(ref.period_end, cpi.period_end),
        "PL", ref.run_id, "", "", "", ref.citations + cpi.citations, "IRREGULAR",
        input_ids=(ref.fact_id, cpi.fact_id),
    )})


def build_fact_citations(observations):
    return [{
        **{field: row.get(field) for field in (
            "observation_id", "indicator_code", "evidence_id", "source_id", "period_start",
            "period_end", "unit_code", "value_decimal", "run_id",
        )},
        "idx": index,
        "institution": SOURCES.get(row.get("source_id"), ("", set()))[0],
        "indicator_name": CATALOG.get(row.get("indicator_code"), ("", "", ""))[0],
        "period": f"{row.get('period_start')} – {row.get('period_end')}",
        "url": row.get("source_url"),
        "is_official": True,
    } for index, row in enumerate(observations, 1)]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "INVALID_JSON", "Powtórzony klucz JSON.")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise FactValidationError("INVALID_JSON", "Niedozwolona stała JSON.")


def _validate_analysis(text, facts):
    rule = ANALYSIS_RULES.get(text) if isinstance(text, str) else None
    valid = False
    if len(facts) == 1:
        fact = facts[0]
        code = fact.indicator_code
        sign = "positive" if fact.value_decimal > 0 else "negative" if fact.value_decimal < 0 else "zero"
        valid = (
            code in ("PL_GDP_YOY", "PL_GDP_QOQ", "EU_GDP_YOY", "EU_GDP_QOQ") and rule == f"gdp_{sign}"
            or code in ("PL_CPI_YOY", "PL_CPI_MOM", "PL_HICP_YOY", "EU_HICP_YOY") and rule == f"inflation_{sign}"
            or code in REFERENCES and rule == "credit"
            or code == "PL_UNEMPLOYMENT_REGISTERED_RATE" and rule == "employment"
            or code in ("PL_FX_EUR_PLN", "PL_FX_USD_PLN") and rule == "fx"
            or bool(fact.input_ids) and rule == f"real_rate_{sign}"
        )
    elif len(facts) == 2 and rule in ("higher", "lower", "cpi_disinflation", "registered_unemployment_higher"):
        older, newer = sorted(facts, key=lambda f: f.period_start)
        comparable = (older.indicator_code == newer.indicator_code and older.country_code == newer.country_code
                      and older.frequency == newer.frequency and older.unit_code == newer.unit_code
                      and older.source_id == newer.source_id and not older.input_ids and not newer.input_ids
                      and older.period_end < newer.period_start)
        if comparable:
            if rule == "cpi_disinflation":
                valid = newer.indicator_code == "PL_CPI_YOY" and 0 < newer.value_decimal < older.value_decimal
            elif rule == "registered_unemployment_higher":
                valid = (newer.indicator_code == "PL_UNEMPLOYMENT_REGISTERED_RATE"
                         and newer.value_decimal > older.value_decimal)
            elif rule == "higher":
                valid = newer.value_decimal > older.value_decimal
            else:
                valid = newer.value_decimal < older.value_decimal
    _require(valid, "UNSUPPORTED_ANALYSIS", "Analiza nie wynika ze wskazanych faktów.")


PAIR_RULES = {
    "growth_slowing": ("PL_GDP_YOY", "Wzrost gospodarczy wyhamował", lambda old, new: 0 < new < old),
    "growth_accelerating": ("PL_GDP_YOY", "Wzrost gospodarczy przyspieszył", lambda old, new: new > old > 0),
    "growth_turning_negative": ("PL_GDP_YOY", "Dynamika PKB r/r stała się ujemna", lambda old, new: new < 0 <= old),
    "disinflation": ("PL_CPI_YOY", "Inflacja osłabła, choć ceny nadal rosną w skali roku", lambda old, new: 0 < new < old),
    "inflation_accelerating": ("PL_CPI_YOY", "Tempo wzrostu cen przyspieszyło", lambda old, new: new > old >= 0),
    "deflation": ("PL_CPI_YOY", "Poziom cen zaczął spadać w skali roku", lambda old, new: new < 0 <= old),
    "labour_weakening": ("PL_UNEMPLOYMENT_REGISTERED_RATE", "Stopa bezrobocia rejestrowanego wzrosła", lambda old, new: new > old),
}
ANALYSIS_OPTIONS = {}
for statement, rule_id in ANALYSIS_RULES.items():
    ANALYSIS_OPTIONS.setdefault(rule_id, statement)
ANALYSIS_OPTIONS.update({
    "purchasing_power": "Przy wzroście cen utrzymanie nominalnego budżetu oznacza słabszą siłę nabywczą względem koszyka tego odczytu.",
    "demand_risk": "Przy spadku PKB przedsiębiorstwa są narażone na słabszy popyt krajowy.",
    "variable_rate_cost": "Jeśli oprocentowanie kredytu o zmiennej stopie wzrośnie, przy niezmienionym saldzie wzrośnie jego koszt odsetkowy.",
    "import_cost_risk": "Jeśli złoty osłabnie względem tej waluty, import rozliczany w niej podrożeje w złotych przy niezmienionych cenach dostawcy.",
})


def published_period(fact):
    start, end = fact.period_start, fact.period_end
    if fact.frequency == "MONTHLY":
        return f"{MONTHS[start.month - 1]} {start.year}"
    if fact.frequency == "QUARTERLY":
        return f"{('I', 'II', 'III', 'IV')[(start.month - 1) // 3]} kwartał {start.year}"
    if fact.frequency == "ANNUAL":
        return f"{start.year} r."
    return start.strftime("%d.%m.%Y") if start == end else f"{start:%d.%m.%Y} – {end:%d.%m.%Y}"


def _references(facts):
    return " ".join(f"[{idx}]" for idx in dict.fromkeys(idx for fact in facts for idx in fact.citations))


def _recent(fact, as_of, registry):
    return ReportIndicatorPolicy.fact_status(fact, as_of, registry) in (
        FreshnessStatus.CURRENT, FreshnessStatus.EFFECTIVE,
    )


def _comparable(older, newer):
    return (older.indicator_code, older.unit_code, older.country_code, older.source_id, older.frequency) == (
        newer.indicator_code, newer.unit_code, newer.country_code, newer.source_id, newer.frequency,
    ) and older.methodology == newer.methodology and (newer.period_start - older.period_end).days == 1


def _compose_claim(claim, registry, derived, as_of):
    _require(isinstance(claim, dict) and claim.keys() == {"rule", "fact_ids"}
             and isinstance(claim["rule"], str) and isinstance(claim["fact_ids"], list)
             and all(isinstance(item, str) for item in claim["fact_ids"]),
             "INVALID_ANALYSIS", "Wniosek wymaga reguły i identyfikatorów faktów.")
    all_facts = registry | derived
    ids = claim["fact_ids"]
    _require(ids and len(ids) == len(set(ids)) and all(item in all_facts for item in ids),
             "UNKNOWN_FACT_ID", "Brak wskazanego faktu.")
    facts = [all_facts[item] for item in ids]
    rule = claim["rule"]
    if rule in PAIR_RULES and len(facts) == 2:
        older, newer = sorted(facts, key=lambda item: item.period_start)
        code, sentence, accepts = PAIR_RULES[rule]
        _require(newer.indicator_code == code and _comparable(older, newer)
                 and _recent(newer, as_of, registry) and accepts(older.value_decimal, newer.value_decimal),
                 "UNSUPPORTED_ANALYSIS", "Wniosek jest sprzeczny z odczytami lub okresy są nieporównywalne.")
        with localcontext() as context:
            context.prec = 100
            change = newer.value_decimal - older.value_decimal
            delta = format(change.copy_abs().normalize(), "f").replace(".", ",")
        return f"{sentence}. Różnica między odczytami wynosi {delta} p.p. {_references((older, newer))}."
    phrase = ANALYSIS_OPTIONS.get(rule)
    _require(bool(phrase) and all(_recent(fact, as_of, registry) for fact in facts),
             "UNSUPPORTED_ANALYSIS", "Wniosek wymaga aktualnych, zgodnych odczytów.")
    _validate_analysis(phrase, facts)
    return f"{phrase.removesuffix('.')} {_references(facts)}."


def validate_candidate(candidate, registry, derived, requirements, *, as_of=None):
    """Validate exact JSON shape and independently verify each interpretive sentence."""
    _require(isinstance(candidate, str), "INVALID_JSON", "Odpowiedź musi być tekstem JSON.")
    try:
        data = json.loads(candidate, object_pairs_hook=_unique_object, parse_constant=_reject_json_constant)
    except (ValueError, RecursionError) as error:
        raise FactValidationError("INVALID_JSON", "Nie można odczytać odpowiedzi JSON.") from error
    _require(isinstance(data, dict) and data.keys() == {"version", "sections"}
             and data["version"] in (VERSION, PROFESSIONAL_VERSION),
             "INVALID_CONTRACT", "Nieobsługiwany kontrakt Fact-First.")
    professional = data["version"] == PROFESSIONAL_VERSION
    sections = data["sections"]
    _require(isinstance(sections, dict) and sections.keys() == {"1", "2", "3", "4", "5"}
             and isinstance(sections["3"], dict) and sections["3"].keys() == SECTION_NAMES.keys(),
             "INVALID_SECTIONS", "Brak wymaganych sekcji lub podsekcji.")
    expected = {
        "fact": {"type", "fact_id"},
        "derived_fact": {"type", "fact_id"},
        "comparison": {"type", "fact_ids"},
        "analysis": {"type", "claims"} if professional else {"type", "fact_ids", "text"},
        "missing_data": {"type", "indicator_code"},
    }
    all_facts = registry | derived
    for section, blocks in [*((key, value) for key, value in sections.items() if key != "3"),
                            *sections["3"].items()]:
        _require(isinstance(blocks, list) and (bool(blocks) or section in requirements),
                 "INVALID_BLOCK", "Sekcja wymaga listy bloków.")
        for block in blocks:
            kind = block.get("type") if isinstance(block, dict) else None
            _require(isinstance(kind, str) and kind in expected and block.keys() == expected[kind],
                     "INVALID_BLOCK", "Blok ma niepoprawne pola lub typ.")
            if kind == "missing_data":
                _require((block["indicator_code"], None) in requirements.get(section, ()),
                         "FALSE_MISSING_DATA", "Brak danych niezgodny z polityką raportu.")
                continue
            if kind == "analysis" and professional:
                claims = block["claims"]
                _require(isinstance(claims, list) and 1 <= len(claims) <= 4 and as_of is not None,
                         "INVALID_ANALYSIS", "Akapit wymaga od jednego do czterech sprawdzalnych wniosków.")
                for claim in claims:
                    _compose_claim(claim, registry, derived, as_of)
                continue
            ids = block.get("fact_ids", [block.get("fact_id")])
            _require(isinstance(ids, list) and ids and all(isinstance(item, str) for item in ids)
                     and len(ids) == len(set(ids)) and (kind != "comparison" or len(ids) >= 2),
                     "INVALID_FACT_IDS", "Wymagana jest lista różnych identyfikatorów.")
            allowed = {"derived_fact": derived, "analysis": all_facts}.get(kind, registry)
            _require(all(item in allowed for item in ids), "UNKNOWN_FACT_ID", "Brak wskazanego faktu.")
            if kind == "analysis":
                _validate_analysis(block["text"], [all_facts[item] for item in ids])
    return sections


def render_fact(fact, *, as_of, registry, professional=False):
    def period(item):
        if professional:
            return published_period(item)
        return (item.period_start.isoformat() if item.period_start == item.period_end
                else f"{item.period_start.isoformat()} – {item.period_end.isoformat()}")

    val = format(fact.value_decimal, "f").replace(".", ",")
    symbol = SYMBOLS[fact.unit_code]
    refs = " ".join(f"[{idx}]" for idx in fact.citations)
    if fact.input_ids:
        rate, cpi = (registry[item] for item in fact.input_ids)
        return f"{fact.label}: {val} {symbol} {refs} (NBP: {period(rate)}, CPI: {period(cpi)})."
    freshness = ReportIndicatorPolicy.fact_freshness(fact, as_of, registry)
    if professional:
        when = f"od {period(fact)}" if fact.indicator_code in REFERENCES else period(fact)
        return f"{fact.label} — {val}{'' if symbol == '%' else ' '}{symbol} ({when}{freshness}) {refs}."
    return f"{fact.label}: {val}{'' if symbol == '%' else ' '}{symbol} {refs} ({period(fact)}{freshness})."


def report_overview(registry, requirements, *, as_of, verified_at):
    cards = []
    charts = []
    title = "Polska gospodarka w świetle zweryfikowanych danych"
    verdict = "Brak aktualnego odczytu PKB r/r ogranicza ocenę ogólnej kondycji gospodarki."
    for scope, label in (("5", "PKB r/r"), ("prices", "Inflacja CPI"), ("credits", "Stopa NBP"),
                         ("employment", "Bezrobocie rejestrowane")):
        _, selected = requirements[scope][0]
        fact = registry.get(selected)
        if not fact or not _recent(fact, as_of, registry):
            cards.append({"label": label, "value": "Niedostępny", "period": "", "status": "Brak aktualnego potwierdzenia", "citation": None})
            continue
        is_rate = fact.indicator_code in REFERENCES
        cards.append({
            "label": label, "value": f"{format(fact.value_decimal, 'f').replace('.', ',')}%",
            "period": ("Od " if is_rate else "") + published_period(fact),
            "status": "Decyzja obowiązująca" if is_rate else "Odczyt aktualny",
            "citation": fact.citations[0],
        })
        if scope == "5":
            title = ("Polska gospodarka: wzrost PKB w ujęciu rocznym" if fact.value_decimal > 0 else
                     "Polska gospodarka: spadek PKB w ujęciu rocznym" if fact.value_decimal < 0 else
                     "Polska gospodarka: stagnacja PKB w ujęciu rocznym")
            verdict = ("Ostatni odczyt PKB wskazuje na wzrost produkcji względem poprzedniego roku" if fact.value_decimal > 0 else
                       "Ostatni odczyt PKB wskazuje na spadek produkcji względem poprzedniego roku" if fact.value_decimal < 0 else
                       "Ostatni odczyt PKB wskazuje na stabilizację produkcji względem poprzedniego roku")
            verdict += f" {_references((fact,))}. Ocena kierunku zmian zależy od porównania kolejnych okresów."
        previous = next((item for item in registry.values() if _comparable(item, fact)), None)
        if previous is not None and not is_rate:
            maximum = max(abs(item.value_decimal) for item in (previous, fact)) or Decimal(1)
            charts.append({
                "label": label,
                "points": [{
                    "period": published_period(item),
                    "value": f"{format(item.value_decimal, 'f').replace('.', ',')}%",
                    "width": int(100 * abs(item.value_decimal) / maximum),
                    "negative": item.value_decimal < 0, "citation": item.citations[0],
                } for item in (previous, fact)],
            })
    return {"title": title, "kpis": cards, "charts": charts, "verified_at": verified_at, "verdict": verdict}


def validate_and_render(candidate, registry, derived, requirements, *, as_of, expected_version=None):
    sections = validate_candidate(candidate, registry, derived, requirements, as_of=as_of)
    version = json.loads(candidate)["version"]
    _require(expected_version is None or expected_version == version,
             "INVALID_CONTRACT", "Odpowiedź nie odpowiada bieżącej wersji kontraktu.")
    professional = version == PROFESSIONAL_VERSION
    all_facts = registry | derived
    rendered_ids = set()
    rendered_claims = set()
    history = {}

    def render(item):
        if professional and item in rendered_ids:
            return ""
        rendered_ids.add(item)
        fact = all_facts[item]
        if professional and not fact.input_ids and not _recent(fact, as_of, registry):
            history[item] = fact
            return ""
        return render_fact(fact, as_of=as_of, registry=registry, professional=professional)

    def render_blocks(key, blocks):
        result = []
        required_ids = set()
        for code, primary in requirements.get(key, ()):
            value = render(primary) if primary else ""
            if value:
                result.append(value)
            elif not primary or primary in history:
                result.append(f"Brak {'aktualnego odczytu' if professional else 'danych w bieżącym przebiegu'}: {CATALOG[code][0]}.")
            required_ids.add(primary)
        for block in blocks:
            kind = block["type"]
            if kind == "missing_data" or kind == "fact" and block["fact_id"] in required_ids:
                continue
            if kind == "analysis" and professional:
                sentences = []
                for claim in block["claims"]:
                    signature = claim["rule"], frozenset(claim["fact_ids"])
                    if signature not in rendered_claims:
                        sentences.append(_compose_claim(claim, registry, derived, as_of))
                        rendered_claims.add(signature)
                if sentences:
                    result.append(" ".join(sentences))
            elif kind == "analysis":
                result.append(block["text"] + " Podstawa: " + " ".join(
                    render_fact(all_facts[item], as_of=as_of, registry=registry) for item in block["fact_ids"]
                ))
            elif kind == "comparison":
                items = [value for item in block["fact_ids"] if (value := render(item))]
                if items:
                    result.append(" ".join(items) if professional else "\n".join(f"- {item}" for item in items))
            else:
                value = render(block["fact_id"])
                if value:
                    result.append(value)
        return "\n\n".join(result)

    rendered = {
        key: render_blocks(key, sections[key]) if key != "3" else "\n\n".join(
            f"- **{label}:** {render_blocks(subsection, sections[key][subsection])}"
            for subsection, label in SECTION_NAMES.items()
        ) for key in ("1", "2", "3", "4", "5")
    }
    if professional and history:
        rendered["1"] += "\n\n### Kontekst historyczny\n" + "\n".join(
            "- " + render_fact(fact, as_of=as_of, registry=registry, professional=True)
            for fact in history.values()
        )
    if professional and not rendered["2"]:
        rendered["2"] = "Dostępne odczyty nie uzasadniają odrębnego wniosku o ryzyku w tej analizie."
    return rendered
