"""Replay a saved fact-first candidate without opening an application database."""

import argparse
from datetime import date, datetime, time
import json
from pathlib import Path

from modules import fact_first
from modules.report_indicator_policy import ReportIndicatorPolicy


def replay_snapshot(snapshot, *, warnings=None, analysis_metadata=None, html_path=None):
    version = snapshot.get("version")
    if version not in (fact_first.VERSION, fact_first.PROFESSIONAL_VERSION, fact_first.LIVE_VERSION,
                       fact_first.REASONING_VERSION):
        raise fact_first.FactValidationError("UNSUPPORTED_VERSION", "Nieznana wersja migawki.")
    run_id = snapshot["run_id"]
    as_of = date.fromisoformat(snapshot["as_of"])
    observations = snapshot["observations"]
    citations = snapshot["citations"]
    registry = fact_first.build_fact_registry(observations, citations, run_id=run_id, as_of=as_of)
    derived = fact_first.build_derived_facts(
        registry, as_of=as_of, legacy=version in (fact_first.VERSION, fact_first.PROFESSIONAL_VERSION),
    )
    approved = fact_first.build_analysis_registry(registry, derived, as_of=as_of) if version == fact_first.LIVE_VERSION else None
    plan = ReportIndicatorPolicy.evaluate(
        observations, citations, as_of.strftime("%d.%m.%Y"),
        now=datetime.combine(as_of, time.min), country_code="PL", run_id=run_id,
    )
    requirements = ReportIndicatorPolicy.fact_requirements(plan)
    warnings = [] if warnings is None else warnings
    sections = fact_first.validate_and_render(
        snapshot["candidate"], registry, derived, requirements, as_of=as_of,
        expected_version=None if version == fact_first.VERSION else version,
        approved=approved, warnings=warnings, analysis_metadata=analysis_metadata,
    )
    if html_path is not None:
        from app import build_html_template
        from modules.evaluator import EconomyEvaluator

        report_date = as_of.strftime("%d.%m.%Y")
        overview = fact_first.report_overview(
            registry, requirements, as_of=as_of,
            verified_at=max((row.get("validated_at_utc") or "" for row in observations), default=""),
        )
        overview["publication_date"] = report_date
        display_citations = []
        for citation in citations:
            fact = registry.get(citation.get("observation_id"))
            if fact:
                display_citations.append({
                    **citation, "indicator_name": fact.label, "period": fact_first.published_period(fact),
                })
        display_sections = dict(sections)
        if warnings:
            display_sections["5"] += (
                f"\n\nOstrzeżenie walidacji: Pominięto {len(warnings)} nieprawidłowych wyborów opcjonalnych bloków lub wniosków."
            )
        country = snapshot.get("country", "Polska")
        assembled = EconomyEvaluator()._assemble_report_from_sections(
            country, report_date, snapshot.get("periods_summary") or plan.executive_horizon_summary,
            display_sections, display_citations, overview=overview,
        )
        report = f"{fact_first.REPORT_METADATA_PREFIX}{json.dumps(overview, ensure_ascii=False)}\n{assembled}"
        Path(html_path).write_text(build_html_template(report, country), encoding="utf-8")
    return sections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--html", type=Path, help="Zapis lokalnego podglądu HTML.")
    args = parser.parse_args()
    warnings = []
    analysis_metadata = {}
    try:
        sections = replay_snapshot(json.loads(args.snapshot.read_text(encoding="utf-8")),
                                   warnings=warnings, analysis_metadata=analysis_metadata, html_path=args.html)
    except fact_first.FactValidationError as error:
        print(json.dumps({"status": "REJECTED", "error_code": error.code, "details": error.details}))
        return 1
    print(json.dumps({"status": "ACCEPTED_WITH_WARNINGS" if warnings else "ACCEPTED",
                      "sections": sections, "warnings": warnings, **analysis_metadata}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
