"""Testy offline konfiguracji modelu OpenAI API."""

import importlib
import pytest
from langchain_core.runnables import RunnableLambda
import config
from modules import evaluator as evaluator_module
from modules.evaluator import EconomyEvaluator
from modules.data_fetcher import EconomyDataFetcher
from modules.gpt_fetcher import OpenAIDataFetcher
from modules.sources import PolishEconomySourceChecker
from modules.diagnostics import base_run_summary
from modules.pipeline_v2 import MacroPipelineV2
from modules.storage_v2 import SQLiteV2Storage


def test_default_openai_model_is_gpt_6_sol():
    """Domyślny model w konfiguracji to gpt-6-sol."""
    assert config.OPENAI_MODEL == "gpt-6-sol"
    assert config.DEFAULT_OPENAI_MODEL == "gpt-6-sol"


def test_openai_model_can_be_overridden_via_env(monkeypatch):
    """Zmienna środowiskowa OPENAI_MODEL pozwala na zmianę modelu bez edycji kodu."""
    monkeypatch.setenv("OPENAI_MODEL", "custom-economic-model-v1")
    reloaded_config = importlib.reload(config)
    try:
        assert reloaded_config.OPENAI_MODEL == "custom-economic-model-v1"
        assert reloaded_config.DEFAULT_OPENAI_MODEL == "custom-economic-model-v1"
    finally:
        monkeypatch.delenv("OPENAI_MODEL", raising=False)
        importlib.reload(config)


def test_evaluator_uses_configured_model_and_omits_temperature_for_reasoning_models(monkeypatch):
    """Dla modeli reasoning (np. gpt-6-sol) parametr temperature nie jest przekazywany do ChatOpenAI."""
    monkeypatch.setattr(config, "OPENAI_MODEL", "gpt-6-sol")
    monkeypatch.setattr(config, "DEFAULT_OPENAI_MODEL", "gpt-6-sol")
    captured = {}

    def fake_chat_openai(**kwargs):
        captured.update(kwargs)
        return RunnableLambda(lambda _: '{"claims": [], "sections": {"1": "A", "2": "B", "3": "C", "4": "D", "5": "E"}}')

    monkeypatch.setattr(evaluator_module, "ChatOpenAI", fake_chat_openai)

    evaluator = EconomyEvaluator()
    evaluator._run_llm_synthesis(
        country="Polska",
        report_date="26.11.2026",
        periods_summary="październik 2026",
        chronological_context="test",
        allow_fallback=False,
    )

    assert captured["model"] == "gpt-6-sol"
    assert captured["streaming"] is True
    assert "temperature" not in captured
    assert captured.get("model_kwargs", {}).get("response_format") == {"type": "json_object"}


def test_evaluator_retains_temperature_for_legacy_models(monkeypatch):
    """Dla modeli tradycyjnych (np. gpt-4o) parametr temperature=0.2 jest przekazywany poprawnie."""
    monkeypatch.setattr(config, "OPENAI_MODEL", "gpt-4o")
    monkeypatch.setattr(config, "DEFAULT_OPENAI_MODEL", "gpt-4o")
    captured = {}

    def fake_chat_openai(**kwargs):
        captured.update(kwargs)
        return RunnableLambda(lambda _: '{"claims": [], "sections": {"1": "A", "2": "B", "3": "C", "4": "D", "5": "E"}}')

    monkeypatch.setattr(evaluator_module, "ChatOpenAI", fake_chat_openai)

    evaluator = EconomyEvaluator()
    evaluator._run_llm_synthesis(
        country="Polska",
        report_date="26.11.2026",
        periods_summary="październik 2026",
        chronological_context="test",
        allow_fallback=False,
    )

    assert captured["model"] == "gpt-4o"
    assert captured["streaming"] is True
    assert captured["temperature"] == 0.2
    assert captured.get("model_kwargs", {}).get("response_format") == {"type": "json_object"}


def test_offline_mode_does_not_instantiate_chat_openai(tmp_path, monkeypatch):
    """W trybie offline (offline_mode=True) klient ChatOpenAI nie jest w ogóle tworzony ani wywoływany."""
    db_path = str(tmp_path / "test_offline.db")
    storage = SQLiteV2Storage(db_path=db_path)

    chat_openai_called = False

    def explode_on_chat_openai(**kwargs):
        nonlocal chat_openai_called
        chat_openai_called = True
        raise RuntimeError("ChatOpenAI NIE MOŻE być wywołany w trybie offline!")

    monkeypatch.setattr(evaluator_module, "ChatOpenAI", explode_on_chat_openai)

    pipeline = MacroPipelineV2(
        db=storage,
        offline_mode=True,
        diagnostics_dir=tmp_path / "diag",
    )

    result = pipeline.run(
        country="Polska",
        output_html_path=str(tmp_path / "report.html"),
    )

    assert chat_openai_called is False
    assert result.status == "COMPLETED"
    assert result.report_id is not None


def test_modules_fetchers_respect_configured_model(monkeypatch):
    """Moduły pomocnicze (DataFetcher, GPTFetcher, SourceChecker) respektują skonfigurowany model."""
    captured_instances = []

    class MockLLM(RunnableLambda):
        def with_structured_output(self, schema):
            return self

    def mock_chat_openai(**kwargs):
        captured_instances.append(kwargs)
        return MockLLM(lambda _: None)

    from modules import data_fetcher as df_mod
    from modules import gpt_fetcher as gf_mod
    from modules import sources as src_mod

    monkeypatch.setattr(df_mod, "ChatOpenAI", mock_chat_openai)
    monkeypatch.setattr(gf_mod, "ChatOpenAI", mock_chat_openai)
    monkeypatch.setattr(src_mod, "ChatOpenAI", mock_chat_openai)

    monkeypatch.setattr(config, "OPENAI_MODEL", "gpt-6-sol")
    monkeypatch.setattr(config, "DEFAULT_OPENAI_MODEL", "gpt-6-sol")

    EconomyDataFetcher()
    OpenAIDataFetcher()
    PolishEconomySourceChecker()

    assert len(captured_instances) == 3
    for inst in captured_instances:
        assert inst["model"] == "gpt-6-sol"
        assert "temperature" not in inst


def test_diagnostics_summary_records_configured_model(monkeypatch):
    """Podsumowanie diagnostyczne base_run_summary rejestruje poprawny identyfikator modelu."""
    monkeypatch.setattr(config, "OPENAI_MODEL", "gpt-6-sol")
    summary = base_run_summary(run_id="RUN_TEST", offline_mode=False)
    assert summary["model"] == "gpt-6-sol"
