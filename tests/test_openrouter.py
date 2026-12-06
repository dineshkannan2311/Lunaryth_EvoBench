"""OpenRouter: one key, many AI companies (no network, no real key)."""

from evobench.m4_verification.evaluate import vendor
from evobench.shared.config import PROJECT_ROOT, ModelChoice, load_settings
from evobench.shared.llm import _raw_client, prices
from evobench.shared.llm.errors import classify


def test_request_and_settings(monkeypatch):
    monkeypatch.setenv("OPENROUTER_KEY", "not-a-real-key")
    settings = load_settings(PROJECT_ROOT / "config" / "models.openrouter.yaml")
    assert settings.providers_in_use() == {"openrouter"}
    gem = _raw_client(ModelChoice(provider="openrouter", model="google/gemini-4-hydrogen", effort="low"))
    req = gem.request("hi", "sys", {"type": "object"})
    assert req["temperature"] == 0.2 and req["max_tokens"] and req["response_format"] == {"type": "json_object"}
    assert req["extra_body"] == {"reasoning": {"effort": "low"}} and len(req["messages"]) == 2
    claude = _raw_client(ModelChoice(provider="openrouter", model="anthropic/claude-sonnet-5.5"))
    assert "temperature" not in claude.request("hi", "", None)       # these models accept only the default
    for student in settings.fairness_students:
        assert prices.cost(student.model, 1000, 1000) is not None    # the money limit needs a price


def test_company_price_and_no_credit():
    assert vendor("openrouter", "anthropic/claude-sonnet-5.5") == "claude"
    assert vendor("openrouter", "google/gemini-4-hydrogen") == vendor("gemini", "x") == "gemini"
    assert vendor("openrouter", "deepseek/deepseek-v4.1-flash") == "deepseek"
    assert prices.cost("google/gemma-4-31b-it:free", 10_000, 10_000) == 0
    assert classify(RuntimeError("Error code: 402 - Insufficient credits"))[0] == "no credit"
