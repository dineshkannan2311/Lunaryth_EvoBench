"""Escalation: when the developer's own model fails every attempt, one more try goes to the 'escalation' model."""

import json

import pytest

from evobench.m3_forward_engineering import station
from evobench.shared.agent_runner import AgentRecord, AgentRejectedError, Attempt
from evobench.shared.config import ModelChoice, PartialChoice, Settings


def _settings(escalation: bool = True) -> Settings:
    agents = {"escalation": PartialChoice(provider="deepseek", model="gpt-5")} if escalation else {}
    return Settings(default=ModelChoice(provider="deepseek", model="DeepSeek-V4-Pro"), agents=agents)


def _rejected() -> AgentRejectedError:
    return AgentRejectedError(AgentRecord(agent="developer", provider="deepseek", model="DeepSeek-V4-Pro",
                                          accepted=False, attempts=[Attempt(number=1, problems=["empty patch"])]))


def test_escalation_retries_with_the_stronger_model(tmp_path, monkeypatch):
    seen = {}

    def fake(role, folder, target, settings, brief, agent=None):
        seen.update(agent=agent, brief=brief)
        return "ok"

    monkeypatch.setattr(station, "_api_developer", fake)
    assert station._escalate("developer", tmp_path, None, _settings(), "BRIEF", _rejected()) == "ok"
    assert seen["agent"] == "escalation" and "empty patch" in seen["brief"]
    note = json.loads((tmp_path / "escalation.json").read_text(encoding="utf-8"))
    assert note["to"] == "deepseek/gpt-5" and note["result"] == "accepted"


def test_no_escalation_model_means_the_first_failure_stands(tmp_path):
    err = _rejected()
    with pytest.raises(AgentRejectedError) as got:
        station._escalate("developer", tmp_path, None, _settings(escalation=False), "BRIEF", err)
    assert got.value is err
    assert not (tmp_path / "escalation.json").exists()
