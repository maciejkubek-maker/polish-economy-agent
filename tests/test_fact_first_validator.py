from datetime import date
from decimal import Decimal
from html import unescape
import json
import os
import random

import pytest
from langchain_core.runnables import RunnableLambda

import config
from modules import fact_first as ff
from modules import economic_claims
from modules import evaluator as evaluator_module
from modules.connectors.base import MacroObservation, RawEvidence
from modules.diagnostics import PipelineDiagnostics
from modules.evaluator import EconomyEvaluator
from modules.pipeline_v2 import MacroPipelineV2
from modules.replay_validator import replay_snapshot
from modules.report_indicator_policy import ReportIndicatorPolicy
from modules.storage_v2 import SQLiteV2Storage

RUN = "RUN_0bebdc88da89"
AS_OF = date(2026, 12, 6)
RAW_FACTS = {
    "GDP": ("PL_GDP_QOQ", "0.8", "2026-07-01", "2026-09-30", "QUARTERLY", "SRC_EUROSTAT", "https://ec.europa.eu/eurostat/gdp"),
    "GDP_YOY": ("PL_GDP_YOY", "2.6", "2026-07-01", "2026-09-30", "QUARTERLY", "SRC_EUROSTAT", "https://ec.europa.eu/eurostat/gdp"),
    "UNEMP": ("PL_UNEMPLOYMENT_REGISTERED_RATE", "5.8", "2026-10-01", "2026-10-31", "MONTHLY", "SRC_GUS_DBW", "https://api-dbw.stat.gov.pl/unemployment"),
    "CPI": ("PL_CPI_YOY", "3.7", "2026-10-01", "2026-10-31", "MONTHLY", "SRC_GUS_DBW", "https://api-dbw.stat.gov.pl/cpi"),
    "CPI_PREVIOUS": ("PL_CPI_YOY", "3.2", "2026-09-01", "2026-09-30", "MONTHLY", "SRC_GUS_DBW", "https://api-dbw.stat.gov.pl/cpi"),
    "HICP": ("PL_HICP_YOY", "3.7", "2026-10-01", "2026-10-31", "MONTHLY", "SRC_EUROSTAT", "https://ec.europa.eu/eurostat/hicp"),
    "NBP": ("PL_NBP_REFERENCE_RATE", "4.00", "2026-10-05", "2026-10-05", "IRREGULAR", "SRC_NBP", "https://static.nbp.pl/rates"),
}
EXTRA_ACCEPTANCE_FACTS = {
    "LFS": ("PL_UNEMPLOYMENT_LFS_RATE", "3.4", "2026-10-01", "2026-10-31", "MONTHLY", "SRC_EUROSTAT", "https://ec.europa.eu/eurostat/lfs"),
    "EUR": ("PL_FX_EUR_PLN", "4.2942", "2026-10-30", "2026-10-30", "DAILY", "SRC_NBP", "https://api.nbp.pl/api/exchangerates/rates/A/EUR/2026-10-30/"),
    "USD": ("PL_FX_USD_PLN", "3.9241", "2026-10-30", "2026-10-30", "DAILY", "SRC_NBP", "https://api.nbp.pl/api/exchangerates/rates/A/USD/2026-10-30/"),
}


def observations(*ids):
    rows = []
    for key in ids or RAW_FACTS:
        code, amount, start, end, frequency, source, url = (RAW_FACTS | EXTRA_ACCEPTANCE_FACTS)[key]
        rows.append({
            "observation_id": key, "indicator_code": code, "value_decimal": amount,
            "period_start": start, "period_end": end, "frequency": frequency, "source_id": source,
            "source_url": url, "evidence_id": f"EVI_{key}", "unit_code": ff.CATALOG[code][1], "status": "VERIFIED",
            "country_code": "PL", "run_id": RUN, "revision_type": "FINAL",
        })
    return rows


def make_candidate(*blocks):
    return json.dumps({
        "version": ff.VERSION, "sections": {
            "1": [], "2": list(blocks), "3": {"credits": [], "prices": [], "employment": []},
            "4": list(blocks), "5": [],
        },
    })


def professional_candidate(*claims):
    block = {"type": "analysis", "claims": list(claims)}
    return json.dumps({
        "version": ff.PROFESSIONAL_VERSION,
        "sections": {"1": [], "2": [block], "3": {"credits": [], "prices": [], "employment": []},
                     "4": [], "5": []},
    })


def live_candidate(*blocks, scope="2"):
    sections = {"1": [], "2": [], "3": {"credits": [], "prices": [], "employment": []}, "4": [], "5": []}
    if scope.startswith("3."):
        sections["3"][scope[2:]] = list(blocks)
    else:
        sections[scope] = list(blocks)
    return json.dumps({
        "version": ff.LIVE_VERSION,
        "sections": sections,
    })


def snapshot(candidate, rows=None, citations=None):
    rows = observations() if rows is None else rows
    return {
        "observations": rows, "citations": ff.build_fact_citations(rows) if citations is None else citations,
        "as_of": AS_OF.isoformat(), "version": ff.VERSION, "run_id": RUN, "candidate": candidate,
    }


def economic_claim(kind="INTERPRETATION", **changes):
    return {
        "claim_id": "prices", "claim_type": kind,
        "text": "Uporczywa inflacja może ograniczać siłę nabywczą przy sztywnych dochodach.",
        "supporting_fact_ids": ["CPI"], "supporting_source_ids": ["SRC_GUS_DBW"],
        "assumptions": [], "uncertainty": "MEDIUM",
        "reason_for_uncertainty": "Koszyki wydatków gospodarstw są zróżnicowane.",
        "time_horizon": None, "verification_conditions": [], "scenario_role": None,
        **changes,
    }


def reasoning_candidate(*claims, extra_blocks=()):
    data = json.loads(live_candidate(scope="1"))
    data["version"] = ff.REASONING_VERSION
    data["sections"]["1"] = [{"type": "claim", "claim": claim} for claim in claims] + list(extra_blocks)
    return json.dumps(data)


@pytest.mark.parametrize(("changes", "condition"), [
    ({"claim_type": "FACT"}, "canonical_fact_only"),
    ({"claim_type": "DERIVED_FACT", "text": None}, "canonical_fact_only"),
    ({"claim_type": "SCENARIO", "assumptions": ["Stałe dochody"], "time_horizon": "Kolejny kwartał",
      "verification_conditions": ["Sprawdź CPI"]}, "scenario_role"),
    ({"claim_type": "FORECAST"}, "missing_conditional_metadata"),
    ({"claim_type": "FORECAST", "supporting_fact_ids": [], "supporting_source_ids": []}, "missing_evidence"),
    ({"claim_type": "HYPOTHESIS", "supporting_source_ids": ["SRC_NBP"]}, "matching_source_ids"),
    ({"text": "Inflacja spadnie z prawdopodobieństwem 80%"}, "invalid_narrative"),
    ({"text": "<script>alert('a')</script>"}, "invalid_narrative"),
    ({"text": "Fałszywy przypis [99]"}, "invalid_narrative"),
])
def test_v6_omits_invalid_claim_but_preserves_report(changes, condition):
    rows = observations("CPI")
    candidate = reasoning_candidate(
        economic_claim(**changes), economic_claim(claim_id="valid", text="Presja na domowe budżety jest możliwa."),
    )
    warnings = []
    rendered = replay_snapshot({**snapshot(candidate, rows), "version": ff.REASONING_VERSION}, warnings=warnings)
    assert [warning["condition"] for warning in warnings] == [condition]
    assert "Presja na domowe budżety" in rendered["1"]
    assert "Uporczywa inflacja" not in rendered["1"]


