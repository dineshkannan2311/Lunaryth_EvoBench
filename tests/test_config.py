import pytest

from evobench.shared.config import MissingKeyError, load_settings

YAML = """
default: {provider: gemini, model: gemini-4-argon, temperature: 0.2}
agents:
  reader: {model: gemini-3.8-flash}
  developer: {provider: claude, model: claude-sonnet-5-5}
fairness_students:
  - {provider: openai, model: some-gpt}
"""


def write(tmp_path, text=YAML):
    p = tmp_path / "models.yaml"
    p.write_text(text)
    return p


def test_overrides_and_defaults(tmp_path):
    s = load_settings(write(tmp_path), require_keys=False)
    assert s.for_agent("reader").model == "gemini-3.8-flash"
    assert s.for_agent("reader").provider == "gemini"
    assert s.for_agent("developer").provider == "claude"
    assert s.for_agent("tester").model == "gemini-4-argon"
    assert s.providers_in_use() == {"gemini", "claude", "openai"}


def test_missing_keys_are_reported(tmp_path, monkeypatch):
    # Look for .env in an empty folder, so the real project .env cannot refill the keys.
    monkeypatch.setattr("evobench.shared.config.PROJECT_ROOT", tmp_path)
    for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    with pytest.raises(MissingKeyError) as e:
        load_settings(write(tmp_path), require_keys=True)
    assert "ANTHROPIC_API_KEY" in str(e.value) and "OPENAI_API_KEY" in str(e.value)


def test_provider_switch_needs_a_model(tmp_path):
    s = load_settings(write(tmp_path, "default: {provider: gemini, model: g}\nagents:\n  tester: {provider: claude}\n"),
                      require_keys=False)
    with pytest.raises(ValueError):
        s.for_agent("tester")


def test_unknown_agent(tmp_path):
    s = load_settings(write(tmp_path), require_keys=False)
    with pytest.raises(ValueError):
        s.for_agent("nobody")
