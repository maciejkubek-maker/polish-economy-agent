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
UNCERTAINTY_LABELS = dict(zip(UNCERTAINTIES, ("niska", "umiarkowana", "wysoka")))


def sources_for(fact, registry):
    return {registry[item].source_id for item in fact.input_ids} if fact.input_ids else {fact.source_id}


def _plain(value, *, horizon=False):
    return (
        isinstance(value, str) and 0 < len(value) <= 1200 and value == value.strip()
        and value.isprintable() and not re.search(r"[%<>\[\]*`]|\bprocent(?:a|ów|y)?\b|https?://", value, re.I)
        and (horizon or not any(char.isnumeric() for char in value))
    )


def _list_of(value, check):
    return isinstance(value, list) and len(value) <= 12 and all(check(item) for item in value)


def claim_error(claim, registry, derived, seen):
    """Return a rejection reason for a single claim, without assessing prose semantics."""
    if not isinstance(claim, dict) or claim.keys() != set(FIELDS):
        return "claim_shape"
    claim_id = claim["claim_id"]
    if not isinstance(claim_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", claim_id) or claim_id in seen:
        return "unique_claim_id"
    kind = claim["claim_type"]
    if kind not in CLAIM_TYPES:
        return "claim_type"
    facts = registry | derived
    ids, sources = claim["supporting_fact_ids"], claim["supporting_source_ids"]
    if not _list_of(ids, lambda item: isinstance(item, str) and item in facts) or len(set(ids)) != len(ids):
        return "known_fact_ids"
    expected_sources = set().union(*(sources_for(facts[item], registry) for item in ids))
    if (not _list_of(sources, lambda item: isinstance(item, str) and item in expected_sources)
            or len(sources) != len(expected_sources) or set(sources) != expected_sources):
        return "matching_source_ids"
    text, assumptions, checks = (claim[key] for key in ("text", "assumptions", "verification_conditions"))
    uncertainty, reason, horizon, role = (
        claim[key] for key in ("uncertainty", "reason_for_uncertainty", "time_horizon", "scenario_role")
    )
    if kind in FACT_TYPES:
        allowed = registry if kind == "FACT" else derived
        if len(ids) != 1 or ids[0] not in allowed or text is not None:
            return "canonical_fact_only"
        if any(value is not None for value in (uncertainty, reason, horizon, role)) or assumptions != [] or checks != []:
            return "factual_metadata"
        return None
    if not ids and kind != "LIMITATION":
        return "missing_evidence"
    if not (_plain(text) and _list_of(assumptions, _plain) and _list_of(checks, _plain)):
        return "invalid_narrative"
    if uncertainty not in UNCERTAINTIES or not _plain(reason):
        return "qualitative_uncertainty"
    if horizon is not None and not _plain(horizon, horizon=True):
        return "invalid_horizon"
    if kind in ("SCENARIO", "FORECAST", "HYPOTHESIS") and (
        not assumptions or not checks or not horizon
    ):
        return "missing_conditional_metadata"
    if (role not in SCENARIO_ROLES if kind == "SCENARIO" else role is not None):
        return "scenario_role"
    return None


def render_narrative(claim, references):
    label = LABELS[claim["claim_type"]]
    if claim["scenario_role"]:
        label += " bazowy" if claim["scenario_role"] == "BASELINE" else " alternatywny"
    parts = [f"**{label}.** {claim['text']} {references}".strip()]
    parts.append(f"Niepewność {UNCERTAINTY_LABELS[claim['uncertainty']]} — {claim['reason_for_uncertainty']}")
    for field, caption in (("assumptions", "Założenia"), ("verification_conditions", "Warunki weryfikacji")):
        if claim[field]:
            parts.append(f"{caption} — " + " / ".join(claim[field]))
    if claim["time_horizon"]:
        parts.append(f"Horyzont — {claim['time_horizon']}")
    return "  \n".join(parts)