def test_v6_calendar_periods_preserve_run_12bc7794a868_verification_conditions():
    baseline = [
        "PKB kw/kw za IV kwartał 2026 pozostaje dodatni; wynik niedodatni podważy wariant.",
        "HICP r/r za listopad i grudzień 2026 nie przekracza odczytu z października 2026; ponowny trwały wzrost podważy wariant.",
        "Miesięczna stopa bezrobocia BAEL za listopad i grudzień 2026 pozostaje bliska odczytowi z października 2026; wyraźny wzrost w obu miesiącach podważy wariant.",
    ]
    alternative = [
        "PKB kw/kw za IV kwartał 2026 jest niedodatni lub niższy od odczytu za III kwartał 2026; ponowne przyspieszenie podważy wariant.",
        "Miesięczna stopa bezrobocia BAEL za listopad i grudzień 2026 rośnie ponad odczyt z października 2026; stabilizacja podważy wariant.",
        "HICP r/r za listopad i grudzień 2026 nie spada poniżej odczytu z października 2026; dalszy spadek podważy wariant.",
    ]
    scenario = {
        "assumptions": ["Popyt krajowy pozostaje stabilny."],
        "time_horizon": "Kolejne miesiące i następny kwartał po ostatnich odczytach",
    }
    data = snapshot(reasoning_candidate(
        economic_claim(text="Odczyt z października 2026 może wskazywać na presję cenową."),
        economic_claim("SCENARIO", claim_id="c13", scenario_role="BASELINE", verification_conditions=baseline, **scenario),
        economic_claim("SCENARIO", claim_id="c14", scenario_role="ALTERNATIVE", verification_conditions=alternative, **scenario),
    ), observations("CPI"))
    warnings, metadata = [], {}
    rendered = replay_snapshot({**data, "version": ff.REASONING_VERSION}, warnings=warnings, analysis_metadata=metadata)
    assert warnings == [] and metadata["fact_integrity_status"] == "VALIDATED"
    assert metadata["analysis_status"] == "INCOMPLETE"  # Scenarios outside the outlook do not cover it.
    assert [claim["claim_id"] for claim in metadata["economic_claims"]] == ["prices", "c13", "c14"]
    assert "Odczyt z października 2026" in rendered["1"]
    assert all(condition in rendered["1"] for condition in baseline + alternative)


@pytest.mark.parametrize(("field", "payload", "reason"), [
    ("verification_conditions", "W grudniu 2026 CPI wyniesie 3,1%", "percentage_expression"),
    ("verification_conditions", "Szansa na spadek PKB to osiemdziesiąt procent", "percentage_expression"),
    ("verification_conditions", "PKB za IV kwartał 2026 wyniesie 42", "number_outside_calendar_period"),
    ("verification_conditions", "Porównaj z odczytem z 2026", "number_outside_calendar_period"),
    ("verification_conditions", "PKB za IV kwartał 2026 [99]", "markup_url_or_citation"),
    ("verification_conditions", "W listopadzie 2026 <img src=x onerror=alert()>", "markup_url_or_citation"),
    ("time_horizon", "PKB wyniesie 42 w grudniu 2026", "number_outside_calendar_period"),
])
def test_v6_calendar_fails_closed_and_diagnoses_exact_field(field, payload, reason):
    scenario = {
        "assumptions": ["Popyt krajowy pozostaje stabilny."],
        "verification_conditions": ["Porównaj z odczytem z października 2026."],
        "time_horizon": "3 miesiące",
    }
    bad = {**scenario, field: [payload] if field == "verification_conditions" else payload}
    data = snapshot(reasoning_candidate(
        economic_claim(),
        economic_claim("SCENARIO", claim_id="c13", scenario_role="BASELINE", **scenario),
        economic_claim("SCENARIO", claim_id="c14", scenario_role="ALTERNATIVE", **bad),
    ), observations("CPI"))
    warnings = []
    rendered = replay_snapshot({**data, "version": ff.REASONING_VERSION}, warnings=warnings)
    assert len(warnings) == 1
    warning = warnings[0]
    assert (warning["claim_id"], warning["field"], warning["reason"]) == ("c14", field, reason)
    if field == "verification_conditions":
        assert warning["item_index"] == 0
    assert payload not in rendered["1"]
    assert "3 miesiące" in rendered["1"]
    assert "scenariusza alternatywnego" in rendered["5"]


def test_v6_rejects_noncomparable_series_and_requires_all_derived_sources():
    rows = observations("CPI", "HICP", "NBP")
    rows[-1]["is_current_table"] = True
    derived_id = "DERIVED_PL_REAL_INTEREST_RATE"
    claim = economic_claim(
        "DERIVED_FACT", text=None, uncertainty=None, reason_for_uncertainty=None,
        supporting_fact_ids=[derived_id], supporting_source_ids=["SRC_GUS_DBW", "SRC_NBP"],
    )
    warnings = []
    metadata = {}
    data = snapshot(reasoning_candidate(
        claim, {**claim, "claim_id": "wrong", "supporting_source_ids": ["SRC_NBP"]},
        extra_blocks=[{"type": "comparison", "fact_ids": ["CPI", "HICP"]}],
    ), rows)
    rendered = replay_snapshot({**data, "version": ff.REASONING_VERSION}, warnings=warnings, analysis_metadata=metadata)
    assert "0,30 p.p." in rendered["1"]
    assert [warning["condition"] for warning in warnings] == ["matching_source_ids", "same_indicator_code"]
    assert [claim["claim_id"] for claim in metadata["economic_claims"]] == ["prices"]


@pytest.mark.parametrize(("new_value", "direction", "delta", "phrase"), [
    ("3.5", "UP", "0.3", "wzrósł o 0,3 p.p."),
    ("3.0", "DOWN", "-0.2", "spadł o 0,2 p.p."),
    ("3.2", "UNCHANGED", "0.0", "się nie zmienił"),
])
def test_v6_compacts_cpi_dynamics_alongside_inference(new_value, direction, delta, phrase):
    rows = observations("CPI", "CPI_PREVIOUS", "HICP", "GDP", "GDP_YOY", "LFS")
    rows[0]["value_decimal"] = new_value
    metadata = {}
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    series = ff.comparable_series(registry)
    cpi = next(series for series in series if series["indicator_code"] == "PL_CPI_YOY")
    assert cpi["latest_fact_id"] == "CPI" and cpi["historical_fact_ids"] == ["CPI_PREVIOUS"]
    assert [(change["direction"], change["difference"], change["unit_code"]) for change in cpi["changes"]] == [
        (direction, delta, "PP"),
    ]
    assert registry["LFS"].label == "Zharmonizowana stopa bezrobocia Eurostat (Polska)"
    assert all(not item["changes"] for item in series if item is not cpi)
    claim = economic_claim(supporting_fact_ids=["CPI", "CPI_PREVIOUS"])
    candidate = json.loads(reasoning_candidate(
        claim, extra_blocks=[{"type": "comparison", "fact_ids": ["CPI", "CPI_PREVIOUS"]}],
    ))
    candidate["sections"]["1"].reverse()
    rendered = ff.validate_and_render(json.dumps(candidate), registry, {}, {}, as_of=AS_OF,
                                      analysis_metadata=metadata)
    paragraph = rendered["1"]
    assert paragraph.startswith(claim["text"]) and phrase in paragraph
    assert "Interpretacja." not in paragraph and "Niepewność" not in paragraph
    assert "[1]" in paragraph and "[2]" in paragraph
    assert paragraph.count("Inflacja CPI r/r") == 1
    assert metadata["economic_claims"][0] == claim
    assert metadata["analysis_coverage"]["trends"]["has_analysis"]
    assert not metadata["analysis_coverage"]["firms"]["has_analysis"]


def test_v6_distinguishes_gaps_and_different_gus_methodologies():
    rows = observations("CPI", "CPI_PREVIOUS")
    rows[0]["metadata"] = {"gus_dbw_przekroj": 1722}
    rows[1].update(period_start="2026-08-01", period_end="2026-08-31", metadata={"gus_dbw_przekroj": 1722})
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    assert ff.comparable_series(registry)[0]["changes"][0]["consecutive_calendar_periods"] is False
    rows[1].update(period_start="2025-12-01", period_end="2025-12-31", metadata={"gus_dbw_przekroj": 736})
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    assert len(ff.comparable_series(registry)) == 2
    assert all(not item["changes"] for item in ff.comparable_series(registry))


