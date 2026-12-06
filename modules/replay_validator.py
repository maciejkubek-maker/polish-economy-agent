"""Replay a saved fact-first candidate without opening an application database."""

import argparse
from datetime import date, datetime, time
import json
from pathlib import Path

from modules import fact_first
from modules.report_indicator_policy import ReportIndicatorPolicy


def replay_snapshot(snapshot):
    if snapshot.get("version") not in (fact_first.VERSION, fact_first.PROFESSIONAL_VERSION):
        raise fact_first.FactValidationError("UNSUPPORTED_VERSION", "Nieznana wersja migawki.")
    run_id = snapshot["run_id"]
    as_of = date.fromisoformat(snapshot["as_of"])
    observations = snapshot["observations"]
    citations = snapshot["citations"]
    registry = fact_first.build_fact_registry(observations, citations, run_id=run_id, as_of=as_of)
    derived = fact_first.build_derived_facts(registry, as_of=as_of)
    plan = ReportIndicatorPolicy.evaluate(
        observations, citations, as_of.strftime("%d.%m.%Y"),
        now=datetime.combine(as_of, time.min), country_code="PL", run_id=run_id,
    )
    return fact_first.validate_and_render(
        snapshot["candidate"], registry, derived, ReportIndicatorPolicy.fact_requirements(plan), as_of=as_of,
        expected_version=fact_first.PROFESSIONAL_VERSION if snapshot["version"] == fact_first.PROFESSIONAL_VERSION else None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        sections = replay_snapshot(json.loads(args.snapshot.read_text(encoding="utf-8")))
    except fact_first.FactValidationError as error:
        print(json.dumps({"status": "REJECTED", "error_code": error.code}))
        return 1
    print(json.dumps({"status": "ACCEPTED", "sections": sections}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
