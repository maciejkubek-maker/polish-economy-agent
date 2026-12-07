"""Reproduce the offline V6 acceptance sample using the recorded ingestion run."""

import argparse
import datetime
import json
from pathlib import Path
import socket
import sqlite3
from unittest.mock import patch

import config
from app import build_html_template
from modules import evaluator
from modules.storage_v2 import SQLiteV2Storage


class Clock(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 7, 16, 5, 41, tzinfo=tz)


class ReadOnly(SQLiteV2Storage):
    def __init__(self, path):
        self.uri = path.resolve().as_uri() + "?mode=ro"

    def get_connection(self):
        return sqlite3.connect(self.uri, uri=True)


class Replay(evaluator.EconomyEvaluator):
    calls = 0

    def _run_fact_first_synthesis(self, country, context):
        self.calls += 1
        facts = {}
        for f in context["facts"]:
            facts.setdefault(f["indicator_code"], f)
        history = [f for f in context["facts"] if f["indicator_code"] == "PL_GDP_QOQ"]
        print("GDP history:", [(f["period_end"], f["value_decimal"]) for f in history[:2]])
        print("Trusted facts:", len(context["facts"]), "including derived:",
              sum(bool(fact["input_ids"]) for fact in context["facts"]))

        def claim(id, kind, text, codes, reason=None, uncertainty="MEDIUM", assumptions=(),
                  horizon=None, checks=(), role=None):
            support = [facts[code] for code in codes]
            return {"type": "claim", "claim": {
                "claim_id": id, "claim_type": kind, "text": text,
                "supporting_fact_ids": [f["fact_id"] for f in support],
                "supporting_source_ids": sorted({src for f in support for src in f["source_ids"]}),
                "assumptions": list(assumptions), "uncertainty": uncertainty, "reason_for_uncertainty": reason,
                "time_horizon": horizon, "verification_conditions": list(checks), "scenario_role": role,
            }}

        gdp, qoq, cpi = "PL_GDP_YOY", "PL_GDP_QOQ", "PL_CPI_YOY"
        rate = "PL_NBP_REFERENCE_RATE"
        body = {
            "1": [
                {"type": "comparison", "fact_ids": [fact["fact_id"] for fact in history[:2]]},
                claim("activity", "INTERPRETATION",
                      "Wzrost produkcji w ujęciu rocznym i kwartalnym przemawia za kontynuacją ekspansji. "
                      "Dodatnia inflacja ogranicza jednak pole do wniosku, że poprawę odczuły wszystkie gospodarstwa.",
                      (gdp, qoq, cpi), "PKB jest miarą zagregowaną, a odczyty cen i produkcji obejmują różne okresy."),
            ],
            "2": [
                claim("causality", "LIMITATION",
                      "Współwystępowanie wzrostu produkcji i dodatniej inflacji nie rozstrzyga, czy źródłem presji cenowej był popyt.",
                      (gdp, cpi), "Brakuje struktury wzrostu oraz rozbicia inflacji na kategorie."),
            ],
            "3": {
                "credits": [claim("real-rate", "DERIVED_FACT", None, ("PL_REAL_INTEREST_RATE",), uncertainty=None)],
                "prices": [claim("purchasing-power", "INFERENCE",
                                 "Dodatnia inflacja uszczupla siłę nabywczą budżetu przy niezmienionym dochodzie nominalnym.",
                                 (cpi,), "Osobisty koszyk wydatków może odbiegać od koszyka GUS.",
                                 assumptions=("Dochód nominalny jest stały.",))],
                "employment": [claim("labour-measures", "LIMITATION",
                                     "Rejestry urzędów pracy i badanie aktywności ekonomicznej obejmują inaczej zdefiniowane grupy. "
                                     "Różnica odczytów sama nie świadczy o pogorszeniu rynku pracy.",
                                     ("PL_UNEMPLOYMENT_LFS_RATE", "PL_UNEMPLOYMENT_REGISTERED_RATE"),
                                     "Szeregi różnią się metodologią i sposobem wyrównania sezonowego.", uncertainty="LOW")],
            },
            "4": [
                claim("demand", "HYPOTHESIS",
                      "Utrzymanie wzrostu sprzedaży mogłoby poprawić wykorzystanie mocy produkcyjnych, lecz efekt dla marż zależy od kosztów.",
                      (gdp, cpi), "Dane zagregowane nie ujawniają dynamiki sprzedaży ani kosztów poszczególnych branż.",
                      uncertainty="HIGH", assumptions=("Obroty w ujęciu realnym rosną także w danej branży.",),
                      horizon="Najbliższy kwartał", checks=("Porównaj realną sprzedaż, wolumen produkcji i marże branżowe.",)),
            ],
            "5": [
                claim("baseline", "SCENARIO",
                      "Jeżeli popyt utrzyma się, a presja cenowa będzie stopniowo słabła, wzrost aktywności może się utrzymać. "
                      "Przemawiają za tym oba ujęcia dynamiki PKB. Dodatnia inflacja ogranicza jednak tempo odbudowy siły nabywczej.",
                      (gdp, qoq, cpi), "Brak kolejnego odczytu CPI oraz danych o wkładzie konsumpcji i inwestycji.",
                      role="BASELINE", horizon="Najbliższy kwartał",
                      assumptions=("Brak nowego dużego szoku cenowego.", "Popyt krajowy pozostaje odporny."),
                      checks=("Sprawdź następny odczyt CPI oraz składniki kwartalnego wzrostu PKB.",)),
                claim("alternative", "SCENARIO",
                      "Jeżeli presja cenowa się utrzyma i zaostrzą się warunki finansowania, słabsza konsumpcja i inwestycje mogą spowolnić wzrost. "
                      "Punktem wyjścia jest dodatnia inflacja. Bieżące tempo PKB przemawia przeciw wnioskowi o trwającym spadku produkcji.",
                      (gdp, cpi, rate), "Stopa referencyjna jest tylko jednym z czynników determinujących warunki kredytowania.",
                      role="ALTERNATIVE", horizon="Najbliższy kwartał", uncertainty="HIGH",
                      assumptions=("Presja cenowa nie słabnie.", "Koszt nowego kredytu dla firm i gospodarstw rośnie."),
                      checks=("Sprawdź kolejne odczyty CPI, oprocentowanie nowych kredytów i dynamikę inwestycji.",)),
            ],
        }
        return json.dumps({"version": context["version"], "sections": body}, ensure_ascii=False)