@pytest.mark.parametrize(("claim_id", "section", "text", "period", "unverified"), [
    ("c5", "2",
     "Stabilizacja bezrobocia Eurostatu w ostatnich miesiącach nie usuwa ryzyka dla zatrudnienia: jego stopa wzrosła względem początku 2026. Nie wiadomo jednak, czy oznacza to mniej ofert pracy, ponieważ rejestr nie zawiera danych o wakatach ani zatrudnieniu.",
     "początku 2026", "początku 2025"),
    ("c10", "4",
     "Od grudniowego szczytu widocznego w podanych odczytach kursy EUR/PLN i USD/PLN spadły do 8 grudnia 2026. Dla importerów płacących w euro lub dolarach oznacza to niższy koszt waluty potrzebnej na niezmienioną fakturę, co może wspierać marżę; dla eksporterów otrzymujących te waluty działa odwrotnie. Kilka dziennych notowań nie przesądza o trwałym trendzie ani o faktycznych marżach firm.",
     "8 grudnia 2026", "9 grudnia 2026"),
])
def test_run_d9bcfc79848d_accepts_only_grounded_calendar_references(claim_id, section, text, period, unverified):
    as_of = date(2026, 12, 8)
    if claim_id == "c5":
        latest = {**observations("LFS")[0], "value_decimal": "3.6"}
        rows = [latest, {**latest, "observation_id": "LFS_JAN", "value_decimal": "3.0",
                        "period_start": "2026-01-01", "period_end": "2026-01-31"}]
    else:
        rows = []
        for key, old, new in (("EUR", "4.4490", "4.4382"), ("USD", "4.1175", "4.0913")):
            row = observations(key)[0]
            for day, value in (("04", old), ("08", new)):
                date_text = f"2026-12-{day}"
                rows.append({**row, "observation_id": f"{key}_{day}", "value_decimal": value,
                             "period_start": date_text, "period_end": date_text,
                             "source_url": row["source_url"].replace("2026-10-30", date_text)})
    claim = economic_claim(
        claim_id=claim_id, claim_type="INFERENCE" if claim_id == "c10" else "INTERPRETATION",
        supporting_fact_ids=[row["observation_id"] for row in rows],
        supporting_source_ids=[rows[0]["source_id"]], text=text,
    )
    candidate = json.loads(reasoning_candidate())
    candidate["sections"][section] = [{"type": "claim", "claim": claim}]
    data = {**snapshot("", rows), "version": ff.REASONING_VERSION, "as_of": as_of.isoformat()}
    for narrative in (text, text.replace(period, unverified), text + " Odczyt wyniósł 42."):
        claim["text"] = narrative
        warnings = []
        rendered = replay_snapshot({**data, "candidate": json.dumps(candidate)}, warnings=warnings)
        if narrative == text:
            assert warnings == []
            assert text in rendered[section]
            if claim_id == "c10":
                assert "0,0108 zł (0,24%)" in rendered[section]
                assert "0,0262 zł (0,64%)" in rendered[section]
                assert "złoty umocnił się wobec euro" in rendered[section]
                assert "złoty umocnił się wobec dolara" in rendered[section]
        else:
            assert [(w["claim_id"], w["section"], w["field"], w["reason"]) for w in warnings] == [
                (claim_id, section, "text", "number_outside_calendar_period"),
            ]


@pytest.mark.parametrize(("expression", "valid"), [
    ("Od 2 do 8 grudnia 2026", True),
    ("Od 2–8 grudnia 2026", True),
    ("Od 2 grudnia 2026 do 8 grudnia 2026", True),
    ("Od 8 do 2 grudnia 2026", False),
    ("Od 9 do 8 grudnia 2026", False),
    ("Od 2 do 7 grudnia 2026", False),
    ("Od 31 listopada do 8 grudnia 2026", False),
    ("Od 2 do 8 grudnia 2026 kurs wyniósł 42", False),
])
def test_v6_daily_range_requires_grounded_ordered_endpoints(expression, valid):
    base = observations("EUR")[0]
    rows = [{**base, "observation_id": f"EUR_{day}", "period_start": f"2026-12-{day}",
             "period_end": f"2026-12-{day}", "source_url": base["source_url"].replace("2026-10-30", f"2026-12-{day}")}
            for day in ("02", "08")]
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=date(2026, 12, 8))
    claim = economic_claim(text=f"{expression}.", supporting_fact_ids=list(registry),
                           supporting_source_ids=["SRC_NBP"])
    error = economic_claims.claim_error(claim, registry, {}, set())
    assert error == (None if valid else {
        "condition": "invalid_narrative", "field": "text", "reason": "number_outside_calendar_period",
    })


@pytest.mark.parametrize(("case", "field"), [
    ("valid", None),
    ("duplicate", "supporting_fact_ids"),
    ("unknown", "supporting_fact_ids"),
    ("non_string", "supporting_fact_ids"),
    ("wrong_source", "supporting_source_ids"),
])
def test_v6_many_supporting_facts_still_require_valid_ids_and_sources(case, field):
    base = observations("EUR")[0]
    rows = [{**base, "observation_id": f"EUR_{day:02}", "period_start": f"2026-12-{day:02}",
             "period_end": f"2026-12-{day:02}",
             "source_url": base["source_url"].replace("2026-10-30", f"2026-12-{day:02}")}
            for day in range(1, 15)]
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=date(2026, 12, 14))
    ids = list(registry)
    if case in {"duplicate", "unknown", "non_string"}:
        ids[-1] = {"duplicate": ids[0], "unknown": "UNKNOWN", "non_string": []}[case]
    claim = economic_claim(supporting_fact_ids=ids,
                           supporting_source_ids=["SRC_EUROSTAT"] if case == "wrong_source" else ["SRC_NBP"])
    error = economic_claims.claim_error(claim, registry, {}, set())
    assert (error["field"] if error else None) == field


def test_v6_keeps_distinct_eurostat_datasets_out_of_the_same_series():
    current = observations("HICP")[0]
    current["source_url"] = "https://ec.europa.eu/api/data/teicp000?geo=PL"
    previous = {**current, "observation_id": "HICP_PREVIOUS", "period_start": "2026-09-01",
                "period_end": "2026-09-30", "source_url": "https://ec.europa.eu/api/data/prc_hicp_manr?geo=PL"}
    rows = [current, previous]
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    assert len(ff.comparable_series(registry)) == 2
    warnings = []
    ff.validate_and_render(
        reasoning_candidate(extra_blocks=[{"type": "comparison", "fact_ids": ["HICP", "HICP_PREVIOUS"]}]),
        registry, {}, {}, as_of=AS_OF, warnings=warnings,
    )
    assert [warning["condition"] for warning in warnings] == ["same_methodology"]


@pytest.mark.parametrize(("evidence", "credited"), [
    (["GDP_YOY"], False),
    (["NBP"], True),
    (["DERIVED_PL_REAL_INTEREST_RATE"], True),
])
def test_v6_credits_requires_current_nbp_evidence(evidence, credited):
    rows = observations("GDP_YOY", "NBP", "CPI")
    rows[1]["is_current_table"] = True
    sources = {"GDP_YOY": ["SRC_EUROSTAT"], "NBP": ["SRC_NBP"],
               "DERIVED_PL_REAL_INTEREST_RATE": ["SRC_GUS_DBW", "SRC_NBP"]}
    candidate = json.loads(reasoning_candidate())
    candidate["sections"]["3"]["credits"] = [{"type": "claim", "claim": economic_claim(
        supporting_fact_ids=evidence, supporting_source_ids=sources[evidence[0]],
    )}]
    metadata, warnings = {}, []
    replay_snapshot({**snapshot(json.dumps(candidate), rows), "version": ff.REASONING_VERSION},
                    analysis_metadata=metadata, warnings=warnings)
    assert not warnings
    credits = metadata["analysis_coverage"]["credits"]
    assert credits["data_available"] and credits["has_analysis"] is credited


@pytest.mark.parametrize(("section", "includes_latest", "covered"), [
    ("2", True, False), ("4", False, False), ("4", True, True),
])
def test_v6_fx_coverage_requires_comparable_pair_in_firms(section, includes_latest, covered):
    base = observations("EUR")[0]
    rows = [{**base, "observation_id": f"EUR_{day}", "period_start": f"2026-12-{day}",
             "period_end": f"2026-12-{day}", "source_url": base["source_url"].replace("2026-10-30", f"2026-12-{day}")}
            for day in ("02", "03", "04")]
    candidate = json.loads(reasoning_candidate())
    candidate["sections"][section] = [{"type": "claim", "claim": economic_claim(
        supporting_fact_ids=["EUR_02", "EUR_04" if includes_latest else "EUR_03"],
        supporting_source_ids=["SRC_NBP"],
    )}]
    metadata = {}
    replay_snapshot({**snapshot(json.dumps(candidate), rows), "version": ff.REASONING_VERSION},
                    analysis_metadata=metadata)
    firms = metadata["analysis_coverage"]["firms"]
    assert firms["data_available"] and firms["fx_comparisons"] == {"PL_FX_EUR_PLN": covered}


