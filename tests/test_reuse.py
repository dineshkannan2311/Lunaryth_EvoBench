"""After a rule fix, a saved answer from an earlier try that now passes is used, with no new AI call."""

import json

import pytest
from pydantic import BaseModel

from evobench.shared.agent_runner import AgentRejectedError, ask_checked
from evobench.shared.llm.base import LLMResult
from evobench.shared.llm.cache import CachedClient


class Ans(BaseModel):
    n: int


class _Counting:
    def __init__(self):
        self.calls = 0

    def complete(self, prompt, *, system="", json_schema=None):
        self.calls += 1
        return LLMResult(text=json.dumps({"n": self.calls}), provider="f", model="m", input_tokens=1, output_tokens=1)


def test_saved_answer_that_passes_new_rules_is_reused(tmp_path, monkeypatch):
    monkeypatch.delenv("EVOBENCH_TOKEN_BUDGET", raising=False)
    inner = _Counting()
    client = CachedClient(inner, "f", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    strict = lambda a: [f"bad {a.n}"]                  # noqa: E731 - old rule: nothing passes
    with pytest.raises(AgentRejectedError):
        ask_checked(client, agent="developer", system="s", prompt="p", schema=Ans, check=strict)
    assert inner.calls == 3                              # answers n=1, 2, 3 saved
    fixed = lambda a: [] if a.n == 2 else ["no"]       # noqa: E731 - the fixed rule accepts try 2
    got = ask_checked(client, agent="developer", system="s", prompt="p", schema=Ans, check=fixed)
    assert got.value.n == 2 and inner.calls == 3        # no new call
    assert got.record.attempts[0].reused and got.record.accepted
