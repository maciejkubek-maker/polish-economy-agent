"""Structural checks for economic reasoning and its provenance."""

import re


FACT_TYPES = {"FACT", "DERIVED_FACT"}
CLAIM_TYPES = (
    "FACT", "DERIVED_FACT", "INFERENCE", "INTERPRETATION", "ASSUMPTION",
    "HYPOTHESIS", "SCENARIO", "FORECAST", "LIMITATION",
)
UNCERTAINTIES = ("LOW", "MEDIUM", "HIGH")
SCENARIO_ROLES = ("BASELINE", "ALTERNATIVE")
FIELDS = (
    "claim_id", "claim_type", "text", "supporting_fact_ids", "supporting_source_ids",
    "assumptions", "uncertainty", "reason_for_uncertainty", "time_horizon",
    "verification_conditions", "scenario_role",
)
LABELS = dict(zip(CLAIM_TYPES, (
    "Fakt", "Fakt pochodny", "Wniosek", "Interpretacja", "Założenie",
    "Hipoteza", "Scenariusz", "Prognoza", "Ograniczenie",
)))


def sources_for(fact, registry):
    return {registry[item].source_id for item in fact.input_ids} if fact.input_ids else {fact.source_id}


_CLAIM_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_MONTH = (
    r"stycz(?:eń|nia|niu|niem)|lut(?:y|ego|emu|ym)|mar(?:zec|ca|cu|cem)|kwiet(?:ień|nia|niu|niem)|"
    r"maj(?:a|u|em)?|czer(?:wiec|wca|wcu|wcem)|lip(?:iec|ca|cu|cem)|sierp(?:ień|nia|niu|niem)|"
    r"wrze(?:sień|śnia|śniu|śniem)|paździer(?:nik|nika|niku|nikiem)|listopad(?:a|zie|em)?|"
    r"grud(?:zień|nia|niu|niem)"
)
_CALENDAR_PERIOD = re.compile(
    rf"\b(?:{_MONTH}|(?:IV|III|II|I|[1-4])\.? +(?:kwartał(?:u|em)?|kwartale|kw\.))"
    r" +[12][0-9]{3}\b", re.IGNORECASE,
)
_MONTH_GENITIVE = (
    "stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
    "lipca", "sierpnia", "września", "października", "listopada", "grudnia",
)
_DAY = r"0?[1-9]|[12][0-9]|3[01]"
_MONTH_DAY = "|".join(_MONTH_GENITIVE)
_YEAR = r"[12][0-9]{3}"
_DAILY_PERIOD = re.compile(rf"\b({_DAY}) +({_MONTH_DAY}) +({_YEAR})\b", re.IGNORECASE)
_DAILY_RANGE = re.compile(
    rf"\b(?P<start_day>{_DAY})(?: +(?P<start_month>{_MONTH_DAY})(?: +(?P<start_year>{_YEAR}))?)?"
    rf"(?: +do +| *[-–—] *)(?P<end_day>{_DAY}) +(?P<end_month>{_MONTH_DAY}) +(?P<end_year>{_YEAR})\b",
    re.IGNORECASE,
)
_YEAR_START = re.compile(r"\bpoczątku +([12][0-9]{3})\b", re.IGNORECASE)
_HORIZON_DURATION = re.compile(
    r"\b[1-9][0-9]{0,2} +(?:dni|tydzień|tygodnie|tygodni|miesiąc|miesiące|miesięcy|"
    r"kwartał|kwartały|kwartałów|rok|lata|lat)\b", re.IGNORECASE,
)
_FORBIDDEN_MARKUP = re.compile(r"[<>\[\]*`]|https?://", re.IGNORECASE)
_PERCENTAGE = re.compile(r"[%‰‱]|\b(?:procent(?:a|ach|ami|em|om|ów|y)?\b|proc\.)", re.IGNORECASE)


def _plain_error(value, *, horizon=False, supporting=()):
    if not isinstance(value, str) or not 0 < len(value) <= 1200 or value != value.strip() or not value.isprintable():
        return "invalid_plain_text"
    if _FORBIDDEN_MARKUP.search(value):
        return "markup_url_or_citation"
    if _PERCENTAGE.search(value):
        return "percentage_expression"
    # Mask recognized periods only for validation. The claim retains the original text.
    remaining = value
    if supporting:
        days = {(fact.period_start.year, fact.period_start.month, fact.period_start.day)
                for fact in supporting if fact.frequency == "DAILY" and fact.period_start == fact.period_end}
        year_starts = {fact.period_start.year for fact in supporting
                       if fact.frequency == "MONTHLY" and fact.period_start.month == 1}
        def day(year, month, number):
            return int(year), _MONTH_GENITIVE.index(month.lower()) + 1, int(number)

        def mask_range(match):
            start = day(match["start_year"] or match["end_year"],
                        match["start_month"] or match["end_month"], match["start_day"])
            end = day(match["end_year"], match["end_month"], match["end_day"])
            # Keep a numeric token when a range fails so its parts cannot pass independently.
            return " " if start <= end and start in days and end in days else "0"

        remaining = _DAILY_RANGE.sub(mask_range, remaining)
        remaining = _DAILY_PERIOD.sub(
            lambda match: " " if day(match[3], match[2], match[1]) in days else match[0],
            remaining,
        )
        remaining = _YEAR_START.sub(lambda match: " " if int(match[1]) in year_starts else match[0], remaining)
    remaining = _CALENDAR_PERIOD.sub(" ", remaining)
    if horizon:
        remaining = _HORIZON_DURATION.sub(" ", remaining)
    if any(char.isnumeric() for char in remaining):
        return "number_outside_calendar_period"
    return None