@pytest.mark.parametrize(("outlook_evidence", "assessment"), [
    (None, None), (["GDP_YOY", "GDP"], None), (["GDP_YOY", "CPI"], "verdict"),
])
def test_v6_outlook_requires_its_own_multidomain_assessment(outlook_evidence, assessment):
    rows = observations("GDP_YOY", "GDP", "CPI")
    candidate = json.loads(reasoning_candidate(economic_claim(
        claim_id="trends", supporting_fact_ids=["GDP_YOY", "CPI"],
        supporting_source_ids=["SRC_EUROSTAT", "SRC_GUS_DBW"], text="Ocena wcześniejszych trendów.",
    )))
    conditional = {"assumptions": ["Popyt pozostaje stabilny."], "time_horizon": "Kolejny kwartał",
                   "verification_conditions": ["Sprawdź odczyt CPI."]}
    blocks = candidate["sections"]["5"]
    for role in ("BASELINE", "ALTERNATIVE"):
        blocks.append({"type": "claim", "claim": economic_claim(
            "SCENARIO", claim_id=role, scenario_role=role, **conditional,
        )})
    if outlook_evidence:
        blocks.append({"type": "claim", "claim": economic_claim(
            claim_id="verdict", supporting_fact_ids=outlook_evidence, text="Ocena sytuacji gospodarczej.",
            supporting_source_ids=["SRC_EUROSTAT", "SRC_GUS_DBW"] if "CPI" in outlook_evidence else ["SRC_EUROSTAT"],
        )})
    metadata, warnings = {}, []
    rendered = replay_snapshot({**snapshot(json.dumps(candidate), rows), "version": ff.REASONING_VERSION},
                               analysis_metadata=metadata, warnings=warnings)
    assert not warnings and metadata["fact_integrity_status"] == "VALIDATED"
    outlook = metadata["analysis_coverage"]["outlook"]
    assert outlook["assessment_claim_id"] == assessment and outlook["has_analysis"] is bool(assessment)
    assert "Ocena wcześniejszych trendów." in rendered["1"]
    assert "Ocena wcześniejszych trendów." not in rendered["5"]
    if assessment:
        assert rendered["5"].startswith("Ocena sytuacji gospodarczej.")
    else:
        assert metadata["analysis_status"] == "INCOMPLETE"
        assert "syntetycznej oceny przed scenariuszami" in rendered["5"]


def test_run_0bebdc88da89_reconstructed_attribution():
    """Rekonstrukcja odrzuconego przypisania [4]. Pełna odpowiedź GPT jest niedostępna."""
    rows = observations("GDP", "UNEMP")
    citations = ff.build_fact_citations(rows)
    citations[0]["idx"], citations[1]["idx"] = 4, 10
    rendered = replay_snapshot(snapshot(
        make_candidate({"type": "comparison", "fact_ids": ["GDP", "UNEMP"]}), rows, citations,
    ))
    assert "PKB kw/kw Polska: 0,8% [4]" in rendered["2"]
    assert "Stopa bezrobocia rejestrowanego: 5,8% [10]" in rendered["2"]


@pytest.mark.parametrize("ids", [
    ["CPI", "HICP"], ["UNEMP", "NBP"], ["CPI", "UNEMP", "NBP"], ["CPI_PREVIOUS", "CPI"],
])
def test_comparison_preserves_each_observation_and_citation(ids):
    data = snapshot(make_candidate({"type": "comparison", "fact_ids": ids}))
    rendered = replay_snapshot(data)
    expected = [citation for citation in data["citations"] if citation["observation_id"] in ids]
    for citation in expected:
        assert f"{citation['indicator_name']}: {citation['value_decimal'].replace('.', ',')}% [{citation['idx']}]" in rendered["2"]
        assert citation["period_start"] in rendered["2"]
    assert "CPI r/r" in rendered["3"] and "HICP" not in rendered["3"]
    assert "Dynamika PKB r/r" in rendered["1"] and "Dynamika PKB r/r" in rendered["5"]


def test_immutable_registry_and_decimal_derivation():
    rows = observations()
    rows[-1]["is_current_table"] = True
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    with pytest.raises(TypeError):
        registry["unknown"] = registry["NBP"]
    derived = ff.build_derived_facts(registry, as_of=AS_OF)
    key = "DERIVED_PL_REAL_INTEREST_RATE"
    assert derived[key].value_decimal == Decimal("0.30")
    assert derived[key].unit_code == "PP"
    assert derived[key].input_ids == ("NBP", "CPI")
    assert derived[key].citations == registry["NBP"].citations + registry["CPI"].citations
    rendered = replay_snapshot(snapshot(make_candidate({"type": "derived_fact", "fact_id": key})))
    assert "0,30 p.p. [7] [4]" in rendered["2"]
    assert "NBP: 2026-10-05, CPI: 2026-10-01 – 2026-10-31" in rendered["2"]
    block = {"type": "analysis", "fact_ids": [key],
             "text": "Po odjęciu odczytu CPI od stopy referencyjnej wynik jest dodatni."}
    assert "0,30 p.p. [7] [4]" in replay_snapshot(snapshot(make_candidate(block)))["2"]


@pytest.mark.parametrize(("field", "value", "code"), [
    ("observation_id", "OBS_LEGACY", "INVALID_OBSERVATION"),
    ("observation_id", "DERIVED_PL_REAL_INTEREST_RATE", "INVALID_OBSERVATION"),
    ("run_id", "RUN_OLDER", "UNVERIFIED_OBSERVATION"),
    ("status", "CONFLICT", "UNVERIFIED_OBSERVATION"),
    ("unit_code", "PP", "INVALID_UNIT"),
    ("period_start", "2026-10-02", "INVALID_PERIOD"),
    ("period_end", "2027-10-31", "INVALID_PERIOD"),
    ("frequency", "IRREGULAR", "INVALID_PERIOD"),
    ("source_id", "SRC_TAVILY", "INVALID_SOURCE"),
    ("source_id", "SRC_NBP", "INVALID_SOURCE"),
    ("source_url", "https://api-dbw.stat.gov.pl.example.org/cpi", "INVALID_SOURCE"),
    ("value_decimal", "NaN", "INVALID_VALUE"),
])
def test_refuses_untrusted_observations(field, value, code):
    rows = observations("CPI")
    rows[0][field] = value
    with pytest.raises(ff.FactValidationError, match=code):
        replay_snapshot(snapshot(make_candidate({"type": "fact", "fact_id": "CPI"}), rows))


def test_rejects_mismatched_citation_for_same_indicator():
    rows = observations("CPI", "CPI_PREVIOUS")
    citations = ff.build_fact_citations(rows)
    citations[0]["observation_id"], citations[1]["observation_id"] = "CPI_PREVIOUS", "CPI"
    with pytest.raises(ff.FactValidationError, match="INVALID_CITATION"):
        replay_snapshot(snapshot(make_candidate({"type": "fact", "fact_id": "CPI"}), rows, citations))


@pytest.mark.parametrize("text", [
    "Inflacja wyniosła 12%.", "Inflacja wyniosła dwanaście procent.", "Inflacja wyniosła １２％.",
    "Inflacja wyniosła Ⅻ procent.", "Inflacja [1].", "<script>alert('x')</script>",
    "Inflacja trwale spada.", "PKB wzrośnie w następnym okresie.",
    "Dodatnia dynamika PKB wskazuje na wzrost produkcji w ujęciu tego odczytu.",
    "Ujemna inflacja oznacza spadek poziomu cen w ujęciu tego odczytu.",
    "W nowszym okresie odczyt tego wskaźnika jest niższy.",
])
def test_refuses_unsupported_analysis(text):
    with pytest.raises(ff.FactValidationError, match="UNSUPPORTED_ANALYSIS"):
        replay_snapshot(snapshot(make_candidate({"type": "analysis", "fact_ids": ["CPI"], "text": text})))