def block_network(*args, **kwargs):
    raise AssertionError("Unexpected network access")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    runner = Replay()
    with (patch.object(config, "OFFLINE_MODE", False), patch.object(evaluator.datetime, "datetime", Clock),
          patch.object(socket.socket, "connect", block_network), patch.object(socket.socket, "connect_ex", block_network)):
        report = runner.evaluate_from_v2(storage=ReadOnly(args.database), run_id="RUN_46a529fc9b23")
        html = build_html_template(report, "Polska")

    metadata = runner.last_generation_diagnostics
    assert runner.calls == 1 and metadata["analysis_status"] == "COMPLETE", metadata
    assert not metadata["analysis_warnings"], metadata
    assert "Scenariusz bazowy" in html and "Scenariusz alternatywny" in html and "0,25 p.p." in html
    intro = ("**Odtworzenie offline RUN_46a529fc9b23.** Narrację przygotowano do testu i przekazano przez atrapę GPT. "
             "Datą odniesienia jest data przebiegu. Prognozę punktową pominięto z powodu braku podstaw.\n\n")
    args.output.mkdir(parents=True, exist_ok=True)
    markdown = report.split("\n", 1)[1].replace("  \n", "\\\n")
    (args.output / "report.md").write_text(intro + markdown, encoding="utf-8")
    (args.output / "report.html").write_text(html, encoding="utf-8")
    (args.output / "claims.json").write_text(
        json.dumps(metadata["economic_claims"], ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print("Calls:", runner.calls, "claims:", len(metadata["economic_claims"]), "status:", metadata["analysis_status"])


if __name__ == "__main__":
    main()
