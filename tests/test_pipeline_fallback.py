"""Офлайн-проверки fallback: пайплайн запускается без ключей и при ошибке API."""

import pytest

import main
from agents.arbitrator import ArbitratorAgent
from agents.classifier import ClassifierAgent
from agents.worker import WorkerAgent
from core.budget import BudgetManager
from core.config import config
from core.llm_client import LLMResult
from core.contracts import UsageSource


@pytest.fixture
def no_keys(monkeypatch):
    monkeypatch.setattr(config, "classifier_api_key", "")
    monkeypatch.setattr(config, "api_key_worker", "")
    monkeypatch.setattr(config, "api_key_arbitrator", "")


def test_classifier_regex_fallback_without_key(no_keys):
    classifier = ClassifierAgent()
    routing = classifier.classify("Сколько будет 2+2?", "req_test")
    assert routing["source"] == "regex_fallback"
    assert routing["tier"] == "simple"

    routing = classifier.classify("Проанализируй архитектуру системы", "req_test2")
    assert routing["tier"] == "complex"


def test_worker_stub_on_api_error(monkeypatch):
    monkeypatch.setattr(config, "api_key_worker", "test-key")

    def fail(*args, **kwargs):
        return LLMResult(
            content="",
            model=config.worker_model_name,
            prompt_tokens=0,
            completion_tokens=0,
            cached_input_tokens=0,
            latency_ms=5,
            usage_source=UsageSource.UNAVAILABLE,
            success=False,
            error="connection refused",
        )

    monkeypatch.setattr("agents.worker.chat_completion", fail)
    worker = WorkerAgent(budget_manager=BudgetManager())
    response = worker.generate("Привет", request_id="req_err", attempt=0)
    assert response.success  # заглушка не роняет пайплайн
    assert "Заглушка" in response.content
    assert response.error == "connection refused"


def test_arbitrator_stub_without_key(no_keys):
    arbitrator = ArbitratorAgent()
    response = arbitrator.answer("Сложный запрос", "req_stub")
    assert response.success
    assert "Заглушка" in response.content


def test_pipeline_runs_without_keys(no_keys):
    result = main.run_cascade("Столица Франции?")
    assert "content" in result
    assert result["tier"] in {"simple", "complex"}