def test_approved_comparable_change_has_explicit_fact_basis():
    text = "W nowszym okresie odczyt tego wskaźnika jest wyższy."
    block = {"type": "analysis", "fact_ids": ["CPI", "CPI_PREVIOUS"], "text": text}
    assert "Podstawa:" in replay_snapshot(snapshot(make_candidate(block)))["2"]
    block["fact_ids"] = ["CPI", "HICP"]
    with pytest.raises(ff.FactValidationError, match="UNSUPPORTED_ANALYSIS"):
        replay_snapshot(snapshot(make_candidate(block)))


@pytest.mark.parametrize(("text", "ids", "values", "wrong_id"), [
    ("Przy spadku PKB przedsiębiorstwa są narażone na słabszy popyt krajowy.", ("GDP_YOY",), ("-0.8",), "NBP"),
    ("Jeśli oprocentowanie kredytu o zmiennej stopie wzrośnie, przy niezmienionym saldzie wzrośnie jego koszt odsetkowy.", ("NBP",), ("4.00",), "CPI"),
    ("Ceny nadal rosły, ale w nowszym odczycie ich roczna dynamika była niższa.", ("CPI", "CPI_PREVIOUS"), ("3.2", "3.7"), "HICP"),
    ("W nowszym okresie wzrósł udział bezrobotnych zarejestrowanych według metodologii GUS.", ("UNEMP", "UNEMP_PREVIOUS"), ("5.8", "5.5"), "LFS"),
    ("Jeśli złoty osłabnie względem tej waluty, import rozliczany w niej podrożeje w złotych przy niezmienionych cenach dostawcy.", ("EUR",), ("4.29",), "GDP"),
])
def test_extended_analysis_rules_require_matching_economic_evidence(text, ids, values, wrong_id):
    rows = []
    for fact_id, amount in zip(ids, values, strict=True):
        if fact_id == "UNEMP_PREVIOUS":
            row = observations("UNEMP")[0]
            row.update(observation_id=fact_id, period_start="2026-09-01", period_end="2026-09-30")
        else:
            row = observations(fact_id)[0]
        rows.append({**row, "value_decimal": amount})
    rows += observations(wrong_id)
    block = {"type": "analysis", "fact_ids": list(ids), "text": text}
    assert text in replay_snapshot(snapshot(make_candidate(block), rows))["2"]
    block["fact_ids"][0] = wrong_id
    with pytest.raises(ff.FactValidationError, match="UNSUPPORTED_ANALYSIS"):
        replay_snapshot(snapshot(make_candidate(block), rows))


@pytest.mark.parametrize("block", [
    {"type": "fact", "fact_id": "ABSENT"},
    {"type": "fact", "fact_id": "OBS_LEGACY"},
    {"type": "fact", "fact_id": "CPI", "value": "3.7"},
    {"type": "missing_data", "indicator_code": "PL_CPI_YOY"},
])
def test_refuses_invalid_blocks(block):
    with pytest.raises(ff.FactValidationError):
        replay_snapshot(snapshot(make_candidate(block)))


def test_false_missing_data_rejected_in_correct_subsection_and_python_reports_real_gap():
    candidate = json.loads(make_candidate({"type": "fact", "fact_id": "HICP"}))
    candidate["sections"]["3"]["prices"] = [{"type": "missing_data", "indicator_code": "PL_CPI_YOY"}]
    with pytest.raises(ff.FactValidationError, match="FALSE_MISSING_DATA"):
        replay_snapshot(snapshot(json.dumps(candidate)))
    assert "Brak danych w bieżącym przebiegu: Inflacja CPI r/r." in replay_snapshot(
        snapshot(json.dumps(candidate), observations("HICP")),
    )["3"]


@pytest.mark.parametrize("raw", ["{", '{"version": 1, "version": 2}', '{"version": NaN}'])
def test_rejects_invalid_json(raw):
    with pytest.raises(ff.FactValidationError, match="INVALID_JSON"):
        replay_snapshot(snapshot(raw))


def test_legacy_claims_and_model_bibliography_are_rejected():
    candidate = json.loads(make_candidate({"type": "fact", "fact_id": "CPI"}))
    candidate["claims"] = []
    with pytest.raises(ff.FactValidationError, match="INVALID_CONTRACT"):
        replay_snapshot(snapshot(json.dumps(candidate)))
    del candidate["claims"]
    candidate["sections"]["6"] = []
    with pytest.raises(ff.FactValidationError, match="INVALID_SECTIONS"):
        replay_snapshot(snapshot(json.dumps(candidate)))


@pytest.mark.parametrize("old_input", ["CPI", "NBP"])
def test_archival_or_noncomparable_cpi_cannot_be_used_for_real_rate(old_input):
    rows = observations("CPI", "NBP")
    if old_input == "CPI":
        rows[0].update(period_start="2025-12-01", period_end="2025-12-31")
    else:
        rows[1].update(period_start="2026-06-05", period_end="2026-06-05")
    candidate = make_candidate({"type": "derived_fact", "fact_id": "DERIVED_PL_REAL_INTEREST_RATE"})
    with pytest.raises(ff.FactValidationError, match="UNKNOWN_FACT_ID"):
        replay_snapshot(snapshot(candidate, rows))


def test_policy_binds_latest_cpi_to_its_own_citation():
    rows = observations("CPI", "CPI_PREVIOUS")
    plan = ReportIndicatorPolicy.evaluate(rows, ff.build_fact_citations(rows), "06.12.2026")
    cpi = next(entry for entry in plan.core_indicators if entry.indicator_code == "PL_CPI_YOY")
    assert cpi.citation_idx == 1


def test_empty_registry_fails_closed():
    with pytest.raises(ff.FactValidationError, match="NO_VERIFIED_FACTS"):
        ff.build_fact_registry([], [], run_id=RUN, as_of=AS_OF)


def test_reject_snapshot_redacts_and_replays_without_truncating(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-fakekey123456")
    diagnostic = PipelineDiagnostics(tmp_path / "logs")
    candidate = make_candidate({"type": "analysis", "fact_ids": ["CPI"], "text": "x" * 800 + " sk-fakekey123456"})
    path = diagnostic.write_rejected_candidate(RUN, {**snapshot(candidate), "error_code": "UNSUPPORTED_ANALYSIS"})
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "x" * 800 in saved["candidate"]
    assert "sk-fakekey123456" not in saved["candidate"]
    with pytest.raises(ff.FactValidationError, match=saved["error_code"]):
        replay_snapshot(saved)
    accepted = snapshot(make_candidate({"type": "fact", "fact_id": "CPI"}))
    assert replay_snapshot(accepted) == replay_snapshot(json.loads(json.dumps(accepted)))


def pipeline_for_test(tmp_path, monkeypatch, rows=None, *, version=ff.LIVE_VERSION):
    monkeypatch.setattr(config, "OFFLINE_MODE", False)
    evaluator = EconomyEvaluator()
    monkeypatch.setattr(evaluator, "fact_first_version", version)
    for method in ("_evaluate_legacy_from_v2", "_parse_candidate_payload", "_validate_structured_report",
                   "_detect_claim_indicator", "_verify_claim_context_consistency"):
        def unexpected(*args, **kwargs):
            pytest.fail("Legacy evaluator called on production LIVE path")
        monkeypatch.setattr(evaluator, method, unexpected)
    if rows is None:
        rows = observations("CPI")
        monkeypatch.setattr(evaluator, "_run_fact_first_synthesis", lambda country, context: live_candidate(
            {"type": "analysis", "analysis_ids": [context["approved_analyses"]["3.prices"][0]["analysis_id"]]},
            scope="3.prices",
        ))
    evidence = [RawEvidence(
        evidence_id=row["evidence_id"], source_id=row["source_id"], source_url=row["source_url"],
        document_type="API_RESPONSE", content_hash=f"hash-{row['evidence_id']}", payload_text="official fixture",
        status_code=200, retrieved_at_utc="2026-11-02T00:00:00+00:00",
    ) for row in rows]
    saved_observations = [MacroObservation(**{
        field: row[field] for field in ("observation_id", "indicator_code", "value_decimal", "period_start",
                                        "period_end", "frequency", "unit_code", "status", "country_code",
                                        "revision_type", "evidence_id")
    }, publication_date=row.get("publication_date"),
        metadata={"is_current_table": bool(row.get("is_current_table"))}) for row in rows]
    storage = SQLiteV2Storage(db_path=str(tmp_path / "test.db"))
    pipeline = MacroPipelineV2(db=storage, offline_mode=False, evaluator=evaluator, diagnostics_dir=tmp_path / "logs")
    monkeypatch.setattr(pipeline, "fetch_official_data", lambda _: (evidence, saved_observations, [], []))
    monkeypatch.setattr(pipeline, "search_enrichment", lambda *_: [])
    return pipeline, storage


def test_production_live_path_publishes_mocked_fact_first_report(tmp_path, monkeypatch):
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch)
    path = tmp_path / "report.html"
    result = pipeline.run(output_html_path=str(path))
    assert result.success, result.errors
    published = storage.get_latest_report("PL")
    assert published["publication_status"] == "PUBLISHED"
    assert "3,7%" in published["report_markdown"]
    assert "https://api-dbw.stat.gov.pl/cpi" in published["report_markdown"]
    assert "3,7%" in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("with_warning", [False, True])
