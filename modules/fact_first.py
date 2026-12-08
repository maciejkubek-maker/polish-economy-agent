"""Deterministic validation and rendering of the fact-first report contract."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
from itertools import combinations
import json
import re
from types import MappingProxyType
from urllib.parse import parse_qsl, urlsplit

from modules import economic_claims
from modules.report_indicator_policy import FreshnessStatus, ReportIndicatorPolicy
from modules.storage_v2 import DEFAULT_INDICATOR_CATALOG, DEFAULT_UNITS

VERSION = "fact-first-v3"
PROFESSIONAL_VERSION = "fact-first-v4"
LIVE_VERSION = "fact-first-v5"
REASONING_VERSION = "fact-first-v6"
REPORT_METADATA_PREFIX = "FACT-FIRST-REPORT "
MONTHS = ("styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec",
          "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień")
REFERENCES = ("PL_NBP_REFERENCE_RATE", "PL_POLICY_RATE_REF", "PL_INTEREST_RATE_REFERENCE")
SECTION_NAMES = {"credits": "Kredyty i Raty", "prices": "Ceny i Zakupy", "employment": "Praca i Zarobki"}
CATALOG = {code: (name, unit, domain) for code, name, _, _, unit, domain, _ in DEFAULT_INDICATOR_CATALOG}
for reference in REFERENCES:
    _, unit, domain = CATALOG[reference]
    CATALOG[reference] = ("Stopa referencyjna NBP", unit, domain)
_, unit, domain = CATALOG["PL_UNEMPLOYMENT_LFS_RATE"]
CATALOG["PL_UNEMPLOYMENT_LFS_RATE"] = ("Zharmonizowana stopa bezrobocia Eurostat (Polska)", unit, domain)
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
    def __init__(self, code, message, *, details=None):
        self.code = code
        self.details = details or {}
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
    publication_date: str | None = None

    @property
    def label(self):
        if self.input_ids:
            return "Realna stopa referencyjna NBP (stopa NBP minus CPI GUS)"
        if self.indicator_code in REFERENCES:
            return "Stopa referencyjna NBP"
        return CATALOG[self.indicator_code][0]


@dataclass(frozen=True)
class ApprovedAnalysis:
    analysis_id: str
    rule: str
    fact_ids: tuple[str, ...]
    text: str
    citations: tuple[int, ...]
    allowed_sections: tuple[str, ...]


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
        methodology = str((row.get("metadata") or {}).get("gus_dbw_przekroj") or "")
        if source_id == "SRC_EUROSTAT" and "/data/" in url.path:
            dimensions = {"age", "coicop", "geo", "na_item", "s_adj", "sex", "unit"}
            series_parameters = sorted((key, value) for key, value in parse_qsl(url.query) if key in dimensions)
            methodology = json.dumps([url.path.rstrip("/").rsplit("/", 1)[-1], series_parameters])
        facts[fact_id] = Fact(
            fact_id, code, value, unit, start, end, "PL" if country == "Polska" else country,
            run_id, row["evidence_id"], source_id, source_url, (citation["idx"],), frequency,
            bool(row.get("is_current_table") and institution == "NBP" and code in REFERENCES),
            methodology=methodology,
            publication_date=(row.get("metadata") or {}).get("publication_date"),
        )
    _require(facts.keys() == by_id.keys(), "INVALID_CITATION", "Przypis bez zweryfikowanej obserwacji.")
    _require(bool(facts), "NO_VERIFIED_FACTS", "Brak zweryfikowanych obserwacji do raportu.")
    return MappingProxyType(facts)


def build_derived_facts(registry, *, as_of, legacy=False):
    def latest(codes):
        return max((f for f in registry.values() if f.indicator_code in codes and f.country_code == "PL"),
                   key=lambda f: (f.period_end, f.period_start, f.fact_id), default=None)

    cpi = latest(("PL_CPI_YOY",))
    if legacy:
        ref = latest(REFERENCES)
    else:
        effective = [fact for fact in registry.values()
                     if fact.indicator_code in REFERENCES and fact.country_code == "PL"
                     and ReportIndicatorPolicy.fact_status(fact, as_of, registry) == FreshnessStatus.EFFECTIVE]
        if len({fact.value_decimal for fact in effective}) > 1:
            raise FactValidationError("CONFLICTING_POLICY_RATES", "Sprzeczne obowiązujące stopy NBP.")
        ref = max(effective, key=lambda fact: (fact.period_start, fact.fact_id), default=None)
    if not ref or not cpi or not 0 <= (as_of - cpi.period_end).days <= 90 or ref.period_end > as_of:
        return MappingProxyType({})
    if legacy:
        if abs((ref.period_end - cpi.period_end).days) > 90:
            return MappingProxyType({})
    elif (not _recent(cpi, as_of, registry) or ref.run_id != cpi.run_id or not ref.citations or not cpi.citations):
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
        if not _comparison_failure(older, newer, consecutive=False):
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


SERIES_FIELDS = ("indicator_code", "source_id", "country_code", "unit_code", "frequency", "methodology")


def _comparison_failure(older, newer, *, consecutive=True):
    for field in SERIES_FIELDS:
        if getattr(older, field) != getattr(newer, field):
            return f"same_{field}"
    if older.input_ids or newer.input_ids:
        return "observations_only"
    gap = (newer.period_start - older.period_end).days
    if gap < 1:
        return "non_overlapping_periods"
    if consecutive and gap != 1:
        return "consecutive_periods"
    return None


def _comparable(older, newer):
    return _comparison_failure(older, newer) is None


def _series_key(fact):
    return tuple(getattr(fact, field) for field in SERIES_FIELDS)


def _series_groups(facts):
    groups = {}
    for fact in facts:
        groups.setdefault(_series_key(fact), {})[fact.fact_id] = fact
    return [sorted(group.values(), key=lambda fact: (fact.period_start, fact.period_end, fact.fact_id))
            for group in groups.values()]


def _change(older, newer):
    if _comparison_failure(older, newer, consecutive=False):
        return None
    with localcontext() as context:
        context.prec = 100
        delta = newer.value_decimal - older.value_decimal
        relative = (100 * delta / older.value_decimal).quantize(Decimal("0.01")) if (
            newer.unit_code in ("EUR_PLN", "USD_PLN") and older.value_decimal > 0
        ) else None
    return {
        "from_fact_id": older.fact_id, "to_fact_id": newer.fact_id,
        "direction": "UP" if delta > 0 else "DOWN" if delta < 0 else "UNCHANGED",
        "difference": str(abs(delta) if delta == 0 else delta),
        "unit_code": "PP" if newer.unit_code == "PCT" else newer.unit_code,
        "consecutive_calendar_periods": _comparable(older, newer),
        **({"relative_change_pct": str(relative)} if relative is not None else {}),
    }


def comparable_series(registry):
    """Chronological evidence and pairwise changes. Each series has its own latest reading."""
    return [{
        **dict(zip(SERIES_FIELDS, (getattr(facts[-1], field) for field in SERIES_FIELDS))),
        "latest_fact_id": facts[-1].fact_id,
        "historical_fact_ids": [fact.fact_id for fact in facts[:-1] if fact.period_end < facts[-1].period_start],
        "changes": [change for older, newer in zip(facts, facts[1:]) if (change := _change(older, newer))],
        "period_change": _change(facts[0], facts[-1]) if len(facts) > 2 else None,
    } for facts in _series_groups(registry.values())]


def _analysis_error(condition, message):
    return FactValidationError("UNSUPPORTED_ANALYSIS", message, details={"condition": condition})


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
        if failure := _comparison_failure(older, newer):
            raise _analysis_error(failure, "Okresy lub definicje odczytów są nieporównywalne.")
        if newer.indicator_code != code:
            raise _analysis_error("required_indicator", "Reguła dotyczy innego wskaźnika.")
        if not _recent(newer, as_of, registry):
            raise _analysis_error("current_observation", "Nowszy odczyt jest archiwalny.")
        if not accepts(older.value_decimal, newer.value_decimal):
            raise _analysis_error("required_direction", "Kierunek lub znak zmiany nie spełnia reguły.")
        with localcontext() as context:
            context.prec = 100
            change = newer.value_decimal - older.value_decimal
            delta = format(change.copy_abs().normalize(), "f").replace(".", ",")
        return f"{sentence}. Różnica między odczytami wynosi {delta} p.p. {_references((older, newer))}."
    phrase = ANALYSIS_OPTIONS.get(rule)
    if not phrase:
        condition = "required_pair" if rule in PAIR_RULES else "known_rule"
        raise _analysis_error(condition, "Reguła nie istnieje albo wymaga dokładnie dwóch odczytów.")
    if not all(_recent(fact, as_of, registry) for fact in facts):
        raise _analysis_error("current_observations", "Wniosek wymaga aktualnych odczytów.")
    if rule in ("real_rate_positive", "real_rate_negative") and (len(facts) != 1 or not facts[0].input_ids):
        raise _analysis_error("requires_derived_real_rate", "Reguła wymaga jednego obliczonego faktu o realnej stopie.")
    if len(facts) == 2:
        older, newer = sorted(facts, key=lambda item: item.period_start)
        if failure := _comparison_failure(older, newer, consecutive=False):
            raise _analysis_error(failure, "Okresy lub definicje odczytów są nieporównywalne.")
    try:
        _validate_analysis(phrase, facts)
    except FactValidationError as error:
        raise _analysis_error("rule_fact_count_indicator_or_direction", "Liczba, rodzaj lub wartość faktów nie spełnia reguły.") from error
    return f"{phrase.removesuffix('.')} {_references(facts)}."


def build_analysis_registry(registry, derived, *, as_of):
    """Approve economic claims before GPT has access to report options."""
    facts = tuple(sorted((registry | derived).values(), key=lambda fact: (fact.period_start, fact.fact_id)))
    approved = {}
    latest = {
        (fact.country_code, fact.indicator_code, fact.frequency): fact.fact_id
        for fact in sorted(facts, key=lambda fact: (fact.period_end, fact.period_start, fact.fact_id))
    }
    sections_by_rule = {
        "gdp_positive": ("1", "5"),
        "gdp_negative": ("1", "2", "5"),
        "inflation_positive": ("1", "3.prices", "4", "5"),
        "inflation_negative": ("1", "3.prices", "5"),
        "purchasing_power": ("3.prices", "4"),
        "demand_risk": ("2", "4"),
        "variable_rate_cost": ("3.credits", "4"),
        "import_cost_risk": ("2", "4"),
        "credit": ("3.credits", "4"),
        "employment": ("3.employment",),
        "fx": ("2", "3.prices", "4"),
        "real_rate_positive": ("3.credits",),
        "real_rate_negative": ("2", "3.credits"),
        "growth_slowing": ("1", "2", "5"),
        "growth_accelerating": ("1", "5"),
        "growth_turning_negative": ("1", "2", "5"),
        "disinflation": ("1", "3.prices", "5"),
        "inflation_accelerating": ("1", "2", "3.prices", "5"),
        "deflation": ("1", "3.prices", "5"),
        "labour_weakening": ("1", "2", "3.employment", "5"),
    }

    def approve(rule, inputs):
        ids = tuple(fact.fact_id for fact in inputs)
        try:
            text = _compose_claim({"rule": rule, "fact_ids": list(ids)}, registry, derived, as_of)
        except FactValidationError as error:
            if error.code == "UNSUPPORTED_ANALYSIS":
                return
            raise
        digest = sha256(json.dumps([inputs[0].run_id, rule, ids]).encode("utf-8")).hexdigest()
        key = f"A_{digest[:20]}"
        citations = tuple(dict.fromkeys(idx for fact in inputs for idx in fact.citations))
        basis = [registry[item] for fact in inputs for item in fact.input_ids] or inputs
        periods = " oraz ".join(
            f"{fact.label}, {published_period(fact)} {_references((fact,))}" for fact in basis
        )
        approved[key] = ApprovedAnalysis(
            key, rule, ids, f"{text} Podstawa: {periods}.", citations, sections_by_rule[rule],
        )

    for fact in facts:
        if latest[fact.country_code, fact.indicator_code, fact.frequency] == fact.fact_id:
            for rule in sections_by_rule.keys() - PAIR_RULES.keys():
                approve(rule, (fact,))
    for older, newer in combinations(facts, 2):
        if (latest[newer.country_code, newer.indicator_code, newer.frequency] == newer.fact_id
                and _comparable(older, newer)):
            for rule, (indicator, _, _) in PAIR_RULES.items():
                if newer.indicator_code == indicator:
                    approve(rule, (older, newer))
    return MappingProxyType(dict(sorted(approved.items())))


def _claim_details(error, claim, facts, section, block_index, claim_index):
    ids = claim.get("fact_ids", []) if isinstance(claim, dict) else []
    ids = ids if isinstance(ids, list) else []
    return {
        "section": section, "block_index": block_index, "claim_index": claim_index,
        "rule": claim.get("rule") if isinstance(claim, dict) else None,
        "fact_ids": ids,
        "facts": [{
            "fact_id": item, "indicator_code": facts[item].indicator_code,
            "value_decimal": str(facts[item].value_decimal),
            "period_start": facts[item].period_start.isoformat(),
            "period_end": facts[item].period_end.isoformat(),
        } for item in ids if isinstance(item, str) and item in facts],
        "condition": error.details.get("condition", error.code),
    }


def _select_analysis(block, approved, warnings, section, block_index):
    def warn(condition, **context):
        warnings.append({"code": "OPTIONAL_ANALYSIS_OMITTED", "condition": condition,
                         "section": section, "block_index": block_index, **context})

    ids = block.get("analysis_ids")
    if block.keys() != {"type", "analysis_ids"} or not isinstance(ids, list) or len(ids) > 4:
        warn("analysis_ids_shape")
        return []
    valid = []
    for index, key in enumerate(ids):
        if not isinstance(key, str) or key not in approved:
            warn("known_analysis_id", claim_index=index, analysis_id=key if isinstance(key, str) else None)
        elif section not in approved[key].allowed_sections:
            warn("allowed_section", claim_index=index, analysis_id=key)
        else:
            valid.append(key)
    return valid


def validate_candidate(candidate, registry, derived, requirements, *, as_of=None,
                       approved=None, warnings=None, expected_version=None):
    """Validate the versioned report contract against the trusted registries."""
    _require(isinstance(candidate, str), "INVALID_JSON", "Odpowiedź musi być tekstem JSON.")
    try:
        data = json.loads(candidate, object_pairs_hook=_unique_object, parse_constant=_reject_json_constant)
    except (ValueError, RecursionError) as error:
        raise FactValidationError("INVALID_JSON", "Nie można odczytać odpowiedzi JSON.") from error
    _require(isinstance(data, dict) and data.keys() == {"version", "sections"}
             and data["version"] in (VERSION, PROFESSIONAL_VERSION, LIVE_VERSION, REASONING_VERSION),
             "INVALID_CONTRACT", "Nieobsługiwany kontrakt Fact-First.")
    version = data["version"]
    _require(expected_version is None or expected_version == version,
             "INVALID_CONTRACT", "Odpowiedź nie odpowiada bieżącej wersji kontraktu.")
    preapproved = version == LIVE_VERSION
    reasoning = version == REASONING_VERSION
    _require(not preapproved or approved is not None, "MISSING_ANALYSIS_REGISTRY", "Brak rejestru analizy dla przebiegu.")
    if preapproved or reasoning:
        _require(all(item is None or item in registry for entries in requirements.values() for _, item in entries),
                 "INVALID_FACT_REGISTRY", "Wymagany odczyt nie istnieje w rejestrze.")
    warnings = [] if warnings is None else warnings
    sections = data["sections"]
    _require(isinstance(sections, dict) and sections.keys() == {"1", "2", "3", "4", "5"}
             and isinstance(sections["3"], dict) and sections["3"].keys() == SECTION_NAMES.keys(),
             "INVALID_SECTIONS", "Brak wymaganych sekcji lub podsekcji.")
    expected = {
        "fact": {"type", "fact_id"},
        "derived_fact": {"type", "fact_id"},
        "comparison": {"type", "fact_ids"},
        "analysis": {"type", "claims"} if version == PROFESSIONAL_VERSION else {"type", "fact_ids", "text"},
        "missing_data": {"type", "indicator_code"},
    }
    all_facts = registry | derived
    seen_claims = set()
    for section, blocks in [*((key, value) for key, value in sections.items() if key != "3"),
                            *sections["3"].items()]:
        location = f"3.{section}" if section in SECTION_NAMES else section
        _require(isinstance(blocks, list) and (reasoning or preapproved or bool(blocks) or section in requirements),
                 "INVALID_BLOCK", "Sekcja wymaga listy bloków.")
        validated = []
        for block_index, block in enumerate(blocks):
            kind = block.get("type") if isinstance(block, dict) else None
            if reasoning and kind == "claim":
                claim = block.get("claim")
                error = (economic_claims.rejection("block_shape", "claim", "unexpected_claim_block_fields")
                         if block.keys() != {"type", "claim"}
                         else economic_claims.claim_error(claim, registry, derived, seen_claims))
                if error:
                    warnings.append({"code": "OPTIONAL_CLAIM_OMITTED", "section": location,
                                     "block_index": block_index, "claim_id": economic_claims.claim_identifier(claim),
                                     **error})
                else:
                    seen_claims.add(claim["claim_id"])
                    validated.append(block)
                continue
            _require(not (reasoning and kind == "analysis"), "INVALID_BLOCK",
                     "V6 wymaga typowanego twierdzenia.")
            if kind == "analysis" and preapproved:
                validated.append({"type": "analysis", "analysis_ids": _select_analysis(
                    block, approved, warnings, location, block_index,
                )})
                continue
            _require(isinstance(kind, str) and kind in expected and block.keys() == expected[kind],
                     "INVALID_BLOCK", "Blok ma niepoprawne pola lub typ.")
            if kind == "missing_data":
                _require((block["indicator_code"], None) in requirements.get(section, ()),
                         "FALSE_MISSING_DATA", "Brak danych niezgodny z polityką raportu.")
                validated.append(block)
                continue
            if kind == "analysis" and version == PROFESSIONAL_VERSION:
                claims = block["claims"]
                _require(isinstance(claims, list) and 1 <= len(claims) <= 4 and as_of is not None,
                         "INVALID_ANALYSIS", "Akapit wymaga od jednego do czterech sprawdzalnych wniosków.")
                for claim_index, claim in enumerate(claims):
                    try:
                        _compose_claim(claim, registry, derived, as_of)
                    except FactValidationError as error:
                        error.details = _claim_details(error, claim, all_facts, location, block_index, claim_index)
                        raise
                validated.append(block)
                continue
            ids = block.get("fact_ids", [block.get("fact_id")])
            _require(isinstance(ids, list) and ids and all(isinstance(item, str) for item in ids)
                     and len(ids) == len(set(ids)) and (kind != "comparison" or len(ids) >= 2),
                     "INVALID_FACT_IDS", "Wymagana jest lista różnych identyfikatorów.")
            allowed = {"derived_fact": derived, "analysis": all_facts}.get(kind, registry)
            unknown = [item for item in ids if item not in allowed]
            if (preapproved or reasoning) and unknown:
                warnings.append({
                    "code": "OPTIONAL_FACT_OMITTED", "condition": "known_fact_id", "section": location,
                    "block_index": block_index, "block_type": kind, "fact_ids": unknown,
                })
                continue
            _require(not unknown, "UNKNOWN_FACT_ID", "Brak wskazanego faktu.")
            if reasoning and kind == "comparison":
                ordered = sorted((registry[item] for item in ids), key=lambda fact: fact.period_start)
                condition = next((error for a, b in zip(ordered, ordered[1:])
                                  if (error := _comparison_failure(a, b, consecutive=False))), None)
                if condition:
                    warnings.append({"code": "OPTIONAL_COMPARISON_OMITTED", "condition": condition,
                                     "section": location, "block_index": block_index})
                    continue
                block["fact_ids"] = [fact.fact_id for fact in ordered]
            if kind == "analysis":
                try:
                    _validate_analysis(block["text"], [all_facts[item] for item in ids])
                except FactValidationError as error:
                    rule = ANALYSIS_RULES.get(block["text"]) if isinstance(block["text"], str) else None
                    error.details = _claim_details(error, {"rule": rule, "fact_ids": ids}, all_facts, location, block_index, 0)
                    raise
            validated.append(block)
        blocks[:] = validated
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


def _render_series(facts, *, as_of, registry):
    changes = [_change(older, newer) for older, newer in zip(facts, facts[1:])]
    if not changes or None in changes:
        return " ".join(render_fact(fact, as_of=as_of, registry=registry, professional=True) for fact in facts)
    points = []
    for fact in facts:
        value = format(fact.value_decimal, "f").replace(".", ",")
        symbol = SYMBOLS[fact.unit_code]
        freshness = ReportIndicatorPolicy.fact_freshness(fact, as_of, registry)
        points.append(f"{value}{'' if symbol == '%' else ' '}{symbol} ({published_period(fact)}{freshness}) {_references((fact,))}")
    readings = f"{facts[0].label} — " + ", ".join(points) + "."
    latest = changes[-1]
    period = _change(facts[0], facts[-1])

    def describe(change, subject, unit):
        delta = Decimal(change["difference"])
        if not delta:
            return f"{subject} się nie zmienił."
        direction = "wzrósł" if delta > 0 else "spadł"
        magnitude = format(abs(delta), "f").replace(".", ",")
        relative = change.get("relative_change_pct")
        percent = f" ({format(abs(Decimal(relative)), 'f').replace('.', ',')}%)" if relative else ""
        return f"{subject} {direction} o {magnitude} {unit}{percent}".rstrip(".") + "."

    if latest["unit_code"] == "PP":
        if all(change["direction"] == "UNCHANGED" for change in changes):
            return f"{readings} Odczyt się nie zmienił."
        result = [readings, describe(latest, "Ostatni odczyt", "p.p.")]
        if len(facts) > 2:
            delta = format(Decimal(period["difference"]), "+f").replace(".", ",")
            result.append(f"Różnica od pierwszego do ostatniego odczytu wyniosła {delta} p.p.")
        return " ".join(result)
    if "relative_change_pct" in latest:
        result = [readings, describe(latest, "Od poprzedniego notowania kurs", "zł")]
        if len(facts) > 2:
            result.append(describe(period, "Od pierwszego pokazanego notowania kurs", "zł"))
        if period["direction"] != "UNCHANGED":
            movement = "umocnił się" if period["direction"] == "DOWN" else "osłabił się"
            currency = "euro" if latest["unit_code"] == "EUR_PLN" else "dolara"
            result.append(f"W tym okresie złoty {movement} wobec {currency}.")
        return " ".join(result)
    return readings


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
        if scope == "5" and previous is not None:
            level = "wzrost" if fact.value_decimal > 0 else "spadek" if fact.value_decimal < 0 else "stagnacja"
            if fact.value_decimal == previous.value_decimal:
                title = f"Polska gospodarka: {level} PKB r/r w tym samym tempie" if level != "stagnacja" else title
            elif fact.value_decimal == 0:
                title = f"Polska gospodarka: od {'wzrostu' if previous.value_decimal > 0 else 'spadku'} do stagnacji PKB r/r"
            elif previous.value_decimal * fact.value_decimal <= 0:
                previous_level = "stagnacji" if not previous.value_decimal else (
                    "spadku" if previous.value_decimal < 0 else "wzroście"
                )
                title = f"Polska gospodarka: {level} PKB r/r po {previous_level}"
            else:
                pace = "szybszy" if abs(fact.value_decimal) > abs(previous.value_decimal) else "wolniejszy"
                title = f"Polska gospodarka: {pace} {level} PKB r/r"
            verdict = f"{title}. {_references((previous, fact))}"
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


def validate_and_render(candidate, registry, derived, requirements, *, as_of, expected_version=None,
                        approved=None, warnings=None, analysis_metadata=None):
    warnings = [] if warnings is None else warnings
    sections = validate_candidate(candidate, registry, derived, requirements, as_of=as_of,
                                  approved=approved, warnings=warnings, expected_version=expected_version)
    version = json.loads(candidate)["version"]
    professional = version in (PROFESSIONAL_VERSION, LIVE_VERSION, REASONING_VERSION)
    all_facts = registry | derived
    rendered_ids = set()
    rendered_claims = set()
    accepted_claims = []
    history = {}
    coverage = {}
    assessment_types = {"INFERENCE", "INTERPRETATION"}
    analysis_types = assessment_types | {"HYPOTHESIS", "FORECAST"}
    current_facts = {}
    if version == REASONING_VERSION:
        current_facts = {item: fact for item, fact in registry.items() if _recent(fact, as_of, registry)}
    domains = {}
    for item, fact in current_facts.items():
        code = fact.indicator_code
        if code in REFERENCES and fact.source_id == "SRC_NBP":
            domains[item] = "credits"
        elif code in {"PL_CPI_YOY", "PL_CPI_MOM", "PL_HICP_YOY"}:
            domains[item] = "prices"
        elif ((code in {"PL_UNEMPLOYMENT_REGISTERED_RATE", "PL_UNEMPLOYMENT_REGISTERED_COUNT"}
               and fact.source_id.startswith("SRC_GUS"))
              or (code == "PL_UNEMPLOYMENT_LFS_RATE" and fact.source_id == "SRC_EUROSTAT")):
            domains[item] = "employment"
        elif CATALOG[code][2] == "ECONOMIC_GROWTH":
            domains[item] = "gdp"
        elif code in {"PL_FX_EUR_PLN", "PL_FX_USD_PLN"}:
            domains[item] = "fx"
    section_domains = {
        "credits": {"credits"}, "prices": {"prices"}, "employment": {"employment"},
        "4": {"gdp", "credits", "prices", "fx"},
    }
    firm_assessments = []

    def observation_ids(claim):
        return {observation for item in claim["supporting_fact_ids"]
                for observation in all_facts[item].input_ids or (item,)}

    def evidence_text(facts):
        sentences = []
        for series in _series_groups(facts):
            ids = {fact.fact_id for fact in series}
            if ids - rendered_ids:
                sentences.append(_render_series(series, as_of=as_of, registry=registry))
                rendered_ids.update(ids)
        return "\n\n".join(sentences)

    def render_reasoning_blocks(key, blocks):
        result = []
        claims = []
        prose = []
        explicit = []
        missing_indicators = []
        anchors = []
        for code, primary in requirements.get(key, ()):
            fact = registry.get(primary)
            if fact:
                anchors.append(fact)
            if not fact or not _recent(fact, as_of, registry):
                missing_indicators.append(code)
        for block in blocks:
            kind = block["type"]
            if kind == "missing_data":
                continue
            if kind == "claim":
                claim = block["claim"]
                supporting = [all_facts[item] for item in claim["supporting_fact_ids"]]
                if claim["claim_type"] in economic_claims.FACT_TYPES:
                    text = render_fact(supporting[0], as_of=as_of, registry=registry, professional=True)
                    explicit.extend(supporting)
                else:
                    text = claim["text"]
                    prose.append((claim, supporting))
                claims.append({**claim, "text": text})
            else:
                ids = block["fact_ids"] if kind == "comparison" else [block["fact_id"]]
                explicit.extend(all_facts[item] for item in ids)
        if key in section_domains:
            eligible = {item for item, domain in domains.items() if domain in section_domains[key]}
        elif key == "5":
            eligible = domains.keys()
        else:
            eligible = current_facts.keys()
        interpreted = any(claim["claim_type"] in analysis_types and observation_ids(claim) & eligible
                          for claim in claims)
        assessment = None
        if key == "5":
            required_domains = min(2, len(set(domains.values())))
            assessment = next((claim for claim, _ in prose if claim["claim_type"] in assessment_types
                               and required_domains
                               and len({domains[item] for item in observation_ids(claim) & domains.keys()})
                               >= required_domains), None)
            if assessment:
                prose.sort(key=lambda item: item[0] is not assessment)
            interpreted = bool(assessment)
        if key == "4":
            firm_assessments.extend(observation_ids(claim) for claim in claims
                                    if claim["claim_type"] in assessment_types)
        remaining = explicit + anchors
        for claim, supporting in prose:
            keys = {_series_key(fact) for fact in supporting}
            related = [fact for fact in remaining if _series_key(fact) in keys]
            remaining = [fact for fact in remaining if _series_key(fact) not in keys]
            fresh_evidence = all(fact.fact_id not in rendered_ids for fact in supporting)
            references = "" if fresh_evidence and claim["claim_type"] in assessment_types else _references(supporting)
            result.append(economic_claims.render_narrative(claim, references))
            result.append(evidence_text(supporting + related))
        result.append(evidence_text(remaining))
        if missing_indicators:
            result.append("Brak aktualnego odczytu: " + ", ".join(CATALOG[code][0] for code in missing_indicators) + ".")
        accepted_claims.extend(claims)
        area = {"1": "trends", "2": "risks", "4": "firms", "5": "outlook"}.get(key, key)
        coverage[area] = {
            "data_available": bool(eligible), "has_analysis": interpreted, "missing_indicators": missing_indicators,
            "claim_ids": [claim["claim_id"] for claim in claims],
            "scenario_roles": sorted({claim["scenario_role"] for claim in claims if claim["claim_type"] == "SCENARIO"}),
        }
        if area == "outlook":
            coverage[area]["assessment_claim_id"] = assessment["claim_id"] if assessment else None
        return "\n\n".join(filter(None, result))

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
        if version == REASONING_VERSION:
            return render_reasoning_blocks(key, blocks)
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
            if kind == "analysis" and version == LIVE_VERSION:
                sentences = []
                for analysis_id in block["analysis_ids"]:
                    if analysis_id not in rendered_claims:
                        sentences.append(approved[analysis_id].text)
                        rendered_claims.add(analysis_id)
                if sentences:
                    result.append(" ".join(sentences))
            elif kind == "analysis" and professional:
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

    rendered = {}
    for key in ("1", "2", "3", "4", "5"):
        if key != "3":
            rendered[key] = render_blocks(key, sections[key])
            continue
        subsections = []
        for subsection, label in SECTION_NAMES.items():
            contents = render_blocks(subsection, sections[key][subsection])
            if version == REASONING_VERSION:
                subsections.append(f"### {label}\n\n{contents}")
            else:
                subsections.append(f"- **{label}:** {contents}")
        rendered[key] = "\n\n".join(subsections)
    if professional and history:
        rendered["1"] += "\n\n### Kontekst historyczny\n" + "\n".join(
            "- " + render_fact(fact, as_of=as_of, registry=registry, professional=True)
            for fact in history.values()
        )
    if version == LIVE_VERSION:
        status = "COMPLETE" if rendered_claims else "INCOMPLETE" if approved else "NO_SUPPORTED_ANALYSIS"
        if analysis_metadata is not None:
            analysis_metadata["analysis_status"] = status
        if status == "INCOMPLETE":
            rendered["5"] += "\n\nAnaliza niekompletna. Model nie wybrał żadnego z dopuszczonych wniosków."
    if version == REASONING_VERSION:
        outlook = coverage["outlook"]
        roles = outlook["scenario_roles"]
        missing = []
        if not outlook["has_analysis"]:
            missing.append("syntetycznej oceny przed scenariuszami")
        if "BASELINE" not in roles:
            missing.append("scenariusza bazowego")
        if "ALTERNATIVE" not in roles:
            missing.append("scenariusza alternatywnego")
        area_labels = {"trends": "trendów", "risks": "ryzyk", "credits": "kredytów",
                       "prices": "cen", "employment": "rynku pracy", "firms": "firm"}
        for area, label in area_labels.items():
            if coverage[area]["data_available"] and not coverage[area]["has_analysis"]:
                missing.append(f"analizy {label} na podstawie dostępnych danych")
        latest_fx = {}
        for item, domain in domains.items():
            if domain == "fx":
                fact = registry[item]
                code = fact.indicator_code
                latest_fx[code] = max(latest_fx.get(code, fact.period_end), fact.period_end)
        fx_coverage = {}
        for series in _series_groups(registry.values()):
            latest = series[-1]
            code = latest.indicator_code
            if latest.fact_id not in current_facts or latest.period_end != latest_fx.get(code):
                continue
            comparable = {item.fact_id for item in series[:-1]
                          if not _comparison_failure(item, latest, consecutive=False)}
            if comparable:
                fx_coverage[code] = fx_coverage.get(code, False) or any(
                    latest.fact_id in ids and comparable.intersection(ids) for ids in firm_assessments
                )
        coverage["firms"]["fx_comparisons"] = fx_coverage
        if not all(fx_coverage.values()):
            missing.append("interpretacji dostępnych porównań walutowych")
        if analysis_metadata is not None:
            analysis_metadata.update(analysis_status="INCOMPLETE" if missing else "COMPLETE",
                                     fact_integrity_status="VALIDATED_WITH_OMISSIONS" if warnings else "VALIDATED",
                                     economic_claims=accepted_claims, analysis_coverage=coverage)
        if missing:
            rendered["5"] += "\n\nAnaliza niekompletna. W raporcie brakuje " + ", ".join(missing) + "."
    if version == LIVE_VERSION and not rendered["2"]:
        rendered["2"] = "W tej sekcji nie przedstawiono zatwierdzonych wniosków o ryzyku."
    elif version == REASONING_VERSION and not rendered["2"]:
        rendered["2"] = (
            "Model nie przedstawił odrębnej oceny ryzyka dla dostępnych odczytów."
            if coverage["risks"]["data_available"] else "Brak aktualnych odczytów do oceny ryzyka."
        )
    elif professional and not rendered["2"]:
        rendered["2"] = "Dostępne odczyty nie uzasadniają odrębnego wniosku o ryzyku w tej analizie."
    return rendered