def _list_of(value, check):
    return isinstance(value, list) and all(check(item) for item in value)


def claim_identifier(claim):
    value = claim.get("claim_id") if isinstance(claim, dict) else None
    return value if isinstance(value, str) and _CLAIM_ID.fullmatch(value) else None


def rejection(condition, field, reason, **details):
    return {"condition": condition, "field": field, "reason": reason, **details}


def claim_error(claim, registry, derived, seen):
    """Return structured diagnostics for a single claim's contract violation."""
    if not isinstance(claim, dict) or claim.keys() != set(FIELDS):
        return rejection("claim_shape", "claim", "unexpected_claim_fields")
    claim_id = claim_identifier(claim)
    if claim_id is None or claim_id in seen:
        return rejection("unique_claim_id", "claim_id", "invalid_id" if claim_id is None else "duplicate_id")
    kind = claim["claim_type"]
    if kind not in CLAIM_TYPES:
        return rejection("claim_type", "claim_type", "unsupported_type")
    facts = registry | derived
    ids, sources = claim["supporting_fact_ids"], claim["supporting_source_ids"]
    if not _list_of(ids, lambda item: isinstance(item, str) and item in facts) or len(set(ids)) != len(ids):
        return rejection("known_fact_ids", "supporting_fact_ids", "invalid_unknown_or_duplicate_fact_ids")
    expected_sources = {source for item in ids for source in sources_for(facts[item], registry)}
    if (not _list_of(sources, lambda item: isinstance(item, str) and item in expected_sources)
            or len(sources) != len(expected_sources) or set(sources) != expected_sources):
        return rejection("matching_source_ids", "supporting_source_ids", "source_ids_do_not_match_fact_provenance")
    text, assumptions, checks = (claim[key] for key in ("text", "assumptions", "verification_conditions"))
    uncertainty, reason, horizon, role = (
        claim[key] for key in ("uncertainty", "reason_for_uncertainty", "time_horizon", "scenario_role")
    )
    if kind in FACT_TYPES:
        allowed = registry if kind == "FACT" else derived
        if len(ids) != 1 or ids[0] not in allowed:
            return rejection("canonical_fact_only", "supporting_fact_ids", "requires_one_fact_of_matching_type")
        if text is not None:
            return rejection("canonical_fact_only", "text", "fact_text_generated_from_registry")
        for field in ("uncertainty", "reason_for_uncertainty", "time_horizon", "scenario_role",
                      "assumptions", "verification_conditions"):
            empty = [] if field in ("assumptions", "verification_conditions") else None
            if claim[field] != empty:
                return rejection("factual_metadata", field, "requires_empty_factual_metadata")
        return None
    if not ids and kind != "LIMITATION":
        return rejection("missing_evidence", "supporting_fact_ids", "requires_verified_fact")
    if error := _plain_error(text, supporting=[registry[item] for item in ids if item in registry]):
        return rejection("invalid_narrative", "text", error)
    for field, entries in (("assumptions", assumptions), ("verification_conditions", checks)):
        if not isinstance(entries, list) or len(entries) > 12:
            return rejection("invalid_narrative", field, "invalid_text_list")
        for index, entry in enumerate(entries):
            if error := _plain_error(entry):
                return rejection("invalid_narrative", field, error, item_index=index)
    if uncertainty not in UNCERTAINTIES:
        return rejection("qualitative_uncertainty", "uncertainty", "requires_qualitative_level")
    if error := _plain_error(reason):
        return rejection("qualitative_uncertainty", "reason_for_uncertainty", error)
    if horizon is not None and (error := _plain_error(horizon, horizon=True)):
        return rejection("invalid_horizon", "time_horizon", error)
    if kind in ("SCENARIO", "FORECAST", "HYPOTHESIS"):
        missing = [field for field in ("assumptions", "verification_conditions", "time_horizon") if not claim[field]]
        if missing:
            return rejection("missing_conditional_metadata", missing[0], "requires_conditional_metadata",
                             missing_fields=missing)
    if (role not in SCENARIO_ROLES if kind == "SCENARIO" else role is not None):
        return rejection("scenario_role", "scenario_role", "role_inconsistent_with_claim_type")
    return None


def render_narrative(claim, references):
    kind = claim["claim_type"]
    conditional = kind in ("HYPOTHESIS", "SCENARIO", "FORECAST")
    prefix = ""
    if conditional:
        label = LABELS[kind]
        if claim["scenario_role"]:
            label += " bazowy" if claim["scenario_role"] == "BASELINE" else " alternatywny"
        if not re.match(rf"{re.escape(label)}\b", claim["text"], re.IGNORECASE):
            prefix = f"**{label}.** "
    parts = [" ".join(filter(None, (prefix + claim["text"], references)))]
    if conditional:
        parts.append(f"**Co ogranicza ocenę?** {claim['reason_for_uncertainty']}")
    if claim["time_horizon"]:
        parts.append(f"**Horyzont.** {claim['time_horizon']}")
    for field, caption in (("assumptions", "Założenia"), ("verification_conditions", "Warunki weryfikacji")):
        if claim[field]:
            items = "\n".join(f"- {item}" for item in claim[field])
            parts.append(f"**{caption}**\n\n{items}")
    return "\n\n".join(parts)