def test_v6_production_path_uses_one_call_and_archives_claim_metadata(tmp_path, monkeypatch, with_warning):
    rows = observations("CPI", "CPI_PREVIOUS")
    rows[0]["publication_date"] = "2026-11-15"
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch, rows,
                                          version=EconomyEvaluator.fact_first_version)
    calls = []
    candidates = []

    def fake_openai(**kwargs):
        assert kwargs["max_retries"] == 0
        assert kwargs["model_kwargs"]["response_format"]["json_schema"]["name"] == "fact_first_v6"

        def respond(prompt):
            calls.append(prompt)
            context = json.loads(prompt.messages[-1].content.split("Dane do analizy:\n", 1)[1])
            assert context["facts"][0]["source_ids"] == ["SRC_GUS_DBW"]
            assert context["facts"][0]["publication_date"] == "2026-11-15"
            assert "approved_analyses" not in context
            series = context["comparable_series"][0]
            assert series["latest_fact_id"] == "CPI"
            assert series["historical_fact_ids"] == ["CPI_PREVIOUS"]
            assert series["changes"][0]["difference"] == "0.5"
            conditional = {
                "time_horizon": "Kolejny kwartał", "assumptions": ["Dochody nominalne pozostają stabilne."],
                "verification_conditions": ["Sprawdź kolejne odczyty CPI i dynamikę wynagrodzeń."],
            }
            claims = [
                economic_claim(),
                economic_claim("SCENARIO", claim_id="base", scenario_role="BASELINE", **conditional),
                economic_claim("SCENARIO", claim_id="alt", scenario_role="ALTERNATIVE",
                               text="Osłabienie presji cenowej może poprawić siłę nabywczą.", **conditional),
            ]
            if with_warning:
                claims.append(economic_claim("FORECAST", claim_id="unsupported"))
            candidates.append(reasoning_candidate(*claims))
            return candidates[-1]

        return RunnableLambda(respond)

    monkeypatch.setattr(evaluator_module, "ChatOpenAI", fake_openai)
    result = pipeline.run(output_html_path=str(tmp_path / "report.html"))
    assert result.success, result.errors
    assert len(calls) == 1
    published = storage.get_latest_report("PL")
    metadata = json.loads(published["model_metadata_json"])
    assert metadata["analysis_status"] == "INCOMPLETE"
    assert metadata["fact_integrity_status"] == ("VALIDATED_WITH_OMISSIONS" if with_warning else "VALIDATED")
    assert [claim["claim_id"] for claim in metadata["economic_claims"]] == ["prices", "base", "alt"]
    assert [warning["condition"] for warning in metadata["analysis_warnings"]] == (
        ["missing_conditional_metadata"] if with_warning else []
    )
    assert metadata["analysis_coverage"]["prices"]["data_available"]
    assert not metadata["analysis_coverage"]["prices"]["has_analysis"]
    assert "Scenariusz bazowy" in result.report_html and "Scenariusz alternatywny" in result.report_html
    assert "<h3>Kredyty i Raty</h3>" in result.report_html
    assert "<li>Sprawdź kolejne odczyty CPI i dynamikę wynagrodzeń.</li>" in result.report_html
    snapshot_path = tmp_path / "diagnostics" / f"{result.run_id}.json"
    saved = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert saved["candidate"] == candidates[0]
    assert saved["economic_claims"] == metadata["economic_claims"]
    assert saved["status"] == ("ACCEPTED_WITH_WARNINGS" if with_warning else "ACCEPTED")
    replay_path = tmp_path / "replay.html"
    replay_snapshot(saved, html_path=replay_path)
    assert replay_path.read_text(encoding="utf-8") == result.report_html


def test_live_acceptance_publishes_all_nine_facts_and_exact_bibliography(tmp_path, monkeypatch):
    rows = observations("GDP", "GDP_YOY", "UNEMP", "CPI", "HICP", "NBP", "LFS", "EUR", "USD")
    rows[1]["source_url"] += "?metric=yoy"
    for row in rows:
        if row["observation_id"] in ("EUR", "USD"):
            row["period_start"] = row["period_end"] = date.today().isoformat()
        if row["observation_id"] == "NBP":
            row["is_current_table"] = True
    expected_codes = {row["indicator_code"] for row in rows}
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch, rows)
    text = "Jeśli złoty osłabnie względem tej waluty"

    def fake_chat_openai(**kwargs):
        assert kwargs["streaming"] is False
        assert kwargs["model_kwargs"]["response_format"]["type"] == "json_schema"

        def fake_response(prompt):
            context = json.loads(prompt.messages[-1].content.split("\n", 2)[-1])
            assert {fact["indicator_code"] for fact in context["facts"] if not fact["input_ids"]} == expected_codes
            assert "analysis_catalog" not in context
            options = context["approved_analyses"]["2"]
            assert all(item.keys() == {"analysis_id", "text"} for item in options)
            selected = next(item["analysis_id"] for item in options if text in item["text"])
            return live_candidate({"type": "analysis", "analysis_ids": [selected]})

        return RunnableLambda(fake_response)

    monkeypatch.setattr(evaluator_module, "ChatOpenAI", fake_chat_openai)
    monkeypatch.setattr(config, "OPENAI_MODEL", "gpt-6-sol")
    path = tmp_path / "report.html"
    result = pipeline.run(output_html_path=str(path))
    assert result.success, result.errors
    assert {row["indicator_code"] for row in storage.get_latest_verified_observations("PL", run_id=result.run_id)} == expected_codes
    published = storage.get_latest_report("PL")
    assert published["publication_status"] == "PUBLISHED"
    report_body, bibliography = published["report_markdown"].split("## 6. Źródła danych i Metodologia")
    html = unescape(path.read_text(encoding="utf-8"))
    assert text in html and "Brak aktualnego odczytu" not in report_body
    assert len(bibliography.strip().splitlines()) == 9
    for idx, row in enumerate(sorted(rows, key=lambda row: row["indicator_code"]), 1):
        name, unit, _ = ff.CATALOG[row["indicator_code"]]
        decimal = row["value_decimal"].replace(".", ",")
        symbol = ff.SYMBOLS[unit]
        amount = f"{decimal}{'' if symbol == '%' else ' '}{symbol}"
        if row["indicator_code"] in ff.REFERENCES:
            name = "Stopa referencyjna NBP"
        assert f"{name} — {amount}" in report_body
        assert f"{name} — {amount}" in html
        assert f'href="{row["source_url"]}"' in html
        source_line = next(line for line in bibliography.splitlines() if line.startswith(f"[{idx}] "))
        for expected in (name, row["source_url"]):
            assert expected in source_line


def test_professional_analysis_combines_verified_claims_and_deduplicates():
    rows = observations("CPI", "CPI_PREVIOUS", "GDP_YOY")
    rows[0]["value_decimal"], rows[1]["value_decimal"] = "2.9", "3.7"
    first = {"rule": "disinflation", "fact_ids": ["CPI_PREVIOUS", "CPI"]}
    second = {"rule": "gdp_positive", "fact_ids": ["GDP_YOY"]}
    candidate = json.loads(professional_candidate(first, second))
    candidate["sections"]["5"] = candidate["sections"]["2"]
    rendered = replay_snapshot(snapshot(json.dumps(candidate), rows))
    assert "ceny nadal rosną" in rendered["2"] and "0,8 p.p." in rendered["2"]
    assert "Dodatnia dynamika PKB" in rendered["2"]
    assert "Podstawa" not in rendered["2"] and not rendered["5"]
    first["rule"] = "deflation"
    with pytest.raises(ff.FactValidationError, match="UNSUPPORTED_ANALYSIS"):
        replay_snapshot(snapshot(professional_candidate(first, second), rows))


def test_run_805134ce0d12_real_rate_selection_replays_with_exact_diagnostics():
    rows = observations("NBP", "CPI")
    rows[0].update(observation_id="OBS_API_1693543d4a7b", value_decimal="3.75",
                   period_start="2026-03-05", period_end="2026-03-05", is_current_table=True)
    rows[1].update(observation_id="OBS_API_f329eb5a1e57", value_decimal="3.5")
    for row in rows:
        row["run_id"] = "RUN_805134ce0d12"
    ids = [row["observation_id"] for row in rows]
    legacy = json.loads(professional_candidate({"rule": "credit", "fact_ids": ids[:1]}))
    legacy["sections"]["3"]["credits"] = [{"type": "analysis", "claims": [
        {"rule": "credit", "fact_ids": ids[:1]}, {"rule": "real_rate_positive", "fact_ids": ids},
    ]}]
    data = {**snapshot(json.dumps(legacy), rows), "version": ff.PROFESSIONAL_VERSION, "run_id": rows[0]["run_id"]}
    with pytest.raises(ff.FactValidationError) as rejected:
        replay_snapshot(data)
    details = rejected.value.details
    assert (details["section"], details["block_index"], details["claim_index"]) == ("3.credits", 0, 1)
    assert details["rule"] == "real_rate_positive" and details["fact_ids"] == ids
    assert details["condition"] == "requires_derived_real_rate"
    assert [(fact["value_decimal"], fact["period_end"]) for fact in details["facts"]] == [
        ("3.75", "2026-03-05"), ("3.5", "2026-10-31"),
    ]
    registry = ff.build_fact_registry(rows, data["citations"], run_id=data["run_id"], as_of=AS_OF)
    derived = ff.build_derived_facts(registry, as_of=AS_OF)
    rate = derived["DERIVED_PL_REAL_INTEREST_RATE"]
    assert rate.value_decimal == Decimal("0.25")
    assert rate.input_ids == tuple(ids) and rate.citations == (1, 2)
    approved = ff.build_analysis_registry(registry, derived, as_of=AS_OF)
    analysis = next(item for item in approved.values() if item.rule == "real_rate_positive")
    assert analysis.citations == (1, 2)
    candidate = live_candidate({"type": "analysis", "analysis_ids": [analysis.analysis_id]},
                               {"type": "derived_fact", "fact_id": rate.fact_id})
    rendered = replay_snapshot({**data, "version": ff.LIVE_VERSION, "candidate": candidate})
    assert "0,25 p.p. [1] [2]" in rendered["2"]


def test_no_current_cpi_or_confirmed_nbp_rate_yields_no_real_rate():
    rows = observations("NBP", "CPI")
    for active, ending in [(False, "2026-10-31"), (True, "2025-12-31")]:
        rows[0]["is_current_table"] = active
        rows[1].update(period_start=ending[:8] + "01", period_end=ending)
        registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
        assert not ff.build_derived_facts(registry, as_of=AS_OF)


def test_approved_registry_validates_randomized_inputs_and_model_selections():
    rng = random.Random(805134)
    for _ in range(50):
        rows = observations("CPI", "CPI_PREVIOUS", "GDP_YOY", "NBP")
        for row in rows:
            row["value_decimal"] = str(Decimal(rng.randrange(-40, 100)) / 10)
        comparable = rng.choice((True, False))
        rows[0]["metadata"] = {"gus_dbw_przekroj": 1722}
        rows[1]["metadata"] = {"gus_dbw_przekroj": 1722 if comparable else 736}
        rows[-1]["is_current_table"] = True
        registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
        derived = ff.build_derived_facts(registry, as_of=AS_OF)
        approved = ff.build_analysis_registry(registry, derived, as_of=AS_OF)
        for key, entry in approved.items():
            assert key == entry.analysis_id
            expected = ff._compose_claim(
                {"rule": entry.rule, "fact_ids": list(entry.fact_ids)}, registry, derived, AS_OF,
            )
            assert entry.text.startswith(expected + " Podstawa: ")
            assert entry.allowed_sections
            if not comparable:
                assert not {"CPI", "CPI_PREVIOUS"} <= set(entry.fact_ids)
            assert entry.rule not in {"higher", "lower"}
        options = [key for key, entry in approved.items() if "2" in entry.allowed_sections]
        selected = rng.sample(options, min(3, len(options)))
        unknown = "<script>unknown()</script>"
        selected.insert(rng.randrange(len(selected) + 1), unknown)
        warnings = []
        rendered = ff.validate_and_render(
            live_candidate({"type": "analysis", "analysis_ids": selected}), registry, derived, {},
            as_of=AS_OF, approved=approved, warnings=warnings,
        )
        assert len(warnings) == 1 and warnings[0]["analysis_id"] == unknown
        assert unknown not in rendered["2"]
        offsets = [rendered["2"].index(approved[key].text) for key in selected if key in approved]
        assert offsets == sorted(offsets)
        with pytest.raises(TypeError):
            approved["bad"] = None


def test_unjustified_analysis_does_not_prevent_live_report(tmp_path, monkeypatch):
    rows = observations("CPI")
    rows[0].update(period_start="2025-12-01", period_end="2025-12-31")
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch, rows)

    def select(country, context):
        assert not any(context["approved_analyses"].values())
        return live_candidate(
            {"type": "analysis", "analysis_ids": []},
            {"type": "analysis", "analysis_ids": ['<img src=x onerror="alert(1)">']},
            {"type": "analysis", "claims": [{"rule": "inflation_positive", "fact_ids": ["CPI"]}]},
        )

    monkeypatch.setattr(pipeline.evaluator, "_run_fact_first_synthesis", select)
    path = tmp_path / "report.html"
    result = pipeline.run(output_html_path=str(path))
    assert result.success, result.errors
    assert storage.get_latest_report("PL")["publication_status"] == "PUBLISHED"
    rendered = path.read_text(encoding="utf-8")
    assert "Ostrzeżenie walidacji" in rendered and "Pominięto 2" in rendered
    assert "onerror=" not in rendered and "Dodatnia inflacja oznacza" not in rendered
    saved = json.loads((tmp_path / "diagnostics" / f"{result.run_id}.json").read_text(encoding="utf-8"))
    assert saved["status"] == "ACCEPTED_WITH_WARNINGS"
    warnings = []
    replay_snapshot(saved, warnings=warnings)
    assert [item["condition"] for item in warnings] == ["known_analysis_id", "analysis_ids_shape"]


def test_missing_required_fact_still_blocks_even_when_optional_fact_can_be_omitted():
    rows = observations("CPI")
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    candidate = live_candidate({"type": "analysis", "analysis_ids": ["unknown"]},
                               {"type": "fact", "fact_id": "invented"})
    with pytest.raises(ff.FactValidationError, match="INVALID_FACT_REGISTRY"):
        ff.validate_and_render(candidate, registry, {}, {"prices": [("PL_CPI_YOY", "missing")]},
                               as_of=AS_OF, approved={})


@pytest.mark.parametrize("block", [
    {"type": "fact", "fact_id": "invented"},
    {"type": "derived_fact", "fact_id": "CPI"},
    {"type": "comparison", "fact_ids": ["CPI", "invented"]},
])
def test_unknown_optional_fact_omits_entire_block_and_preserves_required_data(block):
    rows = observations("CPI")
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    warnings = []
    sections = ff.validate_and_render(
        live_candidate(block), registry, {}, {"prices": [("PL_CPI_YOY", "CPI")]},
        as_of=AS_OF, approved={}, warnings=warnings,
    )
    assert warnings[0]["code"] == "OPTIONAL_FACT_OMITTED"
    assert warnings[0]["block_type"] == block["type"]
    assert "3,7%" in sections["3"] and "3,7%" not in sections["2"]


@pytest.mark.parametrize(("block", "code"), [
    ({"type": "fact", "fact_id": 1}, "INVALID_FACT_IDS"),
    ({"type": "derived_fact"}, "INVALID_BLOCK"),
    ({"type": "comparison", "fact_ids": ["CPI", "CPI"]}, "INVALID_FACT_IDS"),
    ({"type": "missing_data", "indicator_code": "PL_CPI_YOY"}, "FALSE_MISSING_DATA"),
    ({"type": "unexpected"}, "INVALID_BLOCK"),
])
def test_malformed_live_blocks_and_false_gaps_fail_validation(block, code):
    rows = observations("CPI")
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    with pytest.raises(ff.FactValidationError, match=code):
        ff.validate_and_render(live_candidate(block), registry, {}, {}, as_of=AS_OF, approved={})


def test_approved_registry_uses_latest_cpi_and_labels_both_periods_in_comparison():
    rows = observations("CPI", "CPI_PREVIOUS", "NBP")
    rows[-1]["is_current_table"] = True
    registry = ff.build_fact_registry(rows, ff.build_fact_citations(rows), run_id=RUN, as_of=AS_OF)
    assert ff._recent(registry["CPI_PREVIOUS"], AS_OF, registry)
    derived = ff.build_derived_facts(registry, as_of=AS_OF)
    approved = ff.build_analysis_registry(registry, derived, as_of=AS_OF)
    assert not any(entry.fact_ids == ("CPI_PREVIOUS",) for entry in approved.values())
    trend = next(entry for entry in approved.values() if entry.rule == "inflation_accelerating")
    assert trend.fact_ids == ("CPI_PREVIOUS", "CPI")
    assert all(text in trend.text for text in ("wrzesień 2026", "październik 2026", registry["CPI"].label))
    real = next(entry for entry in approved.values() if entry.rule == "real_rate_positive")
    assert real.allowed_sections == ("3.credits",)
    assert derived[real.fact_ids[0]].value_decimal == Decimal("0.30")
    assert len(real.citations) == 2 and "październik 2026" in real.text and "05.10.2026" in real.text


@pytest.mark.parametrize("wrong_section", [False, True])
def test_live_incomplete_analysis_is_published_as_partial(tmp_path, monkeypatch, wrong_section):
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch)
    monkeypatch.setattr(pipeline, "search_enrichment", lambda *_: [{"title": "Kontekst testowy"}])

    def select(country, context):
        option = context["approved_analyses"]["3.prices"][0]
        assert option not in context["approved_analyses"]["3.credits"]
        if wrong_section:
            return live_candidate({"type": "analysis", "analysis_ids": [option["analysis_id"]]}, scope="3.credits")
        return live_candidate()

    monkeypatch.setattr(pipeline.evaluator, "_run_fact_first_synthesis", select)
    result = pipeline.run(output_html_path=str(tmp_path / "report.html"))
    assert result.success and result.status == "PARTIAL"
    assert "Analiza niekompletna" in result.report_html and "3,7%" in result.report_html
    assert "Dodatnia inflacja oznacza" not in result.report_html
    report_meta = json.loads(storage.get_latest_report("PL")["model_metadata_json"])
    summary = json.loads(pipeline.diagnostics.summary_path.read_text(encoding="utf-8"))
    for metadata in (report_meta, summary):
        assert metadata["analysis_status"] == "INCOMPLETE"
        assert metadata["generation_mode"] == "LIVE_AI_ANALYSIS_INCOMPLETE"
        assert [warning["condition"] for warning in metadata["analysis_warnings"]] == (
            ["allowed_section"] if wrong_section else []
        )


@pytest.mark.parametrize("model", ["gpt-4.1", "gpt-6-sol"])
def test_supported_model_structured_schema_enumerates_only_approved_ids(model):
    context = {"facts": [{"fact_id": "CPI", "input_ids": []}],
               "approved_analyses": {"3.prices": [{"analysis_id": "A_CPI", "text": "verified"}]}, "requirements": {}}
    schema = EconomyEvaluator._fact_first_response_format(model, context)["json_schema"]
    sections = schema["schema"]["properties"]["sections"]["properties"]
    variants = sections["3"]["properties"]["prices"]["items"]["anyOf"]
    analysis = next(item for item in variants if item["properties"]["type"]["enum"] == ["analysis"])
    assert schema["strict"] and analysis["additionalProperties"] is False
    assert analysis["properties"]["analysis_ids"]["items"]["enum"] == ["A_CPI"]
    assert all(item["properties"]["type"]["enum"] != ["analysis"] for item in sections["2"]["items"]["anyOf"])
    context["facts"] = []
    empty = EconomyEvaluator._fact_first_response_format(model, context)["json_schema"]
    assert empty["schema"]["properties"]["sections"]["properties"]["2"]["maxItems"] == 0


def test_professional_overview_keeps_archival_cpi_out_of_current_kpis():
    rows = observations("CPI", "GDP_YOY", "NBP")
    rows[0].update(period_start="2025-12-01", period_end="2025-12-31")
    rows[2].update(period_start="2026-03-05", period_end="2026-03-05", is_current_table=True)
    citations = ff.build_fact_citations(rows)
    registry = ff.build_fact_registry(rows, citations, run_id=RUN, as_of=AS_OF)
    plan = ReportIndicatorPolicy.evaluate(rows, citations, "06.12.2026")
    requirements = ReportIndicatorPolicy.fact_requirements(plan)
    overview = ff.report_overview(registry, requirements, as_of=AS_OF, verified_at="")
    assert overview["kpis"][1]["value"] == "Niedostępny"
    assert overview["kpis"][2]["period"] == "Od 05.03.2026"
    assert overview["kpis"][2]["status"] == "Decyzja obowiązująca"
    rendered = replay_snapshot(snapshot(professional_candidate({"rule": "gdp_positive", "fact_ids": ["GDP_YOY"]}), rows))
    assert "Brak aktualnego odczytu: Inflacja CPI" in rendered["3"]
    assert "Kontekst historyczny" in rendered["1"] and "grudzień 2025" in rendered["1"]
    with pytest.raises(ff.FactValidationError, match="UNSUPPORTED_ANALYSIS"):
        replay_snapshot(snapshot(professional_candidate({"rule": "inflation_positive", "fact_ids": ["CPI"]}), rows))


def test_production_live_rejection_saves_replay_and_preserves_existing_html(tmp_path, monkeypatch):
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch)
    monkeypatch.setattr(pipeline.evaluator, "_run_fact_first_synthesis", lambda *args: "{")
    path = tmp_path / "report.html"
    path.write_bytes(b"previous")
    result = pipeline.run(output_html_path=str(path))
    assert not result.success and result.status == "FAILED"
    assert storage.get_latest_report("PL") is None
    verified = storage.get_latest_verified_observations("PL", run_id=result.run_id)
    assert [(row["observation_id"], row["value_decimal"]) for row in verified] == [("CPI", "3.7")]
    assert path.read_bytes() == b"previous"
    saved = json.loads((tmp_path / "diagnostics" / f"{result.run_id}.json").read_text(encoding="utf-8"))
    with pytest.raises(ff.FactValidationError, match=saved["error_code"]):
        replay_snapshot(saved)
    from app import server
    with server.test_client() as client:
        assert client.get(f"/instance/diagnostics/{result.run_id}.json").status_code == 404


@pytest.mark.parametrize("failure_point", ["save_report", "replace_html", "mark_report_published"])
def test_failed_publication_preserves_previous_html(tmp_path, monkeypatch, failure_point):
    pipeline, storage = pipeline_for_test(tmp_path, monkeypatch)
    path = tmp_path / "report.html"
    if failure_point == "save_report":
        def fail_save(*args, **kwargs):
            raise OSError("test I/O failure")
        monkeypatch.setattr(storage, failure_point, fail_save)
    elif failure_point == "replace_html":
        original_replace = os.replace

        def fail_html_replace(source, target):
            if target == str(path):
                raise OSError("test HTML I/O failure")
            return original_replace(source, target)

        monkeypatch.setattr(os, "replace", fail_html_replace)
    else:
        monkeypatch.setattr(storage, failure_point, lambda _: False)
    path.write_bytes(b"previous\r\nreport")
    result = pipeline.run(output_html_path=str(path))
    assert not result.success and result.status == "FAILED"
    assert storage.get_latest_report("PL") is None
    assert path.read_bytes() == b"previous\r\nreport"
    assert not list(tmp_path.glob("report.html.*"))
